import os
import requests
from dotenv import load_dotenv

load_dotenv()

AVIATIONSTACK_API_KEY = os.getenv("AVIATIONSTACK_API_KEY")
BASE_URL = "http://api.aviationstack.com/v1"


def _as_dict(value):
    return value if isinstance(value, dict) else {}


def _time_of(value, fallback):
    text = value if isinstance(value, str) else ""
    return text[11:16] if len(text) >= 16 else fallback


def transform_to_status_model(raw_flight):
    raw = _as_dict(raw_flight)
    flight = _as_dict(raw.get("flight"))
    airline = _as_dict(raw.get("airline"))
    dep = _as_dict(raw.get("departure"))
    arr = _as_dict(raw.get("arrival"))
    raw_status = raw.get("flight_status", "scheduled")
    status = "On Time"
    if raw_status == "active":
        status = "Boarding"
    elif raw_status == "delayed":
        status = "Delayed"
    elif raw_status == "landed":
        status = "Departed"
    return {
        "flightNumber": flight.get("iata", "N/A"),
        "airlineName": airline.get("name", "Unknown Airline"),
        "airlineCode": airline.get("iata", "XX"),
        "route": "{} -> {}".format(dep.get("iata", "DEP"), arr.get("iata", "ARR")),
        "scheduledDeparture": _time_of(dep.get("scheduled"), "08:00"),
        "estimatedDeparture": _time_of(dep.get("estimated"), "08:00"),
        "scheduledArrival": _time_of(arr.get("scheduled"), "12:00"),
        "gate": dep.get("gate") or "N/A",
        "terminal": dep.get("terminal") or "N/A",
        "status": status,
        "delayMinutes": dep.get("delay") or 0,
        "aircraft": "Boeing 737",
    }


def fetch_flight_status(flight_iata: str):
    if not AVIATIONSTACK_API_KEY:
        return []
    params = {"access_key": AVIATIONSTACK_API_KEY, "limit": 10}
    if flight_iata:
        params["flight_iata"] = str(flight_iata).replace(" ", "").upper()
    try:
        response = requests.get("{}/flights".format(BASE_URL), params=params, timeout=10)
        data = response.json()
        if not isinstance(data, dict) or "error" in data:
            return []
        raw_flights = data.get("data", [])
        if not isinstance(raw_flights, list):
            return []
        return [transform_to_status_model(f) for f in raw_flights]
    except Exception:
        return []


def transform_to_flight_model(raw_flight, depart_date, cabin="Economy"):
    raw = _as_dict(raw_flight)
    flight = _as_dict(raw.get("flight"))
    airline = _as_dict(raw.get("airline"))
    dep = _as_dict(raw.get("departure"))
    arr = _as_dict(raw.get("arrival"))
    flight_num = flight.get("iata", "N/A")
    dep_iata = dep.get("iata", "DEP")
    arr_iata = arr.get("iata", "ARR")
    cabin_name = cabin if cabin in ("Economy", "Business") else "Economy"
    return {
        "id": "av-{}-{}".format(flight_num, depart_date),
        "airlineName": airline.get("name", "Unknown Airline"),
        "airlineCode": airline.get("iata", "XX"),
        "airlineColor": "#0F6B5D",
        "flightNumber": flight_num,
        "cabin": cabin_name,
        "departureTime": _time_of(dep.get("scheduled"), "08:00"),
        "departureIata": dep_iata,
        "departureCity": dep.get("airport", dep_iata),
        "arrivalTime": _time_of(arr.get("scheduled"), "12:00"),
        "arrivalIata": arr_iata,
        "arrivalCity": arr.get("airport", arr_iata),
        "duration": "Variable",
        "stops": 0,
        "stopLabel": "Nonstop",
        "price": 450,
        "currency": "USD",
        "date": depart_date,
        "seatsAvailable": 5,
        "delayRisk": {"level": "low", "probabilityPct": 10, "label": "Low Risk - 10%", "disclaimer": "Live and historical data signal", "modelVersion": "v1"},
        "refundPolicy": {"label": "Standard Rules", "refundable": True, "details": "Standard cancellation options apply."},
        "amenities": {"carryOn": "1 x 8kg", "checkedBag": "1 x 23kg", "wifi": True, "meals": "Snacks included", "power": True},
        "timeline": [],
    }


def search_flights_api(from_iata: str, to_iata: str, depart_date: str = "2026-08-06", passengers: int = 1, cabin: str = "Economy", **kwargs):
    if not AVIATIONSTACK_API_KEY:
        return []
    params = {"access_key": AVIATIONSTACK_API_KEY, "limit": 5}
    if from_iata:
        params["dep_iata"] = str(from_iata).strip().upper()
    if to_iata:
        params["arr_iata"] = str(to_iata).strip().upper()
    try:
        response = requests.get("{}/flights".format(BASE_URL), params=params, timeout=10)
        data = response.json()
        if not isinstance(data, dict) or "error" in data:
            return []
        raw_flights = data.get("data", [])
        if not isinstance(raw_flights, list):
            return []
        return [transform_to_flight_model(f, depart_date, cabin=cabin) for f in raw_flights]
    except Exception:
        return []
