#A tool contract in agentic AI is the strict agreement between an AI model and an external tool on how to call it and what it returns.
#Also Define available tools

#Tools:
# retrieve_travel_information--->Retrieve travel policies using RAG
# search_flights---->Find available flights
# get_flight_status---->Check flight status
# predict_delay--->Predict possible delays
# book_flight---->Book a selected flight
# cancel_booking--->Cancel an existing booking


from typing import TypedDict, List, Dict, Any, Optional


# =================================
# 1. RAG / TRAVEL INFORMATION
# =================================

class RetrieveRequest(TypedDict):
    query: str
    filters: Dict[str, str]


class RetrieveResponse(TypedDict):
    chunks: List[Dict[str, Any]]
    citations: List[Dict[str, str]]


def retrieve_travel_information(
    request: RetrieveRequest
) -> RetrieveResponse:
    ...


# =================================
# 2. FLIGHT SEARCH
# =================================

class SearchFlightsRequest(TypedDict):
    origin: str
    destination: str
    departure_date: str
    passengers: int


class SearchFlightsResponse(TypedDict):
    offers: List[Dict[str, Any]]


def search_flights(
    request: SearchFlightsRequest
) -> SearchFlightsResponse:
    ...


# =================================
# 3. FLIGHT STATUS
# =================================

class FlightStatusRequest(TypedDict):
    flight_number: str
    flight_date: str


class FlightStatusResponse(TypedDict):
    status: str
    departure_time: Optional[str]
    arrival_time: Optional[str]
    delay_minutes: Optional[int]


def get_flight_status(
    request: FlightStatusRequest
) -> FlightStatusResponse:
    ...


# =================================
# 4. DELAY PREDICTION
# =================================

class DelayPredictionRequest(TypedDict):
    flight_number: str
    departure_date: str
    origin: str
    destination: str


class DelayPredictionResponse(TypedDict):
    delay_probability: float
    predicted_delay_minutes: int
    risk_level: str


def predict_delay(
    request: DelayPredictionRequest
) -> DelayPredictionResponse:
    ...


# =================================
# 5. FLIGHT BOOKING
# =================================

class BookingRequest(TypedDict):
    offer_id: str
    passenger_details: List[Dict[str, Any]]
    contact_email: str
    confirmation: bool


class BookingResponse(TypedDict):
    booking_id: Optional[str]
    status: str
    message: str


def book_flight(
    request: BookingRequest
) -> BookingResponse:
    ...


# =================================
# 6. CANCEL BOOKING
# =================================

class CancelBookingRequest(TypedDict):
    booking_id: str
    confirmation: bool


class CancelBookingResponse(TypedDict):
    status: str
    message: str


def cancel_booking(
    request: CancelBookingRequest
) -> CancelBookingResponse:
    ...
