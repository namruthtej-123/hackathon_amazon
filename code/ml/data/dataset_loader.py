"""Dataset loader for Railway Delay Prediction (XGBoost & LSTM).

Supports:
1. Hugging Face: `Mangesh-07/indian-railways-delays` (tabular & sequential)
2. Realistic synthetic Indian Railways + Winter Fog/Weather dataset (for offline/fast end-to-end runs)
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def generate_synthetic_railway_data(
    n_trains: int = 120,
    n_stations: int = 12,
    n_days: int = 10,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate realistic Indian Railways delay records with weather & delay propagation."""
    rng = np.random.default_rng(seed)

    stations = [f"STN_{i:02d}" for i in range(n_stations)]
    rows = []

    for day in range(n_days):
        base_date = pd.Timestamp("2024-12-15") + pd.Timedelta(days=day)
        for train_idx in range(n_trains):
            train_id = f"TRN_{12000 + train_idx}"
            train_type = rng.choice(["Rajdhani", "Shatabdi", "Express", "Passenger"], p=[0.15, 0.15, 0.5, 0.2])
            type_factor = {"Rajdhani": 0.7, "Shatabdi": 0.65, "Express": 1.0, "Passenger": 1.35}[train_type]

            start_hour = int(rng.integers(0, 24))
            current_time = base_date + pd.Timedelta(hours=start_hour)
            prev_delay = max(0.0, rng.normal(2.0, 3.0))

            for seq in range(n_stations):
                station = stations[seq]
                hour = current_time.hour
                day_of_week = current_time.dayofweek

                # Winter fog is heaviest between 22:00 and 09:00
                is_fog_hour = 1 if (hour >= 22 or hour <= 9) else 0
                visibility_m = float(
                    np.clip(
                        rng.normal(250 if is_fog_hour else 3500, 150 if is_fog_hour else 800),
                        50,
                        6000,
                    )
                )
                temperature_c = float(np.clip(rng.normal(8 if is_fog_hour else 18, 3), 2, 30))
                wind_speed_kmh = float(np.clip(rng.normal(8, 4), 0, 35))
                precipitation_mm = float(max(0.0, rng.exponential(0.5) if rng.random() < 0.15 else 0.0))

                # Congestion & delay propagation
                congestion = float(rng.uniform(0.2, 1.0))
                fog_penalty = max(0.0, (1000.0 - visibility_m) / 40.0)
                weather_penalty = fog_penalty + precipitation_mm * 2.5
                noise = float(rng.normal(0.0, 3.0))

                delay_minutes = max(
                    0.0,
                    0.78 * prev_delay + type_factor * (weather_penalty * 0.45 + congestion * 6.0) + noise,
                )

                rows.append(
                    {
                        "train_id": train_id,
                        "train_type": train_type,
                        "date": base_date.strftime("%Y-%m-%d"),
                        "station_code": station,
                        "station_seq": seq,
                        "scheduled_arrival": current_time,
                        "hour": hour,
                        "day_of_week": day_of_week,
                        "visibility_m": round(visibility_m, 1),
                        "temperature_c": round(temperature_c, 1),
                        "wind_speed_kmh": round(wind_speed_kmh, 1),
                        "precipitation_mm": round(precipitation_mm, 2),
                        "congestion_index": round(congestion, 3),
                        "delay_minutes": round(delay_minutes, 2),
                    }
                )

                prev_delay = delay_minutes
                current_time += pd.Timedelta(minutes=int(rng.integers(35, 75)))

    return pd.DataFrame(rows)


def load_huggingface_railway_data(max_rows: int = 50000) -> pd.DataFrame:
    """Load `Mangesh-07/indian-railways-delays` from Hugging Face if `datasets` is installed."""
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise ImportError(
            "The `datasets` package is required for Hugging Face loading. "
            "Install it with `pip install datasets` or use `--source synthetic`."
        ) from exc

    ds = load_dataset("Mangesh-07/indian-railways-delays", split="train")
    df = ds.to_pandas()
    if max_rows and len(df) > max_rows:
        df = df.iloc[:max_rows].copy()
    return df


def load_dataset_by_source(source: str = "synthetic", max_rows: int = 50000) -> pd.DataFrame:
    """Dispatch dataset loading by source name."""
    if source == "synthetic":
        return generate_synthetic_railway_data()
    if source == "huggingface":
        return load_huggingface_railway_data(max_rows=max_rows)
    raise ValueError(f"Unknown dataset source: {source}. Choose 'synthetic' or 'huggingface'.")
