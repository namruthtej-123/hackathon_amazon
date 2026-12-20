# Self-contained FastAPI production container (CPU-only PyTorch wheel to minimize image size)
# Build from the repository root (`hackathon_amazon/`):
#   docker build -f wintershield_website/backend/Dockerfile -t wintershield-backend .
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WS_PROJECT_ROOT=/app \
    WS_STORAGE_DIR=/data/storage \
    WS_DERIVED_DIR=/app/derived \
    WS_MODEL_BUNDLE=/app/trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt \
    WS_EVAL_DIR=/app/trained_models/wintershield_fog_delay_v1/evaluation \
    WS_FORECAST_MODULE=/app/code/ml_fog_delay/02_realtime_rolling_forecast.py \
    WS_STATIONS_JSON=/app/datasets/gps_estimated/datameet_stations.json

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /data/storage/tmp_uploads

COPY wintershield_website/backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    -r requirements.txt

# Copy backend code + compact runtime artifacts (~60 MB total; raw multi-GB parquets excluded via .dockerignore)
COPY wintershield_website/backend/app ./app
COPY wintershield_website/storage/derived ./derived
COPY trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt ./trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt
COPY trained_models/wintershield_fog_delay_v1/models/ensemble_meta.json ./trained_models/wintershield_fog_delay_v1/models/ensemble_meta.json
COPY trained_models/wintershield_fog_delay_v1/evaluation ./trained_models/wintershield_fog_delay_v1/evaluation
COPY code/ml_fog_delay/02_realtime_rolling_forecast.py ./code/ml_fog_delay/02_realtime_rolling_forecast.py
COPY datasets/gps_estimated/datameet_stations.json ./datasets/gps_estimated/datameet_stations.json

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
