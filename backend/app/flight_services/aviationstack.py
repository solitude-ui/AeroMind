import os
import requests
from dotenv import load_dotenv

load_dotenv()

AVIATIONSTACK_API_KEY = os.getenv("AVIATIONSTACK_API_KEY")
BASE_URL = "http://api.aviationstack.com/v1"

def transform_to_status_model(raw_flight):
    flight_num = raw_flight.get("flight", {}).get("iata", "N/A")
    airline_name = raw_flight.get("airline", {}).get("name", "Unknown Airline")
    airline_code = raw_flight.get("airline", {}).get("iata", "XX")
    
    dep = raw_flight.get("departure", {})
    arr = raw_flight.get("arrival", {})
    
    dep_iata = dep.get("iata", "DEP")
    arr_iata = arr.get("iata", "ARR")
    
    # Status mapping
    raw_status = raw_flight.get("flight_status", "scheduled")
    status = "On Time"
    if raw_status == "active": status = "Boarding"
    elif raw_status == "delayed": status = "Delayed"
    elif raw_status == "landed": status = "Departed"

    return {
        "flightNumber": flight_num,
        "airlineName": airline_name,
        "airlineCode": airline_code,
        "route": f"{dep_iata} -> {arr_iata}",
        "scheduledDeparture": dep.get("scheduled", "")[11:16] if dep.get("scheduled") else "08:00",
        "estimatedDeparture": dep.get("estimated", "")[11:16] if dep.get("estimated") else "08:00",
        "scheduledArrival": arr.get("scheduled", "")[11:16] if arr.get("scheduled") else "12:00",
        "gate": dep.get("gate") or "N/A",
        "terminal": dep.get("terminal") or "N/A",
        "status": status,
        "delayMinutes": dep.get("delay") or 0,
        "aircraft": "Boeing 737"
    }

def fetch_flight_status(flight_iata: str):
    if not AVIATIONSTACK_API_KEY:
        return []
    
    params = {
        "access_key": AVIATIONSTACK_API_KEY,
        "limit": 10
    }
    if flight_iata:
        params["flight_iata"] = flight_iata.replace(" ", "").upper()
    
    try:
        response = requests.get(f"{BASE_URL}/flights", params=params, timeout=10)
        data = response.json()
        if "error" in data:
            return []
        raw_flights = data.get("data", [])
        return [transform_to_status_model(f) for f in raw_flights]
    except Exception:
        return []

def transform_to_flight_model(raw_flight, depart_date, cabin="Economy"):
    flight_num = raw_flight.get("flight", {}).get("iata", "N/A")
    airline_name = raw_flight.get("airline", {}).get("name", "Unknown Airline")
    airline_code = raw_flight.get("airline", {}).get("iata", "XX")
    
    dep = raw_flight.get("departure", {})
    arr = raw_flight.get("arrival", {})
    
    dep_iata = dep.get("iata", "DEP")
    arr_iata = arr.get("iata", "ARR")
    
    dep_time = dep.get("scheduled", "")[11:16] if dep.get("scheduled") else "08:00"
    arr_time = arr.get("scheduled", "")[11:16] if arr.get("scheduled") else "12:00"
    
    return {
        "id": f"av-{flight_num}-{depart_date}",
        "airlineName": airline_name,
        "airlineCode": airline_code,
        "airlineColor": "#0F6B5D",
        "flightNumber": flight_num,
        "cabin": cabin,
        "departureTime": dep_time,
        "departureIata": dep_iata,
        "departureCity": dep.get("airport", dep_iata),
        "arrivalTime": arr_time,
        "arrivalIata": arr_iata,
        "arrivalCity": arr.get("airport", arr_iata),
        "duration": "Variable",
        "stops": 0,
        "stopLabel": "Nonstop",
        "price": 450,
        "currency": "USD",
        "date": depart_date,
        "seatsAvailable": 5,
        "delayRisk": {
            "level": "low",
            "probabilityPct": 10,
            "label": "Low Risk · 10%",
            "disclaimer": "Live & historical data signal",
            "modelVersion": "v1"
        },
        "refundPolicy": {
            "label": "Standard Rules",
            "refundable": True,
            "details": "Standard cancellation options apply."
        },
        "amenities": {
            "carryOn": "1 x 8kg",
            "checkedBag": "1 x 23kg",
            "wifi": True,
            "meals": "Snacks included",
            "power": True
        },
        "timeline": []
    }

def search_flights_api(from_iata: str, to_iata: str, depart_date: str = "2026-08-06"):
    if not AVIATIONSTACK_API_KEY:
        return []

    params = {
        "access_key": AVIATIONSTACK_API_KEY,
        "limit": 5
    }
    if from_iata:
        params["dep_iata"] = from_iata.upper()
    if to_iata:
        params["arr_iata"] = to_iata.upper()

    try:
        response = requests.get(f"{BASE_URL}/flights", params=params, timeout=10)
        data = response.json()
        if "error" in data:
            return []
        
        raw_flights = data.get("data", [])
        return [transform_to_flight_model(f, depart_date) for f in raw_flights]
    except Exception:
        return []
