"""
Airline comparison and transparent ranking service for WayFare.

Ranks all airlines operating a given route using ONLY features present in the
dataset: predicted price, duration, number of stops, and departure time
convenience. No invented ratings, punctuality, or external reviews.
"""

from __future__ import annotations

from typing import Any, Literal

from backend.services.fuel_service import get_fuel_adjustment
from backend.services.predictor import (
    load_analytics_data,
    load_route_stats,
    predict_batch,
)
from backend.config import DATASET_COLLECTION_WINDOW, MAX_PRICE_INR, MIN_PRICE_INR

RankingMode = Literal["cheapest", "fastest", "best_value"]

# Transparent stops penalty (0 = best, 2 = worst)
STOPS_PENALTY = {
    "zero": 0.0,
    "one": 1.0,
    "two_or_more": 2.0,
}

# Transparent departure time convenience score (higher = more convenient daytime slot)
DEPARTURE_CONVENIENCE = {
    "Morning": 1.0,
    "Afternoon": 0.9,
    "Evening": 0.85,
    "Early_Morning": 0.65,
    "Night": 0.55,
    "Late_Night": 0.3,
}


def _min_max_norm(values: list[float], invert: bool = False) -> list[float]:
    """Normalize values to [0, 1]. If all equal, return 1.0 for every item."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [1.0 for _ in values]
    if invert:
        return [(hi - v) / (hi - lo) for v in values]
    return [(v - lo) / (hi - lo) for v in values]


def _format_duration_diff(hours_diff: float) -> str:
    mins = int(round(abs(hours_diff) * 60))
    if mins < 60:
        return f"{mins} min"
    hrs, rem = divmod(mins, 60)
    return f"{hrs}h {rem}m" if rem else f"{hrs}h"


def rank_airline_options(
    options: list[dict[str, Any]],
    mode: RankingMode = "best_value",
    weights: dict[str, float] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """
    Score and rank airline options deterministically, returning (ranked_list, reason).
    Handles empty lists, single-airline routes, and exact ties cleanly.
    """
    if not options:
        return [], "No airlines found for this route in the dataset."

    w = weights or {
        "price": 0.50,
        "duration": 0.25,
        "stops": 0.15,
        "departure": 0.10,
    }
    w_sum = sum(max(0.0, float(v)) for v in w.values()) or 1.0
    wn = {k: max(0.0, float(v)) / w_sum for k, v in w.items()}

    prices = [float(o["adjusted_price"]) for o in options]
    durations = [float(o["duration"]) for o in options]
    stops_vals = [STOPS_PENALTY.get(o["stops"], 1.0) for o in options]
    dep_vals = [DEPARTURE_CONVENIENCE.get(o["departure"], 0.7) for o in options]

    p_scores = _min_max_norm(prices, invert=True)
    d_scores = _min_max_norm(durations, invert=True)
    s_scores = _min_max_norm(stops_vals, invert=True)
    dep_scores = _min_max_norm(dep_vals, invert=False)

    scored: list[dict[str, Any]] = []
    for i, opt in enumerate(options):
        if mode == "cheapest":
            score = p_scores[i]
        elif mode == "fastest":
            score = d_scores[i]
        else:
            score = (
                wn["price"] * p_scores[i]
                + wn["duration"] * d_scores[i]
                + wn["stops"] * s_scores[i]
                + wn["departure"] * dep_scores[i]
            )
        item = {
            **opt,
            "score": round(score * 100, 1),
            "score_breakdown": {
                "price_score": round(p_scores[i] * 100, 1),
                "duration_score": round(d_scores[i] * 100, 1),
                "stops_score": round(s_scores[i] * 100, 1),
                "departure_score": round(dep_scores[i] * 100, 1),
            },
        }
        scored.append(item)

    if mode == "cheapest":
        scored.sort(key=lambda x: (x["adjusted_price"], x["duration"], x["airline"]))
    elif mode == "fastest":
        scored.sort(key=lambda x: (x["duration"], x["adjusted_price"], x["airline"]))
    else:
        scored.sort(key=lambda x: (-x["score"], x["adjusted_price"], x["duration"], x["airline"]))

    for idx, item in enumerate(scored):
        item["rank"] = idx + 1
        item["recommended"] = idx == 0

    best = scored[0]
    best_name = best["airline"].replace("_", " ")

    if len(scored) == 1:
        reason = f"{best_name} is the only carrier operating this route in the dataset."
        return scored, reason

    runner_up = scored[1]
    runner_name = runner_up["airline"].replace("_", " ")
    price_diff = runner_up["adjusted_price"] - best["adjusted_price"]
    dur_diff = best["duration"] - runner_up["duration"]

    if mode == "cheapest":
        if price_diff == 0:
            reason = f"{best_name} ties {runner_name} on lowest estimated fare (₹{best['adjusted_price']:,}) with {best['duration']}h flight duration."
        elif dur_diff > 0.05:
            reason = f"{best_name} is ₹{price_diff:,} cheaper than {runner_name} with {_format_duration_diff(dur_diff)} longer duration."
        else:
            reason = f"{best_name} is ₹{price_diff:,} cheaper than {runner_name} and at least as fast."
    elif mode == "fastest":
        if abs(dur_diff) < 0.05:
            reason = f"{best_name} ties {runner_name} on fastest duration ({best['duration']}h) at ₹{best['adjusted_price']:,}."
        else:
            saved = _format_duration_diff(dur_diff)
            if price_diff >= 0:
                reason = f"{best_name} is {saved} faster than {runner_name} and ₹{price_diff:,} cheaper."
            else:
                reason = f"{best_name} is {saved} faster than {runner_name} (₹{abs(price_diff):,} more)."
    else:
        if best["score"] == runner_up["score"]:
            reason = f"{best_name} ties {runner_name} on Best Value score ({best['score']}/100) and wins the price/duration tie-breaker."
        elif price_diff > 0 and dur_diff > 0.05:
            reason = f"{best_name} is ₹{price_diff:,} cheaper than {runner_name} with only {_format_duration_diff(dur_diff)} longer duration."
        elif price_diff > 0:
            reason = f"{best_name} leads Best Value ({best['score']}/100): ₹{price_diff:,} cheaper than {runner_name} at {best['duration']}h."
        else:
            reason = f"{best_name} leads Best Value ({best['score']}/100) by balancing ₹{best['adjusted_price']:,} fare, {best['duration']}h duration, and {best['stops']} stops."

    return scored, reason


def compare_airlines_for_route(
    source: str,
    destination: str,
    flight_class: str = "Economy",
    days_left: int = 15,
    departure: str = "Morning",
    arrival: str = "Afternoon",
    stops: str | None = None,
    duration: float | None = None,
    mode: RankingMode = "best_value",
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Predict fares for every airline available on source -> destination and rank them."""
    analytics = load_analytics_data()
    route_key_ui = f"{source} -> {destination}"
    route_key_stats = f"{source}->{destination}"

    airlines = analytics["categorical_options"]["route_airlines"].get(route_key_ui)
    if not airlines:
        airlines = analytics["categorical_options"]["airlines"]

    route_stats = load_route_stats().get(route_key_stats, {})
    fuel_adj = get_fuel_adjustment()
    factor = float(fuel_adj["factor"])

    rows_to_predict: list[dict[str, Any]] = []
    meta_per_row: list[dict[str, Any]] = []

    for air in airlines:
        air_stat = route_stats.get(air, {})
        eff_duration = float(duration) if duration is not None else float(air_stat.get("median_duration", 2.5))
        eff_stops = stops if stops is not None else str(air_stat.get("typical_stops", "one"))
        rows_to_predict.append({
            "airline": air,
            "source": source,
            "destination": destination,
            "departure": departure,
            "arrival": arrival,
            "stops": eff_stops,
            "class": flight_class,
            "duration": eff_duration,
            "days_left": int(days_left),
        })
        meta_per_row.append({
            "airline": air,
            "duration": round(eff_duration, 2),
            "stops": eff_stops,
            "departure": departure,
            "arrival": arrival,
            "sample_count": int(air_stat.get("sample_count", 0)),
        })

    unadjusted_prices = predict_batch(rows_to_predict)
    options: list[dict[str, Any]] = []
    for meta, unadj in zip(meta_per_row, unadjusted_prices):
        adj = int(min(MAX_PRICE_INR, max(MIN_PRICE_INR, round(unadj * factor))))
        options.append({
            **meta,
            "unadjusted_price": unadj,
            "adjusted_price": adj,
        })

    ranked, reason = rank_airline_options(options, mode=mode, weights=weights)

    return {
        "route": f"{source} -> {destination}",
        "class": flight_class,
        "days_left": days_left,
        "mode": mode,
        "recommendation": {
            "airline": ranked[0]["airline"] if ranked else None,
            "reason": reason,
        },
        "airlines": ranked,
        "fuel_adjustment": fuel_adj,
        "historical_note": (
            f"Estimates reflect {DATASET_COLLECTION_WINDOW} dataset fare levels plus an unvalidated fuel adjustment."
        ),
    }
