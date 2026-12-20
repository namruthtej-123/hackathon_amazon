# WinterShield AI — Data & ML Pipelines (`code/`)

This directory contains the offline data engineering, track-routed GPS estimation, Open-Meteo weather enrichment, and fog-delay ML training and rolling-forecast inference pipelines that produce the datasets and trained artifacts used by WinterShield AI.

> **Important boundary:** Web application code lives strictly in [`../wintershield_website/`](../wintershield_website/README.md). The backend loads the trained model bundle from [`../trained_models/wintershield_fog_delay_v1/`](../trained_models/wintershield_fog_delay_v1/README.md) without modifying or retraining the pipelines in this directory.

## Pipeline Index

### Active WinterShield v1 Pipeline (Production)

Run these stages in order to reproduce the full dataset and model bundle from raw historical train runs:

| Stage | Directory | Purpose | Primary Output |
|---|---|---|---|
| **1. Cleaning & Timetable Recovery** | [`preprocessing_pipeline/`](./preprocessing_pipeline/README.md) | Cleans raw Indian Railways observations, fixes midnight crossings, recovers missing timetable stops | `datasets/preprocessed/cleaned_train_dataset.parquet` (8.56M rows) |
| **2. Track-Routed GPS Estimation** | [`gps_estimation/`](./gps_estimation/README.md) | Routes consecutive stations along OSM `railway=rail` tracks (A* + great-circle fallback) and interpolates 20-min positions | `segments_with_gps_estimates.parquet`, `gps_points_20min_estimated.parquet` (30.68M rows) |
| **3. Weather & Fog Enrichment** | [`weather_enrichment/`](./weather_enrichment/README.md) | Matches 30.68M 20-min GPS points to Open-Meteo ERA5 hourly weather and rule-based `fog_risk` | `railway_dataset_with_weather.parquet` (20 columns) |
| **4. Segment ML & Training** | [`ml_fog_delay/`](./ml_fog_delay/README.md) | Aggregates weather onto 7.22M station-to-station segments, trains leak-free Stacked Ensemble, provides rolling forecast CLI | `segment_ml_dataset.parquet`, `trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt` |

### Legacy & Exploratory Modules (Not Used by Production Website)

| Directory | Status | Notes |
|---|---|---|
| `legacy_preprocessing/` | Legacy | Early single-file preprocessing script (`railway_preprocessing.py`), superseded by `preprocessing_pipeline/`. |
| [`train_delay_prediction/`](./train_delay_prediction/README.md) | Prototype | Earlier LSTM + XGBoost prototype notebooks (`01`–`03`) and `ensemble_predictor.py`. |
| `models/` | Prototype artifacts | Saved `.pkl`/`.json` artifacts from the older prototype (`lstm_model.pkl`, `xgboost_model.pkl`). **Not interchangeable** with `trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt`. |

## End-to-End Data & Training Flow

```mermaid
flowchart LR
    RAW["Raw Historical Runs<br/>+ NTES Timetables<br/>+ DataMeet Stations<br/>+ OSM Rail Network"] --> S1["1. preprocessing_pipeline/<br/>cleaned_train_dataset.parquet"]
    S1 --> S2["2. gps_estimation/<br/>30.68M 20-min GPS points"]
    S2 --> S3["3. weather_enrichment/<br/>Open-Meteo ERA5 hourly"]
    S3 --> S4["4. ml_fog_delay/<br/>7.22M ML segments (34 features)"]
    S4 --> M["trained_models/wintershield_fog_delay_v1/<br/>wintershield_all_models.pt (37.8 MB)"]
    M --> WEB["wintershield_website/backend/<br/>Real-time Stacked Ensemble API"]
```

## Related Documentation

- [Project Root README](../README.md)
- [Trained Models & Evaluation](../trained_models/wintershield_fog_delay_v1/README.md)
- [Web Application Overview](../wintershield_website/README.md)
- [Raw Dataset Metadata](../datasets/raw/metadata/README.md)
