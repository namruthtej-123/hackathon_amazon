# WinterShield AI — Track-Routed GPS Estimation (`code/gps_estimation/`)

This module estimates intermediate train coordinates every 20 minutes between consecutive station stops ($A \rightarrow B$) along India's OpenStreetMap railway network so each segment can be enriched with spatially accurate weather and fog data.

> **Data Honesty Notice:** The source railway dataset contains **no real train GPS telemetry** between stations. Every intermediate coordinate is an **estimate** assuming constant speed along routed OSM `railway=rail` tracks (or a great-circle fallback when track geometry is missing or exceeds `2.5x` straight-line distance). Every output row explicitly sets `is_estimate = True` / `gps_is_estimate = True` and records `position_method`.

## Files in This Directory

| File | Purpose |
|---|---|
| `train_gps_pipeline.py` | Main streaming pipeline: downloads DataMeet `stations.json` and India OSM `railway=rail` tiles via Overpass, routes station pairs with A* + haversine heuristic, and writes 20-minute estimated positions. |
| `build_idea1_18col_dataset.py` | Memory-safe PyArrow helper that combines the 17 original cleaned columns with a compact 18th JSON column (`[[lat, lon], ...]`) into `train_dataset_with_gps_18cols.parquet`. |

## How It Works

```mermaid
flowchart LR
    CLEAN["cleaned_train_dataset.parquet<br/>(8.56M stops)"] --> PIPE["train_gps_pipeline.py"]
    DM["DataMeet stations.json<br/>(8,697 geocoded stations)"] --> PIPE
    OSM["OSM Overpass API<br/>india_rail.geojson (4° tiles)"] --> PIPE
    PIPE --> SEG["segments_with_gps_estimates.parquet"]
    PIPE --> PTS["gps_points_20min_estimated.parquet<br/>(30.68M rows, 14 cols)"]
    SEG --> COMPACT["build_idea1_18col_dataset.py"]
    PTS --> COMPACT
    COMPACT --> C18["train_dataset_with_gps_18cols.parquet"]
```

### Routing & Quality Parameters (`train_gps_pipeline.py`)
- `INTERVAL_MIN = 20` — Sampling interval anchored to each segment's departure timestamp (IST `+05:30`).
- `MAX_SPEED_KMH = 160.0` — Segments implying straight-line speed above 160 km/h are flagged as `implausible_speed`.
- `MAX_ROUTE_RATIO = 2.5` — If OSM track length exceeds `2.5x` great-circle distance, falls back to `great_circle_fallback`.
- `MAX_SNAP_KM = 3.0` — Maximum snap radius from a station coordinate to the nearest OSM rail graph node.
- `MIN_COMPONENT_NODES = 200` — Drops small disconnected OSM track fragments.

## Usage

### Run built-in unit tests (midnight-crossing & curved-track routing)
```bash
python code/gps_estimation/train_gps_pipeline.py --test
```

### Run full GPS estimation pipeline
```bash
python code/gps_estimation/train_gps_pipeline.py
```

### Build optional compact 18-column dataset
```bash
python code/gps_estimation/build_idea1_18col_dataset.py
```

> **Note:** Default input/output paths are configured at the top of each script (`datasets/preprocessed/cleaned_train_dataset.parquet` → `datasets/gps_estimated/`). Large output `.parquet` files are excluded from Git via `.gitignore`.

## Related Documentation

- [Stage 1: Preprocessing Pipeline](../preprocessing_pipeline/README.md)
- [Stage 3: Weather Enrichment Pipeline](../weather_enrichment/README.md)
- [Code Directory Overview](../README.md)
