"""End-to-end training & evaluation pipeline for Railway Delay Prediction (XGBoost & LSTM)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Ensure `code/ml` is on sys.path when executed directly
ML_ROOT = Path(__file__).resolve().parents[1]
if str(ML_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_ROOT))

from data.dataset_loader import load_dataset_by_source
from features.feature_engineering import (
    build_sequence_dataset,
    build_tabular_dataset,
    prepare_base_features,
)
from models.lstm_model import predict_lstm, save_lstm, train_lstm
from models.xgboost_model import save_xgboost, train_xgboost


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, RMSE, and R2 metrics."""
    y_pred = np.clip(y_pred, 0.0, None)
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {"MAE_min": round(mae, 3), "RMSE_min": round(rmse, 3), "R2": round(r2, 4)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train XGBoost & LSTM Railway Delay Models")
    parser.add_argument("--source", choices=["synthetic", "huggingface"], default="synthetic")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--seq-len", type=int, default=3)
    args = parser.parse_args()

    print(f"[1/5] Loading dataset (source={args.source})...")
    raw_df = load_dataset_by_source(source=args.source)
    print(f"      Loaded {len(raw_df):,} rows across {raw_df['train_id'].nunique()} trains.")

    print("[2/5] Engineering tabular & sequential features...")
    df, _ = prepare_base_features(raw_df)
    X_tab_train, y_tab_train, X_tab_test, y_tab_test = build_tabular_dataset(df)
    X_seq_train, y_seq_train, X_seq_test, y_seq_test, _ = build_sequence_dataset(df, seq_len=args.seq_len)
    print(f"      XGBoost train/test: {X_tab_train.shape} / {X_tab_test.shape}")
    print(f"      LSTM    train/test: {X_seq_train.shape} / {X_seq_test.shape}")

    print("[3/5] Training XGBoost...")
    xgb_model = train_xgboost(X_tab_train, y_tab_train, X_tab_test, y_tab_test)
    xgb_preds = xgb_model.predict(X_tab_test)
    xgb_metrics = evaluate_predictions(y_tab_test, xgb_preds)

    print("[4/5] Training LSTM...")
    lstm_model = train_lstm(X_seq_train, y_seq_train, epochs=args.epochs)
    lstm_preds = predict_lstm(lstm_model, X_seq_test)
    lstm_metrics = evaluate_predictions(y_seq_test, lstm_preds)

    print("[5/5] Saving artifacts & printing comparison...")
    artifacts_dir = ML_ROOT / "models" / "artifacts"
    save_xgboost(xgb_model, artifacts_dir / "xgboost_delay.json")
    save_lstm(lstm_model, artifacts_dir / "lstm_delay.pt")

    results = {"XGBoost": xgb_metrics, "LSTM": lstm_metrics}
    (artifacts_dir / "metrics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n=== Model Comparison (Test Set) ===")
    print(f"{'Model':<10} | {'MAE (min)':<10} | {'RMSE (min)':<10} | {'R2':<8}")
    print("-" * 46)
    for name, m in results.items():
        print(f"{name:<10} | {m['MAE_min']:<10.3f} | {m['RMSE_min']:<10.3f} | {m['R2']:<8.4f}")
    print(f"\nSaved models & metrics to: {artifacts_dir}")


if __name__ == "__main__":
    main()
