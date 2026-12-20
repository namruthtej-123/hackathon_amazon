# WinterShield AI — Backend & REST API

Modular monolithic **FastAPI** backend serving automatic direct & connecting-train discovery, independent two-train ML fog-delay forecasting, Open-Meteo corridor weather aggregation, deterministic connection-risk math, historical replay re-anchoring, and AI ticket OCR extraction.

> See [`../docs/API_CONTRACT.md`](../docs/API_CONTRACT.md) for full JSON schema definitions.

---

## Table of Contents

- [Architecture & Services](#architecture--services)
- [REST API Reference](#rest-api-reference)
- [Environment Configuration](#environment-configuration)
- [Setup, Running & Testing](#setup-running--testing)
- [Troubleshooting](#troubleshooting)

---

## Architecture & Services

```text
backend/
├── app/
│   ├── main.py                      # FastAPI app, CORS, startup lifespan (loads datasets & ML bundle once)
│   ├── config.py                    # Environment-driven settings (relative to repo root by default)
│   ├── database.py                  # SQLAlchemy SQLite models (journeys, predictions, replay_sessions, app_meta)
│   ├── schemas/__init__.py          # Pydantic v2 request/response validation schemas
│   ├── api/                         # Thin HTTP routers
│   │   ├── health.py                # /api/health, /api/system/status, /api/system/coverage
│   │   ├── stations.py              # /api/stations
│   │   ├── trains.py                # /api/trains/samples, /api/trains/{n}, /route, /status
│   │   ├── journeys.py              # /api/journeys/discover, /assess, /availability, /history
│   │   ├── predictions.py           # /api/predict/station
│   │   ├── weather.py               # /api/weather/segment
│   │   ├── replay.py                # /api/replay/start, /api/replay/step
│   │   ├── alternatives.py          # /api/journeys/alternatives
│   │   ├── tickets.py               # /api/tickets/upload, /confirm, /{id}/status
│   │   └── metrics.py               # /api/models/health, /metrics, /artifacts/{name}
│   ├── services/
│   │   ├── discovery_service.py     # Automatic From→To direct & multi-hub 1-transfer discovery
│   │   ├── prediction_engine.py     # Independent rolling-horizon Train A & B forecasting + re-anchoring
│   │   ├── ml_service.py            # Thin adapter loading wintershield_all_models.pt (34 features)
│   │   ├── connection_service.py    # Deterministic transfer buffer & combined uncertainty math
│   │   ├── weather_service.py       # Open-Meteo Forecast & Historical API client + SQLite cache
│   │   ├── gps_service.py           # 20-min OSM track-routed coordinate sampling (GPS-ESTIMATED)
│   │   ├── alternative_service.py   # Backup itinerary search when connections are risky
│   │   ├── availability_service.py  # Modular seat availability adapter (honest unavailable + IRCTC link)
│   │   ├── station_service.py       # DataMeet geocoded station search & validation
│   │   ├── railway_service.py       # Timetable lookup & route resolution
│   │   ├── ticket_service.py        # Secure temp upload lifecycle & cleanup
│   │   ├── ticket_ocr_service.py    # Native PDF text (PyMuPDF) + optional Tesseract image OCR
│   │   ├── ticket_parser.py         # PNR masking, PII stripping, regex/layout extraction
│   │   └── journey_extraction_service.py
│   └── repositories/
│       ├── train_repository.py      # In-memory timetable (4,094 trains) + Parquet history reader
│       └── journey_repository.py    # SQLite persistence for assessments & replay sessions
├── tests/test_api.py                # 12 automated pytest integration & unit tests
├── requirements.txt
├── .env.example
└── Dockerfile
```

### Key Design Guarantees

- **ML Bundle Loaded Once at Startup:** `ml_service.load()` loads `trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt` once during FastAPI lifespan and validates XGBoost feature order via explicit `xgb.DMatrix(x2d, feature_names=self.features)`. Returns HTTP `503` if models are unavailable — never fabricates predictions.
- **No PII Retention on Ticket Uploads:** Uploaded files are validated (PDF/JPG/JPEG/PNG, ≤10 MB), processed in temporary storage, and deleted immediately. PNR numbers are masked (`XXXXXX3047`) and passenger names/phones are stripped.
- **Weather Caching & Fallback:** Open-Meteo responses are cached in `storage/weather_cache.sqlite`. If upstream weather is unreachable, segments return explicit `UNAVAILABLE` / `UNKNOWN` rather than fabricated values.

---

## REST API Reference

| Method | Endpoint | Purpose | Error Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Liveness & readiness (`models_loaded`, dataset flags) | `200` |
| `GET` | `/api/system/status` | Service capabilities (OCR, weather reachability, counts) | `200` |
| `GET` | `/api/system/coverage` | Honest nationwide coverage report (trains, stations, limitations) | `200` |
| `GET` | `/api/stations?q=&limit=` | Station autocomplete by code or name | `200` |
| `GET` | `/api/trains/samples` | Live sample journeys & historical fog replay scenarios | `200` |
| `GET` | `/api/trains/{train_number}` | Train metadata & historical delay summary | `200`, `404` |
| `GET` | `/api/trains/{train_number}/route` | Ordered stop list + OSM-estimated geometry | `200`, `404` |
| `GET` | `/api/trains/{train_number}/status` | Historical stop delay distribution (explicitly `live_available: false`) | `200`, `404` |
| `POST` | `/api/journeys/discover` | Automatic direct & 1-transfer connecting-train discovery (`source`, `destination`, `journey_date`) | `200`, `422` |
| `POST` | `/api/journeys/assess` | Full independent Train A + B ML & fog connection assessment | `200`, `422`, `503` |
| `POST` | `/api/journeys/alternatives` | Ranked backup itineraries when a connection is risky | `200`, `422` |
| `GET` | `/api/journeys/availability` | Seat availability check (modular adapter; explicit unavailable fallback) | `200`, `422` |
| `GET` | `/api/journeys/history` | Recent SQLite journey assessments | `200` |
| `POST` | `/api/predict/station` | Single-segment ML delay prediction & per-model breakdown | `200`, `422`, `503` |
| `POST` | `/api/weather/segment` | Open-Meteo weather & fog risk for coordinate/timestamp points | `200`, `422` |
| `POST` | `/api/replay/start` | Initialize a historical winter fog replay session | `200`, `404` |
| `POST` | `/api/replay/step` | Advance Train A or Train B by one stop and re-anchor predictions | `200`, `404` |
| `POST` | `/api/tickets/upload` | Multipart upload (1–5 PDF/image files) for OCR journey extraction | `200`, `422` |
| `POST` | `/api/tickets/confirm` | Validate passenger-confirmed extracted journey against timetables | `200`, `422` |
| `GET` | `/api/tickets/{ticket_id}/status` | Ticket extraction status lookup | `200`, `404` |
| `GET` | `/api/models/health` | ML bundle load status & 34-feature count | `200` |
| `GET` | `/api/models/metrics` | Held-out winter test-set metrics, weights & transparency metadata | `200` |
| `GET` | `/api/models/artifacts/{name}` | Serves SHAP bar, SHAP beeswarm, and Actual-vs-Predicted PNGs | `200`, `404` |

### Example: Automatic Connecting-Train Discovery

```bash
curl -X POST http://127.0.0.1:8000/api/journeys/discover \
  -H "Content-Type: application/json" \
  -d '{"source":"HYB","destination":"LKO","journey_date":"2026-12-20","transfer_min":15}'
```

---

## Environment Configuration

Copy `.env.example` to `.env` if you want to override defaults (all paths resolve relative to the repository root automatically):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `WS_CORS_ORIGINS` | `http://localhost:5173,...,4173` | Allowed frontend origins |
| `WS_TIGHT_PROB` / `WS_HIGH_RISK_PROB` / `WS_MISSED_PROB` | `0.10` / `0.30` / `0.50` | Connection-risk miss probability thresholds |
| `WS_DEFAULT_TRANSFER_MIN` | `15` | Default platform transfer time (minutes) |
| `WS_WEATHER_TIMEOUT_S` | `15` | Open-Meteo HTTP timeout |
| `WS_MAX_UPLOAD_MB` | `10` | Maximum ticket upload file size |
| `WS_TESSERACT_CMD` | *(optional)* | Path to local `tesseract.exe` for scanned image OCR |
| `RAIL_AVAILABILITY_PROVIDER` / `RAIL_AVAILABILITY_API_KEY` | *(unset)* | Optional authorized live seat availability provider |

---

## Setup, Running & Testing

```powershell
cd wintershield_website\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# Start API server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Run all 12 automated tests
.\.venv\Scripts\python.exe -m pytest -q
```

## Troubleshooting

- **`WinError 10048` (address already in use):** Stop the existing `uvicorn` process (`Ctrl+C`) on port `8000` before starting a new instance.
- **`models_loaded: false` in `/api/health`:** Confirm `trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt` exists or set `WS_MODEL_BUNDLE` in `.env`.
