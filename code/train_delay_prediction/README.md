# Train Delay Prediction (LSTM & XGBoost)

End-to-end, leak-free railway delay prediction pipeline comparing **LSTM** (sequential station-to-station delay propagation) and **XGBoost** (tabular gradient boosting), plus ensemble investigation.

## Folder Structure

```text
code/
├── models/                         # Trained model artifacts (xgboost_model.pkl, lstm_model.pkl, configs)
└── train_delay_prediction/
    ├── 01_data_preprocessing.ipynb # Chronological split, leak-free lag/rolling features, scaling, feature selection
    ├── 02_lstm_model.ipynb         # Sequence length, architecture, optimizer/LR/loss tuning, ablation & evaluation
    ├── 03_xgboost_model.ipynb      # Hist/depth/regularization tuning, early stopping, SHAP/importance, ensemble
    ├── processed_data/             # train_data/, validation_data/, test_data/
    ├── preprocessing_objects/      # Saved scalers, encoders, feature lists
    ├── output/
    │   ├── lstm/                   # evaluation_metrics/, predictions/, training_history/, plots/
    │   ├── xgboost/                # evaluation_metrics/, predictions/, feature_importance/, shap_analysis/, plots/
    │   └── model_comparison/       # comparison_report/, comparison_plots/
    └── run_all.py                  # Automated end-to-end runner
```

## Quick Start

```powershell
python code/train_delay_prediction/run_all.py
```
