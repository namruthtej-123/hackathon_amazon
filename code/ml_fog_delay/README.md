# WinterShield AI — Fog-Delay ML Pipeline (`code/ml_fog_delay/`)

This module builds the station-to-station ML feature dataset, trains the leak-free WinterShield v1 fog-delay ensemble (LightGBM, LightGBM P90, XGBoost, PyTorch Causal GRU, and Ridge Stacked Ensemble), and provides a standalone real-time rolling-horizon forecaster.

## Table of Contents

- [Files in This Directory](#files-in-this-directory)
- [ML Pipeline Architecture](#ml-pipeline-architecture)
- [Step 1 — Build Segment ML Dataset](#step-1--build-segment-ml-dataset)
- [Step 2 — Model Training & Leakage Audit](#step-2--model-training--leakage-audit)
- [Step 3 — Real-Time Rolling-Horizon Inference](#step-3--real-time-rolling-horizon-inference)
- [Verified Test-Set Performance](#verified-test-set-performance)
- [Known Limitations & Assumptions](#known-limitations--assumptions)

---

## Files in This Directory

| File | Role |
|---|---|
| `01_build_segment_ml_dataset.py` | Out-of-core DuckDB pipeline that aggregates 30.68M weather-enriched 20-min GPS points onto 8.56M railway segments and produces `segment_ml_dataset.parquet` (7,218,158 valid target segments). |
| `kaggle_train_fog_delay_optionA.ipynb` | Kaggle GPU (T4 ×2) training notebook with chronological train/val/test split, SHAP leakage audit, LightGBM, LightGBM P90, XGBoost, PyTorch `FogDelayCausalGRU`, Ridge stacking, and export to `wintershield_all_models.pt`. |
| `02_realtime_rolling_forecast.py` | Reusable Python inference module (`RollingFogDelayForecaster` + `FogDelayCausalGRU` + `fetch_forecast_weather`) that loads `wintershield_all_models.pt`, fetches Open-Meteo hourly forecasts, and propagates delays station-by-station with live re-anchoring. |

---

## ML Pipeline Architecture

```mermaid
flowchart TD
    SEG["segments_with_gps_estimates.parquet<br/>(8.56M segments)"] --> DUCK["01_build_segment_ml_dataset.py<br/>(DuckDB out-of-core aggregation)"]
    WX["railway_dataset_with_weather.parquet<br/>(30.68M Open-Meteo ERA5 points)"] --> DUCK
    DUCK --> DS["segment_ml_dataset.parquet<br/>(7,218,158 segments, 34 leak-free features)"]
    DS --> SPLIT["Chronological Split<br/>Train / Val / Unseen Test (2026-01-11 → 2026-02-07)"]
    SPLIT --> LGBM["LightGBM Point Regressor"]
    SPLIT --> P90["LightGBM P90 Quantile<br/>(Worst-Case Bound)"]
    SPLIT --> XGB["XGBoost Regressor"]
    SPLIT --> GRU["PyTorch FogDelayCausalGRU<br/>(2-layer, hidden=128)"]
    LGBM --> RIDGE["Ridge Stacked Ensemble<br/>(LGBM 0.9807 · GRU 0.0212 · XGB 0.0 · b -0.1475)"]
    XGB --> RIDGE
    GRU --> RIDGE
    RIDGE --> BUNDLE["wintershield_all_models.pt (37.8 MB)"]
    P90 --> BUNDLE
    BUNDLE --> INF["02_realtime_rolling_forecast.py<br/>& backend/app/services/ml_service.py"]
```

---

## Step 1 — Build Segment ML Dataset

`01_build_segment_ml_dataset.py` uses DuckDB with configurable memory and thread limits so it runs identically on Kaggle notebooks and 16 GB Windows laptops.

### Inputs & Output
- **Input 1:** `segments_with_gps_estimates.parquet` (from [`../gps_estimation/`](../gps_estimation/README.md))
- **Input 2:** `railway_dataset_with_weather.parquet` (from [`../weather_enrichment/`](../weather_enrichment/README.md))
- **Output:** `segment_ml_dataset.parquet` (`198.11 MB`, stored in `datasets/ml_ready/` — excluded from Git via `.gitignore`)

### Command

```bash
python code/ml_fog_delay/01_build_segment_ml_dataset.py \
    --segments datasets/gps_estimated/segments_with_gps_estimates.parquet \
    --weather  datasets/gps_estimated/railway_dataset_with_weather.parquet \
    --output   datasets/ml_ready/segment_ml_dataset.parquet
```

### Target & Feature Groups
- **Prediction target:** `target_next_arrival_delay_min` — actual arrival delay (minutes) at the next station $B$ along the same `(train_number, start_date)` run.
- **Leak-free operational & spatio-temporal features (34 total):**
  - Current delay state (`current_delay_min`, upstream lag delays, rolling delay momentum)
  - Scheduled operational baseline (`scheduled_run_min` computed strictly from `scheduled_departure` → next `scheduled_arrival`, stop sequence `seq`)
  - Segment-aggregated weather & fog features (`temp_mean`, `temp_min`, `humidity_mean`, `humidity_max`, `dew_point_mean`, `dew_depression_min`, `dew_depression_mean`, `pressure_mean`, `wind_speed_mean`, `wind_speed_min`, `fog_high_count`, `fog_medium_count`, `fog_high_pct`, `fog_med_high_pct`, `has_high_fog`)
  - Temporal seasonality (hour/day/month cyclical encodings)
  - Target-encoded station, train, and category priors (fit strictly on the training split and saved in `inference_encoders.json`)

---

## Step 2 — Model Training & Leakage Audit

`kaggle_train_fog_delay_optionA.ipynb` trains and benchmarks all models on an unseen chronological test window (`2026-01-11` to `2026-02-07`).

### SHAP Leakage Audit
During development, SHAP analysis identified 4 post-arrival / duration-derived leakage columns (such as realized `segment_duration_min` and post-arrival weather point counts) that are unavailable before the train completes the segment. Those columns were explicitly removed so inference depends strictly on real-time-available information.

### Models Bundled in `wintershield_all_models.pt`
1. **LightGBM** — Gradient-boosted point regressor (`lgbm_model.txt`)
2. **LightGBM P90** — 90th-percentile quantile regressor for worst-case delay estimation (`lgbm_p90_model.txt`)
3. **XGBoost** — Histogram gradient-boosted regressor (`xgb_model.json`)
4. **PyTorch `FogDelayCausalGRU`** — Causal 2-layer GRU (`hidden=128`, LayerNorm + GELU input projection, unidirectional so future stops never leak backward) (`causal_gru_model.pt`)
5. **Ridge Stacked Ensemble** — Combines LightGBM, XGBoost, and Causal GRU validation predictions (`ensemble_meta.json`)

---

## Step 3 — Real-Time Rolling-Horizon Inference

`02_realtime_rolling_forecast.py` implements:
- `FogDelayCausalGRU` — PyTorch model class matching training weights.
- `fetch_forecast_weather(lat, lon, target_dt_ist)` — Queries Open-Meteo Forecast API (`https://api.open-meteo.com/v1/forecast`) in `Asia/Kolkata` timezone and applies the exact fog-risk rules:
  - **HIGH:** WMO weather code in `(45, 48)`, OR `humidity >= 95%` and `temp - dew_point <= 1.0°C`
  - **MEDIUM:** (`humidity >= 90%` and `temp - dew_point <= 2.0°C`) OR (`humidity >= 85%` and `temp - dew_point <= 2.5°C` and `wind_speed <= 5.0 km/h`)
  - **LOW:** Otherwise
- `RollingFogDelayForecaster` — Loads `wintershield_all_models.pt`, forecasts remaining stops sequentially, and supports live re-anchoring whenever an actual station arrival is reported.

In the production web app, [`../../wintershield_website/backend/app/services/ml_service.py`](../../wintershield_website/backend/app/services/ml_service.py) wraps the same `wintershield_all_models.pt` bundle and loads it once at FastAPI startup.

---

## Verified Test-Set Performance

Unseen chronological test window (`2026-01-11` to `2026-02-07`), sourced from [`../../trained_models/wintershield_fog_delay_v1/evaluation/model_comparison_metrics.csv`](../../trained_models/wintershield_fog_delay_v1/evaluation/model_comparison_metrics.csv):

| Model | MAE (min) | RMSE (min) | R² | Within ±10m | Within ±15m | MAE High Fog | MAE No Fog |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Stacked Ensemble** | **5.397** | 10.706 | 0.9618 | **86.19%** | 92.78% | **6.767** | **5.213** |
| LightGBM (Test) | 5.414 | **10.703** | **0.9619** | 86.17% | **92.79%** | 6.775 | 5.231 |
| Causal GRU (Test) | 5.781 | 11.870 | 0.9531 | 85.06% | 91.68% | 7.715 | 5.521 |
| XGBoost (Test) | 5.800 | 11.975 | 0.9523 | 85.11% | 91.98% | 7.598 | 5.558 |
| Baseline (Persist) | 6.821 | 14.297 | 0.9319 | 80.86% | 87.66% | 8.689 | 6.570 |

---

## Known Limitations & Assumptions

- **Cold-start trains/stations:** Trains or stations absent from the training history fall back to global/category target-encoder priors rather than train-specific embeddings.
- **Weather forecast horizon:** Open-Meteo Forecast API provides hourly forecasts up to ~16 days ahead; longer-range or offline requests fall back to explicit `UNKNOWN` weather states without fabricating values.
- **No live railway telemetry:** The model predicts delay propagation given an anchor delay (historical replay or user-supplied current delay); live IRCTC/NTES running status requires an external feed adapter.

## Related Documentation

- [Trained Model Artifacts & SHAP Plots](../../trained_models/wintershield_fog_delay_v1/README.md)
- [Backend ML Service](../../wintershield_website/backend/README.md)
- [Weather Enrichment Pipeline](../weather_enrichment/README.md)
- [GPS Estimation Pipeline](../gps_estimation/README.md)
