# WinterShield AI — AWS Deployment Guide

## 1. Service Separation Strategy
To keep AWS hosting economical and avoid shipping multi-gigabyte training datasets or CUDA wheels into production:

| Service | Runtime | AWS Target | Why |
| :--- | :--- | :--- | :--- |
| **Frontend SPA** | Static Vite build (`dist/`) | **Amazon S3 + CloudFront** (or **AWS Amplify Hosting**) | Near-zero cost, global edge caching, HTTPS out of the box. |
| **Backend + ML API** | Self-contained FastAPI (`uvicorn`) + CPU PyTorch + LightGBM + XGBoost + compact `derived/` & `wintershield_all_models.pt` (~60 MB assets) | **AWS App Runner** (via ECR) or **EC2 + Docker Compose** | Single lightweight container (~600–900 MB vs 4+ GB CUDA); zero raw datasets needed. |
| **Raw Dataset Backup** | `datasets/gps_estimated/` (~3 GB) | **Amazon S3** (optional archive) | Never baked into production Docker images. |
| **External Adapters** | Open-Meteo (free CC BY 4.0) + modular `availability_service.py` | Environment variables / **AWS Secrets Manager** | Keeps API keys out of Git. |

## 2. What Is Already Configured in This Repo
- **`hackathon_amazon/.dockerignore`** — Excludes multi-GB Parquet files, `node_modules/`, `.venv/`, and redundant standalone model weights when building from the repo root.
- **`wintershield_website/backend/Dockerfile`** — Self-contained CPU-only PyTorch image that bundles `app/`, `storage/derived/`, `wintershield_all_models.pt`, `evaluation/`, `02_realtime_rolling_forecast.py`, and `datameet_stations.json`. Uses `WS_DERIVED_DIR=/app/derived` so mounting `/data/storage` never shadows the derived datasets.
- **`wintershield_website/frontend/src/services/api.js`** — Supports `VITE_API_BASE_URL` for split-origin deploys (S3/CloudFront/Amplify → App Runner) and defaults to `/api` for same-origin proxy deploys (Nginx / CloudFront path routing).
- **`wintershield_website/frontend/nginx.conf.template` & `Dockerfile`** — Adds SPA fallback (`try_files`), `/api/` reverse proxy with `${BACKEND_URL}` substitution, gzip, static asset caching, and `client_max_body_size 25M` for ticket uploads.
- **`wintershield_website/docker-compose.yml`** — Builds both services cleanly with a single command (`docker compose up --build`).

---

## 3. Option A — Recommended Production Deploy (ECR + App Runner + S3/CloudFront)

### Step 1: Build & push the Backend image to Amazon ECR
Run from the **`hackathon_amazon/`** repo root (replace `<ACCOUNT_ID>` and `<REGION>`, e.g. `ap-south-1`):
```bash
aws ecr create-repository --repository-name wintershield-backend --region ap-south-1

aws ecr get-login-password --region ap-south-1 \
  | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com

docker build -f wintershield_website/backend/Dockerfile -t wintershield-backend .
docker tag wintershield-backend:latest <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/wintershield-backend:latest
docker push <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/wintershield-backend:latest
```

### Step 2: Deploy Backend on AWS App Runner
1. Open **AWS Console → App Runner → Create service**.
2. Choose **Container registry → Amazon ECR** and pick `wintershield-backend:latest`.
3. Configure:
   - **CPU / Memory:** `1 vCPU / 2 GB` (recommended for PyTorch + LightGBM + XGBoost startup).
   - **Port:** `8000`
   - **Health check:** HTTP `GET /api/health` (timeout `10s`, healthy threshold `1`, interval `10s`).
   - **Environment variables:**
     - `WS_CORS_ORIGINS`: `https://<your-cloudfront-or-amplify-domain>`
     - *(Optional)* `RAIL_AVAILABILITY_PROVIDER`, `RAIL_AVAILABILITY_API_KEY` (via Secrets Manager).
4. Copy the generated App Runner service URL (e.g. `https://abcd1234.ap-south-1.awsapprunner.com`).

### Step 3: Build & upload the Frontend to S3 + CloudFront
```bash
cd wintershield_website/frontend
npm ci

# Option 3a (separate origins): bake in the App Runner URL
VITE_API_BASE_URL=https://abcd1234.ap-south-1.awsapprunner.com npm run build
# (On PowerShell: $env:VITE_API_BASE_URL="https://abcd1234.ap-south-1.awsapprunner.com"; npm run build)

# Upload to S3
aws s3 mb s3://wintershield-frontend-<unique-suffix> --region ap-south-1
aws s3 sync dist s3://wintershield-frontend-<unique-suffix> --delete
```
In **CloudFront**:
- Create a distribution pointing to your S3 bucket via **Origin Access Control (OAC)**.
- Set **Default root object** to `index.html`.
- Under **Error pages**, add custom error responses for **403** and **404** → `/index.html` with HTTP status **200** (for React Router SPA routes).
- *(Option 3b — zero CORS)*: leave `VITE_API_BASE_URL` empty at build time, add your App Runner domain as a second CloudFront origin, and add a behavior matching `/api/*` forwarding all methods & headers to that origin.

---

## 4. Option B — Fastest Hackathon Demo (Single EC2 VM + Docker Compose)
1. Launch an **Ubuntu 22.04/24.04 EC2 instance** (`t3.medium`, 2 vCPU / 4 GB RAM, 30 GB gp3 disk).
2. In the **Security Group**, allow inbound **TCP 22** (SSH, your IP), **TCP 80** (HTTP), and optionally **TCP 8080** / **443**.
3. SSH into EC2 and install Docker + Compose plugin:
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker $USER && newgrp docker
   ```
4. Clone your repo (with `wintershield_website/storage/derived/` committed) and run:
   ```bash
   cd hackathon_amazon/wintershield_website
   docker compose up -d --build
   ```
   Wait ~30–60 seconds for startup, then verify:
   - App UI: `http://<EC2_PUBLIC_IP>:8080`
   - Health Check: `http://<EC2_PUBLIC_IP>:8080/api/health`
   - API Docs: `http://<EC2_PUBLIC_IP>:8000/docs`

   To serve directly on port **80**, change `"8080:80"` to `"80:80"` in `docker-compose.yml` and re-run `docker compose up -d`.

---

## 5. Health Checks & Observability
- `GET /api/health` — Liveness & readiness check (verifies ML bundle + timetable + stations + geometry loaded).
- `GET /api/system/coverage` — Reports exact loaded train/station counts and live provider status.
- Structured stdout logging (`wintershield.*`) streams directly to **Amazon CloudWatch Logs**.
