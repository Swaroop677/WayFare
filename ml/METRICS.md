# Phase 1 Evaluation & Model Selection Report

- **Dataset**: `train (1).csv` (40,000 raw rows -> 39,750 deduplicated rows)
- **Mean / Median Price**: INR 20,752.44 / INR 7,352.00
- **CV Protocol**: 5-fold `GroupKFold(groups=flight)` with `flight` excluded from features
- **Target**: Trained on `log(price)`, evaluated in original INR scale
- **scikit-learn**: `1.7.2`

## Model Comparison (GroupKFold vs Random 80/20 Split)

| Model | GroupKFold MAE (INR) | MAE % of Mean | GroupKFold RMSE (INR) | GroupKFold R² | Random Split MAE | Random Split R² | Size (MB) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 0 Deployed Linear (in-sample, w/ flight ID) | 4,083.24 | 19.68% | 6,119.06 | 0.9275 | — | — | 0.04 |
| Naive Baseline (Route+Airline+Class Mean) | 4,434.80 | 21.37% | 7,169.39 | 0.9004 | 4,335.42 | 0.9019 | 0.0 |
| HistGradientBoosting | 3,013.83 | 14.52% | 5,248.66 | 0.9466 | 2,710.95 | 0.9555 | 0.41 |
| RandomForest (Compact) | 2,999.17 | 14.45% | 5,368.57 | 0.9441 | 2,348.90 | 0.9642 | 10.15 |
| XGBoost | 3,034.72 | 14.62% | 5,364.83 | 0.9442 | 2,291.28 | 0.9670 | 1.38 |

**Selected Production Model**: `HistGradientBoosting` (0.41 MB compressed `.joblib`) — chosen for balancing accuracy and lightweight serverless deployment.
