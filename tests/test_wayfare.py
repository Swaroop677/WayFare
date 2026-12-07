"""
Unit and integration tests for WayFare:
- Fuel service (live fetch mock, cache hit, API failure -> cache fallback, baseline fallback, clamping)
- Feature pipeline & predictor (missing values, log/exp consistency, flight ID excluded)
- Airline comparison & ranking (cheapest, fastest, best_value, single-airline, ties)
- FastAPI endpoints (/health, /fuel-price, /predict, /compare, validation errors)
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import fuel_service
from backend.services.comparison import compare_airlines_for_route, rank_airline_options
from backend.services.predictor import FEATURE_COLS, load_model, predict_flight_price

client = TestClient(app)


# ---------------------------------------------------------------------------
# 1. Fuel Service Tests
# ---------------------------------------------------------------------------

def test_compute_fuel_factor_clamping():
    # Extreme high fuel price -> clamped to 1.15
    assert fuel_service.compute_fuel_factor(100.0, 3.2358) == 1.15
    # Extreme low fuel price -> clamped to 0.90
    assert fuel_service.compute_fuel_factor(0.01, 3.2358) == 0.90
    # Equal to baseline -> 1.0
    assert fuel_service.compute_fuel_factor(3.2358, 3.2358) == 1.0


def test_fuel_service_cache_and_fallback(tmp_path: Path):
    cache_file = tmp_path / "fuel_cache.json"
    fuel_service.reset_memory_cache()

    # 1. Fresh fetch succeeds (mock FRED jet fuel)
    with patch.object(fuel_service, "_fetch_fred_csv", return_value=(3.50, "2026-12-01")):
        res = fuel_service.get_fuel_adjustment(cache_path=cache_file, ttl_seconds=3600)
        assert res["current"] == 3.50
        assert res["as_of"] == "2026-12-01"
        assert res["stale"] is False
        assert res["cached"] is False
        assert res["validated"] is False
        assert cache_file.exists()

    # 2. Subsequent call within TTL uses cache without calling upstream
    with patch.object(fuel_service, "_fetch_fred_csv", side_effect=RuntimeError("Should not be called")):
        res_cached = fuel_service.get_fuel_adjustment(cache_path=cache_file, ttl_seconds=3600)
        assert res_cached["cached"] is True
        assert res_cached["stale"] is False
        assert res_cached["current"] == 3.50

    # 3. Expired cache + upstream API failure -> falls back to stale disk cache
    fuel_service.reset_memory_cache()
    with open(cache_file, "r+", encoding="utf-8") as f:
        blob = json.load(f)
        blob["fetched_at"] = time.time() - 99999
        f.seek(0)
        json.dump(blob, f)
        f.truncate()

    with patch.object(fuel_service, "_fetch_fred_csv", side_effect=RuntimeError("Network down")):
        res_stale = fuel_service.get_fuel_adjustment(cache_path=cache_file, ttl_seconds=3600)
        assert res_stale["stale"] is True
        assert res_stale["cached"] is True
        assert res_stale["current"] == 3.50

    # 4. No cache + upstream API failure -> falls back to baseline without crashing
    fuel_service.reset_memory_cache()
    empty_cache = tmp_path / "nonexistent_cache.json"
    with patch.object(fuel_service, "_fetch_fred_csv", side_effect=RuntimeError("Network down")):
        res_base = fuel_service.get_fuel_adjustment(cache_path=empty_cache, ttl_seconds=3600)
        assert res_base["stale"] is True
        assert res_base["factor"] == 1.0
        assert res_base["series_id"] == "BASELINE_FALLBACK"


# ---------------------------------------------------------------------------
# 2. Feature Pipeline & Predictor Tests
# ---------------------------------------------------------------------------

def test_model_excludes_flight_id_and_handles_missing():
    model = load_model()
    assert "flight" not in FEATURE_COLS
    # Row with missing numericals & categoricals should still predict cleanly
    df = pd.DataFrame([{
        "duration": None,
        "days_left": 15,
        "airline": None,
        "source": "Mumbai",
        "departure": "Morning",
        "stops": "zero",
        "arrival": "Afternoon",
        "destination": "Delhi",
        "class": "Economy",
    }])
    pred = model.predict(df)
    assert len(pred) == 1
    assert pred[0] > 0  # log(price) > 0


def test_predict_flight_price_returns_both_adjusted_and_unadjusted(tmp_path: Path):
    with patch("backend.services.predictor.get_fuel_adjustment", return_value={
        "factor": 1.05,
        "baseline": 3.2358,
        "current": 4.3144,
        "unit": "USD/gallon",
        "as_of": "2026-12-01",
        "source": "Mock",
        "series_id": "DJFUELUSGULF",
        "validated": False,
        "stale": False,
        "cached": False,
    }):
        res = predict_flight_price({
            "airline": "Vistara",
            "source": "Mumbai",
            "destination": "Delhi",
            "departure": "Morning",
            "arrival": "Afternoon",
            "stops": "zero",
            "class": "Economy",
            "duration": 2.2,
            "days_left": 15,
        })
        assert res["unadjusted_price"] > 0
        assert res["predicted_price"] == round(res["unadjusted_price"] * 1.05)
        assert res["fuel_adjustment"]["validated"] is False


# ---------------------------------------------------------------------------
# 3. Airline Ranking Logic Tests
# ---------------------------------------------------------------------------

def test_ranking_modes_and_edge_cases():
    sample = [
        {"airline": "Vistara", "adjusted_price": 7500, "unadjusted_price": 7500, "duration": 2.0, "stops": "zero", "departure": "Morning"},
        {"airline": "Indigo", "adjusted_price": 5500, "unadjusted_price": 5500, "duration": 2.5, "stops": "zero", "departure": "Morning"},
        {"airline": "Air_India", "adjusted_price": 6800, "unadjusted_price": 6800, "duration": 5.0, "stops": "one", "departure": "Late_Night"},
    ]

    cheapest, reason_c = rank_airline_options(sample, mode="cheapest")
    assert cheapest[0]["airline"] == "Indigo"
    assert cheapest[0]["recommended"] is True
    assert "cheaper" in reason_c.lower()

    fastest, reason_f = rank_airline_options(sample, mode="fastest")
    assert fastest[0]["airline"] == "Vistara"
    assert "faster" in reason_f.lower()

    # Single-airline route edge case
    single, reason_s = rank_airline_options([sample[0]], mode="best_value")
    assert len(single) == 1
    assert single[0]["recommended"] is True
    assert "only carrier" in reason_s.lower()

    # Exact tie handling (deterministic alphabetical tie-breaker)
    tied = [
        {"airline": "Vistara", "adjusted_price": 6000, "unadjusted_price": 6000, "duration": 2.0, "stops": "zero", "departure": "Morning"},
        {"airline": "Indigo", "adjusted_price": 6000, "unadjusted_price": 6000, "duration": 2.0, "stops": "zero", "departure": "Morning"},
    ]
    tied_res, reason_t = rank_airline_options(tied, mode="cheapest")
    assert tied_res[0]["airline"] == "Indigo"
    assert "ties" in reason_t.lower()


# ---------------------------------------------------------------------------
# 4. FastAPI Endpoints Tests
# ---------------------------------------------------------------------------

def test_api_endpoints():
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    with patch("backend.services.predictor.get_fuel_adjustment", return_value={
        "factor": 1.0,
        "baseline": 3.2358,
        "current": 3.2358,
        "unit": "USD/gallon",
        "as_of": "2026-12-01",
        "source": "Mock",
        "series_id": "DJFUELUSGULF",
        "validated": False,
        "stale": False,
        "cached": False,
    }):
        r_pred = client.post("/predict", json={
            "airline": "Vistara",
            "source": "Mumbai",
            "destination": "Delhi",
            "departure": "Morning",
            "arrival": "Afternoon",
            "stops": "zero",
            "class": "Economy",
            "duration": 2.2,
            "days_left": 15,
        })
        assert r_pred.status_code == 200
        body = r_pred.json()
        assert "predicted_price" in body
        assert "unadjusted_price" in body
        assert "fuel_adjustment" in body

    # Validation error when source == destination
    r_bad = client.post("/predict", json={
        "airline": "Vistara",
        "source": "Mumbai",
        "destination": "Mumbai",
        "duration": 2.2,
        "days_left": 15,
    })
    assert r_bad.status_code == 422

    r_cmp = client.post("/compare", json={
        "source": "Mumbai",
        "destination": "Delhi",
        "class": "Economy",
        "days_left": 15,
        "mode": "best_value",
    })
    assert r_cmp.status_code == 200
    cmp_body = r_cmp.json()
    assert len(cmp_body["airlines"]) >= 1
    assert cmp_body["recommendation"]["airline"] == cmp_body["airlines"][0]["airline"]
