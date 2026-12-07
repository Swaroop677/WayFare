"""
Model loading and prediction service for WayFare.

Loads the Phase 1 HistGradientBoosting pipeline trained on log(price),
computes unadjusted fare in INR, and applies the unvalidated fuel-price
adjustment factor from `fuel_service.py` so both values are returned.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.config import (
    ANALYTICS_DATA_PATH,
    DATASET_COLLECTION_WINDOW,
    MAX_PRICE_INR,
    MIN_PRICE_INR,
    MODEL_PATH,
    ROUTE_STATS_PATH,
)
from backend.services.fuel_service import get_fuel_adjustment

FEATURE_COLS = ["duration", "days_left", "airline", "source", "departure", "stops", "arrival", "destination", "class"]
MODEL_MAE_INR = 3013.83  # Phase 1 5-fold GroupKFold MAE


@lru_cache(maxsize=1)
def load_model():
    return joblib.load(MODEL_PATH)


@lru_cache(maxsize=1)
def load_analytics_data() -> dict[str, Any]:
    with open(ANALYTICS_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_route_stats() -> dict[str, Any]:
    if not ROUTE_STATS_PATH.exists():
        return {}
    with open(ROUTE_STATS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def predict_batch(rows: list[dict[str, Any]]) -> list[int]:
    """Predict unadjusted fares (INR) for one or more flight parameter dicts."""
    model = load_model()
    df = pd.DataFrame(rows)[FEATURE_COLS]
    log_preds = model.predict(df)
    raw_preds = np.exp(log_preds)
    clipped = np.clip(np.round(raw_preds), MIN_PRICE_INR, MAX_PRICE_INR)
    return [int(v) for v in clipped]


def predict_flight_price(input_data: dict[str, Any]) -> dict[str, Any]:
    """Return unadjusted + fuel-adjusted prediction with context statistics."""
    unadjusted_price = predict_batch([input_data])[0]
    fuel_adj = get_fuel_adjustment()
    factor = float(fuel_adj["factor"])
    adjusted_price = int(
        min(MAX_PRICE_INR, max(MIN_PRICE_INR, round(unadjusted_price * factor)))
    )

    analytics = load_analytics_data()
    meta = analytics["metadata"]
    median_price = float(meta["median_price"])
    avg_price = float(meta["avg_price"])

    diff_from_median = abs(adjusted_price - median_price)
    pct_diff = round((diff_from_median / median_price) * 100) if median_price else 0

    low_range = int(max(MIN_PRICE_INR, adjusted_price - round(MODEL_MAE_INR)))
    high_range = int(min(MAX_PRICE_INR, adjusted_price + round(MODEL_MAE_INR)))

    return {
        "predicted_price": adjusted_price,
        "unadjusted_price": unadjusted_price,
        "low_range": low_range,
        "high_range": high_range,
        "is_below_median": adjusted_price < median_price,
        "diff_from_median": int(round(diff_from_median)),
        "percent_diff_from_median": int(pct_diff),
        "median_price": median_price,
        "avg_price": avg_price,
        "model_name": "HistGradientBoosting (GroupKFold MAE ₹3,014)",
        "fuel_adjustment": fuel_adj,
        "historical_note": (
            f"Model trained on a historical snapshot ({DATASET_COLLECTION_WINDOW}). "
            "Predictions reflect that era's fare levels plus an unvalidated fuel-price estimate."
        ),
        "input": input_data,
    }
