import json
import logging
import os
import random
import string
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException

from app.schemas.booking import (
    BookingCreateRequest,
    TicketBookingResponse,
    VerifyFlightRequest,
    VerifyFlightResponse,
)

logger = logging.getLogger("aeromind.booking")

# Load Supabase env from backend/.env and backend/app/api/.env (same files
# used by the Travelport client). Real secrets live in those files only.
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
load_dotenv(
    os.path.join(os.path.dirname(__file__), "..", "api", ".env")
)
load_dotenv()

router = APIRouter()

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
BOOKINGS_FILE = DATA_DIR / "bookings.json"


def _read_bookings() -> dict:
    try:
        if BOOKINGS_FILE.exists():
            data = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception as exc:  # corrupt file must not break booking flow
        logger.warning("Could not read local bookings file: %s", exc)
    return {}


def _save_locally(booking: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    bookings = _read_bookings()
    bookings[booking["bookingRef"]] = booking
    BOOKINGS_FILE.write_text(
        json.dumps(bookings, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _save_to_supabase(booking: dict) -> bool:
    """Best-effort mirror to Supabase REST. Failure never fails the booking."""
    url_base = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    table = os.getenv("SUPABASE_BOOKINGS_TABLE", "bookings")
    if not url_base or not key:
        logger.info("Supabase not configured; skipping remote save for %s", booking["bookingRef"])
        return False

    row = {
        "booking_ref": booking["bookingRef"],
        "flight_id": booking.get("flight", {}).get("id", ""),
        "passenger_name": booking.get("passengerName", ""),
        "passenger_email": booking.get("passengerEmail", ""),
        "passenger_phone": booking.get("passengerPhone"),
        "passengers": [p.model_dump() if hasattr(p, "model_dump") else p for p in booking.get("passengers", [])],
        "total_price": booking.get("totalPrice"),
        "currency": booking.get("flight", {}).get("currency", "USD"),
        "payment_method": booking.get("paymentMethod", "mock_qr"),
        "payment_status": booking.get("paymentStatus", "PAID_MOCK"),
        "created_at": booking.get("createdAt"),
    }
    try:
        resp = requests.post(
            f"{url_base}/rest/v1/{table}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json=row,
            timeout=8,
        )
        if resp.status_code >= 400:
            logger.warning(
                "Supabase save failed (%s) for %s: %s",
                resp.status_code,
                booking["bookingRef"],
                resp.text[:300],
            )
            return False
        logger.info("Booking %s saved to Supabase table %s", booking["bookingRef"], table)
        return True
    except Exception as exc:
        logger.warning("Supabase save error for %s: %s", booking["bookingRef"], exc)
        return False


@router.post("/flights/verify", response_model=VerifyFlightResponse)
def verify_flight(payload: VerifyFlightRequest) -> VerifyFlightResponse:
    """Mock fare verification.

    Search results may be locally-generated mock flights, so we confirm the
    displayed fare instead of failing with a 404. Swap in a live Travelport
    verify call here when ids come from the real catalog.
    """
    seats_remaining = 7
    price = payload.expected_price
    return VerifyFlightResponse(
        flightId=payload.flight_id,
        available=True,
        verifiedPrice=price,
        currency="USD",
        seatsRemaining=seats_remaining,
        verifiedAt=datetime.now(timezone.utc).strftime("%H:%M UTC"),
        message=f"Fare verified at ${price:,.0f}/passenger ({seats_remaining} seats left).",
    )


@router.post("/booking/create", response_model=TicketBookingResponse)
def create_booking(payload: BookingCreateRequest) -> TicketBookingResponse:
    if not payload.passenger_name.strip():
        raise HTTPException(status_code=400, detail="Passenger name cannot be empty.")
    if not payload.passenger_email.strip():
        raise HTTPException(status_code=400, detail="Passenger email cannot be empty.")

    flight = payload.flight or {"id": payload.flight_id}
    unit_price = flight.get("price") or (payload.expected_price if hasattr(payload, "expected_price") else None)
    if unit_price is None:
        raise HTTPException(status_code=400, detail="Flight price is missing from booking details.")
    total_price = payload.total_price if payload.total_price is not None else unit_price * payload.passengers_count

    ref = "AM-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    now_iso = datetime.now(timezone.utc).isoformat()

    booking = {
        "bookingRef": ref,
        "createdAt": now_iso,
        "isTestBooking": True,
        "status": "CONFIRMED_TEST",
        "flight": flight,
        "passengers": [p.model_dump() for p in payload.passengers],
        "passengerName": payload.passenger_name,
        "passengerEmail": payload.passenger_email,
        "passengerPhone": payload.passenger_phone,
        "seatPreference": payload.seat_preference,
        "passengersCount": payload.passengers_count,
        "totalPrice": total_price,
        "paymentMethod": payload.payment_method,
        "paymentStatus": payload.payment_status,
    }

    # Local save always runs so bookings work with zero Supabase config.
    _save_locally(booking)
    _save_to_supabase(booking)

    return TicketBookingResponse(**booking)


@router.get("/booking/{reference}", response_model=TicketBookingResponse)
def get_booking(reference: str) -> TicketBookingResponse:
    bookings = _read_bookings()
    booking = bookings.get(reference)
    if not booking:
        raise HTTPException(status_code=404, detail=f"Booking {reference} not found.")
    return TicketBookingResponse(**booking)
