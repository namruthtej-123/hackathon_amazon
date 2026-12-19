"""
Open-Meteo Weather Enrichment Pipeline for 14-Column Railway Parquet Datasets
===========================================================================

Takes a 14-column railway GPS Parquet file (`gps_points_20min_estimated.parquet`,
30.7M rows) with `latitude`, `longitude`, and IST (`+05:30`) `timestamp`, retrieves
hourly weather from the Open-Meteo Historical Archive API (or Forecast API for
current/future dates), computes rule-based `fog_risk`, and writes an enriched
20-column Parquet file (`railway_dataset_with_weather.parquet`).

Key Engineering Features (Windows 11 / Python 3.14 / 16 GB RAM):
- Spatial grid snapping (default 0.25 deg, matching Open-Meteo ERA5 reanalysis
  resolution ~25 km): collapses 30.7M rows to ~2,225 unique India grid cells.
- Multi-location batched date-window API requests + persistent SQLite disk cache:
  fetches all India hourly weather in ~450 API calls instead of millions, and
  resumes cleanly after any interruption or HTTP 429 rate limit.
- PyArrow-native IST timestamp handling & streaming batch Parquet writer:
  avoids pandas 2.2.2 + Python 3.14 tz-aware Series crashes and keeps RAM < 4 GB.
- Exact 20-column output: all 14 original columns untouched + 6 new columns:
  `temperature`, `humidity`, `dew_point`, `pressure`, `wind_speed`, `fog_risk`.

Note on Temporal Resolution:
Open-Meteo provides hourly weather observations (not 15- or 20-minute intervals).
Each input IST timestamp is matched to the nearest hourly observation in +05:30
(e.g., 09:45 -> 10:00; 09:20 -> 09:00).

Usage (Windows PowerShell):
  python -u weather_enrichment_openmeteo.py --sample 500   # Quick live API test (500 rows)
  python -u weather_enrichment_openmeteo.py                # Full 30.7M-row enrichment (resumable)
"""

from __future__ import annotations

import argparse
import math
import os
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

# ------------------------------------------------------------------ CONFIG
DEFAULT_INPUT = (
    r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\gps_estimated"
    r"\gps_points_20min_estimated.parquet"
)
DEFAULT_OUTPUT = (
    r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\gps_estimated"
    r"\railway_dataset_with_weather.parquet"
)
DEFAULT_CACHE_DB = (
    r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\gps_estimated"
    r"\weather_cache_openmeteo.sqlite"
)

IST = timezone(timedelta(hours=5, minutes=30))
IST_OFFSET_MS = 5 * 3600 * 1000 + 30 * 60 * 1000

EXPECTED_ORIGINAL_COLUMNS = [
    "train_id",
    "start_date",
    "timestamp",
    "latitude",
    "longitude",
    "starting_station",
    "next_station",
    "departure_time",
    "arrival_time",
    "elapsed_travel_time_min",
    "total_segment_duration_min",
    "position_method",
    "time_basis",
    "is_estimate",
]

NEW_WEATHER_COLUMNS = [
    "temperature",
    "humidity",
    "dew_point",
    "pressure",
    "wind_speed",
    "fog_risk",
]

ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"

# Requested from Open-Meteo (weather_code is used internally for fog_risk, not added as a 21st column)
HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "surface_pressure",
    "wind_speed_10m",
    "weather_code",
]


# ------------------------------------------------------------------ 1. LOAD & VALIDATE
def load_dataset(file_path: str | Path, sample_rows: int = 0) -> pq.ParquetFile | pa.Table:
    """Open the input Parquet file (or read first `sample_rows` as an Arrow Table for testing)."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Input Parquet file not found: {path}")
    pf = pq.ParquetFile(path)
    print(f"[Load] {path.name}: {pf.metadata.num_rows:,} rows x {len(pf.schema_arrow.names)} columns")
    if sample_rows > 0:
        batches = []
        remaining = sample_rows
        for batch in pf.iter_batches(batch_size=min(sample_rows, 50_000)):
            if batch.num_rows > remaining:
                batches.append(batch.slice(0, remaining))
                remaining = 0
            else:
                batches.append(batch)
                remaining -= batch.num_rows
            if remaining <= 0:
                break
        tbl = pa.Table.from_batches(batches, schema=pf.schema_arrow)
        print(f"[Load] Sample slice selected: {tbl.num_rows:,} rows")
        return tbl
    return pf


def validate_input_columns(source: pq.ParquetFile | pa.Table | pd.DataFrame) -> List[str]:
    """Verify that the input dataset contains all 14 required original columns in order."""
    if isinstance(source, pq.ParquetFile):
        cols = list(source.schema_arrow.names)
    elif isinstance(source, pa.Table):
        cols = list(source.column_names)
    else:
        cols = list(source.columns)
    missing = [c for c in EXPECTED_ORIGINAL_COLUMNS if c not in cols]
    if missing:
        raise ValueError(f"Missing required input columns: {missing}. Actual columns: {cols}")
    if cols != EXPECTED_ORIGINAL_COLUMNS:
        raise ValueError(
            f"Expected exact 14 columns in order:\n  {EXPECTED_ORIGINAL_COLUMNS}\nGot:\n  {cols}"
        )
    return cols


# ------------------------------------------------------------------ 2. COORDS & IST TIMESTAMPS
def _snap_coord(vals: np.ndarray, grid_deg: float) -> np.ndarray:
    """Snap coordinates to nearest `grid_deg` (e.g. 0.25 deg = ERA5 resolution)."""
    return np.round(vals / grid_deg) * grid_deg


def _timestamp_ms_to_ist_hour_key(ts_ms: np.ndarray) -> np.ndarray:
    """
    Round UTC-epoch millisecond timestamps to the nearest IST (+05:30) hour and return
    an integer hour key (hours since 1970-01-01 00:00 IST).
    Example: 09:45:00+05:30 -> 10:00:00+05:30; 09:20:00+05:30 -> 09:00:00+05:30.
    """
    ist_ms = ts_ms + IST_OFFSET_MS
    # Nearest hour: add 30 min (1_800_000 ms) then floor-divide by 3_600_000 ms
    return (ist_ms + 1_800_000) // 3_600_000


def _iso_ist_hour_to_key(iso_hour: str) -> int:
    """Convert Open-Meteo IST hour string 'YYYY-MM-DDTHH:00' to integer IST hour key."""
    dt = datetime.strptime(iso_hour, "%Y-%m-%dT%H:%M").replace(tzinfo=IST)
    ist_ms = int(dt.timestamp() * 1000) + IST_OFFSET_MS
    return ist_ms // 3_600_000


def prepare_coordinates_and_timestamps(
    batch: pa.RecordBatch | pa.Table,
    grid_deg: float = 0.25,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Extract snapped `(grid_lat, grid_lon)`, rounded IST `hour_key`, and a boolean `valid_mask`
    directly from an Arrow batch without modifying any original columns.
    """
    lat_col = batch.column("latitude").cast(pa.float64())
    lon_col = batch.column("longitude").cast(pa.float64())
    ts_col = batch.column("timestamp")

    lats = lat_col.to_numpy(zero_copy_only=False).astype(np.float64)
    lons = lon_col.to_numpy(zero_copy_only=False).astype(np.float64)

    # Convert timestamp to UTC epoch milliseconds cleanly regardless of unit (ms/us/ns)
    if pa.types.is_timestamp(ts_col.type):
        ts_ms_col = ts_col.cast(pa.timestamp("ms", tz="+05:30")).cast(pa.int64())
        ts_null = ts_ms_col.is_null().to_numpy(zero_copy_only=False)
        ts_ms = np.where(ts_null, 0, ts_ms_col.to_numpy(zero_copy_only=False).astype(np.int64))
    else:
        py_ts = ts_col.cast(pa.string()).to_pylist()
        ts_ms = np.zeros(len(py_ts), dtype=np.int64)
        ts_null = np.zeros(len(py_ts), dtype=bool)
        for i, v in enumerate(py_ts):
            if not v:
                ts_null[i] = True
            else:
                try:
                    dt = datetime.fromisoformat(str(v).strip())
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=IST)
                    ts_ms[i] = int(dt.timestamp() * 1000)
                except ValueError:
                    ts_null[i] = True

    valid = (
        ~np.isnan(lats)
        & ~np.isnan(lons)
        & (lats >= -90.0)
        & (lats <= 90.0)
        & (lons >= -180.0)
        & (lons <= 180.0)
        & ~ts_null
    )
    grid_lat = np.where(valid, _snap_coord(lats, grid_deg), np.nan)
    grid_lon = np.where(valid, _snap_coord(lons, grid_deg), np.nan)
    hour_key = np.where(valid, _timestamp_ms_to_ist_hour_key(ts_ms), -1)
    return grid_lat, grid_lon, hour_key, valid


# ------------------------------------------------------------------ 3. PERSISTENT CACHE & OPEN-METEO API
def _init_cache_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS fetched_windows (
            grid_lat REAL NOT NULL,
            grid_lon REAL NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (grid_lat, grid_lon, start_date, end_date, endpoint)
        );
        CREATE TABLE IF NOT EXISTS hourly_weather (
            grid_lat REAL NOT NULL,
            grid_lon REAL NOT NULL,
            hour_key INTEGER NOT NULL,
            temperature REAL,
            humidity REAL,
            dew_point REAL,
            pressure REAL,
            wind_speed REAL,
            weather_code INTEGER,
            PRIMARY KEY (grid_lat, grid_lon, hour_key)
        );
        """
    )
    con.commit()
    return con


def _cluster_date_windows(dates: List[date], max_gap_days: int = 10) -> List[Tuple[date, date]]:
    """Group active dates into contiguous [start_date, end_date] windows (avoids fetching unused monsoon months)."""
    if not dates:
        return []
    sd = sorted(set(dates))
    windows: List[Tuple[date, date]] = []
    w_start = w_end = sd[0]
    for d in sd[1:]:
        if (d - w_end).days <= max_gap_days:
            w_end = d
        else:
            windows.append((w_start, w_end))
            w_start = w_end = d
    windows.append((w_start, w_end))
    return windows


def fetch_open_meteo_weather(
    coords: List[Tuple[float, float]],
    start_d: date,
    end_d: date,
    session: requests.Session,
    stats: Dict[str, int],
    max_retries: int = 5,
    pause_sec: float = 0.6,
) -> Dict[Tuple[float, float], Dict[int, Tuple[Optional[float], Optional[float], Optional[float], Optional[float], Optional[float], Optional[int]]]]:
    """
    Fetch hourly weather from Open-Meteo Archive (historical) or Forecast (current/future) API
    for a batch of `(grid_lat, grid_lon)` coordinates over `[start_d, end_d]` in Asia/Kolkata (+05:30).

    Returns `{ (lat, lon): { hour_key: (temp, hum, dew, pres, wind, wcode) } }`.
    """
    now_ist = datetime.now(IST).date()
    use_forecast = start_d > (now_ist - timedelta(days=5))
    api_url = FORECAST_API_URL if use_forecast else ARCHIVE_API_URL

    params = {
        "latitude": ",".join(f"{lat:.4f}" for lat, _ in coords),
        "longitude": ",".join(f"{lon:.4f}" for _, lon in coords),
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "hourly": ",".join(HOURLY_VARS),
        "timezone": "Asia/Kolkata",
    }

    for attempt in range(max_retries):
        try:
            stats["unique_api_requests"] += 1
            resp = session.get(api_url, params=params, timeout=60)
            if resp.status_code == 429:
                reason = ""
                try:
                    reason = str(resp.json().get("reason", ""))
                except Exception:
                    reason = resp.text[:160]
                rl = reason.lower()
                if "daily" in rl:
                    raise SystemExit(
                        f"\n[Open-Meteo Daily Limit Reached] {reason}\n"
                        "All fetched cells are safely saved in weather_cache_openmeteo.sqlite. "
                        "Re-run tomorrow (or with a commercial API key) to resume automatically."
                    )
                if "hourly" in rl:
                    wait = 180
                    print(f"  [Hourly Limit HTTP 429] {reason} -> waiting {wait}s (progress saved in SQLite cache)...")
                else:
                    wait = 65
                    print(f"  [Minutely Limit HTTP 429] {reason or 'rate limited'} -> waiting {wait}s before retry {attempt + 1}/{max_retries}...")
                time.sleep(wait)
                continue
            if resp.status_code >= 500:
                raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            resp.raise_for_status()
            payload = resp.json()

            # Open-Meteo returns a JSON object for 1 coordinate, or a JSON list for >1 coordinates
            items = payload if isinstance(payload, list) else [payload]
            if len(items) != len(coords):
                raise ValueError(f"Expected {len(coords)} location responses, got {len(items)}")

            out: Dict[Tuple[float, float], Dict[int, tuple]] = {}
            for coord, item in zip(coords, items):
                hourly = item.get("hourly") or {}
                times = hourly.get("time") or []
                t_arr = hourly.get("temperature_2m") or []
                h_arr = hourly.get("relative_humidity_2m") or []
                d_arr = hourly.get("dew_point_2m") or []
                p_arr = hourly.get("surface_pressure") or []
                w_arr = hourly.get("wind_speed_10m") or []
                c_arr = hourly.get("weather_code") or []

                cmap: Dict[int, tuple] = {}
                for idx, t_str in enumerate(times):
                    hk = _iso_ist_hour_to_key(t_str)
                    cmap[hk] = (
                        float(t_arr[idx]) if idx < len(t_arr) and t_arr[idx] is not None else None,
                        float(h_arr[idx]) if idx < len(h_arr) and h_arr[idx] is not None else None,
                        float(d_arr[idx]) if idx < len(d_arr) and d_arr[idx] is not None else None,
                        float(p_arr[idx]) if idx < len(p_arr) and p_arr[idx] is not None else None,
                        float(w_arr[idx]) if idx < len(w_arr) and w_arr[idx] is not None else None,
                        int(c_arr[idx]) if idx < len(c_arr) and c_arr[idx] is not None else None,
                    )
                out[coord] = cmap

            time.sleep(pause_sec)
            return out
        except (requests.RequestException, ValueError) as exc:
            if attempt == max_retries - 1:
                stats["failed_api_requests"] += 1
                print(f"  [API Error] batch ({len(coords)} locs, {start_d}..{end_d}): {exc}")
                return {}
            time.sleep(min(60, 3 * (2 ** attempt)))
    return {}


def match_weather_to_timestamp(
    weather_lookup: Dict[Tuple[float, float, int], Tuple[Optional[float], ...]],
    grid_lat: float,
    grid_lon: float,
    hour_key: int,
) -> Optional[Dict[str, Optional[float]]]:
    """
    Match a record's `(grid_lat, grid_lon)` and nearest-IST-hour `hour_key`
    against the cached hourly Open-Meteo weather table.
    """
    rec = weather_lookup.get((grid_lat, grid_lon, hour_key))
    if rec is None:
        return None
    return {
        "temperature": rec[0],
        "humidity": rec[1],
        "dew_point": rec[2],
        "pressure": rec[3],
        "wind_speed": rec[4],
        "weather_code": rec[5],
    }


# ------------------------------------------------------------------ 4. REUSABLE FOG RISK CLASSIFIER
def calculate_fog_risk(
    humidity: Optional[float],
    temperature: Optional[float],
    dew_point: Optional[float],
    wind_speed: Optional[float] = None,
    weather_code: Optional[int] = None,
) -> str:
    """
    Transparent rule-based fog risk classifier: LOW, MEDIUM, HIGH, or UNKNOWN.
    Isolated so a trained ML fog-prediction model can replace it directly later.

    Rules:
      - UNKNOWN : temperature, humidity, or dew_point is missing
      - HIGH    : WMO weather_code in {45, 48} (fog / depositing rime fog)
                  OR (humidity >= 95% and temperature - dew_point <= 1.0 C)
      - MEDIUM  : (humidity >= 90% and temperature - dew_point <= 2.0 C)
                  OR (humidity >= 85% and temperature - dew_point <= 2.5 C and wind_speed <= 5.0 km/h)
      - LOW     : otherwise
    """
    if (
        humidity is None
        or temperature is None
        or dew_point is None
        or math.isnan(humidity)
        or math.isnan(temperature)
        or math.isnan(dew_point)
    ):
        return "UNKNOWN"

    if weather_code in (45, 48):
        return "HIGH"

    dew_dep = temperature - dew_point
    if humidity >= 95.0 and dew_dep <= 1.0:
        return "HIGH"
    if humidity >= 90.0 and dew_dep <= 2.0:
        return "MEDIUM"
    if (
        wind_speed is not None
        and not math.isnan(wind_speed)
        and humidity >= 85.0
        and dew_dep <= 2.5
        and wind_speed <= 5.0
    ):
        return "MEDIUM"
    return "LOW"


# ------------------------------------------------------------------ 5. ENRICHMENT ORCHESTRATOR
def _scan_unique_grid_and_dates(
    source: pq.ParquetFile | pa.Table,
    grid_deg: float,
) -> Tuple[List[Tuple[float, float]], List[Tuple[date, date]]]:
    """First streaming pass: collect unique `(grid_lat, grid_lon)` cells and active date windows."""
    unique_coords = set()
    unique_dates = set()

    batches: Iterable[pa.RecordBatch] = (
        source.to_batches(max_chunksize=250_000)
        if isinstance(source, pa.Table)
        else source.iter_batches(batch_size=250_000, columns=["latitude", "longitude", "timestamp"])
    )
    for batch in batches:
        glat, glon, hkey, valid = prepare_coordinates_and_timestamps(batch, grid_deg=grid_deg)
        if not valid.any():
            continue
        v_lat = glat[valid]
        v_lon = glon[valid]
        # Unique pairs per batch via structured view
        pairs = np.unique(np.column_stack((v_lat, v_lon)), axis=0)
        for la, lo in pairs:
            unique_coords.add((round(float(la), 4), round(float(lo), 4)))
        # Unique dates from IST hour keys (day = hour_key // 24)
        days = np.unique(hkey[valid] // 24)
        epoch_d = date(1970, 1, 1)
        for day_off in days:
            unique_dates.add(epoch_d + timedelta(days=int(day_off)))

    return sorted(unique_coords), _cluster_date_windows(sorted(unique_dates), max_gap_days=10)


def enrich_dataset_with_weather(
    source: pq.ParquetFile | pa.Table,
    output_path: str | Path,
    cache_db_path: str | Path = DEFAULT_CACHE_DB,
    grid_deg: float = 0.25,
    locations_per_call: int = 10,
    pause_sec: float = 0.6,
    write_batch_size: int = 200_000,
) -> Dict[str, Any]:
    """
    1. Scans unique `(grid_lat, grid_lon)` cells and contiguous date windows.
    2. Downloads only missing `(cell, window)` hourly weather from Open-Meteo into SQLite cache.
    3. Streams input Parquet batch-by-batch, joins hourly weather, computes `fog_risk`,
       and writes exact 20-column Parquet atomically via `save_enriched_parquet()`.
    """
    t0 = time.time()
    stats: Dict[str, int] = {
        "total_records": source.num_rows if isinstance(source, pa.Table) else source.metadata.num_rows,
        "successful_retrievals": 0,
        "failed_retrievals": 0,
        "unique_api_requests": 0,
        "cache_hits": 0,
        "failed_api_requests": 0,
    }

    print(f"[Scan] Scanning unique {grid_deg} deg grid cells and active date windows...")
    coords, windows = _scan_unique_grid_and_dates(source, grid_deg=grid_deg)
    print(f"[Scan] Found {len(coords):,} unique grid cells across {len(windows)} date window(s):")
    for ws, we in windows:
        print(f"       window: {ws} -> {we}")

    con = _init_cache_db(Path(cache_db_path))
    session = requests.Session()
    session.headers.update({"User-Agent": "WinterShieldAI-OpenMeteoEnricher/2.0"})

    # Fetch missing (cell, date_window) pairs in multi-location batches
    now_ist = datetime.now(IST).date()
    for ws, we in windows:
        endpoint = "forecast" if ws > (now_ist - timedelta(days=5)) else "archive"
        already = set(
            con.execute(
                "SELECT grid_lat, grid_lon FROM fetched_windows "
                "WHERE start_date=? AND end_date=? AND endpoint=?",
                (ws.isoformat(), we.isoformat(), endpoint),
            ).fetchall()
        )
        missing_coords = [c for c in coords if c not in already]
        stats["cache_hits"] += len(already)
        print(
            f"[Fetch] Window {ws}..{we} ({endpoint}): "
            f"{len(already):,} cached, {len(missing_coords):,} to fetch "
            f"(~{math.ceil(len(missing_coords) / max(1, locations_per_call))} API calls)"
        )

        for b_idx in range(0, len(missing_coords), locations_per_call):
            chunk = missing_coords[b_idx : b_idx + locations_per_call]
            fetched = fetch_open_meteo_weather(
                chunk, ws, we, session, stats, pause_sec=pause_sec
            )
            if fetched:
                now_str = datetime.now(IST).isoformat(timespec="seconds")
                wx_rows = []
                win_rows = []
                for (glat, glon), hmap in fetched.items():
                    win_rows.append((glat, glon, ws.isoformat(), we.isoformat(), endpoint, now_str))
                    for hk, vals in hmap.items():
                        wx_rows.append((glat, glon, hk, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5]))
                con.executemany(
                    "INSERT OR REPLACE INTO hourly_weather VALUES (?,?,?,?,?,?,?,?,?)",
                    wx_rows,
                )
                con.executemany(
                    "INSERT OR REPLACE INTO fetched_windows VALUES (?,?,?,?,?,?)",
                    win_rows,
                )
                con.commit()

            done_locs = min(b_idx + len(chunk), len(missing_coords))
            if done_locs % (locations_per_call * 10) == 0 or done_locs == len(missing_coords):
                print(
                    f"  fetched {done_locs:,}/{len(missing_coords):,} cells "
                    f"(API calls={stats['unique_api_requests']:,}, failed={stats['failed_api_requests']:,})"
                )

    # Load only the needed grid cells into an in-memory lookup dict for ultra-fast streaming enrichment
    print("[Join] Loading cached hourly weather into memory for streaming Parquet enrichment...")
    coord_set = set(coords)
    weather_lookup: Dict[Tuple[float, float, int], tuple] = {}
    cur = con.execute(
        "SELECT grid_lat, grid_lon, hour_key, temperature, humidity, dew_point, pressure, wind_speed, weather_code "
        "FROM hourly_weather"
    )
    for row in cur:
        if (row[0], row[1]) in coord_set:
            weather_lookup[(row[0], row[1], row[2])] = row[3:]
    con.close()
    print(f"[Join] Loaded {len(weather_lookup):,} hourly weather observations into lookup table.")

    # Stream input batches -> append 6 columns -> write atomically
    orig_schema = source.schema if isinstance(source, pa.Table) else source.schema_arrow
    out_schema = pa.schema(
        list(orig_schema)
        + [
            pa.field("temperature", pa.float64()),
            pa.field("humidity", pa.float64()),
            pa.field("dew_point", pa.float64()),
            pa.field("pressure", pa.float64()),
            pa.field("wind_speed", pa.float64()),
            pa.field("fog_risk", pa.string()),
        ]
    )

    def _enriched_batch_generator() -> Iterable[pa.RecordBatch]:
        batches: Iterable[pa.RecordBatch] = (
            source.to_batches(max_chunksize=write_batch_size)
            if isinstance(source, pa.Table)
            else source.iter_batches(batch_size=write_batch_size)
        )
        processed = 0
        for batch in batches:
            glat, glon, hkey, valid = prepare_coordinates_and_timestamps(batch, grid_deg=grid_deg)
            n = batch.num_rows
            temps = np.full(n, np.nan, dtype=np.float64)
            hums = np.full(n, np.nan, dtype=np.float64)
            dews = np.full(n, np.nan, dtype=np.float64)
            press = np.full(n, np.nan, dtype=np.float64)
            winds = np.full(n, np.nan, dtype=np.float64)
            fogs: List[str] = ["UNKNOWN"] * n

            glat_list = np.round(glat, 4).tolist()
            glon_list = np.round(glon, 4).tolist()
            hkey_list = hkey.tolist()
            valid_list = valid.tolist()

            ok_cnt = 0
            fail_cnt = 0
            for i in range(n):
                if not valid_list[i]:
                    fail_cnt += 1
                    continue
                wx = match_weather_to_timestamp(weather_lookup, glat_list[i], glon_list[i], hkey_list[i])
                if wx is None:
                    fail_cnt += 1
                    continue
                t_v, h_v, d_v, p_v, w_v, wc_v = (
                    wx["temperature"],
                    wx["humidity"],
                    wx["dew_point"],
                    wx["pressure"],
                    wx["wind_speed"],
                    wx["weather_code"],
                )
                if t_v is not None:
                    temps[i] = t_v
                if h_v is not None:
                    hums[i] = h_v
                if d_v is not None:
                    dews[i] = d_v
                if p_v is not None:
                    press[i] = p_v
                if w_v is not None:
                    winds[i] = w_v
                fogs[i] = calculate_fog_risk(h_v, t_v, d_v, w_v, wc_v)
                ok_cnt += 1

            stats["successful_retrievals"] += ok_cnt
            stats["failed_retrievals"] += fail_cnt
            processed += n
            if processed % 1_000_000 < write_batch_size or processed == stats["total_records"]:
                print(
                    f"  enriched {processed:,} / {stats['total_records']:,} rows "
                    f"(ok={stats['successful_retrievals']:,}, missing={stats['failed_retrievals']:,})"
                )

            out_arrays = [batch.column(i) for i in range(batch.num_columns)] + [
                pa.array(temps, type=pa.float64(), from_pandas=True),
                pa.array(hums, type=pa.float64(), from_pandas=True),
                pa.array(dews, type=pa.float64(), from_pandas=True),
                pa.array(press, type=pa.float64(), from_pandas=True),
                pa.array(winds, type=pa.float64(), from_pandas=True),
                pa.array(fogs, type=pa.string()),
            ]
            yield pa.RecordBatch.from_arrays(out_arrays, schema=out_schema)

    save_enriched_parquet(_enriched_batch_generator(), out_schema, output_path)
    stats["elapsed_sec"] = round(time.time() - t0, 2)
    return stats


# ------------------------------------------------------------------ 6. SAVE & VALIDATE
def save_enriched_parquet(
    batches: Iterable[pa.RecordBatch],
    schema: pa.Schema,
    output_path: str | Path,
) -> Path:
    """Stream-write enriched batches to Parquet atomically via a `.tmp` file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    if tmp.exists():
        tmp.unlink()
    try:
        with pq.ParquetWriter(tmp, schema=schema, compression="zstd") as writer:
            for batch in batches:
                writer.write_batch(batch)
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            tmp.unlink()
        raise
    print(f"[Save] Saved enriched Parquet atomically -> {path}")
    return path


def validate_enriched_dataset(
    orig_source: pq.ParquetFile | pa.Table,
    output_path: str | Path,
) -> Dict[str, Any]:
    """Verify row count, original 14 columns untouched, exact 20 columns, and readability."""
    orig_rows = orig_source.num_rows if isinstance(orig_source, pa.Table) else orig_source.metadata.num_rows
    orig_cols = list(orig_source.column_names if isinstance(orig_source, pa.Table) else orig_source.schema_arrow.names)

    pf_out = pq.ParquetFile(output_path)
    out_rows = pf_out.metadata.num_rows
    out_cols = list(pf_out.schema_arrow.names)

    assert out_rows == orig_rows, f"Row count mismatch: orig={orig_rows:,} vs out={out_rows:,}"
    assert out_cols[:14] == orig_cols, "Original 14 columns were modified or reordered!"
    assert out_cols[14:] == NEW_WEATHER_COLUMNS, f"Unexpected new columns: {out_cols[14:]}"
    assert len(out_cols) == 20, f"Expected 20 columns, got {len(out_cols)}"

    # Verify first row group opens cleanly via PyArrow (and pandas on non-tz columns for Python 3.14 safety)
    first_rg = pf_out.read_row_group(0)
    assert first_rg.num_rows > 0
    pd_check = pd.read_parquet(output_path, columns=["train_id", "latitude", "longitude"] + NEW_WEATHER_COLUMNS)
    assert len(pd_check) == out_rows

    fog_counts = pd_check["fog_risk"].value_counts(dropna=False).to_dict()
    return {
        "original_shape": (orig_rows, len(orig_cols)),
        "enriched_shape": (out_rows, len(out_cols)),
        "fog_risk_distribution": fog_counts,
        "readable_verified": True,
    }


# ------------------------------------------------------------------ MAIN
def main() -> None:
    ap = argparse.ArgumentParser(
        description="Enrich a 14-column railway GPS Parquet dataset with Open-Meteo hourly weather."
    )
    ap.add_argument("--input", default=DEFAULT_INPUT, help="Input 14-column Parquet path.")
    ap.add_argument("--output", default=DEFAULT_OUTPUT, help="Output 20-column Parquet path.")
    ap.add_argument("--cache-db", default=DEFAULT_CACHE_DB, help="Persistent SQLite weather cache path.")
    ap.add_argument("--grid-deg", type=float, default=0.25, help="Spatial grid rounding in degrees (default 0.25 = ERA5).")
    ap.add_argument("--locations-per-call", type=int, default=10, help="Coordinates per Open-Meteo batch request.")
    ap.add_argument("--pause-sec", type=float, default=0.6, help="Polite pause between API calls (seconds).")
    ap.add_argument("--sample", type=int, default=0, help="Optional: enrich only first N rows (0 = full dataset).")
    args = ap.parse_args()

    source = load_dataset(args.input, sample_rows=args.sample)
    validate_input_columns(source)

    stats = enrich_dataset_with_weather(
        source=source,
        output_path=args.output,
        cache_db_path=args.cache_db,
        grid_deg=args.grid_deg,
        locations_per_call=args.locations_per_call,
        pause_sec=args.pause_sec,
    )
    val = validate_enriched_dataset(source, args.output)

    pct = 100.0 * stats["successful_retrievals"] / max(1, stats["total_records"])
    print("\n================ ENRICHMENT VALIDATION SUMMARY ================")
    print(f"Original dimensions          : {val['original_shape'][0]:,} rows x {val['original_shape'][1]} cols")
    print(f"Enriched dimensions          : {val['enriched_shape'][0]:,} rows x {val['enriched_shape'][1]} cols")
    print(f"Successful weather retrievals: {stats['successful_retrievals']:,}")
    print(f"Failed retrievals            : {stats['failed_retrievals']:,}")
    print(f"Unique API requests          : {stats['unique_api_requests']:,}")
    print(f"Cache hits (grid-windows)    : {stats['cache_hits']:,}")
    print(f"Enrichment coverage          : {pct:.2f}%")
    print(f"Fog risk distribution        : {val['fog_risk_distribution']}")
    print(f"Elapsed time                 : {stats['elapsed_sec']:.2f} s")
    print(f"Output Parquet               : {args.output}")
    print("===============================================================")


if __name__ == "__main__":
    main()
