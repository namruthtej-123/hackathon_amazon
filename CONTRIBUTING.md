# Contributing to WinterShield AI

Thank you for your interest in contributing to **WinterShield AI**. Please follow these guidelines to keep the codebase clean, reproducible, and technically honest.

## 1. Repository Boundaries (Mandatory)

This repository separates the **web application** from the **offline ML & data-engineering pipelines**:

- **`wintershield_website/`** — All FastAPI backend code, React frontend code, website tests, Dockerfiles, and web-specific documentation live here.
- **`code/`** — Offline data preprocessing, GPS estimation, weather enrichment, and ML training/inference scripts.
- **`trained_models/`** — Verified trained model bundles and held-out evaluation artifacts.
- **`datasets/`** — Local raw and preprocessed Parquet files (excluded from Git via `.gitignore`).

**Rules:**
1. Do not mix website frontend/backend files into `code/`.
2. Do not modify original ML training scripts or overwrite `trained_models/wintershield_fog_delay_v1/` unless intentionally releasing a newly evaluated model version.
3. Reuse existing ML artifacts through thin adapters inside `wintershield_website/backend/app/services/`.
4. Never commit `.env` files, API keys, `.venv/`, `node_modules/`, `dist/`, uploaded tickets, or multi-gigabyte Parquet datasets.

## 2. Data Integrity & Provenance Standards

WinterShield AI is a passenger safety & decision-support tool. Every contribution must preserve strict data honesty:

- **Never fabricate** live train positions, live running status, weather readings, seat counts, or timetable schedules.
- Always label data sources explicitly (`MODEL PREDICTION`, `OPEN-METEO FORECAST`, `GPS-ESTIMATED`, `TIMETABLE/DATASET ESTIMATE ONLY`, `REPLAY / SIMULATED`, `UNAVAILABLE`).
- Never store or log sensitive passenger PII (names, phone numbers, unmasked PNRs) from uploaded railway tickets.

## 3. Local Development & Testing Checklist

Before opening a pull request, verify all automated checks pass:

```powershell
# Backend tests
cd wintershield_website\backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend tests & production build
cd wintershield_website\frontend
npm test
npm run build
```

## 4. Branch & Pull Request Workflow

1. Create a focused feature or fix branch from `main` (e.g. `feat/multi-hop-discovery`, `fix/timeline-mobile`).
2. Keep pull requests scoped to one logical change.
3. Update relevant module `README.md` files and `wintershield_website/docs/API_CONTRACT.md` if you add or modify endpoints or environment variables.
4. Include test results (and desktop/mobile screenshots for UI changes) in your PR description.
