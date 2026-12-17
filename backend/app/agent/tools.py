import re
from datetime import datetime

from langchain_core.tools import tool

# Import Travelport API client functions
from ..flight_services.travelport.client import search_flights_api, fetch_flight_status, book_flight_api, verify_price_api

# Import the new ML prediction tool
from ..prediction.predict_delay_tool import predict_delay_raw, enrich_flights_with_delay_risk


def _iso_date(value: str):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _departure_iso(item: dict):
    date = str(item.get("date") or "").strip()
    time_text = str(item.get("departureTime") or "").strip()
    match = re.match(r"^(\d{1,2}):(\d{2})", time_text)
    if not date or not match:
        return None
    return f"{date}T{int(match.group(1)):02d}:{match.group(2)}:00"


def _attach_delay_risk(flights: list) -> list:
    """Add the ML delay risk fields to flight search results."""
    requests = []
    for index, item in enumerate(flights):
        departure_datetime = _departure_iso(item)
        if not departure_datetime:
            continue
        requests.append({
            "flight_id": str(item.get("id") or f"flight-{index}"),
            "airline": item.get("airlineName") or item.get("airlineCode") or "",
            "origin": item.get("departureIata") or "",
            "destination": item.get("arrivalIata") or "",
            "departure_datetime": departure_datetime,
        })
    enriched = {item["flight_id"]: item for item in enrich_flights_with_delay_risk(requests)}
    keys = ("delay_percent", "vs_average_pp", "risk_tier", "top_factors", "delay_note", "disclaimer", "delay_error")
    output = []
    for index, item in enumerate(flights):
        key = str(item.get("id") or f"flight-{index}")
        risk = enriched.get(key)
        if not risk:
            output.append(item)
            continue
        extra = {k: risk[k] for k in keys if risk.get(k) is not None}
        output.append({**item, **extra})
    return output


@tool
def search_flights(origin: str, destination: str, departure_date: str):
    """Search for available flights between two cities using Travelport API.

    departure_date must be an ISO date (YYYY-MM-DD) and not in the past.
    """
    parsed = _iso_date(departure_date)
    if parsed is None:
        return {
            "error": "invalid_date",
            "message": "departure_date must be in YYYY-MM-DD format.",
        }
    if parsed < datetime.now().date():
        return {
            "error": "past_date",
            "message": f"{departure_date} is in the past. Ask the user for a future date.",
        }

    results = search_flights_api(origin, destination, departure_date)
    results = _attach_delay_risk(results)
    sources = sorted({str(item.get("dataSource") or "travelport") for item in results})
    return {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "dataSource": sources[0] if len(sources) == 1 else sources,
        "results": results,
        "status": "Flight search completed"
    }


@tool
def predict_delay(airline: str, origin: str, destination: str, departure_datetime: str) -> dict:
    """Estimate the delay risk of ONE flight from historical patterns.
    Use after searching flights, or when the user asks if a flight is likely to be delayed.
    Args: airline name or IATA code; origin and destination airport IATA codes (e.g. DEL, BLR);
    departure_datetime in ISO 8601 local time (e.g. 2026-12-12T18:30:00).
    Returns delay_percent, vs_average_pp, risk_tier (Low/Medium/High), top_factors, fallbacks and a disclaimer.
    This is an estimate, not a live prediction."""
    return predict_delay_raw(airline, origin, destination, departure_datetime)


@tool
def book_flight(flight_number: str, passenger_name: str, email: str = "") -> dict:
    """Book a selected flight for a passenger after explicit user confirmation."""
    result = book_flight_api(flight_number, passenger_name, email)
    return {
        "flight_number": flight_number,
        "passenger_name": passenger_name,
        "status": "Booking processed via Travelport",
        "result": result
    }


@tool
def verify_price(offer_id: str):
    """Verify the price of a selected flight offer."""
    return verify_price_api(offer_id)


# Add RAG retrieval tool
from .rag_tools import retrieve_travel_information


tools = [
    search_flights,
    predict_delay,
    book_flight,
    verify_price,
    retrieve_travel_information
]
