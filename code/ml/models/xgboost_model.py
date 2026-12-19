"""XGBoost model wrapper for tabular railway delay prediction."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import xgboost as xgb


def train_xgboost(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray | None = None,
    y_val: np.ndarray | None = None,
) -> xgb.XGBRegressor:
    """Train an XGBoost regressor on tabular railway delay features."""
    model = xgb.XGBRegressor(
        n_estimators=250,
        max_depth=6,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1,
    )
    if X_val is not None and y_val is not None:
        model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)
    else:
        model.fit(X_train, y_train)
    return model


def save_xgboost(model: xgb.XGBRegressor, path: str | Path) -> None:
    """Save trained XGBoost model to JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    model.save_model(str(path))


def load_xgboost(path: str | Path) -> xgb.XGBRegressor:
    """Load trained XGBoost model from JSON."""
    model = xgb.XGBRegressor()
    model.load_model(str(path))
    return model
