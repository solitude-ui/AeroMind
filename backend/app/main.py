
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .flight_services.aviationstack import (
    fetch_flight_status,
    search_flights_api
)

# Member 2: Import chat router
from .routes.chat import router as chat_router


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
    prefix="/api",
    tags=["Chat"]
)


# Configure CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Flight status endpoint
@app.get("/api/flights/status")
async def get_flight_status(q: str = ""):

    # Always return a list to prevent frontend .map() errors
    data = fetch_flight_status(q)

    if isinstance(data, dict) and "error" in data:
        return []

    return data if isinstance(data, list) else []


# Flight search endpoint
@app.get("/api/flights/search")
async def search_flights(
    from_iata: str = None,
    to_iata: str = None,
    depart_date: str = None
):

    # Ensure we return an array even if empty or error
    try:
        data = search_flights_api(
            from_iata or "",
            to_iata or ""
        )

        if isinstance(data, dict) and "error" in data:
            return []

        return data if isinstance(data, list) else []

    except Exception:
        return []

