# WinterShield AI

**Predict the Delay. Protect Your Connection. Travel Smarter.**

*Fog-Aware Railway Connection Protection & Intelligent Journey Assistant — AWS Winter Hacks 2026*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](wintershield_website/backend/requirements.txt)
[![React 18 + Vite 6](https://img.shields.io/badge/Frontend-React%2018%20%2B%20Vite%206-00ABE4.svg)](wintershield_website/frontend/package.json)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](wintershield_website/backend/README.md)

---

## Table of Contents

- [1. Overview](#1-overview)
- [2. System Architecture](#2-system-architecture)
- [3. How the Datasets Were Created](#3-how-the-datasets-were-created)
- [4. ML Pipeline & Verified Test Metrics](#4-ml-pipeline--verified-test-metrics)
- [5. Repository Structure & Documentation Map](#5-repository-structure--documentation-map)
- [6. Quick Start (Local Execution)](#6-quick-start-local-execution)
- [7. Implemented vs. Planned Capabilities](#7-implemented-vs-planned-capabilities)
- [8. Data Provenance, Coverage & Limitations](#8-data-provenance-coverage--limitations)
- [9. Troubleshooting](#9-troubleshooting)
- [10. Contributing & License](#10-contributing--license)

---

## 1. Overview

Across Northern India's winter fog corridors, dense radiation fog frequently drops visibility below 200 meters, triggering cascading speed restrictions and multi-hour delays. Existing train-tracking apps report isolated single-train delays, leaving connecting passengers unsure whether they will actually catch their onward train.

**WinterShield AI** focuses on one of the central passenger question:

> **Will I catch my connecting train, and what should I do if my transfer becomes too risky?**

### Core Capabilities

- **Automatic Direct & Connecting-Train Discovery:** Enter only a Source station, Destination station, and Journey Date — WinterShield discovers direct trains and multi-hub 1-transfer connecting journeys, calculates transfer buffers, and ranks options transparently.
- **Independent Two-Train Fog Delay Forecasting:** Models incoming Train A and connecting Train B independently using Open-Meteo hourly weather sampled every 20 minutes along OSM-estimated rail corridors.
- **Deterministic Connection Risk Mathematics:** Computes `Transfer Buffer = Predicted Departure B − Predicted Arrival A − Platform Transfer Time` and combined uncertainty $\sigma = \sqrt{\sigma_A^2 + \sigma_B^2}$ to classify connections as **SAFE**, **TIGHT**, **HIGH RISK**, **MISSED**, or **UNKNOWN**.
- **AI Ticket Upload & OCR Verification:** Upload an IRCTC/ERS PDF or ticket photo, verify extracted fields in an editable confirmation screen (with PNR masking and zero personal data storage), and assess connection risk directly.
- **Interactive Connected-Dots Journey Timeline & Fog Corridor Map:** Clickable station-dot timeline (horizontal on desktop, vertical on mobile) plus a full-bleed Leaflet fog corridor map.
- **Interactive Replay & Re-Anchoring:** Advance real historical winter fog runs station-by-station to observe live downstream re-anchoring (`REPLAY / SIMULATED`).
- **22 Indian Scheduled Languages + Light/Dark Themes:** Full language selector (`i18next`) supporting English + all 22 Eighth Schedule Indian languages (with automatic RTL for Urdu, Kashmiri, and Sindhi) and persistent Light/Dark mode.

---

## 2. System Architecture

```mermaid
flowchart LR
    USER["Passenger Browser<br/>React 18 · Vite 6 · Tailwind v4<br/>i18next (22 Languages) · Leaflet · Recharts"]
    API["FastAPI Backend<br/>wintershield_website/backend/<br/>REST API · SQLite · OCR · Discovery"]
    ML["WinterShield ML Adapter<br/>ml_service.py → wintershield_all_models.pt<br/>LightGBM · P90 · XGBoost · Causal GRU · Ensemble"]
    DATA["Compact Derived Indexes<br/>timetable.json · train_history.parquet<br/>segment_geometry.parquet · scenarios.json"]
    WX["Open-Meteo API<br/>Forecast & Historical Hourly Weather<br/>(SQLite Cached, CC BY 4.0)"]
    AVAIL["Seat Availability Adapter<br/>Modular Provider Interface<br/>(Honest Unavailable + IRCTC Link)"]

    USER <-->|"/api/* JSON & Multipart"| API
    API --> ML
    API --> DATA
    API <--> WX
    API --> AVAIL
```

For detailed module-level architecture, see:
- [Website Overview & Workflows](wintershield_website/README.md)
- [Backend & REST API Reference](wintershield_website/backend/README.md)
- [Frontend Architecture & Design System](wintershield_website/frontend/README.md)
- [AWS Deployment Architecture](wintershield_website/docs/AWS_DEPLOYMENT.md)

---

## 3. How the Datasets Were Created

Multi-gigabyte raw and intermediate Parquet datasets are excluded from Git (see [.gitignore](.gitignore)). The end-to-end dataset creation pipeline is preserved under [`code/`](code/README.md) and [`wintershield_website/scripts/`](wintershield_website/scripts/build_derived_data.py):

```mermaid
flowchart TD
    SRC["Raw Sources<br/>Historical Runs · NTES Timetables · DataMeet Stations · OSM Rail Network"]

    S1["Stage 1: Cleaning & Timetable Recovery<br/>code/preprocessing_pipeline/<br/>→ cleaned_train_dataset.parquet (8.56M stops)"]
    S2["Stage 2: Track-Routed GPS Estimation<br/>code/gps_estimation/<br/>→ segments_with_gps_estimates.parquet & 20-min GPS points"]
    S3["Stage 3: Historical Weather Enrichment<br/>code/weather_enrichment/<br/>→ railway_dataset_with_weather.parquet (30.68M ERA5 points)"]
    S4["Stage 4: Segment ML Dataset Builder<br/>code/ml_fog_delay/01_build_segment_ml_dataset.py<br/>→ segment_ml_dataset.parquet (7.22M segments, 34 features)"]
    S5["Stage 5: Model Training & Bundling<br/>code/ml_fog_delay/kaggle_train_fog_delay_optionA.ipynb<br/>→ wintershield_all_models.pt (37.8 MB)"]
    S6["Stage 6: Compact Runtime Web Indexes<br/>wintershield_website/scripts/build_derived_data.py<br/>→ timetable.json (4,094 trains) · train_history.parquet · segment_geometry.parquet · scenarios.json"]

    SRC --> S1 --> S2 --> S3 --> S4 --> S5
    S1 --> S6
    S2 --> S6
```

### Dataset & Model Requirements on a Fresh Clone

- **Trained Models (`trained_models/wintershield_fog_delay_v1/`):** Included in Git (`wintershield_all_models.pt` is 37.8 MB, under GitHub's 100 MB limit).
- **Raw / Training Parquets (`datasets/`):** Excluded from Git due to multi-GB size. Not required to run the web application once `wintershield_website/storage/derived/` is built.
- **Rebuilding Derived Web Indexes:** If `datasets/` and `external/railpull/` are present locally, regenerate compact runtime indexes (~20 MB total) via:
  ```powershell
  cd wintershield_website\backend
  .\.venv\Scripts\python.exe ..\scripts\build_derived_data.py
  ```

---

## 4. ML Pipeline & Verified Test Metrics

Trained on **7,218,158 station-to-station segments** using a strict chronological split (Test window: `2026-01-11` to `2026-02-07`) after removing 4 SHAP-audited post-arrival leakage columns.

| Model | MAE (All) | RMSE (All) | R² | Within ±10 min | Within ±15 min | MAE (High Fog) | MAE (No Fog) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Stacked Ensemble** | **5.397 min** | **10.706 min** | **0.9618** | **86.19%** | **92.78%** | **6.767 min** | **5.213 min** |
| LightGBM | 5.414 min | 10.703 min | 0.9619 | 86.17% | 92.79% | 6.775 min | 5.231 min |
| Causal GRU (PyTorch) | 5.781 min | 11.870 min | 0.9531 | 85.06% | 91.68% | 7.715 min | 5.521 min |
| XGBoost | 5.800 min | 11.975 min | 0.9523 | 85.11% | 91.98% | 7.598 min | 5.558 min |
| Baseline (Persistence) | 6.821 min | 14.297 min | 0.9319 | 80.86% | 87.66% | 8.689 min | 6.570 min |

> *Full ML feature definitions, training workflow, and rolling inference details are documented in [`code/ml_fog_delay/README.md`](code/ml_fog_delay/README.md) and [`trained_models/wintershield_fog_delay_v1/README.md`](trained_models/wintershield_fog_delay_v1/README.md).*

---

## 5. Repository Structure & Documentation Map

```text
hackathon_amazon_organized/
├── README.md                                  # Main entry point (this file)
├── CONTRIBUTING.md                            # Contribution guidelines & repository rules
├── LICENSE                                    # MIT License
├── .gitignore                                 # Excludes raw datasets, .venv, node_modules, secrets
│
├── wintershield_website/                      # Dedicated full-stack web application
│   ├── README.md                              # Web app architecture, workflows & Docker setup
│   ├── backend/                               # FastAPI API, ML adapter, OCR, discovery, tests
│   │   ├── README.md                          # Complete REST API & service documentation
│   │   ├── .env.example                       # Environment variable template
│   │   └── Dockerfile                         # Lightweight CPU-PyTorch container
│   ├── frontend/                              # React 18 + Vite 6 + Tailwind v4 SPA
│   │   ├── README.md                          # Components, i18n, Light/Dark themes & UI guide
│   │   └── Dockerfile                         # Multi-stage Nginx static container
│   ├── docs/
│   │   ├── API_CONTRACT.md                    # Endpoint schemas & provenance vocabulary
│   │   ├── DESIGN.md                          # Passenger-first design system specification
│   │   └── AWS_DEPLOYMENT.md                  # Economical AWS hosting architecture
│   ├── scripts/build_derived_data.py          # Compact runtime dataset builder
│   └── docker-compose.yml                     # Local full-stack container orchestration
│
├── code/                                      # Data engineering & ML pipelines
│   ├── README.md                              # Code workspace overview (active vs. legacy)
│   ├── preprocessing_pipeline/README.md       # Stage 1: Cleaning & timetable recovery
│   ├── gps_estimation/README.md               # Stage 2: OSM track-routed 20-min GPS estimation
│   ├── weather_enrichment/README.md           # Stage 3: Open-Meteo ERA5 weather enrichment
│   ├── ml_fog_delay/README.md                 # Stage 4–5: Segment ML dataset, training & rolling forecast
│   └── train_delay_prediction/README.md       # Earlier prototype LSTM/XGBoost experiment
│
├── trained_models/
│   └── wintershield_fog_delay_v1/README.md    # Verified WinterShield v1 model bundle & SHAP plots
│
└── docs/                                      # Initial hackathon problem definition & architecture notes
```

---

## 6. Quick Start (Local Execution)

### Prerequisites

- **Python** 3.11+ (tested on Python 3.11–3.14)
- **Node.js** 20+ & **npm** 10+
- *(Optional)* **Tesseract OCR** binary on `PATH` for scanned image tickets (native PDF tickets work out of the box via PyMuPDF).

### Terminal 1 — Start the FastAPI Backend (port `8000`)

```powershell
cd wintershield_website\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Wait for: `WinterShield AI startup complete (models_loaded=True)`.

### Terminal 2 — Build & Start the React Frontend (port `4173`)

```powershell
cd wintershield_website\frontend
npm install
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```

### Open in Browser

- **WinterShield AI Web App:** `http://localhost:4173`
- **Swagger API Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/health`
- **Coverage Report:** `http://localhost:8000/api/system/coverage`

### Run Automated Tests

```powershell
# Backend (12 tests)
cd wintershield_website\backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend (5 suites / 22 tests)
cd wintershield_website\frontend
npm test
```

---

## 7. Implemented vs. Planned Capabilities

| Capability | Status | Notes |
| :--- | :--- | :--- |
| Automatic Direct & 1-Transfer Connecting Discovery | **Implemented & Tested** | Searches 4,094 verified NTES schedules (`POST /api/journeys/discover`) |
| Independent 2-Train ML Fog Delay Forecasting | **Implemented & Tested** | Uses `wintershield_all_models.pt` (34 features, Stacked Ensemble + P90) |
| Deterministic Connection Risk & Uncertainty | **Implemented & Tested** | `SAFE` / `TIGHT` / `HIGH_RISK` / `MISSED` / `UNKNOWN` |
| AI Ticket Upload (PDF + Image OCR) & Verification | **Implemented & Tested** | Native PDF via PyMuPDF; image OCR requires local Tesseract binary |
| Interactive Station-Dots Timeline & Fog Corridor Map | **Implemented & Tested** | Responsive horizontal/vertical timeline + Leaflet corridor map |
| Historical Fog Replay & Re-Anchoring | **Implemented & Tested** | 4 real historical scenarios with step-by-step re-anchoring |
| 22 Indian Scheduled Languages + Light/Dark Mode | **Implemented & Tested** | `i18next` + automatic RTL (`ur`, `ks`, `sd`) + persistent theme toggle |
| Live NTES GPS / Running Status Feed | **Planned (Adapter Ready)** | Requires authorized Indian Railways / third-party API credentials |
| Live IRCTC Seat Availability | **Planned (Adapter Ready)** | Displays honest `Live seat availability unavailable` + IRCTC link until configured |
| Full ~11,000-Train Nationwide Snapshot | **Planned** | Local index currently covers 4,094 full-schedule trains + 4,790 history trains |

---

## 8. Data Provenance, Coverage & Limitations

- **Verified Local Coverage:** **4,094** trains with full stop schedules, **4,790** trains with historical delay stats, **8,697** geocoded stations, and **22,504** OSM-estimated track segments.
- **No Fabricated Live Data:** Estimated route positions are labelled `GPS-ESTIMATED`, replay simulations are labelled `REPLAY / SIMULATED`, and unavailable upstream feeds explicitly display `UNAVAILABLE`.
- **Privacy:** Uploaded tickets are stored only in temporary storage and deleted immediately after extraction; PNR numbers are masked (`XXXXXX3047`) and passenger personal details are never persisted or returned.

---

## 9. Troubleshooting

| Symptom | Cause & Fix |
| :--- | :--- |
| `WinError 10048` on port `8000` | Another `uvicorn` instance is already running on port `8000`. Stop it (`Ctrl+C`) or restart it before launching a new one. |
| Frontend `npm run dev` fails with `Unexpected end of file in JSON` | An empty `package.json` in a parent folder (e.g. `Downloads\package.json`) breaks Vite's esbuild dev optimizer. Use `npm run build` followed by `npm run preview -- --host 127.0.0.1 --port 4173`. |
| `POST /api/journeys/discover` returns `404` | Restart the backend `uvicorn` process in Terminal 1 so the latest routes are loaded. |
| Image ticket upload says `OCR Engine Unavailable` | Install Tesseract OCR on your machine and set `WS_TESSERACT_CMD` in `wintershield_website/backend/.env`, or upload a text-selectable IRCTC PDF ticket. |
| `Permission denied` on `git push` | Clear stale cached GitHub credentials (`cmdkey /delete:git:https://github.com`) and re-authenticate via browser. |

---
## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Pydantic, Uvicorn, PyTorch, LightGBM, XGBoost, Scikit-learn, Pandas, PyArrow, SQLite, SQLAlchemy, HTTPX, PyMuPDF, Pytesseract.
- **Frontend:** React 18, Vite 6, Tailwind CSS v4, Framer Motion, React Router, React Leaflet, Recharts, Lucide React, i18next, Vitest.
- **External Data Sources:** Open-Meteo Forecast & Historical APIs (CC BY 4.0), DataMeet Indian Railways Stations, OpenStreetMap Rail Geometry, NTES Timetable Snapshots.

## Attributions

- Weather data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
- Station coordinates: [DataMeet Indian Railways](https://github.com/datameet/railways).
- Rail corridor geometry and map tiles: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- Repository license: [MIT License](LICENSE).
## 10. Contributing & License

- Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.
- Licensed under the **MIT License** — see [LICENSE](LICENSE).
- Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) · Stations by [DataMeet](https://github.com/datameet/railways) · Map & rail geometry by [OpenStreetMap](https://www.openstreetmap.org/copyright).
