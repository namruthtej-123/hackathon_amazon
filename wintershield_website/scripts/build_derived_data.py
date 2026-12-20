"""One-time builder for compact, website-ready indexes derived from the EXISTING
project datasets (read-only). Outputs go to wintershield_website/storage/derived/.

  timetable.json          NTES schedules (4,094 trains) -> compact route index
  train_history.parquet   per (train, station) historical arrival-delay stats
  train_meta.json         per train: name, category, runs, first/last date, origin dep-delay stats
  segment_geometry.parquet  per (station, next_station): GPS-estimated track polyline from the
                          existing OSM-routed GPS pipeline output
  scenarios.json          replay scenarios + live sample journeys (selected from REAL data)

Run:  .venv\\Scripts\\python.exe scripts\\build_derived_data.py   (from wintershield_website/backend)
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import settings  # noqa: E402

OUT = settings.derived_dir
JUNCTIONS = ["NDLS", "CNB", "PRYJ", "LKO", "BPL", "NGP", "ET", "DDU", "MGS", "GZB", "AGC", "JHS", "VGLJ", "MTJ",
             "KOTA", "BRC", "ST", "BSB", "PNBE", "HWH", "SC", "BZA", "MAS", "SBC", "PUNE", "ADI", "JP", "UMB", "LDH",
             "MB", "BE", "ALJN", "GKP", "ASN", "DHN", "KGP", "TATA", "R", "BSP", "WL", "KZJ", "GTL", "RU", "ED"]


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def hhmm_min(s: str | None) -> int | None:
    if not s or ":" not in s:
        return None
    h, m = s.split(":")[:2]
    return int(h) * 60 + int(m)


# ------------------------------------------------------------------ timetable
def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _ms_to_hhmm(ms) -> str | None:
    if ms is None or pd.isna(ms):
        return None
    dt = datetime.fromtimestamp((float(ms) + 19800000.0) / 1000.0, UTC)
    return dt.strftime("%H:%M")


def _ms_to_ist_date(ms) -> date | None:
    if ms is None or pd.isna(ms):
        return None
    return datetime.fromtimestamp((float(ms) + 19800000.0) / 1000.0, UTC).date()


def build_timetable_from_history(df: pd.DataFrame) -> dict:
    """Fallback builder deriving timetable.json from historical parquet when raw NTES JSONs are absent."""
    log("No raw NTES schedule JSONs found; deriving timetable.json from history parquet...")
    st_names: dict[str, str] = {}
    st_coords: dict[str, tuple[float, float]] = {}
    if settings.stations_json.exists():
        sj = json.loads(settings.stations_json.read_text(encoding="utf-8"))
        for f in sj.get("features", []):
            p = f.get("properties") or {}
            c = (p.get("code") or "").strip().upper()
            if c:
                st_names[c] = (p.get("name") or c).strip()
            coords = (f.get("geometry") or {}).get("coordinates") or []
            if c and len(coords) >= 2 and coords[0] is not None and coords[1] is not None:
                st_coords[c] = (float(coords[1]), float(coords[0]))

    day_codes = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    # Pick the latest run per train with the maximum number of stops
    run_counts = df.groupby(["train_number", "start_date"]).size().reset_index(name="n")
    run_counts = run_counts.sort_values(["train_number", "n", "start_date"], ascending=[True, False, False])
    best_runs = run_counts.drop_duplicates("train_number")[["train_number", "start_date"]]
    days_by_train = (
        df[["train_number", "start_date"]]
        .drop_duplicates()
        .assign(wd=lambda x: x["start_date"].dt.dayofweek)
        .groupby("train_number")["wd"]
        .apply(lambda s: ",".join(day_codes[i] for i in sorted(s.unique())))
        .to_dict()
    )

    rep = df.merge(best_runs, on=["train_number", "start_date"], how="inner").sort_values(["train_number", "seq"])
    out: dict[str, dict] = {}
    for tn, g in rep.groupby("train_number", sort=False):
        if len(g) < 2:
            continue
        tn_str = str(tn).zfill(5)
        start_d = g["start_date"].iloc[0].date()
        stops = []
        cum_km = 0.0
        prev_coord = None
        for _, r in g.iterrows():
            code = str(r["station_code"]).strip().upper()
            sa_ms = r["scheduled_arrival"]
            sd_ms = r["scheduled_departure"]
            sta = _ms_to_hhmm(sa_ms)
            std = _ms_to_hhmm(sd_ms)
            ref_d = _ms_to_ist_date(sd_ms if not pd.isna(sd_ms) else sa_ms)
            day_off = max(1, (ref_d - start_d).days + 1) if ref_d else 1
            halt = 0
            if not pd.isna(sa_ms) and not pd.isna(sd_ms):
                halt = max(0, int(round((float(sd_ms) - float(sa_ms)) / 60000.0)))
            coord = st_coords.get(code)
            if coord and prev_coord:
                cum_km += _haversine_km(prev_coord[0], prev_coord[1], coord[0], coord[1])
            if coord:
                prev_coord = coord
            stops.append({
                "seq": int(r["seq"]),
                "code": code,
                "name": st_names.get(code, code),
                "sta": sta,
                "std": std,
                "day": day_off,
                "distance_km": round(cum_km, 1),
                "halt_min": halt,
            })
        out[tn_str] = {
            "train_number": tn_str,
            "train_name": str(g["train_name"].iloc[0] or "").strip(),
            "type_desc": str(g["category"].iloc[0] or "").strip() or None,
            "days_of_run": days_by_train.get(tn, ""),
            "valid_from": start_d.isoformat(),
            "start_dates": [],
            "source": stops[0]["code"],
            "destination": stops[-1]["code"],
            "source_name": stops[0]["name"],
            "destination_name": stops[-1]["name"],
            "stops": stops,
        }
    (OUT / "timetable.json").write_text(json.dumps(out), encoding="utf-8")
    log(f"timetable.json (derived from history): {len(out)} trains")
    return out


def build_timetable(df: pd.DataFrame | None = None) -> dict:
    out = {}
    for f in sorted(settings.schedules_dir.glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        stations = d.get("stations") or d.get("StationList") or []
        if not stations:
            continue
        stops = []
        for s in stations:
            stops.append({"seq": int(s.get("Sr") or len(stops) + 1), "code": (s.get("StationCode") or "").strip().upper(),
                          "name": (s.get("StationName") or "").strip(), "sta": s.get("STA") or None,
                          "std": s.get("STD") or None, "day": int(s.get("Day") or 1),
                          "distance_km": float(s.get("Distance") or 0), "halt_min": int(s.get("Halt") or 0)})
        tn = str(d.get("TrainNumber") or f.stem).zfill(5)
        out[tn] = {"train_number": tn, "train_name": (d.get("TrainName") or "").strip(),
                   "type_desc": d.get("TrainTypeDesc"), "days_of_run": d.get("DaysOfRun"),
                   "valid_from": d.get("ValidFrom"), "start_dates": d.get("vStartDateList") or [],
                   "source": d.get("Source"), "destination": d.get("Destination"),
                   "source_name": d.get("SourceName"), "destination_name": d.get("DestinationName"),
                   "stops": stops}

    # Augment with additional verified trains from datasets/preprocessed/railway_reference_database/
    ref_dir = Path(__file__).resolve().parents[2] / "datasets" / "preprocessed" / "railway_reference_database"
    ref_trains_p = ref_dir / "trains_reference.parquet"
    ref_stops_p = ref_dir / "stops_reference.parquet"
    if ref_trains_p.exists() and ref_stops_p.exists():
        tr_rows = pq.read_table(ref_trains_p).to_pylist()
        st_rows = pq.read_table(ref_stops_p).to_pylist()
        stops_by_ver: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for s in st_rows:
            tn = str(s.get("train_number") or "").zfill(5)
            ver = str(s.get("version_id") or "")
            stops_by_ver[(tn, ver)].append(s)
        added = 0
        for r in tr_rows:
            tn = str(r.get("train_number") or "").zfill(5)
            if tn in out:
                continue
            ver = str(r.get("version_id") or "")
            raw_stops = sorted(stops_by_ver.get((tn, ver), []), key=lambda x: int(x.get("seq") or 0))
            if len(raw_stops) < 2:
                continue
            stops = []
            for s in raw_stops:
                dist_raw = s.get("distance_km")
                try:
                    dist_val = float(dist_raw) if dist_raw not in (None, "") else 0.0
                except Exception:
                    dist_val = 0.0
                stops.append({
                    "seq": int(s.get("seq") or len(stops) + 1),
                    "code": str(s.get("station_code") or "").strip().upper(),
                    "name": str(s.get("station_name") or "").strip(),
                    "sta": (s.get("scheduled_arrival") or None) or None,
                    "std": (s.get("scheduled_departure") or None) or None,
                    "day": int(s.get("day_offset") or 1),
                    "distance_km": dist_val,
                    "halt_min": int(s.get("halt_min") or 0),
                })
            out[tn] = {
                "train_number": tn,
                "train_name": str(r.get("train_name") or "").strip(),
                "type_desc": r.get("category_norm") or r.get("train_type_raw"),
                "days_of_run": r.get("running_days"),
                "valid_from": r.get("timetable_effective_date"),
                "start_dates": [],
                "source": r.get("source_station"),
                "destination": r.get("dest_station"),
                "source_name": stops[0]["name"],
                "destination_name": stops[-1]["name"],
                "stops": stops,
            }
            added += 1
        log(f"Augmented timetable.json with +{added} verified trains from railway_reference_database")

    if not out and df is not None:
        return build_timetable_from_history(df)

    (OUT / "timetable.json").write_text(json.dumps(out), encoding="utf-8")
    log(f"timetable.json: {len(out)} trains")
    return out


# ------------------------------------------------------------------ history
def load_history() -> pd.DataFrame:
    cols = ["train_number", "train_name", "category", "start_date", "seq", "station_code", "scheduled_arrival",
            "scheduled_departure", "arrival_delay_min", "departure_delay_min"]
    t = pq.read_table(settings.history_parquet, columns=cols)
    arrays = {}
    for c in cols:
        a = t.column(c)
        if pa.types.is_dictionary(a.type):
            a = a.cast(pa.string())
        elif pa.types.is_timestamp(a.type):
            a = pc.cast(a, pa.int64())
        arrays[c] = a
    df = pa.table(arrays).to_pandas()
    df["start_date"] = pd.to_datetime(df["start_date"])  # naive date (no tz)
    log(f"history rows: {len(df):,}")
    return df


def build_history_stats(df: pd.DataFrame) -> None:
    g = df.dropna(subset=["arrival_delay_min"]).groupby(["train_number", "station_code"])["arrival_delay_min"]
    st = g.agg(runs="count", mean="mean", median="median", p90=lambda s: float(np.percentile(s, 90))).reset_index()
    st.to_parquet(OUT / "train_history.parquet", index=False)
    log(f"train_history.parquet: {len(st):,} (train, station) rows")

    meta = {}
    first = df[df["seq"] == df.groupby(["train_number", "start_date"])["seq"].transform("min")]
    odep = first.dropna(subset=["departure_delay_min"]).groupby("train_number")["departure_delay_min"]
    od = odep.agg(["count", "median", "mean", "std"]).to_dict("index")
    runs = df.groupby("train_number").agg(name=("train_name", "first"), category=("category", "first"),
                                           first=("start_date", "min"), last=("start_date", "max"),
                                           runs=("start_date", "nunique"))
    last_stop = df[df["seq"] == df.groupby(["train_number", "start_date"])["seq"].transform("max")]
    final = last_stop.groupby("train_number")["arrival_delay_min"].mean().to_dict()
    for tn, r in runs.iterrows():
        o = od.get(tn, {})
        meta[tn] = {"train_name": r["name"], "category": r["category"], "runs": int(r["runs"]),
                    "first_date": r["first"].date().isoformat(), "last_date": r["last"].date().isoformat(),
                    "mean_final_delay_min": None if pd.isna(final.get(tn)) else round(float(final[tn]), 1),
                    "origin_dep_delay": {"count": int(o.get("count", 0) or 0),
                                         "median": None if pd.isna(o.get("median")) else float(o["median"]),
                                         "std": None if pd.isna(o.get("std")) else float(o["std"])}}
    (OUT / "train_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    log(f"train_meta.json: {len(meta)} trains")


# ------------------------------------------------------------------ geometry
def build_geometry() -> None:
    pf = pq.ParquetFile(settings.segments_parquet)
    best: dict[tuple[str, str], tuple[int, str]] = {}
    for i in range(pf.metadata.num_row_groups):
        t = pf.read_row_group(i, columns=["station_code", "next_station", "position_method", "gps_points_estimated"])
        t = t.filter(pc.is_valid(t.column("gps_points_estimated")))
        a, b, m, g = (t.column(c).to_pylist() for c in ["station_code", "next_station", "position_method", "gps_points_estimated"])
        for s1, s2, meth, pts in zip(a, b, m, g):
            k = (s1, s2)
            score = 2 if meth == "osm_track_constant_speed" else 1
            cur = best.get(k)
            if cur is None or score > cur[0] or (score == cur[0] and len(pts) > len(cur[1])):
                best[k] = (score, pts)
        if i % 10 == 0:
            log(f"geometry row group {i + 1}/{pf.metadata.num_row_groups}: {len(best):,} pairs")
    rows = {"from": [], "to": [], "method": [], "points": []}
    for (s1, s2), (score, pts) in best.items():
        pl = [[round(p["latitude"], 5), round(p["longitude"], 5)] for p in json.loads(pts)]
        rows["from"].append(s1); rows["to"].append(s2)
        rows["method"].append("osm_track" if score == 2 else "great_circle")
        rows["points"].append(json.dumps(pl, separators=(",", ":")))
    pq.write_table(pa.table(rows), OUT / "segment_geometry.parquet")
    log(f"segment_geometry.parquet: {len(best):,} station pairs")


# ------------------------------------------------------------------ scenarios
def timetable_pairs(tt: dict, coords: set[str]) -> list[dict]:
    at = defaultdict(list)
    for tn, t in tt.items():
        n = len(t["stops"])
        for i, s in enumerate(t["stops"]):
            if s["code"] in JUNCTIONS:
                at[s["code"]].append((tn, i, n, s))
    pairs = []
    for x, lst in at.items():
        for ta, ia, na, sa in lst:
            arr = hhmm_min(sa["sta"])
            if arr is None or ia < 4:
                continue
            for tb, ib, nb, sb in lst:
                if tb == ta or ib >= nb - 3:
                    continue
                dep = hhmm_min(sb["std"])
                if dep is None:
                    continue
                gap = (dep - arr) % 1440
                if 35 <= gap <= 150:
                    pairs.append({"a": ta, "b": tb, "x": x, "gap": gap, "ia": ia, "ib": ib})
    return pairs


def pick_stops(stops: list[dict], ix: int, before: bool, coords: set[str], n: int) -> str | None:
    rng = range(max(0, ix - n), ix) if before else range(min(len(stops) - 1, ix + n), ix, -1)
    for j in rng:
        if stops[j]["code"] in coords:
            return stops[j]["code"]
    return None


def build_scenarios(tt: dict, df: pd.DataFrame) -> None:
    sj = json.loads(settings.stations_json.read_text(encoding="utf-8"))
    coords = {(f["properties"].get("code") or "").upper() for f in sj["features"]}
    pairs = timetable_pairs(tt, coords)
    log(f"timetable connection pairs at junctions: {len(pairs):,}")

    # ---- live samples: current NTES timetable, both trains running, within forecast horizon
    today = date.today()
    samples, used = [], set()
    for p in sorted(pairs, key=lambda p: abs(p["gap"] - 60)):
        A, B = tt[p["a"]], tt[p["b"]]
        if p["x"] in used:
            continue
        board = pick_stops(A["stops"], p["ia"], True, coords, 6)
        dest = pick_stops(B["stops"], p["ib"], False, coords, 5)
        if not board or not dest or p["x"] not in coords:
            continue
        sa = A["stops"][p["ia"]]; boardstop = next(s for s in A["stops"] if s["code"] == board)
        # journey date = date passenger boards A; need A start date in start_dates
        for k in range(1, 12):
            jd = today + timedelta(days=k)
            a_start = jd - timedelta(days=boardstop["day"] - 1)
            if A["start_dates"] and a_start.strftime("%d-%b-%Y") not in A["start_dates"]:
                continue
            samples.append({"id": f"live-{p['a']}-{p['b']}", "label": f"{p['a']} → {p['b']} via {p['x']}",
                            "description": f"{A['train_name'].title()} connecting to {B['train_name'].title()} at {sa['name'].title()} "
                                           f"(timetable gap {p['gap']} min)",
                            "request": {"train_a": p["a"], "train_b": p["b"], "boarding": board, "interchange": p["x"],
                                        "destination": dest, "journey_date": jd.isoformat(), "transfer_min": 15},
                            "provenance": "TIMETABLE/DATASET ESTIMATE ONLY"})
            used.add(p["x"])
            break
        if len(samples) >= 5:
            break
    log(f"live samples: {len(samples)}")

    # ---- replay scenarios from REAL historical runs (sample top 400 junction pairs for fast scan)
    cand = {(p["a"], p["b"], p["x"]) for p in pairs[:400]}
    trains = {a for a, _, _ in cand} | {b for _, b, _ in cand}
    h = df[df["train_number"].isin(trains)]
    runs = {k: g for k, g in h.groupby(["train_number", "start_date"])}
    by_train_dates = defaultdict(list)
    for (tn, sd) in runs:
        by_train_dates[tn].append(sd)
    found = []
    for (a, b, x) in cand:
        if len(found) >= 1500:
            break
        for sd_a in by_train_dates.get(a, [])[:35]:
            ra = runs[(a, sd_a)]
            rx = ra[ra["station_code"] == x]
            if rx.empty or pd.isna(rx["scheduled_arrival"].iloc[0]) or pd.isna(rx["arrival_delay_min"].iloc[0]):
                continue
            arr_ms = rx["scheduled_arrival"].iloc[0]
            ia = int(rx.index[0])
            for sd_b in (sd_a, sd_a + pd.Timedelta(days=1), sd_a - pd.Timedelta(days=1)):
                rb = runs.get((b, sd_b))
                if rb is None:
                    continue
                bx = rb[rb["station_code"] == x]
                if bx.empty or pd.isna(bx["scheduled_departure"].iloc[0]):
                    continue
                gap = (bx["scheduled_departure"].iloc[0] - arr_ms) / 60000
                if not (30 <= gap <= 180):
                    continue
                a_seq = ra["seq"].tolist(); a_x = int(rx["seq"].iloc[0])
                before = ra[ra["seq"] < a_x]
                if len(before) < 4 or before["arrival_delay_min"].isna().mean() > 0.3:
                    continue
                after_b = rb[rb["seq"] > int(bx["seq"].iloc[0])]
                if len(after_b) < 3:
                    continue
                a_delay = float(rx["arrival_delay_min"].iloc[0])
                b_delay = bx["arrival_delay_min"].iloc[0]
                b_delay = float(b_delay) if not pd.isna(b_delay) else float(bx["departure_delay_min"].fillna(0).iloc[0])
                a_max = float(before["arrival_delay_min"].max(skipna=True) or 0)
                found.append({"a": a, "b": b, "x": x, "sd_a": sd_a, "sd_b": sd_b, "gap": gap, "a_delay": a_delay,
                              "b_delay": b_delay, "a_max": a_max, "month": sd_a.month})
                break
    log(f"historical connection runs found: {len(found):,}")
    fdf = pd.DataFrame(found)
    scen = []

    def add(sid, name, desc, sub):
        if sub.empty:
            log(f"scenario {sid}: no matching historical run")
            return
        r = sub.iloc[0]
        A = tt[r["a"]]; B = tt[r["b"]]
        ra = runs[(r["a"], r["sd_a"])].sort_values("seq"); rb = runs[(r["b"], r["sd_b"])].sort_values("seq")
        ax = ra.index[ra["station_code"] == r["x"]][0]
        a_codes = ra["station_code"].tolist(); i_x = a_codes.index(r["x"])
        board = next((c for c in a_codes[max(0, i_x - 7):i_x] if c in coords), a_codes[0])
        b_codes = rb["station_code"].tolist(); j_x = b_codes.index(r["x"])
        dest = next((c for c in reversed(b_codes[j_x + 1:j_x + 6]) if c in coords), b_codes[-1])
        board_day_ms = ra[ra["station_code"] == board]["scheduled_departure"].iloc[0]
        jd = datetime.fromtimestamp((board_day_ms + 19800000) / 1000, UTC).date() if not pd.isna(board_day_ms) else r["sd_a"].date()
        scen.append({"id": sid, "name": name, "description": desc + f" Historical run: train {r['a']} started "
                     f"{r['sd_a'].date()} (arrival delay at {r['x']}: {r['a_delay']:.0f} min), train {r['b']} started "
                     f"{r['sd_b'].date()} ({r['b_delay']:.0f} min at {r['x']}).",
                     "historical_date": r["sd_a"].date().isoformat(), "start_date_a": r["sd_a"].date().isoformat(),
                     "start_date_b": r["sd_b"].date().isoformat(),
                     "request": {"train_a": r["a"], "train_b": r["b"], "boarding": board, "interchange": r["x"],
                                 "destination": dest, "journey_date": jd.isoformat(), "transfer_min": 15},
                     "provenance": "REPLAY / SIMULATED"})

    if not fdf.empty:
        add("clear-weather", "Clear Weather", "Low-fog season (Apr/May) run with small delays on both trains.",
            fdf[(fdf.month.isin([4, 5])) & (fdf.a_delay.abs() <= 10) & (fdf.b_delay.abs() <= 10)].sort_values("gap"))
        add("dense-fog-incoming", "Dense Fog Incoming Leg", "Winter (Dec/Jan) run where the incoming train accumulated heavy delay.",
            fdf[(fdf.month.isin([12, 1])) & (fdf.a_delay >= fdf.gap) & (fdf.b_delay <= 15)].sort_values("a_delay", ascending=False))
        add("dual-delay", "Dual Train Delay", "Both the incoming and the connecting train ran late on the same day.",
            fdf[(fdf.a_delay >= 45) & (fdf.b_delay >= 30)].sort_values("gap"))
        add("fog-recovery", "Fog Recovery", "Winter run where the incoming train recovered a large part of an earlier delay.",
            fdf[(fdf.month.isin([12, 1, 2])) & (fdf.a_max - fdf.a_delay >= 30) & (fdf.a_delay < fdf.gap - 15)]
            .assign(rec=lambda d: d.a_max - d.a_delay).sort_values("rec", ascending=False))
    (OUT / "scenarios.json").write_text(json.dumps({"sample_journeys": samples, "scenarios": scen}, indent=1), encoding="utf-8")
    log(f"scenarios.json: {len(samples)} samples, {len(scen)} scenarios")


if __name__ == "__main__":
    t0 = time.time()
    only = set(sys.argv[1:])
    need_df = (not only) or bool(only & {"history", "scenarios"}) or (
        "timetable" in only and not any(settings.schedules_dir.glob("*.json"))
    )
    df = load_history() if need_df else None
    tt = build_timetable(df) if not only or "timetable" in only else json.loads((OUT / "timetable.json").read_text(encoding="utf-8"))
    if not only or "history" in only:
        build_history_stats(df)
    if not only or "geometry" in only:
        build_geometry()
    if not only or "scenarios" in only:
        build_scenarios(tt, df)
    log(f"done in {time.time() - t0:.1f}s")
