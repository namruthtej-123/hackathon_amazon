"""Feature engineering for Railway Delay Prediction (XGBoost & LSTM)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, StandardScaler


TABULAR_FEATURE_COLS = [
    "train_type_enc",
    "station_code_enc",
    "station_seq",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "visibility_m",
    "temperature_c",
    "wind_speed_kmh",
    "precipitation_mm",
    "congestion_index",
    "prev_delay_1",
    "prev_delay_2",
]

SEQ_FEATURE_COLS = [
    "train_type_enc",
    "station_code_enc",
    "station_seq",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "visibility_m",
    "temperature_c",
    "wind_speed_kmh",
    "precipitation_mm",
    "congestion_index",
    "delay_minutes",
]


def prepare_base_features(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, LabelEncoder]]:
    """Sort by train/date/station_seq, encode categoricals, and add cyclical/lag features."""
    df = df.copy()
    df = df.sort_values(["train_id", "date", "station_seq"]).reset_index(drop=True)

    encoders: dict[str, LabelEncoder] = {}
    for col, enc_col in [("train_type", "train_type_enc"), ("station_code", "station_code_enc")]:
        le = LabelEncoder()
        df[enc_col] = le.fit_transform(df[col].astype(str))
        encoders[col] = le

    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24.0)

    grouped = df.groupby(["train_id", "date"])["delay_minutes"]
    df["prev_delay_1"] = grouped.shift(1).fillna(0.0)
    df["prev_delay_2"] = grouped.shift(2).fillna(0.0)

    return df, encoders


def build_tabular_dataset(
    df: pd.DataFrame,
    train_ratio: float = 0.8,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build train/test split for XGBoost (chronological split by date)."""
    dates = sorted(df["date"].unique())
    split_idx = max(1, int(len(dates) * train_ratio))
    train_dates = set(dates[:split_idx])

    train_df = df[df["date"].isin(train_dates)]
    test_df = df[~df["date"].isin(train_dates)]

    X_train = train_df[TABULAR_FEATURE_COLS].to_numpy(dtype=np.float32)
    y_train = train_df["delay_minutes"].to_numpy(dtype=np.float32)
    X_test = test_df[TABULAR_FEATURE_COLS].to_numpy(dtype=np.float32)
    y_test = test_df["delay_minutes"].to_numpy(dtype=np.float32)

    return X_train, y_train, X_test, y_test


def build_sequence_dataset(
    df: pd.DataFrame,
    seq_len: int = 3,
    train_ratio: float = 0.8,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, StandardScaler]:
    """Build 3D sequence tensors (N, seq_len, F) for LSTM with chronological split."""
    dates = sorted(df["date"].unique())
    split_idx = max(1, int(len(dates) * train_ratio))
    train_dates = set(dates[:split_idx])

    scaler = StandardScaler()
    train_mask = df["date"].isin(train_dates)
    scaler.fit(df.loc[train_mask, SEQ_FEATURE_COLS].to_numpy(dtype=np.float32))

    X_train_list, y_train_list = [], []
    X_test_list, y_test_list = [], []

    for (_, date), group in df.groupby(["train_id", "date"], sort=False):
        group = group.sort_values("station_seq")
        if len(group) <= seq_len:
            continue

        feats = scaler.transform(group[SEQ_FEATURE_COLS].to_numpy(dtype=np.float32))
        targets = group["delay_minutes"].to_numpy(dtype=np.float32)

        is_train = date in train_dates
        for i in range(seq_len, len(group)):
            seq_x = feats[i - seq_len : i]
            target_y = targets[i]
            if is_train:
                X_train_list.append(seq_x)
                y_train_list.append(target_y)
            else:
                X_test_list.append(seq_x)
                y_test_list.append(target_y)

    return (
        np.array(X_train_list, dtype=np.float32),
        np.array(y_train_list, dtype=np.float32),
        np.array(X_test_list, dtype=np.float32),
        np.array(y_test_list, dtype=np.float32),
        scaler,
    )
