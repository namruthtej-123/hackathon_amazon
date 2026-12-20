"""Central configuration. All artifact paths are relative to the project root
(`hackathon_amazon_organized/`) and can be overridden with environment variables
or a `.env` file in `wintershield_website/backend/`."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
WEBSITE_DIR = BACKEND_DIR.parent
DEFAULT_PROJECT_ROOT = WEBSITE_DIR.parent


def _load_dotenv() -> None:
    env_file = BACKEND_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def _path(env: str, default_rel: str, root: Path) -> Path:
    raw = os.environ.get(env)
    p = Path(raw) if raw else Path(default_rel)
    return p if p.is_absolute() else (root / p)


@dataclass
class Settings:
    project_root: Path = field(default_factory=lambda: Path(os.environ.get("WS_PROJECT_ROOT", DEFAULT_PROJECT_ROOT)))
    storage_dir: Path = field(default_factory=lambda: Path(os.environ.get("WS_STORAGE_DIR", WEBSITE_DIR / "storage")))

    def __post_init__(self) -> None:
        r = self.project_root
        self.model_bundle = _path("WS_MODEL_BUNDLE", "trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt", r)
        self.eval_dir = _path("WS_EVAL_DIR", "trained_models/wintershield_fog_delay_v1/evaluation", r)
        self.forecast_module = _path("WS_FORECAST_MODULE", "code/ml_fog_delay/02_realtime_rolling_forecast.py", r)
        self.stations_json = _path("WS_STATIONS_JSON", "datasets/gps_estimated/datameet_stations.json", r)
        self.schedules_dir = _path("WS_SCHEDULES_DIR", "external/railpull/data/raw/schedules", r)
        self.history_parquet = _path("WS_HISTORY_PARQUET", "datasets/preprocessed/cleaned_train_dataset.parquet", r)
        if not os.environ.get("WS_HISTORY_PARQUET") and not self.history_parquet.exists():
            fallback_hist = r / "datasets/gps_estimated/train_dataset_with_gps_18cols.parquet"
            if fallback_hist.exists():
                self.history_parquet = fallback_hist
        self.segments_parquet = _path("WS_SEGMENTS_PARQUET", "datasets/gps_estimated/segments_with_gps_estimates.parquet", r)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.storage_dir / "wintershield.sqlite"
        self.weather_cache_db = self.storage_dir / "weather_cache.sqlite"
        raw_derived = os.environ.get("WS_DERIVED_DIR")
        self.derived_dir = Path(raw_derived) if raw_derived else (self.storage_dir / "derived")
        self.derived_dir.mkdir(parents=True, exist_ok=True)
        self.tmp_upload_dir = self.storage_dir / "tmp_uploads"
        self.tmp_upload_dir.mkdir(parents=True, exist_ok=True)

    # Connection-risk thresholds (probability of missing the connection)
    tight_prob: float = float(os.environ.get("WS_TIGHT_PROB", 0.10))
    high_risk_prob: float = float(os.environ.get("WS_HIGH_RISK_PROB", 0.30))
    missed_prob: float = float(os.environ.get("WS_MISSED_PROB", 0.50))
    min_sigma_min: float = float(os.environ.get("WS_MIN_SIGMA_MIN", 2.0))
    default_transfer_min: int = int(os.environ.get("WS_DEFAULT_TRANSFER_MIN", 15))

    weather_timeout_s: float = float(os.environ.get("WS_WEATHER_TIMEOUT_S", 15))
    weather_interval_min: int = int(os.environ.get("WS_WEATHER_INTERVAL_MIN", 20))
    max_upload_mb: int = int(os.environ.get("WS_MAX_UPLOAD_MB", 10))
    tesseract_cmd: str | None = os.environ.get("WS_TESSERACT_CMD")
    cors_origins: str = os.environ.get("WS_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    model_version: str = "wintershield_fog_delay_v1"


settings = Settings()
