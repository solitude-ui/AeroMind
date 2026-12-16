import json
import logging
import os
import random
import string
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException

from app.schemas.booking import (
    BookingCreateRequest,
    OtpSendRequest,
    OtpSendResponse,
    OtpVerifyRequest,
    OtpVerifyResponse,
    TicketBookingResponse,
    VerifyFlightRequest,
    VerifyFlightResponse,
)
from app.services.email_service import EmailSendError, send_ticket_email
from app.services.otp_service import (
    EMAIL_RE,
    OtpError,
    check_verified,
    consume_verification,
    normalize_email,
    send_otp,
    verify_otp,
)
from app.services.ticket_pdf import generate_ticket_pdf

logger = logging.getLogger("aeromind.booking")

# Load env from backend/.env and backend/app/api/.env (same files used by the
# Travelport client). Real secrets live in those files only.
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "api", ".env"))
load_dotenv()

router = APIRouter()

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
BOOKINGS_FILE = DATA_DIR / "bookings.json"
TICKETS_DIR = DATA_DIR / "tickets"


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
    key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    )
    table = os.getenv("SUPABASE_BOOKINGS_TABLE", "bookings")
    if not url_base or not key:
        logger.info("Supabase not configured; skipping remote save for %s", booking["bookingRef"])
        return False

    row = {
        "booking_id": booking.get("bookingId"),
        "booking_ref": booking["bookingRef"],
        "booking_reference": booking["bookingRef"],
        "flight_id": booking.get("flight", {}).get("id", ""),
        "passenger_name": booking.get("passengerName", ""),
        "passenger_email": booking.get("passengerEmail", ""),
        "passenger_phone": booking.get("passengerPhone"),
        "passengers": [
            p.model_dump() if hasattr(p, "model_dump") else p
            for p in booking.get("passengers", [])
        ],
        "seat_preference": booking.get("seatPreference", "Any"),
        "passengers_count": booking.get("passengersCount", 1),
        "total_price": booking.get("totalPrice"),
        "currency": booking.get("flight", {}).get("currency", "USD"),
        "payment_method": booking.get("paymentMethod", "mock_qr"),
        "payment_status": booking.get("paymentStatus", "PAID_MOCK"),
        "booking_status": booking.get("status", "CONFIRMED"),
        "ticket_path": booking.get("ticketPath"),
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


def _generate_booking_ref(bookings: dict) -> str:
    for _ in range(20):
        ref = "AM-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if ref not in bookings:
            return ref
    return "AM-" + uuid.uuid4().hex[:8].upper()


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


# ---------- Email OTP verification ----------

@router.post("/booking/otp/send", response_model=OtpSendResponse)
def send_booking_otp(payload: OtpSendRequest) -> OtpSendResponse:
    try:
        result = send_otp(
            payload.email,
            session_id=payload.booking_session_id,
            passenger_name=payload.passenger_name or "traveler",
        )
    except OtpError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        raise HTTPException(status_code=exc.status_code, detail=exc.message, headers=headers)
    except EmailSendError as exc:
        logger.error("OTP email failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Could not send the verification email. Please try again later.",
        )
    except Exception as exc:
        logger.exception("OTP send failed: %s", exc)
        raise HTTPException(status_code=500, detail="Could not create verification code.")
    return OtpSendResponse(**result)


@router.post("/booking/otp/verify", response_model=OtpVerifyResponse)
def verify_booking_otp(payload: OtpVerifyRequest) -> OtpVerifyResponse:
    try:
        result = verify_otp(payload.email, payload.otp, payload.booking_session_id)
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as exc:
        logger.exception("OTP verify failed: %s", exc)
        raise HTTPException(status_code=500, detail="Could not verify the code. Please try again.")
    return OtpVerifyResponse(**result)


# ---------- Booking ----------

@router.post("/booking/create", response_model=TicketBookingResponse)
def create_booking(payload: BookingCreateRequest) -> TicketBookingResponse:
    if not payload.passenger_name.strip():
        raise HTTPException(status_code=400, detail="Passenger name cannot be empty.")
    email = normalize_email(payload.passenger_email)
    if not email or not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Passenger email is not valid.")

    # Server-side check: the frontend cannot mark an email as verified.
    if not payload.booking_session_id or not check_verified(email, payload.booking_session_id):
        raise HTTPException(
            status_code=403,
            detail="Email verification is required before booking. Please verify your email first.",
        )

    # Idempotency: do not create or email the same booking twice.
    bookings = _read_bookings()
    for existing in bookings.values():
        if (
            existing.get("bookingSessionId") == payload.booking_session_id
            and normalize_email(existing.get("passengerEmail", "")) == email
        ):
            return TicketBookingResponse(**existing)

    flight = payload.flight or {"id": payload.flight_id}

    # Recheck availability and pricing before confirming.
    seats = flight.get("seatsAvailable")
    if isinstance(seats, (int, float)) and seats <= 0:
        raise HTTPException(status_code=409, detail="This flight is no longer available.")
    if isinstance(seats, (int, float)) and seats < payload.passengers_count:
        raise HTTPException(
            status_code=409,
            detail=f"Only {int(seats)} seat(s) left on this flight.",
        )

    unit_price = flight.get("price") or payload.expected_price
    if unit_price is None and payload.total_price is not None:
        unit_price = payload.total_price / payload.passengers_count
    if unit_price is None:
        raise HTTPException(status_code=400, detail="Flight price is missing from booking details.")
    if unit_price <= 0:
        raise HTTPException(status_code=400, detail="Flight price is not valid.")
    total_price = (
        payload.total_price
        if payload.total_price is not None
        else unit_price * payload.passengers_count
    )

    ref = _generate_booking_ref(bookings)
    now_iso = datetime.now(timezone.utc).isoformat()

    booking = {
        "bookingId": str(uuid.uuid4()),
        "bookingRef": ref,
        "createdAt": now_iso,
        "isTestBooking": True,
        "status": "CONFIRMED",
        "flight": flight,
        "passengers": [p.model_dump() for p in payload.passengers],
        "passengerName": payload.passenger_name,
        "passengerEmail": email,
        "passengerPhone": payload.passenger_phone,
        "seatPreference": payload.seat_preference,
        "passengersCount": payload.passengers_count,
        "totalPrice": total_price,
        "paymentMethod": payload.payment_method,
        "paymentStatus": payload.payment_status,
        "bookingSessionId": payload.booking_session_id,
    }

    # Generate the PDF ticket from the saved flight information.
    try:
        TICKETS_DIR.mkdir(parents=True, exist_ok=True)
        pdf_bytes = generate_ticket_pdf(booking)
        ticket_file = TICKETS_DIR / f"{ref}.pdf"
        ticket_file.write_bytes(pdf_bytes)
        booking["ticketPath"] = f"tickets/{ref}.pdf"
    except Exception as exc:
        logger.exception("Ticket PDF generation failed for %s: %s", ref, exc)
        raise HTTPException(status_code=500, detail="Could not generate the flight ticket.")

    # Save booking. Local save always runs so bookings work with zero Supabase config.
    _save_locally(booking)
    _save_to_supabase(booking)

    # Single-use verification: invalidate after the booking is saved.
    consume_verification(email, payload.booking_session_id)

    # Send the confirmation email with the PDF attached.
    email_status = "SENT"
    try:
        provider = send_ticket_email(
            to=email,
            passenger_name=payload.passenger_name,
            booking_reference=ref,
            flight=flight,
            passengers_count=payload.passengers_count,
            total_price=total_price,
            currency=flight.get("currency") or payload.currency or "USD",
            pdf_bytes=pdf_bytes,
        )
        if provider == "console":
            email_status = "DEV_CONSOLE"
    except EmailSendError as exc:
        email_status = "FAILED"
        logger.error("Ticket email failed for %s: %s", ref, exc)
    except Exception as exc:
        email_status = "FAILED"
        logger.exception("Ticket email error for %s: %s", ref, exc)

    booking["emailStatus"] = email_status
    _save_locally(booking)

    return TicketBookingResponse(**booking)


@router.get("/booking/{reference}", response_model=TicketBookingResponse)
def get_booking(reference: str) -> TicketBookingResponse:
    bookings = _read_bookings()
    booking = bookings.get(reference)
    if not booking:
        raise HTTPException(status_code=404, detail=f"Booking {reference} not found.")
    return TicketBookingResponse(**booking)
