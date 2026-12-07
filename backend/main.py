"""
FastAPI backend for WayFare flight price prediction, fuel adjustment, and airline comparison.
"""

from __future__ import annotations

from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

from backend.config import get_allowed_origins
from backend.services.comparison import compare_airlines_for_route
from backend.services.fuel_service import get_fuel_adjustment
from backend.services.predictor import load_model, predict_flight_price

load_dotenv()

VALID_CITIES = {"Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad"}
VALID_AIRLINES = {"Vistara", "Air_India", "Indigo", "AirAsia", "GO_FIRST", "SpiceJet"}
VALID_STOPS = {"zero", "one", "two_or_more"}
VALID_CLASSES = {"Economy", "Business"}
VALID_SLOTS = {"Early_Morning", "Morning", "Afternoon", "Evening", "Night", "Late_Night"}


class PredictRequest(BaseModel):
    airline: str
    source: str
    destination: str
    departure: str = "Morning"
    arrival: str = "Afternoon"
    stops: str = "zero"
    flight_class: str = Field(alias="class", default="Economy")
    duration: float = Field(gt=0.0, le=60.0)
    days_left: int = Field(ge=1, le=60)

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def validate_fields(self):
        if self.source not in VALID_CITIES:
            raise ValueError(f"Unsupported source city: {self.source}")
        if self.destination not in VALID_CITIES:
            raise ValueError(f"Unsupported destination city: {self.destination}")
        if self.source == self.destination:
            raise ValueError("Source and destination cannot be the same city.")
        if self.airline not in VALID_AIRLINES:
            raise ValueError(f"Unsupported airline: {self.airline}")
        if self.stops not in VALID_STOPS:
            raise ValueError(f"Unsupported stops value: {self.stops}")
        if self.flight_class not in VALID_CLASSES:
            raise ValueError(f"Unsupported class: {self.flight_class}")
        if self.departure not in VALID_SLOTS or self.arrival not in VALID_SLOTS:
            raise ValueError("Unsupported departure or arrival time slot.")
        return self


class WeightsInput(BaseModel):
    price: float = Field(ge=0.0, le=1.0, default=0.50)
    duration: float = Field(ge=0.0, le=1.0, default=0.25)
    stops: float = Field(ge=0.0, le=1.0, default=0.15)
    departure: float = Field(ge=0.0, le=1.0, default=0.10)


class CompareRequest(BaseModel):
    source: str
    destination: str
    flight_class: str = Field(alias="class", default="Economy")
    days_left: int = Field(ge=1, le=60, default=15)
    departure: str = "Morning"
    arrival: str = "Afternoon"
    stops: str | None = None
    duration: float | None = Field(default=None, gt=0.0, le=60.0)
    mode: Literal["cheapest", "fastest", "best_value"] = "best_value"
    weights: WeightsInput | None = None

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def validate_route(self):
        if self.source not in VALID_CITIES or self.destination not in VALID_CITIES:
            raise ValueError("Unsupported source or destination city.")
        if self.source == self.destination:
            raise ValueError("Source and destination cannot be the same city.")
        if self.flight_class not in VALID_CLASSES:
            raise ValueError(f"Unsupported class: {self.flight_class}")
        if self.stops is not None and self.stops not in VALID_STOPS:
            raise ValueError(f"Unsupported stops value: {self.stops}")
        if self.departure not in VALID_SLOTS or self.arrival not in VALID_SLOTS:
            raise ValueError("Unsupported departure or arrival time slot.")
        return self


app = FastAPI(
    title="WayFare Flight Price API",
    version="2.0.0",
    description="Flight fare prediction, live fuel-price adjustment, and airline comparison API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.on_event("startup")
def warm_up():
    load_model()


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": load_model() is not None}


@app.get("/fuel-price")
def fuel_price():
    return get_fuel_adjustment()


@app.post("/predict")
def predict(req: PredictRequest):
    try:
        payload = {
            "airline": req.airline,
            "source": req.source,
            "destination": req.destination,
            "departure": req.departure,
            "arrival": req.arrival,
            "stops": req.stops,
            "class": req.flight_class,
            "duration": req.duration,
            "days_left": req.days_left,
        }
        return predict_flight_price(payload)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction error: {exc}") from exc


@app.post("/compare")
def compare(req: CompareRequest):
    try:
        weights_dict = req.weights.model_dump() if req.weights is not None else None
        return compare_airlines_for_route(
            source=req.source,
            destination=req.destination,
            flight_class=req.flight_class,
            days_left=req.days_left,
            departure=req.departure,
            arrival=req.arrival,
            stops=req.stops,
            duration=req.duration,
            mode=req.mode,
            weights=weights_dict,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Comparison error: {exc}") from exc
