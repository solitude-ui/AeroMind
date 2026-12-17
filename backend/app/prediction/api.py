"""
api.py - FastAPI service for AeroMind delay prediction.

Run locally:   uvicorn api:app --port 8001 --reload
Model files:   ./artifacts/delay_model.joblib and ./artifacts/model_metadata.json
               (override the folder with the DELAY_MODEL_DIR environment variable)

Endpoints
  POST /api/prediction/delay         one flight
  POST /api/prediction/delay/batch   up to 50 flights (enrich flight-search results in one call)
  GET  /api/prediction/model-info    model version, metrics, limitations
  GET  /health

To mount inside the shared AeroMind backend, copy `router` and its schemas, then:
  app.include_router(router)
"""
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, Field

from .delay_predictor import DelayPredictor

log = logging.getLogger("aeromind.prediction")
DEFAULT_DIR = Path(__file__).parent / "artifacts"


@lru_cache(maxsize=1)
def get_predictor() -> DelayPredictor:
    model_dir = Path(os.getenv("DELAY_MODEL_DIR", str(DEFAULT_DIR)))
    if not (model_dir / "delay_model.joblib").exists():
        raise FileNotFoundError(f"Model files not found in {model_dir}")
    return DelayPredictor(model_dir)


def _predictor_or_503() -> DelayPredictor:
    try:
        return get_predictor()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


# ------------------------------ schemas ------------------------------
class DelayRequest(BaseModel):
    airline: str = Field(..., min_length=1, max_length=60, description="Airline name or IATA code, e.g. 'IndiGo' or '6E'")
    origin: str = Field(..., min_length=2, max_length=4, description="Origin airport code, e.g. 'DEL'")
    destination: str = Field(..., min_length=2, max_length=4, description="Destination airport code, e.g. 'BLR'")
    departure_datetime: datetime = Field(..., description="Scheduled local departure time, ISO 8601")
    flight_id: Optional[str] = Field(None, description="Optional ID (e.g. a flight-offer ID), echoed back")

    model_config = {"json_schema_extra": {"example": {
        "airline": "IndiGo", "origin": "DEL", "destination": "BLR",
        "departure_datetime": "2026-12-05T18:30:00", "flight_id": "offer-1"}}}


class BatchRequest(BaseModel):
    flights: List[DelayRequest] = Field(..., min_length=1, max_length=50)


class Factor(BaseModel):
    factor: str
    effect: str
    impact_pct_points: float


class Fallbacks(BaseModel):
    used: bool
    unknown_airline: bool
    unknown_origin: bool
    unknown_destination: bool
    unknown_route: bool
    route_flights_seen: int
    notes: List[str]


class DelayResponse(BaseModel):
    flight_id: Optional[str]
    input: dict
    delay_probability: float
    delay_percent: float
    base_rate_percent: float
    vs_average_pp: float
    predicted_delayed: bool
    risk_tier: str
    top_factors: List[Factor]
    fallbacks: Fallbacks
    estimator: str
    estimator_version: str
    disclaimer: str
    latency_ms: float


class BatchResponse(BaseModel):
    predictions: List[DelayResponse]
    average_delay_percent: Optional[float] = None


# ----------------------------- endpoints -----------------------------
router = APIRouter(prefix="/api/prediction", tags=["prediction"])


def _run(req: DelayRequest, predictor: DelayPredictor) -> dict:
    try:
        return predictor.predict(req.airline, req.origin, req.destination,
                                 departure_datetime=req.departure_datetime, flight_id=req.flight_id)
    except ValueError as exc:          # e.g. origin == destination
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/delay", response_model=DelayResponse)
def predict_delay(req: DelayRequest):
    return _run(req, _predictor_or_503())


@router.post("/delay/batch", response_model=BatchResponse)
def predict_delay_batch(req: BatchRequest):
    predictor = _predictor_or_503()
    predictions = [_run(r, predictor) for r in req.flights]
    probs = [p["delay_probability"] for p in predictions]
    average = sum(probs) / len(probs)
    spread = (sum((x - average) ** 2 for x in probs) / len(probs)) ** 0.5
    use_batch = len(probs) > 1 and spread > 0
    for p in predictions:
        p["risk_tier"] = predictor.tier_for(
            p["delay_probability"],
            average if use_batch else None,
            spread if use_batch else None,
        )
    return {
        "predictions": predictions,
        "average_delay_percent": round(average * 100, 1),
    }


@router.get("/model-info")
def model_info():
    return _predictor_or_503().model_info()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        get_predictor()                 # load once at startup
        log.info("Delay model loaded")
    except FileNotFoundError as exc:
        log.error("%s - prediction endpoints will return 503", exc)
    yield


app = FastAPI(title="AeroMind Delay Prediction Service", version="2.0.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    try:
        get_predictor()
        return {"status": "ok", "model_loaded": True}
    except FileNotFoundError:
        return {"status": "degraded", "model_loaded": False}
