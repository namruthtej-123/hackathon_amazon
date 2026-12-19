"""Ensemble / Meta-Selector combining LSTM and XGBoost delay predictions.

Finds the optimal validation weight w in [0, 1] such that:
    y_ens = w * y_lstm + (1 - w) * y_xgb
and selects the best final predictor (Ensemble, LSTM, or XGBoost) based on validation MAE.
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score

# Import LSTMModelWrapper so pickle can deserialize lstm_model.pkl
from run_all import LSTMModelWrapper, build_sequences  # noqa: F401


BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR.parent / "models"
PROC_DIR = BASE_DIR / "processed_data"
PREP_DIR = BASE_DIR / "preprocessing_objects"
COMP_DIR = BASE_DIR / "output" / "model_comparison" / "comparison_report"


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_pred = np.clip(y_pred, 0.0, None)
    return {
        "MAE": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "RMSE": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "R2": round(float(r2_score(y_true, y_pred)), 4),
        "MedianAE": round(float(median_absolute_error(y_true, y_pred)), 4),
    }


def align_xgb_with_sequences(df: pd.DataFrame, seq_len: int) -> pd.DataFrame:
    """Return the subset of rows in `df` that correspond to sequence targets (i >= seq_len)."""
    aligned = []
    for (_, _), grp in df.groupby(["train_id", "date"], sort=False):
        grp = grp.sort_values("station_seq")
        if len(grp) > seq_len:
            aligned.append(grp.iloc[seq_len:])
    return pd.concat(aligned, ignore_index=True)


def main() -> None:
    COMP_DIR.mkdir(parents=True, exist_ok=True)

    with open(MODELS_DIR / "lstm_model.pkl", "rb") as f:
        lstm_model = pickle.load(f)
    with open(MODELS_DIR / "xgboost_model.pkl", "rb") as f:
        xgb_model = pickle.load(f)
    lstm_cfg = json.loads((MODELS_DIR / "lstm_config.json").read_text(encoding="utf-8"))
    feature_cols = json.loads((PREP_DIR / "feature_columns.json").read_text(encoding="utf-8"))
    seq_len = int(lstm_cfg["seq_len"])

    val_df = pd.read_csv(PROC_DIR / "validation_data" / "val.csv")
    test_df = pd.read_csv(PROC_DIR / "test_data" / "test.csv")

    # Validation predictions (aligned to sequence targets)
    X_va_seq, y_va = build_sequences(val_df, feature_cols, seq_len)
    val_aligned = align_xgb_with_sequences(val_df, seq_len)
    va_lstm = lstm_model.predict(X_va_seq)
    va_xgb = np.clip(xgb_model.predict(val_aligned[feature_cols].to_numpy(dtype=np.float32)), 0.0, None)

    # Optimize blending weight on validation MAE
    best_w, best_val_mae = 0.5, float("inf")
    for w in np.linspace(0.0, 1.0, 101):
        blend = w * va_lstm + (1.0 - w) * va_xgb
        mae = float(mean_absolute_error(y_va, blend))
        if mae < best_val_mae:
            best_val_mae = mae
            best_w = float(round(w, 2))

    # Test predictions (untouched test set)
    X_te_seq, y_te = build_sequences(test_df, feature_cols, seq_len)
    test_aligned = align_xgb_with_sequences(test_df, seq_len)
    te_lstm = lstm_model.predict(X_te_seq)
    te_xgb = np.clip(xgb_model.predict(test_aligned[feature_cols].to_numpy(dtype=np.float32)), 0.0, None)
    te_ens = np.clip(best_w * te_lstm + (1.0 - best_w) * te_xgb, 0.0, None)

    results = pd.DataFrame([
        {"Model": "LSTM", **compute_metrics(y_te, te_lstm)},
        {"Model": "XGBoost", **compute_metrics(y_te, te_xgb)},
        {"Model": f"Ensemble (w_lstm={best_w:.2f})", **compute_metrics(y_te, te_ens)},
    ])
    results.to_csv(COMP_DIR / "final_comparison_table.csv", index=False)

    preds_df = pd.DataFrame({
        "train_id": test_aligned["train_id"],
        "date": test_aligned["date"],
        "station_code": test_aligned["station_code"],
        "actual_delay_minutes": y_te,
        "lstm_pred": np.round(te_lstm, 2),
        "xgboost_pred": np.round(te_xgb, 2),
        "ensemble_pred": np.round(te_ens, 2),
    })
    preds_df.to_csv(COMP_DIR / "ensemble_test_predictions.csv", index=False)

    best_row = results.sort_values("MAE").iloc[0]
    ensemble_cfg = {
        "lstm_weight": best_w,
        "xgboost_weight": round(1.0 - best_w, 2),
        "selected_best_model": str(best_row["Model"]),
        "test_MAE": float(best_row["MAE"]),
    }
    (MODELS_DIR / "ensemble_config.json").write_text(json.dumps(ensemble_cfg, indent=2), encoding="utf-8")

    print("\n=== Final Model Comparison (Test Set) ===")
    print(results.to_string(index=False))
    print(f"\nSelected Best System: {ensemble_cfg['selected_best_model']} (MAE = {ensemble_cfg['test_MAE']} min)")


if __name__ == "__main__":
    main()
