
from langchain_core.tools import tool


@tool
def search_flights(origin: str, destination: str, departure_date: str):
    """Search for available flights between two cities."""
    return {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "status": "Flight search tool connected"
    }


@tool
def predict_delay(flight_number: str):
    """Predict the possible delay for a flight."""
    return {
        "flight_number": flight_number,
        "status": "Delay prediction tool connected"
    }


@tool
def book_flight(flight_number: str, passenger_name: str):
    """Book a selected flight for a passenger."""
    return {
        "flight_number": flight_number,
        "passenger_name": passenger_name,
        "status": "Booking tool connected"
    }


# Register all tools for LangGraph
tools = [
    search_flights,
    predict_delay,
    book_flight
]
