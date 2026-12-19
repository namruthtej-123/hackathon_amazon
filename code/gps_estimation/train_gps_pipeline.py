"""
SINGLE-FILE PIPELINE: Estimate Indian Railways train positions every 20 minutes
between consecutive stops (A -> B).

1) Auto-downloads DataMeet stations.json and India OSM railway=rail track geometry
   (resumable 4-degree Overpass tiles, cached locally) on first run only.
2) Routes station pairs along the OSM rail graph (A* with haversine heuristic),
   falling back to great-circle interpolation when track is absent or >2.5x straight-line.
3) Streams estimated 20-minute positions to two Parquet outputs in the input folder:
   - segments_with_gps_estimates.parquet  (original columns + segment & JSON point list)
   - gps_points_20min_estimated.parquet   (long format, one row per estimated point)

IMPORTANT HONESTY NOTICE:
The input dataset contains NO real train GPS between stations. Every intermediate
position is an ESTIMATE assuming constant speed along OSM tracks or a great-circle
arc. Only station coordinates and recorded timestamps are real. Every output row
explicitly carries gps_is_estimate = True / is_estimate = True and position_method.

Usage (Windows PowerShell):
  python train_gps_pipeline.py --test     # Run built-in midnight-crossing & curved-track tests
  python train_gps_pipeline.py            # Run full pipeline on configured PARQUET
"""

from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import networkx as nx
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests
from scipy.spatial import cKDTree

# ------------------------------------------------------------------ CONFIG
PARQUET = r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\preprocessed\cleaned_train_dataset.parquet"
OUT_DIR = r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\gps_estimated"
STATIONS_URL = "https://raw.githubusercontent.com/datameet/railways/master/stations.json"
STATIONS_CACHE = os.path.join(OUT_DIR, "datameet_stations.json")
RAIL_GEOJSON = os.path.join(OUT_DIR, "india_rail.geojson")
AUTO_DOWNLOAD_TRACKS = True   # One-time resumable download from Overpass if RAIL_GEOJSON is missing

INTERVAL_MIN = 20             # Grid anchored to each segment's departure time
MAX_SPEED_KMH = 160.0         # Straight-line implied speed above this => implausible_speed
MAX_ROUTE_RATIO = 2.5         # Routed track length / straight-line above this => great_circle_fallback
MAX_SNAP_KM = 3.0             # Max distance from station to nearest OSM rail graph node
MIN_COMPONENT_NODES = 200     # Drop disconnected OSM fragments smaller than this
SELECTED_MONTHS = None        # Optional list e.g. [1, 2, 4, 5, 11, 12]; None = keep all rows in file
IST_TZ = timezone(timedelta(hours=5, minutes=30))
IST_ARROW_TZ = "+05:30"

# If arrival_reported / departure_reported is 100% NULL in the input parquet (as in the
# combined Indian Railways dataset), fall back to actual_* being non-null so real actual
# timestamps are not silently discarded. When boolean flags exist, they are strictly obeyed.
USE_ACTUAL_WHEN_REPORTED_COL_ALL_NULL = True

PROGRESS_EVERY = 100_000
POINTS_FLUSH_ROWS = 500_000   # Flush long-format points to ParquetWriter to keep RAM bounded

REQUIRED_COLUMNS = [
    "train_number",
    "start_date",
    "seq",
    "station_code",
    "scheduled_arrival",
    "scheduled_departure",
    "actual_arrival",
    "actual_departure",
    "arrival_reported",
    "departure_reported",
]

OVERPASS_MIRRORS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
]
INDIA_BBOX = (6.0, 68.0, 37.5, 98.0)  # (S, W, N, E)
TILE_DEG = 4.0
OVERPASS_QUERY = """[out:json][timeout:180];
way["railway"="rail"]["service"!~"yard|siding|spur|crossover"]({s},{w},{n},{e});
out geom;"""

TS_TYPE = pa.timestamp("ms", tz=IST_ARROW_TZ)

POINTS_SCHEMA = pa.schema([
    ("train_id", pa.string()),
    ("start_date", pa.date32()),
    ("timestamp", TS_TYPE),
    ("latitude", pa.float64()),
    ("longitude", pa.float64()),
    ("starting_station", pa.string()),
    ("next_station", pa.string()),
    ("departure_time", TS_TYPE),
    ("arrival_time", TS_TYPE),
    ("elapsed_travel_time_min", pa.float64()),
    ("total_segment_duration_min", pa.float64()),
    ("position_method", pa.string()),
    ("time_basis", pa.string()),
    ("is_estimate", pa.bool_()),
])


# ------------------------------------------------------------------ ATOMIC I/O
def atomic_write_json(path: str, obj: object) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


# ------------------------------------------------------------------ TIME HELPERS (PyArrow-native, Python 3.14 safe)
def parse_to_ist_ms_array(arr: pa.Array) -> pa.Array:
    """Convert any Arrow timestamp or ISO string array into timestamp[ms, tz=+05:30] safely on Windows."""
    t = arr.type
    if pa.types.is_timestamp(t):
        if t.tz is None:
            # Localize naive timestamps as IST (+05:30) without shifting wall-clock time
            ms_naive = arr.cast(pa.timestamp("ms"))
            int_ms = ms_naive.cast(pa.int64())
            # Subtract 5h30m from naive epoch ms so UTC instant represents the same IST wall clock
            offset_ms = 5 * 3600 * 1000 + 30 * 60 * 1000
            shifted = pa.array(
                [None if v is None else (v - offset_ms) for v in int_ms.to_pylist()],
                type=pa.int64(),
            )
            return shifted.cast(TS_TYPE)
        return arr.cast(TS_TYPE)

    # String / dictionary / null fallback -> parse via datetime.fromisoformat
    py_vals = arr.cast(pa.string()).to_pylist() if not pa.types.is_null(t) else [None] * len(arr)
    dts: List[Optional[datetime]] = []
    for v in py_vals:
        if v is None or str(v).strip() == "":
            dts.append(None)
        else:
            try:
                dt = datetime.fromisoformat(str(v).strip())
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=IST_TZ)
                else:
                    dt = dt.astimezone(IST_TZ)
                dts.append(dt)
            except ValueError:
                dts.append(None)
    return pa.array(dts, type=TS_TYPE)


def parse_to_date32_array(arr: pa.Array) -> pa.Array:
    t = arr.type
    if pa.types.is_date32(t):
        return arr
    if pa.types.is_date64(t) or pa.types.is_timestamp(t):
        return arr.cast(pa.date32())
    py_vals = arr.cast(pa.string()).to_pylist()
    out: List[Optional[date]] = []
    for v in py_vals:
        if v is None or str(v).strip() == "":
            out.append(None)
        else:
            try:
                out.append(date.fromisoformat(str(v).strip()[:10]))
            except ValueError:
                out.append(None)
    return pa.array(out, type=pa.date32())


def ms_to_ist_dt(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000.0, tz=IST_TZ)


# ------------------------------------------------------------------ GEOMETRY
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    a = min(1.0, max(0.0, a))
    return 2.0 * 6371.0088 * math.asin(math.sqrt(a))


def great_circle_point(lat1: float, lon1: float, lat2: float, lon2: float, f: float) -> Tuple[float, float]:
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    sin_term = math.sin((p2 - p1) / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin((l2 - l1) / 2.0) ** 2
    d = 2.0 * math.asin(math.sqrt(min(1.0, max(0.0, sin_term))))
    if d < 1e-12:
        return float(lat1), float(lon1)
    sin_d = math.sin(d)
    a = math.sin((1.0 - f) * d) / sin_d
    b = math.sin(f * d) / sin_d
    x = a * math.cos(p1) * math.cos(l1) + b * math.cos(p2) * math.cos(l2)
    y = a * math.cos(p1) * math.sin(l1) + b * math.cos(p2) * math.sin(l2)
    z = a * math.sin(p1) + b * math.sin(p2)
    return math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))


def polyline_point_fn(poly: List[Tuple[float, float]]):
    lat = np.array([p[0] for p in poly], dtype=np.float64)
    lon = np.array([p[1] for p in poly], dtype=np.float64)
    if len(poly) < 2:
        return 0.0, (lambda _f: (float(lat[0]), float(lon[0])))
    seg = np.array(
        [haversine_km(lat[i], lon[i], lat[i + 1], lon[i + 1]) for i in range(len(poly) - 1)],
        dtype=np.float64,
    )
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(cum[-1])
    if total <= 0.0:
        return 0.0, (lambda _f: (float(lat[0]), float(lon[0])))

    def interp(f: float) -> Tuple[float, float]:
        dist = min(max(f, 0.0), 1.0) * total
        return float(np.interp(dist, cum, lat)), float(np.interp(dist, cum, lon))

    return total, interp


# ------------------------------------------------------------------ STATIONS
def load_stations(cache_path: str = STATIONS_CACHE, url: str = STATIONS_URL) -> Dict[str, Tuple[float, float]]:
    if not os.path.exists(cache_path):
        print(f"Downloading DataMeet stations.json -> {cache_path}")
        r = requests.get(url, timeout=60, headers={"User-Agent": "train-position-research/1.0"})
        r.raise_for_status()
        atomic_write_json(cache_path, r.json())
    with open(cache_path, "r", encoding="utf-8") as f:
        feats = json.load(f).get("features", [])
    stations: Dict[str, Tuple[float, float]] = {}
    for feat in feats:
        geom = feat.get("geometry")
        code = (feat.get("properties") or {}).get("code")
        if code and geom and geom.get("coordinates") and len(geom["coordinates"]) >= 2:
            lon, lat = geom["coordinates"][0], geom["coordinates"][1]
            if lat is not None and lon is not None and 6.0 <= lat <= 38.0 and 67.0 <= lon <= 98.0:
                stations[str(code).strip().upper()] = (float(lat), float(lon))
    print(f"Loaded {len(stations):,} valid Indian stations from {cache_path}")
    return stations


# ------------------------------------------------------------------ OSM TRACK DOWNLOAD
def fetch_overpass_tile(s: float, w: float, n: float, e: float, tries: int = 8) -> dict:
    q = OVERPASS_QUERY.format(s=s, w=w, n=n, e=e)
    for k in range(tries):
        url = OVERPASS_MIRRORS[k % len(OVERPASS_MIRRORS)]
        try:
            r = requests.post(
                url,
                data={"data": q},
                timeout=240,
                headers={"User-Agent": "train-position-research/1.0", "Accept": "application/json"},
            )
            if r.status_code == 200:
                ctype = r.headers.get("content-type", "")
                if "json" in ctype or r.text.lstrip().startswith("{"):
                    data = r.json()
                    if "elements" in data:
                        return data
                print(f"  {url} -> non-JSON 200 response ({ctype}): {r.text[:100]!r}")
            else:
                print(f"  {url} -> HTTP {r.status_code}")
        except Exception as ex:
            print(f"  {url} -> {type(ex).__name__}: {ex}")
        time.sleep(min(30, 5 * (k + 1)))
    raise SystemExit(f"Tile ({s},{w},{n},{e}) failed after {tries} tries; re-run to resume.")


def ways_to_features(data: dict) -> List[Tuple[int, dict]]:
    feats = []
    for el in data.get("elements", []):
        if el.get("type") == "way" and len(el.get("geometry", [])) >= 2:
            coords = [[p["lon"], p["lat"]] for p in el["geometry"]]
            feats.append(
                (
                    el["id"],
                    {
                        "type": "Feature",
                        "properties": {"id": el["id"]},
                        "geometry": {"type": "LineString", "coordinates": coords},
                    },
                )
            )
    return feats


def _tile_has_stations(
    s: float,
    w: float,
    n: float,
    e: float,
    stations: Optional[Dict[str, Tuple[float, float]]],
    pad_deg: float = 1.0,
) -> bool:
    if not stations:
        return True
    for lat, lon in stations.values():
        if (s - pad_deg) <= lat <= (n + pad_deg) and (w - pad_deg) <= lon <= (e + pad_deg):
            return True
    return False


def build_rail_geojson(
    out_path: str,
    stations: Optional[Dict[str, Tuple[float, float]]] = None,
) -> None:
    cache_dir = os.path.join(os.path.dirname(os.path.abspath(out_path)), "rail_tiles")
    os.makedirs(cache_dir, exist_ok=True)
    s0, w0, n0, e0 = INDIA_BBOX
    tiles: List[Tuple[float, float, float, float]] = []
    lat = s0
    while lat < n0:
        lon = w0
        while lon < e0:
            s, w, n, e = lat, lon, min(lat + TILE_DEG, n0), min(lon + TILE_DEG, e0)
            if _tile_has_stations(s, w, n, e, stations):
                tiles.append((s, w, n, e))
            lon += TILE_DEG
        lat += TILE_DEG

    print(f"OSM rail download: {len(tiles)} land/station tiles (skipped empty ocean/border tiles)")
    seen, features = set(), []
    for idx, (s, w, n, e) in enumerate(tiles, start=1):
        fp = os.path.join(cache_dir, f"{s}_{w}.json")
        if os.path.exists(fp):
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            print(f"  [{idx}/{len(tiles)}] Downloading OSM rail tile lat {s}-{n}, lon {w}-{e}...")
            data = fetch_overpass_tile(s, w, n, e)
            atomic_write_json(fp, data)
            time.sleep(2)
        for wid, feat in ways_to_features(data):
            if wid not in seen:
                seen.add(wid)
                features.append(feat)
    atomic_write_json(out_path, {"type": "FeatureCollection", "features": features})
    print(f"Saved {len(features):,} deduplicated railway ways -> {out_path}  (c) OpenStreetMap contributors")


# ------------------------------------------------------------------ TRACK ROUTER
class TrackRouter:
    """A* shortest-path router over OSM railway=rail lines. Returns [(lat, lon), ...] or None."""

    def __init__(self, geojson_path: str, min_component_nodes: int = MIN_COMPONENT_NODES):
        with open(geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        G = nx.Graph()
        key = lambda lon, lat: (round(float(lon), 5), round(float(lat), 5))
        for feat in gj.get("features", []):
            geom = feat.get("geometry") or {}
            gtype = geom.get("type")
            if gtype == "LineString":
                lines = [geom["coordinates"]]
            elif gtype == "MultiLineString":
                lines = geom["coordinates"]
            else:
                continue
            for line in lines:
                for a, b in zip(line[:-1], line[1:]):
                    ka, kb = key(a[0], a[1]), key(b[0], b[1])
                    if ka != kb:
                        G.add_edge(ka, kb, length=haversine_km(ka[1], ka[0], kb[1], kb[0]))

        for comp in list(nx.connected_components(G)):
            if len(comp) < min_component_nodes:
                G.remove_nodes_from(comp)

        print(f"Track graph: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges")
        if G.number_of_nodes() == 0:
            raise SystemExit(
                f"{geojson_path} has no usable railway lines after dropping components < {min_component_nodes} nodes."
            )
        self.G = G
        self.nodes = list(G.nodes)
        self.tree = cKDTree(np.array(self.nodes, dtype=np.float64))

    def _snap(self, lat: float, lon: float, max_snap_km: float) -> Optional[Tuple[float, float]]:
        k = min(3, len(self.nodes))
        _, idxs = self.tree.query([lon, lat], k=k)
        if np.isscalar(idxs):
            idxs = [int(idxs)]
        best_node, best_d = None, float("inf")
        for idx in idxs:
            node = self.nodes[int(idx)]
            d = haversine_km(lat, lon, node[1], node[0])
            if d < best_d:
                best_d, best_node = d, node
        return best_node if best_d <= max_snap_km else None

    def route(
        self,
        a: Tuple[float, float],
        b: Tuple[float, float],
        max_snap_km: float = MAX_SNAP_KM,
    ) -> Optional[List[Tuple[float, float]]]:
        na = self._snap(a[0], a[1], max_snap_km)
        nb = self._snap(b[0], b[1], max_snap_km)
        if na is None or nb is None:
            return None
        try:
            path = nx.astar_path(
                self.G,
                na,
                nb,
                weight="length",
                heuristic=lambda u, v: haversine_km(u[1], u[0], v[1], v[0]),
            )
        except Exception:
            return None
        return [(p[1], p[0]) for p in path]


# ------------------------------------------------------------------ CORE PIPELINE
def _flush_points_batch(writer: pq.ParquetWriter, cols_buf: Dict[str, list]) -> None:
    if not cols_buf["train_id"]:
        return
    n = len(cols_buf["train_id"])
    arrays = [
        pa.array(cols_buf["train_id"], type=pa.string()),
        pa.array(cols_buf["start_date"], type=pa.date32()),
        pa.array(cols_buf["timestamp_ms"], type=pa.int64()).cast(TS_TYPE),
        pa.array(cols_buf["latitude"], type=pa.float64()),
        pa.array(cols_buf["longitude"], type=pa.float64()),
        pa.array(cols_buf["starting_station"], type=pa.string()),
        pa.array(cols_buf["next_station"], type=pa.string()),
        pa.array(cols_buf["departure_ms"], type=pa.int64()).cast(TS_TYPE),
        pa.array(cols_buf["arrival_ms"], type=pa.int64()).cast(TS_TYPE),
        pa.array(cols_buf["elapsed_min"], type=pa.float64()),
        pa.array(cols_buf["total_dur_min"], type=pa.float64()),
        pa.array(cols_buf["position_method"], type=pa.string()),
        pa.array(cols_buf["time_basis"], type=pa.string()),
        pa.array([True] * n, type=pa.bool_()),
    ]
    writer.write_table(pa.Table.from_arrays(arrays, schema=POINTS_SCHEMA))
    for lst in cols_buf.values():
        lst.clear()


def run_pipeline(
    parquet_path: str = PARQUET,
    out_dir: Optional[str] = None,
    stations: Optional[Dict[str, Tuple[float, float]]] = None,
    router: Optional[TrackRouter] = None,
    selected_months: Optional[List[int]] = SELECTED_MONTHS,
    auto_download_tracks: bool = AUTO_DOWNLOAD_TRACKS,
    rail_geojson_path: str = RAIL_GEOJSON,
) -> Tuple[str, str]:
    t0 = time.time()
    out_dir = out_dir or os.path.dirname(os.path.abspath(parquet_path))
    os.makedirs(out_dir, exist_ok=True)

    tbl = pq.read_table(parquet_path)
    actual_cols = list(tbl.column_names)
    missing = [c for c in REQUIRED_COLUMNS if c not in actual_cols]
    if missing:
        raise SystemExit(f"Missing required columns: {missing}\nActual columns in file: {actual_cols}")

    # Normalize start_date and IST timestamps in PyArrow (crash-free on Python 3.14 Windows)
    sd_arr = parse_to_date32_array(tbl["start_date"].combine_chunks())
    tbl = tbl.set_column(tbl.schema.get_field_index("start_date"), "start_date", sd_arr)

    if selected_months:
        month_set = set(selected_months)
        mask = pa.array([d is not None and d.month in month_set for d in sd_arr.to_pylist()], type=pa.bool_())
        tbl = tbl.filter(mask)

    for col in ["scheduled_arrival", "scheduled_departure", "actual_arrival", "actual_departure"]:
        ist_arr = parse_to_ist_ms_array(tbl[col].combine_chunks())
        tbl = tbl.set_column(tbl.schema.get_field_index(col), col, ist_arr)

    # Normalize train_number & station_code
    tn_py = [str(v).strip() if v is not None else "" for v in tbl["train_number"].cast(pa.string()).to_pylist()]
    st_py = [str(v).strip().upper() if v is not None else "" for v in tbl["station_code"].cast(pa.string()).to_pylist()]
    tbl = tbl.set_column(tbl.schema.get_field_index("train_number"), "train_number", pa.array(tn_py, type=pa.string()))
    tbl = tbl.set_column(tbl.schema.get_field_index("station_code"), "station_code", pa.array(st_py, type=pa.string()))

    # De-duplicate on (train_number, start_date, seq), preferring higher run_quality / later source_date
    # Use a lightweight tz-free pandas index DataFrame for fast deduplication & sorting
    n0 = tbl.num_rows
    key_df = pd.DataFrame(
        {
            "_idx": np.arange(n0, dtype=np.int64),
            "train_number": tn_py,
            "start_date": tbl["start_date"].to_pylist(),
            "seq": tbl["seq"].to_numpy(zero_copy_only=False),
        }
    )
    sort_pref = []
    if "run_quality" in actual_cols:
        key_df["_rq"] = tbl["run_quality"].to_numpy(zero_copy_only=False)
        sort_pref.append("_rq")
    if "source_date" in actual_cols:
        key_df["_src"] = parse_to_date32_array(tbl["source_date"].combine_chunks()).to_pylist()
        sort_pref.append("_src")
    if sort_pref:
        key_df = key_df.sort_values(sort_pref, na_position="first")
    key_df = (
        key_df.drop_duplicates(["train_number", "start_date", "seq"], keep="last")
        .sort_values(["train_number", "start_date", "seq"])
        .reset_index(drop=True)
    )
    take_idx = pa.array(key_df["_idx"].to_numpy(), type=pa.int64())
    tbl = tbl.take(take_idx)
    n_rows = tbl.num_rows
    print(f"Rows {n0:,} -> {n_rows:,} after de-duplicating on (train_number, start_date, seq)")

    # Extract fast Python/NumPy arrays for segment construction
    col_tn = tbl["train_number"].to_pylist()
    col_sd = tbl["start_date"].to_pylist()
    col_seq = tbl["seq"].to_numpy(zero_copy_only=False).astype(np.int64)
    col_st = tbl["station_code"].to_pylist()

    sched_arr_ms = tbl["scheduled_arrival"].cast(pa.int64()).to_pylist()
    sched_dep_ms = tbl["scheduled_departure"].cast(pa.int64()).to_pylist()
    act_arr_ms = tbl["actual_arrival"].cast(pa.int64()).to_pylist()
    act_dep_ms = tbl["actual_departure"].cast(pa.int64()).to_pylist()
    arr_rep_py = tbl["arrival_reported"].to_pylist()
    dep_rep_py = tbl["departure_reported"].to_pylist()

    dep_rep_all_null = all(v is None for v in dep_rep_py)
    arr_rep_all_null = all(v is None for v in arr_rep_py)
    if USE_ACTUAL_WHEN_REPORTED_COL_ALL_NULL and dep_rep_all_null:
        print("NOTE: 'departure_reported' is 100% NULL; using non-null actual_departure when present.")
    if USE_ACTUAL_WHEN_REPORTED_COL_ALL_NULL and arr_rep_all_null:
        print("NOTE: 'arrival_reported' is 100% NULL; using non-null actual_arrival when present.")

    if stations is None:
        stations = load_stations()

    if router is None:
        if not os.path.exists(rail_geojson_path):
            if auto_download_tracks:
                print("Track GeoJSON missing -> downloading from OpenStreetMap Overpass (one-time, resumable)...")
                build_rail_geojson(rail_geojson_path, stations=stations)
            else:
                print("WARNING: No track GeoJSON found and AUTO_DOWNLOAD_TRACKS=False -> great_circle_fallback only.")
                rail_geojson_path = ""
        if rail_geojson_path and os.path.exists(rail_geojson_path):
            router = TrackRouter(rail_geojson_path)

    @lru_cache(maxsize=200_000)
    def segment_geometry(a: str, b: str):
        A, B = stations[a], stations[b]
        straight = haversine_km(A[0], A[1], B[0], B[1])
        if router is not None:
            path = router.route(A, B)
            if path:
                poly = [A] + path + [B]
                total_km, fn = polyline_point_fn(poly)
                if straight == 0.0 or (total_km / max(straight, 0.01)) <= MAX_ROUTE_RATIO:
                    return total_km, fn, "osm_track_constant_speed"
        return (
            straight,
            (lambda f: great_circle_point(A[0], A[1], B[0], B[1], f)),
            "great_circle_fallback",
        )

    seg_path = os.path.join(out_dir, "segments_with_gps_estimates.parquet")
    pts_path = os.path.join(out_dir, "gps_points_20min_estimated.parquet")
    pts_tmp = pts_path + ".tmp"
    seg_tmp = seg_path + ".tmp"

    next_station_list: List[Optional[str]] = [None] * n_rows
    next_seq_list: List[Optional[int]] = [None] * n_rows
    dep_time_ms_list: List[Optional[int]] = [None] * n_rows
    arr_time_ms_list: List[Optional[int]] = [None] * n_rows
    seg_dur_min_list: List[Optional[float]] = [None] * n_rows
    time_basis_list: List[str] = ["scheduled"] * n_rows
    seq_gap_list: List[bool] = [False] * n_rows
    status_list: List[str] = [""] * n_rows
    method_list: List[Optional[str]] = [None] * n_rows
    gps_json_list: List[Optional[str]] = [None] * n_rows

    pts_buf: Dict[str, list] = {
        "train_id": [],
        "start_date": [],
        "timestamp_ms": [],
        "latitude": [],
        "longitude": [],
        "starting_station": [],
        "next_station": [],
        "departure_ms": [],
        "arrival_ms": [],
        "elapsed_min": [],
        "total_dur_min": [],
        "position_method": [],
        "time_basis": [],
    }
    total_points_written = 0
    step_ms = INTERVAL_MIN * 60 * 1000

    with pq.ParquetWriter(pts_tmp, schema=POINTS_SCHEMA, compression="zstd") as pts_writer:
        for i in range(n_rows):
            if i and i % PROGRESS_EVERY == 0:
                print(f"  processed {i:,} / {n_rows:,} rows (points written: {total_points_written + len(pts_buf['train_id']):,})")

            a = col_st[i]
            # Departure time from A
            dep_use_act = (
                (act_dep_ms[i] is not None)
                if (USE_ACTUAL_WHEN_REPORTED_COL_ALL_NULL and dep_rep_all_null)
                else (bool(dep_rep_py[i]) and act_dep_ms[i] is not None)
            )
            dep_ms = act_dep_ms[i] if dep_use_act else sched_dep_ms[i]
            dep_time_ms_list[i] = dep_ms

            has_next = (i + 1 < n_rows) and (col_tn[i + 1] == col_tn[i]) and (col_sd[i + 1] == col_sd[i])
            if not has_next:
                time_basis_list[i] = "actual" if dep_use_act else "scheduled"
                seq_gap_list[i] = True
                status_list[i] = "last_stop"
                continue

            b = col_st[i + 1]
            nseq = int(col_seq[i + 1])
            next_station_list[i] = b
            next_seq_list[i] = nseq
            is_gap = (nseq - int(col_seq[i])) != 1
            seq_gap_list[i] = is_gap

            arr_use_act = (
                (act_arr_ms[i + 1] is not None)
                if (USE_ACTUAL_WHEN_REPORTED_COL_ALL_NULL and arr_rep_all_null)
                else (bool(arr_rep_py[i + 1]) and act_arr_ms[i + 1] is not None)
            )
            arr_ms = act_arr_ms[i + 1] if arr_use_act else sched_arr_ms[i + 1]
            arr_time_ms_list[i] = arr_ms

            tb = "actual" if (dep_use_act and arr_use_act) else ("scheduled" if (not dep_use_act and not arr_use_act) else "mixed")
            time_basis_list[i] = tb

            if dep_ms is not None and arr_ms is not None:
                dur_ms = arr_ms - dep_ms
                dur_min = dur_ms / 60000.0
                seg_dur_min_list[i] = dur_min
            else:
                dur_ms = None
                dur_min = None

            if a not in stations or b not in stations:
                status_list[i] = "missing_station_coordinates"
            elif dep_ms is None or arr_ms is None:
                status_list[i] = "missing_timestamp"
            elif not (dur_ms > 0):
                status_list[i] = "invalid_duration"
            elif a == b:
                status_list[i] = "same_station"
            else:
                straight_km = haversine_km(stations[a][0], stations[a][1], stations[b][0], stations[b][1])
                implied_kmh = straight_km / (dur_min / 60.0)
                if implied_kmh > MAX_SPEED_KMH:
                    status_list[i] = "implausible_speed"
                else:
                    _, fn, meth = segment_geometry(a, b)
                    method_list[i] = meth
                    status_list[i] = "ok_seq_gap" if is_gap else "ok"

                    times_ms = []
                    t_cur = dep_ms
                    while t_cur < arr_ms:
                        times_ms.append(t_cur)
                        t_cur += step_ms
                    times_ms.append(arr_ms)

                    pts_json_objs = []
                    tn_i, sd_i = col_tn[i], col_sd[i]
                    dur_round = round(dur_min, 2)
                    for t_ms in times_ms:
                        f = min(max((t_ms - dep_ms) / dur_ms, 0.0), 1.0)
                        lat, lon = fn(f)
                        lat_r, lon_r = round(lat, 6), round(lon, 6)
                        el_r = round((t_ms - dep_ms) / 60000.0, 2)
                        pts_json_objs.append(
                            {
                                "timestamp": ms_to_ist_dt(t_ms).isoformat(),
                                "latitude": lat_r,
                                "longitude": lon_r,
                                "elapsed_min": el_r,
                            }
                        )
                        pts_buf["train_id"].append(tn_i)
                        pts_buf["start_date"].append(sd_i)
                        pts_buf["timestamp_ms"].append(t_ms)
                        pts_buf["latitude"].append(lat_r)
                        pts_buf["longitude"].append(lon_r)
                        pts_buf["starting_station"].append(a)
                        pts_buf["next_station"].append(b)
                        pts_buf["departure_ms"].append(dep_ms)
                        pts_buf["arrival_ms"].append(arr_ms)
                        pts_buf["elapsed_min"].append(el_r)
                        pts_buf["total_dur_min"].append(dur_round)
                        pts_buf["position_method"].append(meth)
                        pts_buf["time_basis"].append(tb)

                    gps_json_list[i] = json.dumps(pts_json_objs)

            if len(pts_buf["train_id"]) >= POINTS_FLUSH_ROWS:
                total_points_written += len(pts_buf["train_id"])
                _flush_points_batch(pts_writer, pts_buf)

        if pts_buf["train_id"]:
            total_points_written += len(pts_buf["train_id"])
            _flush_points_batch(pts_writer, pts_buf)

    os.replace(pts_tmp, pts_path)

    # Append extra feature columns to original Arrow table and write atomically
    extra_cols = [
        ("next_station", pa.array(next_station_list, type=pa.string())),
        ("next_seq", pa.array(next_seq_list, type=pa.int32())),
        ("departure_time", pa.array(dep_time_ms_list, type=pa.int64()).cast(TS_TYPE)),
        ("arrival_time", pa.array(arr_time_ms_list, type=pa.int64()).cast(TS_TYPE)),
        ("segment_duration_min", pa.array(seg_dur_min_list, type=pa.float64())),
        ("time_basis", pa.array(time_basis_list, type=pa.string())),
        ("seq_gap", pa.array(seq_gap_list, type=pa.bool_())),
        ("segment_status", pa.array(status_list, type=pa.string())),
        ("position_method", pa.array(method_list, type=pa.string())),
        ("gps_is_estimate", pa.array([True] * n_rows, type=pa.bool_())),
        ("gps_points_estimated", pa.array(gps_json_list, type=pa.string())),
    ]
    out_tbl = tbl
    for col_name, col_arr in extra_cols:
        out_tbl = out_tbl.append_column(col_name, col_arr)

    pq.write_table(out_tbl, seg_tmp, compression="zstd", row_group_size=100_000)
    os.replace(seg_tmp, seg_path)

    print(f"\nCompleted in {time.time() - t0:.2f}s | Total estimated points: {total_points_written:,}")
    print("\n--- segment_status value counts ---")
    print(pd.Series(status_list, name="segment_status").value_counts(dropna=False).to_string())
    print("\n--- position_method value counts ---")
    print(pd.Series(method_list, name="position_method").value_counts(dropna=False).to_string())
    print(f"\nSaved:\n  1) {seg_path}\n  2) {pts_path}")
    return seg_path, pts_path


# ------------------------------------------------------------------ SYNTHETIC TESTS
def run_synthetic_tests() -> None:
    """Test (1) midnight-crossing train with edge cases and (2) curved OSM track routing vs straight chord."""
    print("=== Running Synthetic Tests (Midnight Crossing + Curved Track Routing) ===")
    with tempfile.TemporaryDirectory(prefix="train_gps_test_") as tmpdir:
        # 1. Build a synthetic curved OSM railway arc with 220 nodes (> MIN_COMPONENT_NODES=200)
        #    between STA (28.00, 77.00) and STB (28.00, 78.00) bowing northward by +0.25 deg lat,
        #    plus a straight segment STB -> STC (28.00, 78.80),
        #    plus a >2.5x detour loop STC -> STD (28.00, 79.00) to test great_circle_fallback.
        n_arc = 220
        lons_ab = np.linspace(77.00, 78.00, n_arc)
        lats_ab = 28.00 + 0.25 * np.sin(np.pi * (lons_ab - 77.00) / 1.00)
        arc_coords = [[float(lo), float(la)] for lo, la in zip(lons_ab, lats_ab)]

        lons_bc = np.linspace(78.00, 78.80, 60)
        bc_coords = [[float(lo), 28.00] for lo in lons_bc]

        cd_up = [[float(lo), float(la)] for lo, la in zip(np.linspace(78.80, 78.90, 30), np.linspace(28.00, 28.40, 30))]
        cd_dn = [[float(lo), float(la)] for lo, la in zip(np.linspace(78.90, 79.00, 30), np.linspace(28.40, 28.00, 30))]

        geojson_path = os.path.join(tmpdir, "synthetic_rail.geojson")
        atomic_write_json(
            geojson_path,
            {
                "type": "FeatureCollection",
                "features": [
                    {"type": "Feature", "properties": {"id": 1}, "geometry": {"type": "LineString", "coordinates": arc_coords}},
                    {"type": "Feature", "properties": {"id": 2}, "geometry": {"type": "LineString", "coordinates": bc_coords}},
                    {"type": "Feature", "properties": {"id": 3}, "geometry": {"type": "LineString", "coordinates": cd_up + cd_dn[1:]}},
                ],
            },
        )

        syn_stations = {
            "STA": (28.00, 77.00),
            "STB": (28.00, 78.00),
            "STC": (28.00, 78.80),
            "STD": (28.00, 79.00),
        }

        # 2. Build a synthetic train crossing midnight (2025-12-31 23:20 IST -> 2026-01-01 02:35 IST)
        rows = [
            # Seg 1: STA -> STB (23:20 -> 00:40 = 80 min, crosses midnight & year boundary! 5 pts: 0,20,40,60,80; curved OSM track)
            ("12999", "MIDNIGHT TEST EXP", "SUF", "2025-12-31", "completed", 1, "STA",
             None, "2025-12-31 23:15:00+05:30", None, "2025-12-31 23:20:00+05:30", False, True, None, 5, 1.0, "2026-01-01"),
            # Seg 2: STB -> STC (00:50 -> 01:45 = 55 min, 4 pts: 0,20,40,55; mixed time_basis: sched dep + actual arr)
            ("12999", "MIDNIGHT TEST EXP", "SUF", "2025-12-31", "completed", 2, "STB",
             "2026-01-01 00:35:00+05:30", "2026-01-01 00:50:00+05:30", "2026-01-01 00:40:00+05:30", None, True, False, 5, None, 1.0, "2026-01-01"),
            # Seg 3: STC -> STD (01:55 -> 02:35 = 40 min, seq gap 3->5, detour > 2.5x -> great_circle_fallback)
            ("12999", "MIDNIGHT TEST EXP", "SUF", "2025-12-31", "completed", 3, "STC",
             "2026-01-01 01:40:00+05:30", "2026-01-01 01:55:00+05:30", "2026-01-01 01:45:00+05:30", None, True, False, 5, None, 1.0, "2026-01-01"),
            # Last stop: STD (seq 5 -> seq_gap=True on previous segment)
            ("12999", "MIDNIGHT TEST EXP", "SUF", "2025-12-31", "completed", 5, "STD",
             "2026-01-01 02:30:00+05:30", None, "2026-01-01 02:35:00+05:30", None, True, False, 5, None, 1.0, "2026-01-01"),
        ]
        cols = [
            "train_number", "train_name", "category", "start_date", "status", "seq", "station_code",
            "scheduled_arrival", "scheduled_departure", "actual_arrival", "actual_departure",
            "arrival_reported", "departure_reported", "arrival_delay_min", "departure_delay_min",
            "run_quality", "source_date",
        ]
        syn_in = os.path.join(tmpdir, "synthetic_train.parquet")
        pd.DataFrame(rows, columns=cols).to_parquet(syn_in, index=False)

        router = TrackRouter(geojson_path)
        seg_out, pts_out = run_pipeline(
            parquet_path=syn_in,
            out_dir=tmpdir,
            stations=syn_stations,
            router=router,
            selected_months=None,
            auto_download_tracks=False,
        )

        seg_tbl = pq.read_table(seg_out)
        pts_tbl = pq.read_table(pts_out)

        # Assertions: Midnight crossing & point counts
        s_status = seg_tbl["segment_status"].to_pylist()
        s_method = seg_tbl["position_method"].to_pylist()
        s_tb = seg_tbl["time_basis"].to_pylist()
        s_est = seg_tbl["gps_is_estimate"].to_pylist()
        s_json = seg_tbl["gps_points_estimated"].to_pylist()

        assert s_status[0] == "ok", f"Expected ok, got {s_status[0]}"
        assert s_method[0] == "osm_track_constant_speed", f"Expected osm_track_constant_speed, got {s_method[0]}"
        assert s_tb[0] == "actual", f"Expected actual, got {s_tb[0]}"
        assert all(s_est), "Every row must have gps_is_estimate = True"

        pts0 = json.loads(s_json[0])
        assert [p["elapsed_min"] for p in pts0] == [0.0, 20.0, 40.0, 60.0, 80.0], f"Bad grid: {pts0}"
        assert pts0[0]["timestamp"].startswith("2025-12-31T23:20:00+05:30"), pts0[0]
        assert pts0[2]["timestamp"].startswith("2026-01-01T00:00:00+05:30"), pts0[2]
        assert pts0[-1]["timestamp"].startswith("2026-01-01T00:40:00+05:30"), pts0[-1]

        # Curved-track proof: at f=0.5 (elapsed=40 min), straight chord lat is ~28.00,
        # while curved OSM track apex is ~28.25!
        mid_lat = pts0[2]["latitude"]
        assert mid_lat > 28.20, f"Midpoint did NOT follow curved track! lat={mid_lat}"
        print(f"\n[PASS] Curved-track proof: midpoint at 40 min has lat={mid_lat:.6f} (arc apex ~28.25 vs chord 28.00)")

        # Final interval < 20 min (55 min -> 0, 20, 40, 55) & mixed time_basis
        assert s_tb[1] == "mixed"
        pts1 = json.loads(s_json[1])
        assert [p["elapsed_min"] for p in pts1] == [0.0, 20.0, 40.0, 55.0], f"Bad grid: {pts1}"

        # Detour > 2.5x falls back to great_circle_fallback & seq_gap flagged
        assert s_status[2] == "ok_seq_gap", f"Expected ok_seq_gap, got {s_status[2]}"
        assert s_method[2] == "great_circle_fallback", f"Expected great_circle_fallback, got {s_method[2]}"

        # Last stop skipped with empty gps column
        assert s_status[3] == "last_stop"
        assert s_json[3] is None

        # Long-format points count matches sum of JSON points (5 + 4 + 3 = 12)
        assert pts_tbl.num_rows == 12, f"Expected 12 long-format points, got {pts_tbl.num_rows}"
        assert all(pts_tbl["is_estimate"].to_pylist())

        print("[PASS] Midnight-crossing test (23:20 -> 00:00 -> 00:40 -> 01:45 -> 02:35 IST)")
        print("[PASS] Shorter final interval test (0, 20, 40, 55 min)")
        print("[PASS] Detour > 2.5x fallback test (great_circle_fallback) & seq_gap flagging")
        print("[PASS] Last-stop skipping & long-format Parquet schema verification (12 points)")
        print("=== ALL SYNTHETIC TESTS PASSED ===")


def main() -> None:
    ap = argparse.ArgumentParser(description="Estimate 20-minute Indian Railways train positions between stops.")
    ap.add_argument("--test", action="store_true", help="Run built-in midnight-crossing & curved-track tests.")
    args = ap.parse_args()
    if args.test:
        run_synthetic_tests()
    else:
        run_pipeline()


if __name__ == "__main__":
    main()
