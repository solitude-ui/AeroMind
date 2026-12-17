import os
from pathlib import Path

os.environ.setdefault("DELAY_MODEL_DIR", str(Path(__file__).parent / "artifacts"))

from fastapi.testclient import TestClient

import api

client = TestClient(api.app)
REQ = {"airline": "IndiGo", "origin": "DEL", "destination": "BLR",
       "departure_datetime": "2026-12-12T18:30:00", "flight_id": "offer-1"}


def test_health():
    assert client.get("/health").json() == {"status": "ok", "model_loaded": True}


def test_single_prediction():
    r = client.post("/api/prediction/delay", json=REQ)
    assert r.status_code == 200
    b = r.json()
    assert 0 <= b["delay_probability"] <= 1
    assert b["risk_tier"] in ("Low", "Medium", "High")
    assert b["flight_id"] == "offer-1"


def test_bad_input_rejected():
    assert client.post("/api/prediction/delay", json={**REQ, "destination": REQ["origin"]}).status_code == 422
    assert client.post("/api/prediction/delay", json={**REQ, "departure_datetime": "not-a-date"}).status_code == 422


def test_batch_and_limit():
    out = client.post("/api/prediction/delay/batch", json={"flights": [REQ] * 3}).json()
    assert len(out["predictions"]) == 3
    assert client.post("/api/prediction/delay/batch", json={"flights": [REQ] * 51}).status_code == 422


def test_unknown_airline_is_flagged_not_rejected():
    r = client.post("/api/prediction/delay", json={**REQ, "airline": "Unknown Air"})
    assert r.status_code == 200 and r.json()["fallbacks"]["unknown_airline"] is True
