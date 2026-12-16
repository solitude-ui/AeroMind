from typing import Any, Optional

from pydantic import BaseModel, Field


class VerifyFlightRequest(BaseModel):
    flight_id: str
    expected_price: float = Field(..., gt=0)
    passengers_count: int = Field(default=1, ge=1)


class VerifyFlightResponse(BaseModel):
    flightId: str
    available: bool
    verifiedPrice: float
    currency: str
    seatsRemaining: int
    verifiedAt: str
    message: str


class PassengerPayload(BaseModel):
    id: Optional[int] = None
    name: str
    type: str = "Adult"
    seatPreference: str = "Any"


class OtpSendRequest(BaseModel):
    email: str = Field(..., min_length=3)
    booking_session_id: Optional[str] = None
    passenger_name: Optional[str] = "traveler"


class OtpSendResponse(BaseModel):
    booking_session_id: str
    email: str
    expires_in_seconds: int
    resend_cooldown_seconds: int
    resend_count: int
    resends_remaining: int
    dev_otp: Optional[str] = None
    message: str


class OtpVerifyRequest(BaseModel):
    email: str = Field(..., min_length=3)
    otp: str = Field(..., min_length=6, max_length=6)
    booking_session_id: str = Field(..., min_length=1)


class OtpVerifyResponse(BaseModel):
    verified: bool
    booking_session_id: str
    message: str


class BookingCreateRequest(BaseModel):
    flight_id: str
    flight: Optional[dict[str, Any]] = None
    passenger_name: str = Field(..., min_length=1)
    passenger_email: str = Field(..., min_length=1)
    passenger_phone: Optional[str] = None
    passengers: list[PassengerPayload] = Field(default_factory=list)
    passengers_count: int = Field(default=1, ge=1)
    seat_preference: str = "Any"
    expected_price: Optional[float] = None
    total_price: Optional[float] = None
    currency: str = "USD"
    payment_method: str = "mock_qr"
    payment_status: str = "PAID_MOCK"
    booking_session_id: Optional[str] = None


class TicketBookingResponse(BaseModel):
    bookingRef: str
    createdAt: str
    isTestBooking: bool
    status: str
    flight: dict[str, Any] = Field(default_factory=dict)
    passengers: list[PassengerPayload] = Field(default_factory=list)
    passengerName: str
    passengerEmail: str
    passengerPhone: Optional[str] = None
    seatPreference: str
    passengersCount: int
    totalPrice: float
    paymentMethod: str = "mock_qr"
    paymentStatus: str = "PAID_MOCK"
    ticketPath: Optional[str] = None
    emailStatus: Optional[str] = None
