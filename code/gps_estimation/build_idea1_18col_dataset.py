"""
Build the Idea 1 compact 18-column Parquet dataset (17 original columns + 1 GPS lat/lon column)
in the same final_output directory using:
  1) segments_with_gps_estimates.parquet
  2) gps_points_20min_estimated.parquet (cross-verified for point-count integrity)

Memory-safe streaming PyArrow implementation (Python 3.14 / Windows 11 / 16 GB RAM safe).
Does NOT modify or delete either input Parquet file.

Usage (Windows PowerShell):
  python build_idea1_18col_dataset.py
"""

from __future__ import annotations

import json
import os
import time
from typing import List, Optional

import pyarrow as pa
import pyarrow.parquet as pq

# ------------------------------------------------------------------ CONFIG
FINAL_DIR = r"C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\datasets\gps_estimated"
SEGMENTS_PARQUET = os.path.join(FINAL_DIR, "segments_with_gps_estimates.parquet")
POINTS_PARQUET = os.path.join(FINAL_DIR, "gps_points_20min_estimated.parquet")
OUTPUT_PARQUET = os.path.join(FINAL_DIR, "train_dataset_with_gps_18cols.parquet")

# True  -> 18th column stores compact [[lat, lon], ...] JSON list
# False -> 18th column preserves full [{"timestamp": ..., "latitude": ..., "longitude": ..., "elapsed_min": ...}, ...]
LAT_LON_ONLY = True

BATCH_SIZE = 100_000

ORIGINAL_17_COLS = [
    "train_number",
    "train_name",
    "category",
    "start_date",
    "status",
    "seq",
    "station_code",
    "scheduled_arrival",
    "scheduled_departure",
    "actual_arrival",
    "actual_departure",
    "arrival_reported",
    "departure_reported",
    "arrival_delay_min",
    "departure_delay_min",
    "run_quality",
    "source_date",
]


def _extract_lat_lon(json_list: List[Optional[str]]) -> tuple[List[Optional[str]], int]:
    out: List[Optional[str]] = []
    pt_count = 0
    for s in json_list:
        if s is None:
            out.append(None)
            continue
        pts = json.loads(s)
        pt_count += len(pts)
        if LAT_LON_ONLY:
            out.append(json.dumps([[p["latitude"], p["longitude"]] for p in pts], separators=(",", ":")))
        else:
            out.append(s)
    return out, pt_count


def main() -> None:
    t0 = time.time()
    for path in (SEGMENTS_PARQUET, POINTS_PARQUET):
        if not os.path.exists(path):
            raise FileNotFoundError(f"Required input Parquet not found: {path}")

    pf_seg = pq.ParquetFile(SEGMENTS_PARQUET)
    pf_pts = pq.ParquetFile(POINTS_PARQUET)
    expected_points = pf_pts.metadata.num_rows
    total_seg_rows = pf_seg.metadata.num_rows

    missing = [c for c in ORIGINAL_17_COLS + ["gps_points_estimated"] if c not in pf_seg.schema_arrow.names]
    if missing:
        raise ValueError(f"Missing expected columns in {SEGMENTS_PARQUET}: {missing}")

    gps_col_name = "gps_lat_lon_estimated" if LAT_LON_ONLY else "gps_points_estimated"
    out_fields = [pf_seg.schema_arrow.field(c) for c in ORIGINAL_17_COLS] + [
        pa.field(gps_col_name, pa.string())
    ]
    out_schema = pa.schema(out_fields)

    tmp_out = OUTPUT_PARQUET + ".tmp"
    if os.path.exists(tmp_out):
        os.remove(tmp_out)

    read_cols = ORIGINAL_17_COLS + ["gps_points_estimated"]
    written_rows = 0
    counted_points = 0
    non_null_gps_rows = 0

    print(f"Streaming {total_seg_rows:,} rows from {SEGMENTS_PARQUET} -> {OUTPUT_PARQUET}")
    try:
        with pq.ParquetWriter(tmp_out, schema=out_schema, compression="zstd") as writer:
            for batch in pf_seg.iter_batches(batch_size=BATCH_SIZE, columns=read_cols):
                gps_raw = batch.column("gps_points_estimated").to_pylist()
                gps_out, batch_pts = _extract_lat_lon(gps_raw)
                counted_points += batch_pts
                non_null_gps_rows += sum(1 for x in gps_out if x is not None)

                arrays = [batch.column(c) for c in ORIGINAL_17_COLS] + [
                    pa.array(gps_out, type=pa.string())
                ]
                writer.write_batch(pa.RecordBatch.from_arrays(arrays, schema=out_schema))
                written_rows += batch.num_rows

                if written_rows % 1_000_000 < BATCH_SIZE:
                    print(f"  processed {written_rows:,} / {total_seg_rows:,} rows (points={counted_points:,})")

        os.replace(tmp_out, OUTPUT_PARQUET)
    except Exception:
        if os.path.exists(tmp_out):
            os.remove(tmp_out)
        raise

    # Final verification against both input Parquets
    pf_out = pq.ParquetFile(OUTPUT_PARQUET)
    points_match = (counted_points == expected_points)
    print(f"\nDone in {time.time() - t0:.2f}s")
    print(f"Output file       : {OUTPUT_PARQUET}")
    print(f"Output rows       : {pf_out.metadata.num_rows:,}")
    print(f"Output columns    : {len(pf_out.schema_arrow.names)} -> {pf_out.schema_arrow.names}")
    print(f"Rows with GPS     : {non_null_gps_rows:,} ({non_null_gps_rows / max(1, written_rows) * 100:.2f}%)")
    print(f"Cross-check points: segments={counted_points:,} vs gps_points_20min_estimated={expected_points:,} "
          f"[{'MATCH' if points_match else 'MISMATCH'}]")


if __name__ == "__main__":
    main()
