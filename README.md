# WinterShield AI

**Predict the Delay. Protect Your Connection. Travel Smarter.**

*Fog-Aware Railway Connection Protection & Intelligent Journey Assistant — Built for AWS Winter Hacks 2026*

---

## Overview

Across Northern India's winter fog corridors, dense radiation fog frequently drops visibility below 200 meters, triggering cascading railway speed restrictions and multi-hour delays. Existing train-tracking tools report isolated delays for single trains, leaving connecting passengers to guess whether they will actually catch their onward train.

**WinterShield AI** solves one central passenger question:

> **Will I catch my connecting train, and what should I do if my transfer becomes risky?**

It combines verified Indian Railways timetables, 20-minute OSM track-estimated corridor weather forecasts (Open-Meteo), leak-free sequential ML delay prediction (LightGBM + XGBoost + PyTorch Causal GRU + P90 quantile bounds), deterministic connection-risk mathematics, automatic connecting-train discovery, and AI ticket OCR upload in a passenger-first web application.

---

## Key Features

- **Automatic Direct & Connecting-Train Discovery (`POST /api/journeys/discover`):** Enter only a Source station, Destination station, and Journey Date — WinterShield automatically discovers direct trains and multi-hub 1-transfer connecting journeys, ranks them by connection safety and total duration, and explains why each itinerary is recommended.
- **Independent Two-Train Fog Delay Forecasting:** Models incoming Train A and connecting Train B independently along their station sequences using Open-Meteo hourly weather sampled at 20-minute GPS-estimated route intervals.
- **Deterministic Connection Protection:** Calculates:
  $$\text{Transfer Buffer} = \text{Predicted Departure}_B - \text{Predicted Arrival}_A - \text{Platform Transfer Time}$$
  and combined uncertainty $\sigma = \sqrt{\sigma_A^2 + \sigma_B^2}$ to classify connections as **SAFE**, **TIGHT**, **HIGH RISK**, **MISSED**, or **UNKNOWN** with plain-language passenger guidance.
- **AI Ticket Upload & OCR Verification (`POST /api/tickets/upload`):** Drag-and-drop or photograph an IRCTC/ERS PDF or ticket image. Extracts journey details via PyMuPDF / OCR, masks PNR numbers, strips personal passenger data, and requires passenger confirmation before running predictions.
- **Interactive Connected-Dots Journey Timeline:** Clean horizontal (desktop) and vertical (mobile) station-dot timeline distinguishing Origin, Boarding, Current Train Position (Observed/Estimated), Interchange, and Destination. Clicking any station opens full schedule, predicted arrival, delay, weather, and fog details.
- **Interactive Replay & Re-Anchoring:** Step through real historical winter fog runs station-by-station to watch downstream predictions and connection margins re-anchor dynamically (`REPLAY / SIMULATED`).
- **Fog Corridor Map:** Full-bleed Leaflet map visualizing Train A and Train B routes, OSM-estimated track geometry, 20-minute weather telemetry popups, and fog risk zones.
- **Alternative Journey Recommendations:** Redesigned railway itinerary cards with `Xh Ym` duration formatting, multi-leg transfer banners, semantic risk colors, and honest seat availability (`Live seat availability unavailable` + verified IRCTC booking link).
- **Multilingual & Accessible:** Supports **English + all 22 Eighth Schedule Indian languages** (`i18next`) with automatic RTL layout for Urdu, Kashmiri, and Sindhi, plus persistent **Light Mode & Dark Mode** and a 4.5-second cinematic intro.
- **Strict Data Provenance:** Every prediction, coordinate, weather reading, and replay simulation carries an explicit provenance label (`MODEL PREDICTION`, `OPEN-METEO FORECAST`, `GPS-ESTIMATED`, `TIMETABLE/DATASET ESTIMATE ONLY`, `REPLAY / SIMULATED`, `UNAVAILABLE`).

---

## ML Pipeline & Verified Test-Set Performance

Trained on **7,218,158 station-to-station segments** (8.56M Indian Railways observations enriched with 30.68M Open-Meteo ERA5 hourly weather points) using a strict chronological split to prevent future leakage. Four post-arrival leakage-prone columns were audited via SHAP and removed before final training.

### Held-Out Unseen Winter Test Window (`2026-01-11` to `2026-02-07`)

| Model | MAE (All) | RMSE (All) | R² | Within ±10 min | Within ±15 min | MAE (High Fog) | MAE (No Fog) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Stacked Ensemble** | **5.397 min** | **10.706 min** | **0.9618** | **86.19%** | **92.78%** | **6.767 min** | **5.213 min** |
| LightGBM | 5.414 min | 10.703 min | 0.9619 | 86.17% | 92.79% | 6.775 min | 5.231 min |
| Causal GRU (PyTorch) | 5.781 min | 11.870 min | 0.9531 | 85.06% | 91.68% | 7.715 min | 5.521 min |
| XGBoost | 5.800 min | 11.975 min | 0.9523 | 85.11% | 91.98% | 7.598 min | 5.558 min |
| Baseline (Persistence) | 6.821 min | 14.297 min | 0.9319 | 80.86% | 87.66% | 8.689 min | 6.570 min |

> *Note: These metrics measure held-out historical test-set performance, not guaranteed live operational accuracy.*

---

Raw Historical Runs + NTES Timetables + DataMeet Stations + OSM Rail Network
   │
   ├─► Stage 1: Cleaning & Timetable Recovery  (code/preprocessing_pipeline/)
   │       └─► cleaned_train_dataset.parquet  (8.56M cleaned stop observations)
   │
   ├─► Stage 2: Track-Routed GPS Estimation    (code/gps_estimation/)
   │       ├─► segments_with_gps_estimates.parquet
   │       └─► gps_points_20min_estimated.parquet  (20-min interpolated coordinates)
   │
   ├─► Stage 3: Historical Weather Enrichment  (code/weather_enrichment/)
   │       └─► railway_dataset_with_weather.parquet  (30.68M Open-Meteo ERA5 points)
   │
   ├─► Stage 4: Segment ML Dataset Builder     (code/ml_fog_delay/01_build_segment_ml_dataset.py)
   │       └─► segment_ml_dataset.parquet  (7,218,158 station-to-station segments, 34 leak-free features)
   │
   ├─► Stage 5: Model Training & Bundling      (code/ml_fog_delay/kaggle_train_fog_delay_optionA.ipynb)
   │       └─► trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt  (37.8 MB)
   │
   └─► Stage 6: Compact Runtime Web Indexes    (wintershield_website/scripts/build_derived_data.py)
           ├─► timetable.json  (4,094 NTES train schedules, ~13.9 MB)
           ├─► train_history.parquet & train_meta.json  (4,790 trains delay stats, ~2.1 MB)
           ├─► segment_geometry.parquet  (22,504 OSM-routed track polylines, ~3.8 MB)
           └─► scenarios.json  (real historical winter fog replay runs & live sample journeys)
           
## Repository Structure

```text
hackathon_amazon_organized/
├── code/                                 # Existing ML, GPS estimation, weather & preprocessing pipelines
│   └── ml_fog_delay/
│       ├── 01_build_segment_ml_dataset.py
│       ├── 02_realtime_rolling_forecast.py
│       └── kaggle_train_fog_delay_optionA.ipynb
├── trained_models/
│   └── wintershield_fog_delay_v1/        # Trained model bundle (wintershield_all_models.pt) & SHAP plots
├── wintershield_website/                 # Dedicated full-stack web application
│   ├── backend/                          # FastAPI modular monolith + pytest suite + Dockerfile
│   │   ├── app/
│   │   │   ├── api/                      # REST routes (health, stations, trains, journeys, weather, replay, tickets, metrics)
│   │   │   ├── services/                 # ML adapter, prediction engine, discovery, connection risk, OCR, weather, availability
│   │   │   ├── repositories/             # Timetable, history, and SQLite repositories
│   │   │   └── schemas/                  # Pydantic request/response models
│   │   └── tests/
│   ├── frontend/                         # React + Vite + Tailwind CSS v4 + i18next + Leaflet + Recharts
│   ├── scripts/                          # Compact derived dataset builder (build_derived_data.py)
│   ├── docs/                             # API_CONTRACT.md, DESIGN.md, AWS_DEPLOYMENT.md
│   └── docker-compose.yml
├── datasets/                             # Local raw & preprocessed Parquet datasets (excluded from Git)
└── docs/                                 # Architecture & problem definition docs
```

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Pydantic, Uvicorn, PyTorch, LightGBM, XGBoost, Scikit-learn, Pandas, PyArrow, SQLite / SQLAlchemy, HTTPX, PyMuPDF, Pytesseract
- **Frontend:** React 18, Vite 6, Tailwind CSS v4, Framer Motion, React Router, React Leaflet, Recharts, Lucide React, i18next (`react-i18next`), Vitest
- **External Data Sources:** Open-Meteo Forecast & Historical APIs (CC BY 4.0), DataMeet Indian Railways Stations, OpenStreetMap Rail Geometry, NTES Timetable Snapshots

---

## Local Setup & Execution

### 1. Backend (FastAPI on port `8000`)

```powershell
cd wintershield_website\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Swagger API Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`
- Coverage Report: `http://localhost:8000/api/system/coverage`

### 2. Frontend (Vite on port `4173`)

```powershell
cd wintershield_website\frontend
npm install
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```

- Web App: `http://localhost:4173`

### 3. Docker (Optional)

```bash
cd wintershield_website
docker compose up --build
```

---

## Automated Tests

```powershell
# Backend tests (12 tests: health, stations, ML bundle, XGBoost, discovery, connection math, OCR, replay)
cd wintershield_website\backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend tests (5 suites / 22 tests: duration formatting, itinerary cards, timeline, forms, offline mode)
cd wintershield_website\frontend
npm test
```

---

## Verified Data Coverage & Known Limitations

- **Verified Local Dataset Coverage:** 4,094 Indian Railways trains with complete stop-level timetables, 4,790 trains with historical delay statistics, 8,697 geocoded stations, and 22,504 OSM-estimated track segments.
- **No Live NTES GPS Feed:** Train route positions are estimated from OSM rail geometry and predicted delays (`GPS-ESTIMATED`), not live onboard GPS.
- **No Fabricated Seat Availability:** Live reservation/seat availability requires authorized third-party or IRCTC API credentials (`RAIL_AVAILABILITY_PROVIDER` / `RAIL_AVAILABILITY_API_KEY`); when unconfigured, the app explicitly displays *Live seat availability unavailable* with a direct link to IRCTC.
- **Privacy:** Uploaded tickets are processed temporarily and deleted immediately after extraction; PNR numbers are masked and passenger personal details are never stored or displayed.

---

## Attributions & License

- Weather data provided by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).
- Station coordinates from [DataMeet Indian Railways](https://github.com/datameet/railways).
- Rail corridor geometry and map tiles from [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
- See [LICENSE](LICENSE) for repository licensing terms.
