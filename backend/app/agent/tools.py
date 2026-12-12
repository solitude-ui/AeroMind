from langchain_core.tools import tool

# Import Travelport API client functions
from app.flight_services.travelport.client import search_flights_api, fetch_flight_status, book_flight_api, verify_price_api


@tool
def search_flights(origin: str, destination: str, departure_date: str):
    """Search for available flights between two cities using Travelport API."""
    results = search_flights_api(origin, destination, departure_date)
    return {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "results": results,
        "status": "Travelport flight search tool connected"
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
from app.agent.rag_tools import retrieve_travel_information


tools = [
    search_flights,
    predict_delay,
    book_flight,
    verify_price,
    retrieve_travel_information
]
