from fastapi import FastAPI, Query
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from .flight_services.travelport.client import fetch_flight_status, search_flights_api


# Member 2: Import chat router
from .routes.chat import router as chat_router
from .routes.booking import router as booking_router

# Prediction router
from .prediction.api import router as prediction_router


# Create the main FastAPI application
app = FastAPI(
    title="AeroMind API",
    description="AI-powered Flight Chatbot Backend",
    version="1.0.0"
)


# Root welcome endpoint
@app.get("/")
def home():
    return {"message": "Welcome to AeroMind Flight Chatbot API"}


# Member 2: Register LangGraph chat endpoint
app.include_router(
    chat_router,
    prefix='/api',
    tags=['Chat']
)

# Booking + flight verification + mock QR payment endpoints
app.include_router(
    booking_router,
    prefix='/api',
    tags=['Booking']
)

# Prediction endpoints (router already has the /api/prediction prefix)
app.include_router(
    prediction_router,
    tags=['Prediction']
)


# Configure CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=r'https?://(localhost|127\.0\.0\.1)(:\d+)?',
    allow_methods=['*'],
    allow_headers=['*'],
)

@app.get('/api/flights/status')
async def get_flight_status(q: str = ''):
    data = await run_in_threadpool(fetch_flight_status, q)
    if isinstance(data, dict) and 'error' in data:
        return []
    return data if isinstance(data, list) else []

@app.get('/api/flights/search')
async def search_flights(
    from_iata: str = Query(None, alias='from'),
    to_iata: str = Query(None, alias='to'),
    depart_date: str = Query(None),
    passengers: int = Query(1),
    cabin: str = Query('Economy'),
    return_date: Optional[str] = Query(None)
):
    try:
        data = await run_in_threadpool(
            search_flights_api,
            from_iata or '',
            to_iata or '',
            depart_date or '2026-12-20',
            passengers=passengers,
            cabin=cabin,
            return_date=return_date,
        )
    except Exception:
        data = []
    if isinstance(data, dict) and 'error' in data:
        return []
    return data if isinstance(data, list) else []

from .rag.router import router as rag_router
app.include_router(rag_router, prefix="/api")
