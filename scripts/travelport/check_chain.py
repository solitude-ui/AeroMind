# check_chain.py - Offline smoke test of fallback chain: forces Travelport/AviationStack off, calls search_flights_api(DEL->BOM), expects INDIA_COUNT=3.
# Run from repo root: python scripts/travelport/check_chain.py

import sys
sys.path.insert(0, "backend")
import app.flight_services.travelport.client as tc

# Force live providers off so we test the fallback chain offline
tc._client = object()  # non-None sentinel avoided: make _get_client return None
orig_get = tc._get_client
tc._get_client = lambda: (_ for _ in ()).throw(RuntimeError("offline")) if False else None
tc._search_via_aviationstack = lambda *a, **k: []

india = tc.search_flights_api("DEL", "BOM", "2027-01-21", passengers=1, cabin="Economy")
print("INDIA_COUNT:", len(india))
for f in india:
    print(f["flightNumber"], f["airlineName"], f["price"], f["currency"], f["departureIata"], "->", f["arrivalIata"], f["cabin"])

intl = tc.search_flights_api("JFK", "LHR", "2027-01-21", passengers=1, cabin="Economy")
print("INTL_COUNT:", len(intl), intl[0]["flightNumber"] if intl else None)

from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
r = c.get("/api/flights/search", params={"from": "DEL", "to": "BOM", "depart_date": "2027-01-21", "passengers": 1, "cabin": "Economy"})
print("HTTP:", r.status_code)
data = r.json()
print("HTTP_COUNT:", len(data))
print("HTTP_FIRST:", data[0]["flightNumber"], data[0]["currency"] if data else "EMPTY")
r2 = c.get("/api/flights/search", params={"from": "NEW", "to": "LHR", "depart_date": "2027-01-21", "passengers": 1, "cabin": "Economy"})
print("HTTP2:", r2.status_code, len(r2.json()))
