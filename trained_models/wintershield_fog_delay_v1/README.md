# WinterShield AI — Trained Fog-Delay Ensemble (`trained_models/wintershield_fog_delay_v1/`)

Verified, leak-free v1 model artifacts trained on Kaggle GPU (T4 ×2) using strict chronological train/validation/test splits (**unseen test window: `2026-01-11` to `2026-02-07`**).

This is the **only** model directory loaded by the WinterShield AI web backend ([`../../wintershield_website/backend/app/services/ml_service.py`](../../wintershield_website/backend/app/services/ml_service.py)). Earlier prototype files in `code/models/` are not interchangeable.

## Folder Contents

### `models/`
| File | Size / Role |
|---|---|
| `wintershield_all_models.pt` | `37.81 MB` — Unified PyTorch bundle loaded once at backend startup. Contains LightGBM, LightGBM P90, XGBoost, Causal GRU state dict, Ridge ensemble weights, feature scalers, and target encoders. |
| `lgbm_model.txt` | Standalone LightGBM point regressor. |
| `lgbm_p90_model.txt` | Standalone LightGBM 90th-percentile quantile regressor (worst-case delay bound). |
| `xgb_model.json` | Standalone XGBoost regressor. |
| `causal_gru_model.pt` | Standalone PyTorch `FogDelayCausalGRU` weights (`hidden=128`, `layers=2`). |
| `inference_encoders.json` | Station, train, and train-category target encoders fit strictly on the training split. |
| `ensemble_meta.json` | Ridge stacked meta-learner weights and benchmark metrics table. |

### `evaluation/`
| File | Description |
|---|---|
| `model_comparison_metrics.csv` | Complete held-out test-set comparison across all 5 models. |
| `shap_bar_top15.png` | Top 15 delay drivers ranked by mean `|SHAP|`. |
| `shap_beeswarm_top15.png` | Directional SHAP feature impact plot. |
| `ensemble_actual_vs_predicted.png` | Stacked Ensemble actual vs. predicted delay scatter plot. |

## Held-Out Test Set Benchmarks (`2026-01-11` → `2026-02-07`)

Sourced directly from [`evaluation/model_comparison_metrics.csv`](./evaluation/model_comparison_metrics.csv):

| Model | MAE (min) | RMSE (min) | R² | Within ±10 min | Within ±15 min | High-Fog MAE | No-Fog MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Stacked Ensemble** | **5.397** | 10.706 | 0.9618 | **86.19%** | 92.78% | **6.767** | **5.213** |
| LightGBM (Test) | 5.414 | **10.703** | **0.9619** | 86.17% | **92.79%** | 6.775 | 5.231 |
| Causal GRU (Test) | 5.781 | 11.870 | 0.9531 | 85.06% | 91.68% | 7.715 | 5.521 |
| XGBoost (Test) | 5.800 | 11.975 | 0.9523 | 85.11% | 91.98% | 7.598 | 5.558 |
| Baseline (Persist) | 6.821 | 14.297 | 0.9319 | 80.86% | 87.66% | 8.689 | 6.570 |

### Ridge Meta-Learner Weights (`models/ensemble_meta.json`)
- **LightGBM:** `0.9807`
- **Causal GRU:** `0.0212`
- **XGBoost:** `0.0000` *(XGBoost produces valid standalone predictions exposed via diagnostics; the Ridge meta-learner assigned weight `0.0` due to collinearity with LightGBM on the validation split.)*
- **Intercept:** `-0.1475`

## Runtime Loading & Feature Dataset

- **Backend inference loader:** `wintershield_website/backend/app/services/ml_service.py` reads `wintershield_all_models.pt` via `MODEL_BUNDLE_PATH` (default: `trained_models/wintershield_fog_delay_v1/models/wintershield_all_models.pt`).
- **Training feature dataset:** `datasets/ml_ready/segment_ml_dataset.parquet` (`198.11 MB`) is excluded from Git via `.gitignore` (GitHub's 100 MB file limit) and can be regenerated with [`../../code/ml_fog_delay/01_build_segment_ml_dataset.py`](../../code/ml_fog_delay/README.md).

## Related Documentation

- [ML Training & Rolling Forecast Pipeline](../../code/ml_fog_delay/README.md)
- [Backend FastAPI & ML Service](../../wintershield_website/backend/README.md)
- [Project Root README](../../README.md)
