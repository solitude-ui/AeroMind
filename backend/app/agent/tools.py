from datetime import datetime

from langchain_core.tools import tool

# Import Travelport API client functions
from ..flight_services.travelport.client import search_flights_api, fetch_flight_status, book_flight_api, verify_price_api


def _iso_date(value: str):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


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
def predict_delay(flight_number: str):
    """Predict the possible delay for a flight using Travelport status API."""
    results = fetch_flight_status(flight_number)
    return {
        "flight_number": flight_number,
        "status": "Travelport delay prediction tool connected",
        "results": results
    }


@tool
def book_flight(flight_number: str, passenger_name: str, email: str = ""):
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


#Add Rag retreival tool
from .rag_tools import retrieve_travel_information


tools = [
    search_flights,
    predict_delay,
    book_flight,
    verify_price,
    retrieve_travel_information
]
