#to run--python -m pytest tests/test_travelport_api.py -v -s
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.flight_services.travelport.client import search_flights_api, verify_price_api, book_flight_api, fetch_flight_status


def test_search_returns_list():
    res = search_flights_api("LHR", "JFK", "2027-06-11")
    assert isinstance(res, list)
    assert len(res) > 0
    assert "airlineName" in res[0]


def test_verify_price():
    r = verify_price_api("mock-offer-1")
    assert isinstance(r, dict)


def test_book():
    r = book_flight_api("mock-offer-1", "Test User", "t@x.com")
    assert isinstance(r, dict)


def test_fetch_status():
    assert isinstance(fetch_flight_status("AA100"), list)
