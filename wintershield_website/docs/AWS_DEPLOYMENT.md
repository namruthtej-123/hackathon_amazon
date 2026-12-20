# WinterShield AI — Economical AWS Deployment & Runtime Architecture

## 1. Service Separation Strategy
To keep AWS hosting economical and avoid shipping multi-gigabyte training datasets or CUDA wheels into production:

| Service | Runtime | AWS Target | Why |
| :--- | :--- | :--- | :--- |
| **Frontend SPA** | Static Vite build (`dist/`) | **Amazon S3 + CloudFront** (or **AWS Amplify Hosting**) | Near-zero cost, global edge caching, HTTPS out of the box. |
| **Journey & Discovery API** | FastAPI (`uvicorn`) + compact derived `timetable.json` (~14 MB) + `train_history.parquet` (~1 MB) | **AWS App Runner** (or **ECS Fargate**) | Scales to low idle cost; zero training datasets needed at runtime. |
| **ML Inference Service** | CPU-only PyTorch + LightGBM + XGBoost loading `wintershield_all_models.pt` (38 MB) from S3 on startup | Co-located in App Runner for hackathon demo, or split to dedicated **ECS Fargate / SageMaker Serverless** at scale | Keeps image small (~600 MB with CPU wheel instead of 4+ GB CUDA). |
| **Data Ingestion Pipeline** | `scripts/build_derived_data.py` | **AWS EventBridge + Lambda / Batch** (scheduled weekly) | Rebuilds compact `timetable.json` & `train_history.parquet` in S3 without touching live web containers. |
| **External Adapters** | Open-Meteo (free CC BY 4.0) + modular `availability_service.py` | Environment variables (`RAIL_AVAILABILITY_PROVIDER`, `RAIL_AVAILABILITY_API_KEY`) | Secrets stored in **AWS Secrets Manager / SSM Parameter Store**, never in Git. |

## 2. Production Dependency Optimization
- Use CPU-only PyTorch wheel (`--extra-index-url https://download.pytorch.org/whl/cpu`) in `backend/Dockerfile`.
- Exclude `datasets/` (multi-GB raw/preprocessed Parquet) from production images; only mount or download the compact derived bundle (`storage/derived/` ~20 MB) + `wintershield_all_models.pt` (38 MB).
- OCR (`pymupdf` native PDF extraction) runs in-process without heavy system binaries; optional Tesseract binary is only needed for scanned photo OCR.

## 3. Health Checks & Observability
- `GET /api/health` — Liveness & readiness check (verifies ML bundle + timetable + stations loaded).
- `GET /api/system/coverage` — Reports exact loaded train/station counts and live provider status.
- Structured stdout logging (`wintershield.*`) streams directly to **Amazon CloudWatch Logs**.

## 4. Quick Local Container Verification
```bash
cd wintershield_website
docker compose up --build
```
- Backend API: `http://localhost:8000/docs`
- Frontend SPA: `http://localhost:8080`
