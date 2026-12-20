"""Thin ML adapter loading the existing WinterShield v1 bundle (`wintershield_all_models.pt`)
and reusing `FogDelayCausalGRU` from `code/ml_fog_delay/02_realtime_rolling_forecast.py`
without modifying or duplicating the original training/inference files."""
from __future__ import annotations

import importlib.util
import logging
import math
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import lightgbm as lgb
import numpy as np
import torch
import xgboost as xgb

from app.config import settings
from app.utils.calculations import sigma_from_p90
from app.utils.datetime_utils import IST, iso, now_ist

log = logging.getLogger("wintershield.ml")


def _import_gru_class() -> type:
    """Import FogDelayCausalGRU directly from the existing inference module."""
    mod_path = settings.forecast_module
    spec = importlib.util.spec_from_file_location("ws_existing_forecast", mod_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load inference module at {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FogDelayCausalGRU


class MLService:
    def __init__(self) -> None:
        self.loaded = False
        self.error: Optional[str] = None
        self.features: list[str] = []
        self.feat_mean: Optional[np.ndarray] = None
        self.feat_std: Optional[np.ndarray] = None
        self.weights: dict[str, float] = {}
        self.te: dict[str, Any] = {}
        self.cat_maps: dict[str, Any] = {}
        self.lgb_model: Optional[lgb.Booster] = None
        self.lgb_p90: Optional[lgb.Booster] = None
        self.xgb_model: Optional[xgb.XGBRegressor] = None
        self.gru: Any = None
        self.model_flags = {
            "lightgbm": False,
            "lightgbm_p90": False,
            "xgboost": False,
            "causal_gru": False,
            "ensemble": False,
        }

    def load(self) -> None:
        try:
            bundle_path = settings.model_bundle
            if not bundle_path.exists():
                raise FileNotFoundError("Trained model bundle not found")
            bundle = torch.load(bundle_path, map_location="cpu", weights_only=False)
            self.features = list(bundle["features"])
            self.feat_mean = np.asarray(bundle["feat_mean"], dtype=np.float32)
            self.feat_std = np.asarray(bundle["feat_std"], dtype=np.float32)
            self.weights = dict(bundle["ensemble_weights"])
            self.te = dict(bundle["target_encoders"])
            self.cat_maps = dict(bundle["cat_maps"])

            self.lgb_model = lgb.Booster(model_str=bundle["lgbm_model_str"])
            self.model_flags["lightgbm"] = True

            self.lgb_p90 = lgb.Booster(model_str=bundle["lgbm_p90_model_str"])
            self.model_flags["lightgbm_p90"] = True

            self.xgb_model = xgb.XGBRegressor()
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as tf:
                tf.write(bundle["xgb_model_json"])
                tmp = tf.name
            try:
                self.xgb_model.load_model(tmp)
            finally:
                Path(tmp).unlink(missing_ok=True)
            self.model_flags["xgboost"] = True

            gru_cls = _import_gru_class()
            self.gru = gru_cls(len(self.features))
            self.gru.load_state_dict(bundle["causal_gru_state_dict"])
            self.gru.eval()
            self.model_flags["causal_gru"] = True

            self.model_flags["ensemble"] = True
            self.loaded = True
            self.error = None
            log.info("Loaded WinterShield v1 bundle (%d features, 4 base models + ensemble)", len(self.features))
        except Exception as e:
            self.loaded = False
            self.error = str(e)
            log.exception("Failed to load WinterShield ML bundle")

    def _cat_index(self, map_name: str, value: str) -> int:
        m = self.cat_maps.get(map_name)
        if isinstance(m, dict):
            return int(m.get(str(value), -1))
        if isinstance(m, list):
            try:
                return m.index(str(value))
            except ValueError:
                return -1
        return -1

    def build_feature_vector(
        self,
        *,
        train_number: str,
        category: str,
        station_code: str,
        next_station: str,
        seq: int,
        dep_dt_ist: datetime,
        scheduled_run_min: float,
        current_delay_min: float,
        prev_1_delay_min: float,
        prev_2_delay_min: float,
        wx_agg: dict[str, Any],
        cum_prev_fog_exposure_min: float,
        position_method: str = "osm_track_constant_speed",
    ) -> tuple[np.ndarray, bool, list[str]]:
        """Construct the exact 34-feature vector in training order.
        Never fabricates missing weather: passes NaN for unavailable weather fields and sets `degraded=True`."""
        notes: list[str] = []
        degraded = False
        dt = dep_dt_ist.astimezone(IST)
        g_mean = float(self.te.get("global_mean", 0.0))
        maps = self.te.get("maps", {})

        wx_ok = bool(wx_agg.get("available"))
        if not wx_ok:
            degraded = True
            notes.append("Weather unavailable for this segment; weather features left missing (NaN).")

        def _wx(k: str) -> float:
            v = wx_agg.get(k)
            return float(v) if (wx_ok and v is not None) else float("nan")

        fog_high_pct = _wx("fog_high_pct")
        fog_exp = fog_high_pct * max(scheduled_run_min, 0.0) if not math.isnan(fog_high_pct) else float("nan")

        pm_norm = "osm_track_constant_speed" if "osm" in str(position_method) else "great_circle_fallback"
        row_map = {
            "seq": float(seq),
            "seq_gap": 0.0,
            "dep_hour": float(dt.hour),
            "dep_hour_sin": math.sin(2.0 * math.pi * dt.hour / 24.0),
            "dep_hour_cos": math.cos(2.0 * math.pi * dt.hour / 24.0),
            "dep_dayofweek": float(dt.weekday()),
            "dep_month": float(dt.month),
            "is_night_fog_window": 1.0 if (dt.hour >= 22 or dt.hour <= 9) else 0.0,
            "is_weekend": 1.0 if dt.weekday() >= 5 else 0.0,
            "scheduled_run_min": float(scheduled_run_min),
            "current_delay_min": float(current_delay_min),
            "prev_1_delay_min": float(prev_1_delay_min),
            "prev_2_delay_min": float(prev_2_delay_min),
            "recent_delay_trend_min": float(current_delay_min - prev_1_delay_min),
            "temp_mean": _wx("temp_mean"),
            "temp_min": _wx("temp_min"),
            "humidity_mean": _wx("humidity_mean"),
            "humidity_max": _wx("humidity_max"),
            "dew_point_mean": _wx("dew_point_mean"),
            "dew_depression_min": _wx("dew_depression_min"),
            "dew_depression_mean": _wx("dew_depression_mean"),
            "pressure_mean": _wx("pressure_mean"),
            "wind_speed_mean": _wx("wind_speed_mean"),
            "wind_speed_min": _wx("wind_speed_min"),
            "fog_high_pct": fog_high_pct,
            "fog_med_high_pct": _wx("fog_med_high_pct"),
            "has_high_fog": _wx("has_high_fog"),
            "fog_exposure_min": fog_exp,
            "cum_prev_fog_exposure_min": float(cum_prev_fog_exposure_min),
            "train_number_te": float(maps.get("train_number", {}).get(str(train_number), g_mean)),
            "station_code_te": float(maps.get("station_code", {}).get(str(station_code), g_mean)),
            "next_station_te": float(maps.get("next_station", {}).get(str(next_station), g_mean)),
            "category_id": float(self._cat_index("category", category)),
            "position_method_id": float(self._cat_index("position_method", pm_norm)),
        }
        vec = np.array([row_map[f] for f in self.features], dtype=np.float32)
        return vec, degraded, notes

    def predict_step(
        self, feat_vec: np.ndarray, gru_history_norm: list[np.ndarray]
    ) -> dict[str, Any]:
        """Run LightGBM, LightGBM-P90, XGBoost, Causal GRU, and Stacked Ensemble on one step."""
        if not self.loaded:
            raise RuntimeError("WinterShield ML models are unavailable")
        x2d = feat_vec.reshape(1, -1)
        p_lgb = float(self.lgb_model.predict(x2d)[0])
        p_p90 = float(self.lgb_p90.predict(x2d)[0])
        # Use explicit DMatrix with exact training feature names so XGBoost validates schema order
        dm = xgb.DMatrix(x2d, feature_names=self.features)
        p_xgb = float(self.xgb_model.get_booster().predict(dm)[0])
        if not math.isfinite(p_xgb):
            log.error("XGBoost returned non-finite prediction: %s", p_xgb)
            raise RuntimeError("XGBoost model returned an invalid non-finite prediction")

        std_safe = np.where(self.feat_std == 0, 1.0, self.feat_std)
        x_norm = np.nan_to_num((feat_vec - self.feat_mean) / std_safe, nan=0.0)
        gru_history_norm.append(x_norm)
        with torch.no_grad():
            seq_t = torch.from_numpy(np.array([gru_history_norm], dtype=np.float32))
            p_gru = float(self.gru(seq_t)[0, -1].item())

        p_ens = (
            float(self.weights.get("LightGBM", 0.0)) * p_lgb
            + float(self.weights.get("XGBoost", 0.0)) * p_xgb
            + float(self.weights.get("Causal_GRU", 0.0)) * p_gru
            + float(self.weights.get("intercept", 0.0))
        )
        p_p90_eff = max(p_p90, p_ens)
        sigma = sigma_from_p90(p_ens, p_p90_eff, settings.min_sigma_min)
        return {
            "predicted_delay_min": round(p_ens, 1),
            "p90_delay_min": round(p_p90_eff, 1),
            "sigma_min": round(sigma, 1),
            "model_breakdown": {
                "lightgbm": round(p_lgb, 1),
                "xgboost": round(p_xgb, 1),
                "causal_gru": round(p_gru, 1),
                "ensemble": round(p_ens, 1),
                "p90": round(p_p90_eff, 1),
            },
            "model": {"name": "Stacked Ensemble", "version": settings.model_version},
            "predicted_at": iso(now_ist()),
        }

    def health(self) -> dict[str, Any]:
        return {
            "status": "loaded" if self.loaded else "unavailable",
            "version": settings.model_version,
            "models": dict(self.model_flags),
            "feature_count": len(self.features),
            "error": self.error,
        }


ml_service = MLService()
