"""
predict_delay_tool.py - the predict_delay tool for the AeroMind agent.
Runs the delay model in-process (mounted in the main backend).
If DELAY_API_URL is set, it calls that separate delay API instead.
"""
import os

import requests

API_URL = os.getenv("DELAY_API_URL", "").strip().rstrip("/")
TIMEOUT = 10


def _local_predict(airline, origin, destination, departure_datetime, flight_id=None):
    from .api import get_predictor

    predictor = get_predictor()
    return predictor.predict(
        airline,
        origin,
        destination,
        departure_datetime=departure_datetime,
        flight_id=flight_id,
    )


def _merge_prediction(flight: dict, p: dict) -> dict:
    return {
        **flight,
        "delay_percent": p["delay_percent"],
        "vs_average_pp": p["vs_average_pp"],
        "risk_tier": p["risk_tier"],
        "top_factors": p["top_factors"],
        "delay_note": "; ".join(p["fallbacks"]["notes"]) or None,
        "disclaimer": p["disclaimer"],
    }


def predict_delay_raw(airline: str, origin: str, destination: str, departure_datetime: str) -> dict:
    """Run the delay model for ONE flight. Returns a dict; never raises."""
    if not API_URL:
        try:
            return _local_predict(airline, origin, destination, departure_datetime)
        except FileNotFoundError as exc:
            return {"error": "delay_model_missing", "detail": str(exc)}
        except (ValueError, TypeError) as exc:
            return {"error": "invalid_input", "detail": str(exc)}
        except Exception as exc:  # noqa: BLE001
            return {"error": "delay_prediction_failed", "detail": str(exc)}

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
    Each flight gets delay_percent, vs_average_pp, risk_tier, top_factors, delay_note (or delay_error)."""
    if not flights:
        return []

    if API_URL:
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
            enriched.append(_merge_prediction(f, p))
        return enriched

    try:
        from .api import get_predictor

        predictor = get_predictor()
    except Exception as exc:  # noqa: BLE001
        return [{**f, "delay_error": f"delay prediction failed: {exc}"} for f in flights]

    outcomes = []
    for f in flights:
        try:
            p = _local_predict(
                f.get("airline"), f.get("origin"), f.get("destination"),
                f.get("departure_datetime"), flight_id=f.get("flight_id"),
            )
            outcomes.append((f, p, None))
        except Exception as exc:  # noqa: BLE001
            outcomes.append((f, None, f"delay prediction failed: {exc}"))

    valid = [p for _, p, _ in outcomes if p is not None]
    probs = [p["delay_probability"] for p in valid]
    average = (sum(probs) / len(probs)) if probs else None
    spread = ((sum((x - average) ** 2 for x in probs) / len(probs)) ** 0.5) if probs else None
    use_batch = len(probs) > 1 and spread > 0
    enriched = []
    for f, p, error in outcomes:
        if p is None:
            enriched.append({**f, "delay_error": error})
            continue
        p = {
            **p,
            "risk_tier": predictor.tier_for(
                p["delay_probability"],
                average if use_batch else None,
                spread if use_batch else None,
            ),
        }
        enriched.append(_merge_prediction(f, p))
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
