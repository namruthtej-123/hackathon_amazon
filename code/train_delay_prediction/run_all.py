"""End-to-end Train Delay Prediction Pipeline (Preprocessing, LSTM, XGBoost, Comparison & Verification)."""

from __future__ import annotations

import json
import pickle
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import xgboost as xgb
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score,
)
from sklearn.preprocessing import LabelEncoder, StandardScaler
from torch.utils.data import DataLoader, TensorDataset


# Relative paths from code/train_delay_prediction/
BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR.parent / "models"
PROC_DIR = BASE_DIR / "processed_data"
PREP_DIR = BASE_DIR / "preprocessing_objects"
OUT_DIR = BASE_DIR / "output"

for sub in [
    MODELS_DIR,
    PROC_DIR / "train_data",
    PROC_DIR / "validation_data",
    PROC_DIR / "test_data",
    PREP_DIR,
    OUT_DIR / "lstm" / "evaluation_metrics",
    OUT_DIR / "lstm" / "predictions",
    OUT_DIR / "lstm" / "training_history",
    OUT_DIR / "lstm" / "plots",
    OUT_DIR / "xgboost" / "evaluation_metrics",
    OUT_DIR / "xgboost" / "predictions",
    OUT_DIR / "xgboost" / "feature_importance",
    OUT_DIR / "xgboost" / "shap_analysis",
    OUT_DIR / "xgboost" / "plots",
    OUT_DIR / "model_comparison" / "comparison_report",
    OUT_DIR / "model_comparison" / "comparison_plots",
]:
    sub.mkdir(parents=True, exist_ok=True)


def set_seed(seed: int = 42) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_pred = np.clip(y_pred, 0.0, None)
    return {
        "MAE": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "MSE": round(float(mean_squared_error(y_true, y_pred)), 4),
        "RMSE": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "R2": round(float(r2_score(y_true, y_pred)), 4),
        "MedianAE": round(float(median_absolute_error(y_true, y_pred)), 4),
    }


def generate_dataset(n_trains: int = 80, n_stations: int = 12, n_days: int = 12, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    stations = [f"STN_{i:02d}" for i in range(n_stations)]
    rows = []
    for day in range(n_days):
        base_date = pd.Timestamp("2024-12-10") + pd.Timedelta(days=day)
        for t_idx in range(n_trains):
            train_id = f"TRN_{12000 + t_idx}"
            train_type = str(rng.choice(["Rajdhani", "Shatabdi", "Express", "Passenger"], p=[0.15, 0.15, 0.5, 0.2]))
            type_factor = {"Rajdhani": 0.7, "Shatabdi": 0.65, "Express": 1.0, "Passenger": 1.35}[train_type]
            current_time = base_date + pd.Timedelta(hours=int(rng.integers(0, 24)))
            prev_delay = max(0.0, float(rng.normal(2.0, 3.0)))
            for seq in range(n_stations):
                hour = current_time.hour
                is_fog = 1 if (hour >= 22 or hour <= 9) else 0
                vis = float(np.clip(rng.normal(250 if is_fog else 3500, 150 if is_fog else 800), 50, 6000))
                temp = float(np.clip(rng.normal(8 if is_fog else 18, 3), 2, 30))
                wind = float(np.clip(rng.normal(8, 4), 0, 35))
                precip = float(max(0.0, rng.exponential(0.5) if rng.random() < 0.15 else 0.0))
                cong = float(rng.uniform(0.2, 1.0))
                fog_pen = max(0.0, (1000.0 - vis) / 40.0)
                delay = max(0.0, 0.78 * prev_delay + type_factor * ((fog_pen + precip * 2.5) * 0.45 + cong * 6.0) + float(rng.normal(0.0, 2.5)))
                rows.append({
                    "train_id": train_id, "train_type": train_type, "date": base_date.strftime("%Y-%m-%d"),
                    "station_code": stations[seq], "station_seq": seq, "hour": hour,
                    "day_of_week": current_time.dayofweek, "visibility_m": round(vis, 1),
                    "temperature_c": round(temp, 1), "wind_speed_kmh": round(wind, 1),
                    "precipitation_mm": round(precip, 2), "congestion_index": round(cong, 3),
                    "delay_minutes": round(delay, 2),
                })
                prev_delay = delay
                current_time += pd.Timedelta(minutes=int(rng.integers(35, 75)))
    return pd.DataFrame(rows)


class RailwayLSTM(nn.Module):
    def __init__(self, input_size: int, hidden_size: int = 64, num_layers: int = 2, dropout: float = 0.2):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size, hidden_size=hidden_size, num_layers=num_layers,
            batch_first=True, dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Sequential(nn.Linear(hidden_size, 32), nn.ReLU(), nn.Dropout(dropout), nn.Linear(32, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        return self.head(out[:, -1, :]).squeeze(-1)


class LSTMModelWrapper:
    """Reliable picklable wrapper storing PyTorch LSTM architecture + state_dict."""
    def __init__(self, input_size: int, hidden_size: int, num_layers: int, dropout: float, state_dict: dict):
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.dropout = dropout
        self.state_dict = state_dict

    def predict(self, X: np.ndarray) -> np.ndarray:
        model = RailwayLSTM(self.input_size, self.hidden_size, self.num_layers, self.dropout)
        model.load_state_dict(self.state_dict)
        model.eval()
        with torch.no_grad():
            preds = model(torch.from_numpy(X.astype(np.float32))).numpy()
        return np.clip(preds, 0.0, None)


def build_sequences(df: pd.DataFrame, feature_cols: list[str], seq_len: int) -> tuple[np.ndarray, np.ndarray]:
    X_list, y_list = [], []
    for (_, _), grp in df.groupby(["train_id", "date"], sort=False):
        grp = grp.sort_values("station_seq")
        if len(grp) <= seq_len:
            continue
        feats = grp[feature_cols].to_numpy(dtype=np.float32)
        targets = grp["delay_minutes"].to_numpy(dtype=np.float32)
        for i in range(seq_len, len(grp)):
            X_list.append(feats[i - seq_len : i])
            y_list.append(targets[i])
    return np.array(X_list, dtype=np.float32), np.array(y_list, dtype=np.float32)


def plot_actual_vs_pred(y_true: np.ndarray, y_pred: np.ndarray, title: str, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].scatter(y_true, y_pred, alpha=0.35, s=12)
    lims = [0, max(float(y_true.max()), float(y_pred.max()))]
    axes[0].plot(lims, lims, "r--", lw=1.5)
    axes[0].set_xlabel("Actual Delay (min)")
    axes[0].set_ylabel("Predicted Delay (min)")
    axes[0].set_title(f"{title}: Actual vs Predicted")

    residuals = y_true - y_pred
    axes[1].hist(residuals, bins=35, edgecolor="black", alpha=0.75)
    axes[1].axvline(0, color="r", linestyle="--")
    axes[1].set_xlabel("Residual (Actual - Predicted)")
    axes[1].set_ylabel("Count")
    axes[1].set_title(f"{title}: Residual Distribution")
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close(fig)


def main() -> None:
    set_seed(42)
    print("[1/5] Preprocessing & leak-free feature engineering...")
    df = generate_dataset()
    dates = sorted(df["date"].unique())
    n_d = len(dates)
    train_dates = set(dates[: int(0.7 * n_d)])
    val_dates = set(dates[int(0.7 * n_d) : int(0.85 * n_d)])
    test_dates = set(dates[int(0.85 * n_d) :])

    df = df.sort_values(["train_id", "date", "station_seq"]).reset_index(drop=True)
    g = df.groupby(["train_id", "date"])["delay_minutes"]
    df["prev_delay_1"] = g.shift(1).fillna(0.0)
    df["prev_delay_2"] = g.shift(2).fillna(0.0)
    df["rolling_mean_3"] = g.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean()).fillna(0.0)
    df["rolling_std_3"] = g.transform(lambda s: s.shift(1).rolling(3, min_periods=1).std()).fillna(0.0)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24.0)
    df["fog_congestion_interaction"] = np.maximum(0, 1000 - df["visibility_m"]) * df["congestion_index"]

    encoders = {}
    for col in ["train_type", "station_code"]:
        le = LabelEncoder()
        le.fit(df.loc[df["date"].isin(train_dates), col])
        df[f"{col}_enc"] = le.transform(df[col])
        encoders[col] = le

    feature_cols = [
        "train_type_enc", "station_code_enc", "station_seq", "hour_sin", "hour_cos",
        "day_of_week", "visibility_m", "temperature_c", "wind_speed_kmh",
        "precipitation_mm", "congestion_index", "prev_delay_1", "prev_delay_2",
        "rolling_mean_3", "rolling_std_3", "fog_congestion_interaction",
    ]

    train_df = df[df["date"].isin(train_dates)].copy()
    val_df = df[df["date"].isin(val_dates)].copy()
    test_df = df[df["date"].isin(test_dates)].copy()

    scaler = StandardScaler()
    scaler.fit(train_df[feature_cols])
    for split_df in [train_df, val_df, test_df]:
        split_df[feature_cols] = scaler.transform(split_df[feature_cols])

    train_df.to_csv(PROC_DIR / "train_data" / "train.csv", index=False)
    val_df.to_csv(PROC_DIR / "validation_data" / "val.csv", index=False)
    test_df.to_csv(PROC_DIR / "test_data" / "test.csv", index=False)
    with open(PREP_DIR / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(PREP_DIR / "encoders.pkl", "wb") as f:
        pickle.dump(encoders, f)
    (PREP_DIR / "feature_columns.json").write_text(json.dumps(feature_cols, indent=2), encoding="utf-8")

    # 2. LSTM Optimization
    print("[2/5] Optimizing LSTM (sequence length, hidden units, optimizer)...")
    lstm_trials = []
    best_val_mae = float("inf")
    best_lstm_wrapper = None
    best_history = None
    best_cfg = None

    for seq_len in [3, 5]:
        X_tr_s, y_tr_s = build_sequences(train_df, feature_cols, seq_len)
        X_va_s, y_va_s = build_sequences(val_df, feature_cols, seq_len)
        for hidden in [32, 64]:
            t0 = time.time()
            model = RailwayLSTM(len(feature_cols), hidden_size=hidden, num_layers=2, dropout=0.2)
            opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
            sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, patience=3, factor=0.5)
            loss_fn = nn.HuberLoss()
            loader = DataLoader(TensorDataset(torch.from_numpy(X_tr_s), torch.from_numpy(y_tr_s)), batch_size=64, shuffle=True)

            tr_losses, va_losses = [], []
            for epoch in range(15):
                model.train()
                ep_loss = 0.0
                for bx, by in loader:
                    opt.zero_grad()
                    loss = loss_fn(model(bx), by)
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    opt.step()
                    ep_loss += loss.item() * len(bx)
                tr_losses.append(ep_loss / len(X_tr_s))
                model.eval()
                with torch.no_grad():
                    va_pred = model(torch.from_numpy(X_va_s)).numpy()
                    va_loss = float(loss_fn(torch.from_numpy(va_pred), torch.from_numpy(y_va_s)).item())
                va_losses.append(va_loss)
                sched.step(va_loss)

            val_metrics = compute_metrics(y_va_s, va_pred)
            lstm_trials.append({"seq_len": seq_len, "hidden_size": hidden, **val_metrics, "time_s": round(time.time() - t0, 2)})
            if val_metrics["MAE"] < best_val_mae:
                best_val_mae = val_metrics["MAE"]
                best_cfg = {"seq_len": seq_len, "hidden_size": hidden, "num_layers": 2, "dropout": 0.2, "input_size": len(feature_cols)}
                best_lstm_wrapper = LSTMModelWrapper(len(feature_cols), hidden, 2, 0.2, {k: v.cpu() for k, v in model.state_dict().items()})
                best_history = pd.DataFrame({"epoch": range(1, 16), "train_loss": tr_losses, "val_loss": va_losses})

    X_te_s, y_te_s = build_sequences(test_df, feature_cols, best_cfg["seq_len"])
    lstm_test_preds = best_lstm_wrapper.predict(X_te_s)
    lstm_test_metrics = compute_metrics(y_te_s, lstm_test_preds)

    with open(MODELS_DIR / "lstm_model.pkl", "wb") as f:
        pickle.dump(best_lstm_wrapper, f)
    (MODELS_DIR / "lstm_config.json").write_text(json.dumps(best_cfg, indent=2), encoding="utf-8")

    pd.DataFrame(lstm_trials).to_csv(OUT_DIR / "lstm" / "evaluation_metrics" / "lstm_trials.csv", index=False)
    (OUT_DIR / "lstm" / "evaluation_metrics" / "test_metrics.json").write_text(json.dumps(lstm_test_metrics, indent=2), encoding="utf-8")
    pd.DataFrame({"actual": y_te_s, "predicted": lstm_test_preds}).to_csv(OUT_DIR / "lstm" / "predictions" / "test_predictions.csv", index=False)
    best_history.to_csv(OUT_DIR / "lstm" / "training_history" / "history.csv", index=False)
    plot_actual_vs_pred(y_te_s, lstm_test_preds, "LSTM", OUT_DIR / "lstm" / "plots" / "lstm_diagnostics.png")

    # 3. XGBoost Optimization
    print("[3/5] Optimizing XGBoost (hist, depth, regularization, early stopping)...")
    X_tr, y_tr = train_df[feature_cols].to_numpy(dtype=np.float32), train_df["delay_minutes"].to_numpy(dtype=np.float32)
    X_va, y_va = val_df[feature_cols].to_numpy(dtype=np.float32), val_df["delay_minutes"].to_numpy(dtype=np.float32)
    X_te, y_te = test_df[feature_cols].to_numpy(dtype=np.float32), test_df["delay_minutes"].to_numpy(dtype=np.float32)

    xgb_trials = []
    best_xgb_mae = float("inf")
    best_xgb = None
    best_xgb_params = None

    for max_depth in [4, 6]:
        for lr in [0.05, 0.1]:
            t0 = time.time()
            params = {
                "n_estimators": 300, "max_depth": max_depth, "learning_rate": lr,
                "subsample": 0.85, "colsample_bytree": 0.85, "reg_alpha": 0.1,
                "reg_lambda": 1.0, "tree_method": "hist", "early_stopping_rounds": 20,
                "random_state": 42, "n_jobs": -1,
            }
            m = xgb.XGBRegressor(**params)
            m.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
            va_pred = m.predict(X_va)
            vm = compute_metrics(y_va, va_pred)
            xgb_trials.append({"max_depth": max_depth, "learning_rate": lr, **vm, "time_s": round(time.time() - t0, 2)})
            if vm["MAE"] < best_xgb_mae:
                best_xgb_mae = vm["MAE"]
                best_xgb = m
                best_xgb_params = params

    xgb_test_preds = np.clip(best_xgb.predict(X_te), 0.0, None)
    xgb_test_metrics = compute_metrics(y_te, xgb_test_preds)

    with open(MODELS_DIR / "xgboost_model.pkl", "wb") as f:
        pickle.dump(best_xgb, f)
    (MODELS_DIR / "xgboost_config.json").write_text(json.dumps(best_xgb_params, indent=2), encoding="utf-8")

    pd.DataFrame(xgb_trials).to_csv(OUT_DIR / "xgboost" / "evaluation_metrics" / "xgb_trials.csv", index=False)
    (OUT_DIR / "xgboost" / "evaluation_metrics" / "test_metrics.json").write_text(json.dumps(xgb_test_metrics, indent=2), encoding="utf-8")
    pd.DataFrame({"actual": y_te, "predicted": xgb_test_preds}).to_csv(OUT_DIR / "xgboost" / "predictions" / "test_predictions.csv", index=False)

    imp_df = pd.DataFrame({"feature": feature_cols, "gain_importance": best_xgb.feature_importances_}).sort_values("gain_importance", ascending=False)
    imp_df.to_csv(OUT_DIR / "xgboost" / "feature_importance" / "feature_importance.csv", index=False)

    perm = permutation_importance(best_xgb, X_va, y_va, n_repeats=5, random_state=42, n_jobs=-1)
    perm_df = pd.DataFrame({"feature": feature_cols, "perm_importance_mean": perm.importances_mean}).sort_values("perm_importance_mean", ascending=False)
    perm_df.to_csv(OUT_DIR / "xgboost" / "shap_analysis" / "permutation_importance.csv", index=False)
    plot_actual_vs_pred(y_te, xgb_test_preds, "XGBoost", OUT_DIR / "xgboost" / "plots" / "xgboost_diagnostics.png")

    # 4. Comparison Report
    print("[4/5] Generating model comparison report...")
    comp_df = pd.DataFrame([
        {"Model": "LSTM", **lstm_test_metrics},
        {"Model": "XGBoost", **xgb_test_metrics},
    ])
    comp_df.to_csv(OUT_DIR / "model_comparison" / "comparison_report" / "comparison_table.csv", index=False)

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(comp_df["Model"], comp_df["MAE"], color=["#2b6cb0", "#ed8936"])
    ax.set_ylabel("Test MAE (minutes)")
    ax.set_title("LSTM vs XGBoost Test MAE")
    plt.tight_layout()
    plt.savefig(OUT_DIR / "model_comparison" / "comparison_plots" / "mae_comparison.png", dpi=140)
    plt.close(fig)

    # 5. Mandatory Verification
    print("[5/5] Verifying reloaded models & prediction consistency...")
    with open(MODELS_DIR / "lstm_model.pkl", "rb") as f:
        reloaded_lstm = pickle.load(f)
    with open(MODELS_DIR / "xgboost_model.pkl", "rb") as f:
        reloaded_xgb = pickle.load(f)

    assert np.allclose(lstm_test_preds, reloaded_lstm.predict(X_te_s), atol=1e-5), "LSTM reload mismatch!"
    assert np.allclose(xgb_test_preds, np.clip(reloaded_xgb.predict(X_te), 0.0, None), atol=1e-5), "XGBoost reload mismatch!"

    print("\n=== Test Set Comparison ===")
    print(comp_df.to_string(index=False))
    print("\nAll mandatory checks PASSED.")


if __name__ == "__main__":
    main()
