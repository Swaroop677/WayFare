"""
Central configuration for WayFare backend and fuel-price adjustment assumptions.

All fuel adjustment constants live here with explicit documentation so they are
easy to audit, adjust, or disable.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"

MODEL_PATH = ARTIFACTS_DIR / "flight_price_model.joblib"
ROUTE_STATS_PATH = ARTIFACTS_DIR / "route_airline_stats.json"
FUEL_CACHE_PATH = ARTIFACTS_DIR / "fuel_cache.json"
ANALYTICS_DATA_PATH = ROOT_DIR / "src" / "data" / "flight_analytics_data.json"

# --- Fuel Price Adjustment Assumptions (NOT empirically validated; dataset has no dates) ---
# Dataset source: EaseMyTrip India domestic flight dataset (Kaggle / Shubham Bathwal),
# collected over 50 days from 2022-02-11 to 2022-03-31.
DATASET_COLLECTION_WINDOW = "2022-02-11 to 2022-03-31"

# Arithmetic mean of daily US Gulf Coast Kerosene-Type Jet Fuel Spot Price (FRED/EIA: DJFUELUSGULF)
# over 2022-02-11 to 2022-03-31 (34 trading days): $3.2358 / gallon.
JET_FUEL_BASELINE_USD_PER_GAL = 3.2358

# Arithmetic mean of daily Brent Crude Oil Spot Price (FRED/EIA: DCOILBRENTEU)
# over 2022-02-11 to 2022-03-31 (35 trading days): $110.9437 / barrel.
BRENT_BASELINE_USD_PER_BBL = 110.9437

# Assumed share of airline operating costs attributable to jet fuel (~30% industry norm).
FUEL_COST_SHARE = 0.30

# Assumed fraction of fuel cost changes passed through to passenger ticket fares (~50%).
PASS_THROUGH = 0.50

# Safety clamp bounds on the multiplicative fuel adjustment factor.
FUEL_FACTOR_MIN = 0.90
FUEL_FACTOR_MAX = 1.15

# Cache TTL for daily fuel price series (12 hours).
FUEL_CACHE_TTL_SECONDS = 12 * 3600

# Dataset price clipping bounds (INR)
MIN_PRICE_INR = 1105.0
MAX_PRICE_INR = 114704.0

# CORS allowed origins (comma-separated in ALLOWED_ORIGINS env var)
DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:4173",
    "http://127.0.0.1:5173",
    "https://wayfare.vercel.app",
]


def get_allowed_origins() -> list[str]:
    raw = os.getenv("ALLOWED_ORIGINS", "").strip()
    if not raw:
        return DEFAULT_ALLOWED_ORIGINS
    return [o.strip() for o in raw.split(",") if o.strip()]
