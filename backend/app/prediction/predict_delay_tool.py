"""
predict_delay_tool.py - the predict_delay tool for the AeroMind agent.
Calls the delay-prediction API and enriches flight-search results with delay risk.
"""
import os
import requests

API_URL = os.getenv("DELAY_API_URL", "http://127.0.0.1:8001")
TIMEOUT = 10


def predict_delay_raw(airline: str, origin: str, destination: str, departure_datetime: str) -> dict:
    """Call the delay API for ONE flight. Returns the API JSON, or an error dict (never raises)."""
    try:
        r = requests.post(f"{API_URL}/api/prediction/delay", timeout=TIMEOUT, json={
            "airline": airline, "origin": origin, "destination": destination,
            "departure_datetime": departure_datetime})
        if r.status_code == 200:
            return r.json()
        return {"error": f"delay service returned {r.status_code}", "detail": r.text[:200]}
    except requests.RequestException as exc:
        return {"error": "delay service unavailable", "detail": str(exc)}


def enrich_flights_with_delay_risk(flights: list) -> list:
    """flights: list of dicts with flight_id, airline, origin, destination, departure_datetime (+ price, duration...).
    One batch call; each flight gets delay_percent, vs_average_pp, risk_tier, top_factors, delay_note (or delay_error)."""
    if not flights:
        return []
    payload = {"flights": [{k: f[k] for k in ("flight_id", "airline", "origin", "destination", "departure_datetime")}
                           for f in flights]}
    try:
        r = requests.post(f"{API_URL}/api/prediction/delay/batch", json=payload, timeout=TIMEOUT)
        r.raise_for_status()
        preds = {p["flight_id"]: p for p in r.json()["predictions"]}
    except requests.RequestException as exc:
        return [{**f, "delay_error": f"delay service unavailable: {exc}"} for f in flights]
    enriched = []
    for f in flights:
        p = preds.get(f["flight_id"])
        if p is None:
            enriched.append({**f, "delay_error": "no prediction returned"})
            continue
        enriched.append({**f, "delay_percent": p["delay_percent"], "vs_average_pp": p["vs_average_pp"],
                         "risk_tier": p["risk_tier"], "top_factors": p["top_factors"],
                         "delay_note": "; ".join(p["fallbacks"]["notes"]) or None,
                         "disclaimer": p["disclaimer"]})
    return enriched


try:  
    from langchain_core.tools import tool

    @tool
    def predict_delay(airline: str, origin: str, destination: str, departure_datetime: str) -> dict:
        """Estimate the delay risk of ONE flight from historical patterns.
        Use after searching flights, or when the user asks if a flight is likely to be delayed.
        Args: airline name or IATA code; origin and destination airport IATA codes (e.g. DEL, BLR);
        departure_datetime in ISO 8601 local time (e.g. 2026-12-12T18:30:00).
        Returns delay_percent, vs_average_pp, risk_tier (Low/Medium/High), top_factors, fallbacks and a disclaimer.
        This is an estimate, not a live prediction."""
        return predict_delay_raw(airline, origin, destination, departure_datetime)
except ImportError:
    predict_delay = predict_delay_raw
