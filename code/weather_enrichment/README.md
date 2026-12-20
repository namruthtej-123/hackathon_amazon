# WinterShield AI — Historical Weather & Fog Enrichment (`code/weather_enrichment/`)

This module enriches the 30.68M 20-minute estimated railway GPS points (`gps_points_20min_estimated.parquet`) with hourly meteorological data from the **Open-Meteo Historical Archive API** (ERA5 reanalysis) and computes a deterministic rule-based `fog_risk` label for every point.

## Files in This Directory

| File | Purpose |
|---|---|
| `weather_enrichment_openmeteo.py` | Resumable, memory-safe PyArrow + SQLite pipeline that fetches hourly Open-Meteo weather for snapped `0.25°` India grid cells and writes `railway_dataset_with_weather.parquet` (20 columns). |

## Engineering Design

To enrich 30.68M rows on a 16 GB RAM machine without hitting Open-Meteo rate limits:
1. **0.25° Spatial Grid Snapping:** Snaps all coordinates to `0.25°` (~25 km, matching ERA5 resolution), collapsing 30.68M points into ~2,225 unique India grid cells.
2. **Batched Date-Window API Requests + SQLite Cache:** Fetches multi-location hourly series in ~450 batched API calls and caches every response in `weather_cache_openmeteo.sqlite` so interrupted runs or HTTP 429 retries resume cleanly.
3. **Nearest-Hour IST Matching:** Open-Meteo provides hourly observations; each `+05:30` IST timestamp is matched to the nearest hourly observation (e.g., `09:45 → 10:00`, `09:20 → 09:00`).
4. **Streaming PyArrow Output:** Preserves all 14 original columns and appends exactly 6 weather columns:
   - `temperature` (°C)
   - `humidity` (%)
   - `dew_point` (°C)
   - `pressure` (hPa)
   - `wind_speed` (km/h)
   - `fog_risk` (`HIGH`, `MEDIUM`, `LOW`)

### Fog Risk Classification Rules
- **HIGH:** WMO `weather_code` in `(45, 48)` (fog / depositing rime fog), OR `humidity >= 95%` and `temperature - dew_point <= 1.0°C`.
- **MEDIUM:** (`humidity >= 90%` and `temperature - dew_point <= 2.0°C`) OR (`humidity >= 85%` and `temperature - dew_point <= 2.5°C` and `wind_speed <= 5.0 km/h`).
- **LOW:** All other conditions.

## Usage

### Quick live API smoke test (500 rows)
```bash
python -u code/weather_enrichment/weather_enrichment_openmeteo.py --sample 500
```

### Full 30.68M-row resumable enrichment
```bash
python -u code/weather_enrichment/weather_enrichment_openmeteo.py
```

## Related Documentation

- [Stage 2: GPS Estimation Pipeline](../gps_estimation/README.md)
- [Stage 4: Segment ML & Model Training](../ml_fog_delay/README.md)
- [Code Directory Overview](../README.md)
