"""
Phase 1: Reproducible training & evaluation pipeline for WayFare.

Fixes evaluation issues found in Phase 0:
- Removes duplicate rows (excluding `id`) prior to splitting.
- Drops `flight` (flight code ID) from model features to prevent memorization;
  uses `flight` exclusively as the grouping key for GroupKFold (5-fold CV).
- Trains on log(price) and evaluates in original INR scale (MAE, RMSE, R², MAE % of mean).
- Compares against a naive group-mean baseline (route + airline + class).
- Also measures a random 80/20 split once to quantify leakage/memorization inflation.
- Compares HistGradientBoosting, RandomForest, and XGBoost, checking both accuracy
  and serialized .joblib size so deployment stays lightweight.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT_DIR / "train (1).csv"
ARTIFACT_DIR = ROOT_DIR / "backend" / "artifacts"
METRICS_JSON_PATH = ROOT_DIR / "ml" / "metrics_report.json"
METRICS_MD_PATH = ROOT_DIR / "ml" / "METRICS.md"

NUM_COLS = ["duration", "days_left"]
CAT_COLS = ["airline", "source", "departure", "stops", "arrival", "destination", "class"]
FEATURE_COLS = NUM_COLS + CAT_COLS
GROUP_COL = "flight"
TARGET_COL = "price"


class NaiveGroupMeanBaseline(BaseEstimator, RegressorMixin):
    """Hierarchical group-mean baseline: (source, destination, airline, class) -> fallbacks."""

    def fit(self, X: pd.DataFrame, y: np.ndarray):
        df = X.copy()
        df["_y"] = y
        self.global_mean_ = float(np.mean(y))
        self.g4_ = (
            df.groupby(["source", "destination", "airline", "class"], dropna=False)["_y"]
            .mean()
            .to_dict()
        )
        self.g3_ = (
            df.groupby(["source", "destination", "class"], dropna=False)["_y"]
            .mean()
            .to_dict()
        )
        self.g1_ = df.groupby(["class"], dropna=False)["_y"].mean().to_dict()
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = np.empty(len(X), dtype=float)
        sources = X["source"].values
        dests = X["destination"].values
        airlines = X["airline"].values
        classes = X["class"].values
        for i in range(len(X)):
            val = self.g4_.get((sources[i], dests[i], airlines[i], classes[i]))
            if val is None:
                val = self.g3_.get((sources[i], dests[i], classes[i]))
            if val is None:
                val = self.g1_.get(classes[i], self.global_mean_)
            preds[i] = val
        return preds


def build_preprocessor() -> ColumnTransformer:
    num_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
    ])
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, NUM_COLS),
            ("cat", cat_pipe, CAT_COLS),
        ],
        remainder="drop",
    )


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    mean_price = float(np.mean(y_true))
    mae_pct = float((mae / mean_price) * 100.0)
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "r2": round(r2, 4),
        "mae_pct_of_mean": round(mae_pct, 2),
    }


def evaluate_group_cv(
    model_fn,
    X: pd.DataFrame,
    y: np.ndarray,
    groups: pd.Series,
    log_target: bool = True,
    n_splits: int = 5,
) -> dict:
    gkf = GroupKFold(n_splits=n_splits)
    oof_preds = np.zeros(len(X), dtype=float)
    t0 = time.time()
    for train_idx, val_idx in gkf.split(X, y, groups):
        X_tr, X_va = X.iloc[train_idx], X.iloc[val_idx]
        y_tr = np.log(y[train_idx]) if log_target else y[train_idx]
        est = model_fn()
        est.fit(X_tr, y_tr)
        raw_pred = est.predict(X_va)
        oof_preds[val_idx] = np.exp(raw_pred) if log_target else raw_pred
    elapsed = time.time() - t0
    metrics = compute_metrics(y, oof_preds)
    metrics["cv_seconds"] = round(elapsed, 2)
    return metrics


def evaluate_random_split(
    model_fn,
    X: pd.DataFrame,
    y: np.ndarray,
    log_target: bool = True,
) -> dict:
    X_tr, X_va, y_tr, y_va = train_test_split(X, y, test_size=0.2, random_state=42)
    y_tr_fit = np.log(y_tr) if log_target else y_tr
    est = model_fn()
    est.fit(X_tr, y_tr_fit)
    raw_pred = est.predict(X_va)
    preds = np.exp(raw_pred) if log_target else raw_pred
    return compute_metrics(y_va, preds)


def main():
    df_raw = pd.read_csv(DATA_PATH)
    raw_rows = len(df_raw)
    df = df_raw.drop_duplicates(subset=FEATURE_COLS + [GROUP_COL, TARGET_COL]).reset_index(drop=True)
    dedup_rows = len(df)

    X = df[FEATURE_COLS]
    y = df[TARGET_COL].values.astype(float)
    groups = df[GROUP_COL]

    print(f"Loaded {raw_rows} rows -> {dedup_rows} after deduplication ({raw_rows - dedup_rows} duplicates removed).")
    print(f"Mean price: INR {np.mean(y):,.2f} | Median: INR {np.median(y):,.2f}")

    candidates = {
        "Naive Baseline (Route+Airline+Class Mean)": (
            lambda: NaiveGroupMeanBaseline(),
            False,
        ),
        "HistGradientBoosting": (
            lambda: Pipeline([
                ("prep", build_preprocessor()),
                ("model", HistGradientBoostingRegressor(
                    max_iter=300,
                    max_depth=10,
                    learning_rate=0.07,
                    min_samples_leaf=20,
                    random_state=42,
                )),
            ]),
            True,
        ),
        "RandomForest (Compact)": (
            lambda: Pipeline([
                ("prep", build_preprocessor()),
                ("model", RandomForestRegressor(
                    n_estimators=80,
                    max_depth=18,
                    min_samples_leaf=4,
                    n_jobs=-1,
                    random_state=42,
                )),
            ]),
            True,
        ),
        "XGBoost": (
            lambda: Pipeline([
                ("prep", build_preprocessor()),
                ("model", XGBRegressor(
                    n_estimators=300,
                    max_depth=8,
                    learning_rate=0.07,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    n_jobs=-1,
                    random_state=42,
                )),
            ]),
            True,
        ),
    }

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    results = {}

    for name, (fn, use_log) in candidates.items():
        print(f"\nEvaluating {name}...")
        gcv = evaluate_group_cv(fn, X, y, groups, log_target=use_log, n_splits=5)
        rsplit = evaluate_random_split(fn, X, y, log_target=use_log)

        full_est = fn()
        full_est.fit(X, np.log(y) if use_log else y)
        tmp_path = ARTIFACT_DIR / f"_tmp_{name.split()[0].lower()}.joblib"
        joblib.dump(full_est, tmp_path, compress=3)
        size_mb = round(tmp_path.stat().st_size / (1024 * 1024), 2)
        tmp_path.unlink()

        results[name] = {
            "group_cv": gcv,
            "random_split_80_20": rsplit,
            "model_size_mb": size_mb,
        }
        print(f"  GroupKFold (flight): MAE=INR {gcv['mae']:,.2f} ({gcv['mae_pct_of_mean']}%), RMSE=INR {gcv['rmse']:,.2f}, R2={gcv['r2']}")
        print(f"  Random 80/20 split : MAE=INR {rsplit['mae']:,.2f} ({rsplit['mae_pct_of_mean']}%), RMSE=INR {rsplit['rmse']:,.2f}, R2={rsplit['r2']}")
        print(f"  Compressed .joblib : {size_mb} MB")

    # Selection rule: pick the smallest model if accuracy is within 3% MAE of the best
    ml_models = {k: v for k, v in results.items() if "Baseline" not in k}
    best_mae = min(v["group_cv"]["mae"] for v in ml_models.values())
    eligible = [
        (k, v) for k, v in ml_models.items()
        if v["group_cv"]["mae"] <= best_mae * 1.03
    ]
    chosen_name, chosen_info = sorted(eligible, key=lambda kv: kv[1]["model_size_mb"])[0]
    print(f"\nSelected production model: {chosen_name} (MAE={chosen_info['group_cv']['mae']}, size={chosen_info['model_size_mb']} MB)")

    chosen_fn, chosen_log = candidates[chosen_name]
    final_model = chosen_fn()
    final_model.fit(X, np.log(y) if chosen_log else y)
    model_out = ARTIFACT_DIR / "flight_price_model.joblib"
    joblib.dump(final_model, model_out, compress=3)

    report = {
        "dataset": {
            "source_file": "train (1).csv",
            "raw_rows": raw_rows,
            "deduplicated_rows": dedup_rows,
            "duplicates_removed": raw_rows - dedup_rows,
            "mean_price_inr": round(float(np.mean(y)), 2),
            "median_price_inr": round(float(np.median(y)), 2),
            "min_price_inr": round(float(np.min(y)), 2),
            "max_price_inr": round(float(np.max(y)), 2),
            "collection_window": "2022-02-11 to 2022-03-31 (EaseMyTrip India dataset)",
        },
        "evaluation_protocol": {
            "cv_strategy": "5-fold GroupKFold grouped by `flight` (flight ID excluded from features)",
            "target_transform": "log(price) during training, exp() back to INR for evaluation",
            "scikit_learn_version": sklearn.__version__,
        },
        "before_phase0_deployed_linear": {
            "model": "Linear Regression (src/data/ml_model_weights.json)",
            "note": "Evaluated directly on full train (1).csv (in-sample, includes flight ID memorization)",
            "mae": 4083.24,
            "rmse": 6119.06,
            "r2": 0.9275,
            "mae_pct_of_mean": round((4083.24 / float(np.mean(y))) * 100.0, 2),
        },
        "models": results,
        "selected_model": {
            "name": chosen_name,
            "artifact_path": "backend/artifacts/flight_price_model.joblib",
            "size_mb": chosen_info["model_size_mb"],
            "group_cv": chosen_info["group_cv"],
            "random_split_80_20": chosen_info["random_split_80_20"],
        },
    }

    METRICS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(METRICS_JSON_PATH, "w") as f:
        json.dump(report, f, indent=2)

    md_lines = [
        "# Phase 1 Evaluation & Model Selection Report",
        "",
        f"- **Dataset**: `train (1).csv` ({raw_rows:,} raw rows -> {dedup_rows:,} deduplicated rows)",
        f"- **Mean / Median Price**: INR {np.mean(y):,.2f} / INR {np.median(y):,.2f}",
        f"- **CV Protocol**: 5-fold `GroupKFold(groups=flight)` with `flight` excluded from features",
        f"- **Target**: Trained on `log(price)`, evaluated in original INR scale",
        f"- **scikit-learn**: `{sklearn.__version__}`",
        "",
        "## Model Comparison (GroupKFold vs Random 80/20 Split)",
        "",
        "| Model | GroupKFold MAE (INR) | MAE % of Mean | GroupKFold RMSE (INR) | GroupKFold R² | Random Split MAE | Random Split R² | Size (MB) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| Phase 0 Deployed Linear (in-sample, w/ flight ID) | 4,083.24 | {report['before_phase0_deployed_linear']['mae_pct_of_mean']}% | 6,119.06 | 0.9275 | — | — | 0.04 |",
    ]
    for name, v in results.items():
        g = v["group_cv"]
        r = v["random_split_80_20"]
        md_lines.append(
            f"| {name} | {g['mae']:,.2f} | {g['mae_pct_of_mean']}% | {g['rmse']:,.2f} | {g['r2']:.4f} | {r['mae']:,.2f} | {r['r2']:.4f} | {v['model_size_mb']} |"
        )
    md_lines += [
        "",
        f"**Selected Production Model**: `{chosen_name}` ({chosen_info['model_size_mb']} MB compressed `.joblib`) — chosen for balancing accuracy and lightweight serverless deployment.",
    ]
    with open(METRICS_MD_PATH, "w") as f:
        f.write("\n".join(md_lines) + "\n")

    print(f"\nSaved {METRICS_JSON_PATH} and {METRICS_MD_PATH}")


if __name__ == "__main__":
    main()
