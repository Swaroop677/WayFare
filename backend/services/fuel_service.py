"""
Fuel price service for WayFare.

Primary source: US Gulf Coast Kerosene-Type Jet Fuel Spot Price (EIA API v2 if
`EIA_API_KEY` is set, otherwise FRED public CSV `DJFUELUSGULF`).
Fallback source: Brent Crude Oil Spot Price (`DCOILBRENTEU` via FRED public CSV).
Resilience: Caches daily observations in memory and on disk for 12 hours. If all
upstream APIs fail, falls back to the last cached value (marked `stale: true`),
or to the dataset-era baseline (factor = 1.0, `stale: true`) so the app never crashes.
"""

from __future__ import annotations

import csv
import io
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

from backend.config import (
    BRENT_BASELINE_USD_PER_BBL,
    DATASET_COLLECTION_WINDOW,
    FUEL_CACHE_PATH,
    FUEL_CACHE_TTL_SECONDS,
    FUEL_COST_SHARE,
    FUEL_FACTOR_MAX,
    FUEL_FACTOR_MIN,
    JET_FUEL_BASELINE_USD_PER_GAL,
    PASS_THROUGH,
)

_MEMORY_CACHE: dict[str, Any] | None = None
_MEMORY_CACHE_TS: float = 0.0


def compute_fuel_factor(current_price: float, baseline_price: float) -> float:
    """Compute clamped multiplicative fare adjustment factor from fuel ratio."""
    if baseline_price <= 0:
        return 1.0
    raw_factor = 1.0 + FUEL_COST_SHARE * PASS_THROUGH * (current_price / baseline_price - 1.0)
    clamped = max(FUEL_FACTOR_MIN, min(FUEL_FACTOR_MAX, raw_factor))
    return round(clamped, 4)


def _build_payload(
    current: float,
    baseline: float,
    unit: str,
    as_of: str,
    source: str,
    series_id: str,
    stale: bool = False,
    cached: bool = False,
) -> dict[str, Any]:
    factor = compute_fuel_factor(current, baseline)
    return {
        "factor": factor,
        "baseline": round(baseline, 4),
        "current": round(current, 4),
        "unit": unit,
        "as_of": as_of,
        "source": source,
        "series_id": series_id,
        "validated": False,
        "stale": stale,
        "cached": cached,
        "assumptions": {
            "fuel_cost_share": FUEL_COST_SHARE,
            "pass_through": PASS_THROUGH,
            "clamp_range": [FUEL_FACTOR_MIN, FUEL_FACTOR_MAX],
            "baseline_window": DATASET_COLLECTION_WINDOW,
        },
    }


def _fetch_eia_jet_fuel(api_key: str, timeout: float = 8.0) -> tuple[float, str] | None:
    """Fetch latest US Gulf Coast kerosene-type jet fuel from EIA API v2."""
    url = "https://api.eia.gov/v2/petroleum/pri/spt/data/"
    params = {
        "api_key": api_key,
        "frequency": "daily",
        "data[0]": "value",
        "facets[series][]": "EER_EPJK_PF4_RGC_DPG",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 1,
    }
    resp = httpx.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    rows = resp.json().get("response", {}).get("data", [])
    if not rows:
        return None
    val = float(rows[0]["value"])
    period = str(rows[0]["period"])
    return val, period


def _fetch_fred_csv(series_id: str, timeout: float = 8.0) -> tuple[float, str] | None:
    """Fetch latest non-missing observation from FRED's public CSV endpoint."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    resp = httpx.get(url, timeout=timeout)
    resp.raise_for_status()
    reader = csv.reader(io.StringIO(resp.text))
    next(reader, None)  # skip header
    latest_date, latest_val = None, None
    for row in reader:
        if len(row) >= 2 and row[1] not in ("", "."):
            try:
                latest_val = float(row[1])
                latest_date = row[0]
            except ValueError:
                continue
    if latest_val is None or latest_date is None:
        return None
    return latest_val, latest_date


def _read_disk_cache(cache_path: Path) -> tuple[dict[str, Any], float] | None:
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            blob = json.load(f)
        return blob["payload"], float(blob["fetched_at"])
    except Exception:
        return None


def _write_disk_cache(cache_path: Path, payload: dict[str, Any], fetched_at: float) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump({"fetched_at": fetched_at, "payload": payload}, f, indent=2)
    except Exception:
        pass


def reset_memory_cache() -> None:
    """Helper for unit tests."""
    global _MEMORY_CACHE, _MEMORY_CACHE_TS
    _MEMORY_CACHE = None
    _MEMORY_CACHE_TS = 0.0


def get_fuel_adjustment(
    cache_path: Path = FUEL_CACHE_PATH,
    ttl_seconds: int = FUEL_CACHE_TTL_SECONDS,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """
    Return the current fuel adjustment payload, using memory/disk cache and
    graceful fallbacks if upstream APIs are unavailable.
    """
    global _MEMORY_CACHE, _MEMORY_CACHE_TS
    now = time.time()

    # 1. Check fresh memory cache
    if not force_refresh and _MEMORY_CACHE is not None and (now - _MEMORY_CACHE_TS) < ttl_seconds:
        return {**_MEMORY_CACHE, "cached": True}

    # 2. Check fresh disk cache
    disk = _read_disk_cache(cache_path)
    if not force_refresh and disk is not None:
        disk_payload, disk_ts = disk
        if (now - disk_ts) < ttl_seconds:
            _MEMORY_CACHE = disk_payload
            _MEMORY_CACHE_TS = disk_ts
            return {**disk_payload, "cached": True}

    # 3. Fetch from upstream (EIA Jet Fuel -> FRED Jet Fuel -> FRED Brent Crude)
    eia_key = os.getenv("EIA_API_KEY", "").strip()
    if eia_key:
        try:
            res = _fetch_eia_jet_fuel(eia_key)
            if res is not None:
                val, as_of = res
                payload = _build_payload(
                    current=val,
                    baseline=JET_FUEL_BASELINE_USD_PER_GAL,
                    unit="USD/gallon",
                    as_of=as_of,
                    source="EIA US Gulf Coast Jet Fuel (EER_EPJK_PF4_RGC_DPG)",
                    series_id="EER_EPJK_PF4_RGC_DPG",
                )
                _MEMORY_CACHE, _MEMORY_CACHE_TS = payload, now
                _write_disk_cache(cache_path, payload, now)
                return payload
        except Exception:
            pass

    try:
        res = _fetch_fred_csv("DJFUELUSGULF")
        if res is not None:
            val, as_of = res
            payload = _build_payload(
                current=val,
                baseline=JET_FUEL_BASELINE_USD_PER_GAL,
                unit="USD/gallon",
                as_of=as_of,
                source="FRED/EIA US Gulf Coast Jet Fuel (DJFUELUSGULF)",
                series_id="DJFUELUSGULF",
            )
            _MEMORY_CACHE, _MEMORY_CACHE_TS = payload, now
            _write_disk_cache(cache_path, payload, now)
            return payload
    except Exception:
        pass

    try:
        res = _fetch_fred_csv("DCOILBRENTEU")
        if res is not None:
            val, as_of = res
            payload = _build_payload(
                current=val,
                baseline=BRENT_BASELINE_USD_PER_BBL,
                unit="USD/barrel",
                as_of=as_of,
                source="FRED/EIA Brent Crude Oil Fallback (DCOILBRENTEU)",
                series_id="DCOILBRENTEU",
            )
            _MEMORY_CACHE, _MEMORY_CACHE_TS = payload, now
            _write_disk_cache(cache_path, payload, now)
            return payload
    except Exception:
        pass

    # 4. Upstream failed: fall back to expired memory/disk cache if available
    if _MEMORY_CACHE is not None:
        return {**_MEMORY_CACHE, "stale": True, "cached": True}
    if disk is not None:
        disk_payload, _ = disk
        return {**disk_payload, "stale": True, "cached": True}

    # 5. Last resort: neutral baseline fallback so the app never breaks
    return _build_payload(
        current=JET_FUEL_BASELINE_USD_PER_GAL,
        baseline=JET_FUEL_BASELINE_USD_PER_GAL,
        unit="USD/gallon",
        as_of="2022-03-31",
        source="Dataset Era Baseline Fallback (API Unavailable)",
        series_id="BASELINE_FALLBACK",
        stale=True,
        cached=False,
    )
