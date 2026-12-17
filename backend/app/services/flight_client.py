#the flight REST API client
import os
import httpx


# Member 3's FastAPI base URL
FLIGHT_API_URL = os.getenv(
    "FLIGHT_API_URL",
    "http://localhost:8001"
)


# Search flights through Member 3's REST API
def search_flights(origin, destination, date):

    # REST API CONNECTION:
    # Member 3: GET /api/flights/search
    # Confirm query parameter names with Member 3.

    response = httpx.get(
        f"{FLIGHT_API_URL}/api/flights/search",
        params={
            "origin": origin,
            "destination": destination,
            "date": date
        },
        timeout=20
    )

    response.raise_for_status()
    return response.json()


# Verify flight availability and price
def verify_flight(flight_id):

    # REST API CONNECTION:
    # Member 3: POST /api/flights/verify
    # Confirm expected JSON body with Member 3.

    response = httpx.post(
        f"{FLIGHT_API_URL}/api/flights/verify",
        json={"flight_id": flight_id},
        timeout=20
    )

    response.raise_for_status()
    return response.json()


# Retrieve flight status
def get_flight_status(flight_number):

    # REST API CONNECTION:
    # Member 3: GET /api/flights/status
    # Confirm required parameters with Member 3.

    response = httpx.get(
        f"{FLIGHT_API_URL}/api/flights/status",
        params={"flight_number": flight_number},
        timeout=20
    )

    response.raise_for_status()
    return response.json()