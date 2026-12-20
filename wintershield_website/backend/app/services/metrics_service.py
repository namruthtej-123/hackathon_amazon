"""Model Intelligence service reading real evaluation artifacts from trained_models/."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Optional

from app.config import settings
from app.services.ml_service import ml_service

ALLOWED_ARTIFACTS = {
    "shap_bar": "shap_bar_top15.png",
    "shap_beeswarm": "shap_beeswarm_top15.png",
    "actual_vs_predicted": "ensemble_actual_vs_predicted.png",
}


class MetricsService:
    def get_metrics(self) -> dict[str, Any]:
        csv_path = settings.eval_dir / "model_comparison_metrics.csv"
        rows: list[dict[str, Any]] = []
        if csv_path.exists():
            with csv_path.open("r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    rows.append(
                        {
                            "model": r["model"],
                            "MAE_all": float(r["MAE_all"]),
                            "RMSE_all": float(r["RMSE_all"]),
                            "R2_all": float(r["R2_all"]),
                            "within_10min_pct": float(r["within_10min_pct"]),
                            "within_15min_pct": float(r["within_15min_pct"]),
                            "MAE_high_fog": float(r["MAE_high_fog"]),
                            "MAE_no_fog": float(r["MAE_no_fog"]),
                        }
                    )

        meta_path = settings.model_bundle.parent / "ensemble_meta.json"
        weights = dict(ml_service.weights)
        if not weights and meta_path.exists():
            weights = json.loads(meta_path.read_text(encoding="utf-8")).get("weights", {})

        artifacts = {
            key: f"/api/models/artifacts/{key}"
            for key, fname in ALLOWED_ARTIFACTS.items()
            if (settings.eval_dir / fname).exists()
        }

        return {
            "metrics": rows,
            "ensemble_weights": weights,
            "features": list(ml_service.features),
            "test_window": {"start": "2026-01-11", "end": "2026-02-07"},
            "artifacts": artifacts,
            "transparency": {
                "training_data": "7,218,158 station-to-station segments from 8.56M Indian Railways observations enriched with 30.68M Open-Meteo hourly ERA5 weather points (fog-prone months Nov/Dec/Jan/Feb and low-fog Apr/May).",
                "split": "Strict chronological Train / Validation / Unseen Test split (Test window: 2026-01-11 to 2026-02-07) to prevent future leakage.",
                "leakage": "Four post-arrival leakage-prone columns (wx_point_count, fog_high_count, fog_medium_count, time_basis_id) were audited via SHAP and removed before final training.",
                "target": "target_next_arrival_delay_min (next-station arrival delay in minutes) plus 90th-percentile quantile upper bound (LightGBM P90).",
                "weather_contribution": "Six meteorological fog drivers rank in the SHAP Top 15: temp_min, temp_mean, dew_depression_min, humidity_max, wind_speed_min, wind_speed_mean.",
                "limitations": [
                    "Test-set metrics measure historical unseen-period accuracy, not guaranteed live operational accuracy.",
                    "GPS coordinates along segments are OSM track-routed constant-speed estimates, not live onboard GPS.",
                    "Open-Meteo provides hourly 0.25-degree gridded weather rather than trackside visibility sensors.",
                    "Sudden operational incidents (signal failure, track maintenance, diversions) cannot be foreseen from weather alone.",
                ],
            },
            "note": "Test-set performance on unseen winter dates (2026-01-11 to 2026-02-07) — not live accuracy.",
        }

    def get_artifact_path(self, name: str) -> Optional[Path]:
        fname = ALLOWED_ARTIFACTS.get(name)
        if not fname:
            return None
        p = settings.eval_dir / fname
        return p if p.exists() else None


metrics_service = MetricsService()
