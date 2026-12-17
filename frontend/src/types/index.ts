
export type NavSection = 'bookings' | 'assistant' | 'status' | 'tickets';

export type RightPanelTab = 'details' | 'assistant';

export type CabinClass = 'Economy' | 'Business';

export type DelayRiskLevel = 'low' | 'moderate' | 'elevated';

export type PassengerType = 'Adult' | 'Child' | 'Infant';

export type SeatPreference = 'Window' | 'Aisle' | 'Any';

export interface PassengerDetails {
  id: number;
  name: string;
  type: PassengerType;
  seatPreference: SeatPreference;
}

export interface DelayFactor {
  factor: string;
  effect: string;
  impact_pct_points: number;
}

export interface DelayRisk {
  level: DelayRiskLevel;
  probabilityPct: number;
  label: string;
  disclaimer: string;
  modelVersion?: string;
  riskTier?: 'Low' | 'Medium' | 'High';
  vsAveragePp?: number;
  baseRatePct?: number;
  topFactors?: DelayFactor[];
}

export interface TimelineStop {
  type: 'departure' | 'transit' | 'arrival';
  time: string;
  date: string;
  iata: string;
  city: string;
  airport: string;
  terminal?: string;
  layoverDuration?: string;
}

export interface FlightAmenities {
  carryOn: string;
  checkedBag: string;
  wifi: boolean;
  meals: string;
  power: boolean;
}

export interface Flight {
  id: string;
  airlineName: string;
  airlineCode: string;
  airlineColor: string;
  flightNumber: string;
  cabin: CabinClass;
  departureTime: string;
  departureIata: string;
  departureCity: string;
  arrivalTime: string;
  arrivalIata: string;
  arrivalCity: string;
  duration: string;
  stops: number;
  stopLabel: string;
  price: number;
  currency: string;
  date: string;
  seatsAvailable?: number;
  delayRisk: DelayRisk;
  refundPolicy: {
    label: string;
    refundable: boolean;
    details: string;
  };
  amenities: FlightAmenities;
  timeline: TimelineStop[];
}

export interface FlightVerificationResult {
  flightId: string;
  available: boolean;
  verifiedPrice: number;
  currency: string;
  seatsRemaining: number;
  verifiedAt: string;
  message: string;
}

export interface SearchParams {
  from: string;
  to: string;
  departDate: string;
  hasReturn: boolean;
  returnDate: string;
  passengers: number;
  adultCount: number;
  childCount: number;
  infantCount: number;
  cabin: CabinClass;
}

export interface DateOption {
  iso: string;
  label: string;
  dayName: string;
  minPrice: number;
}

export interface RagSource {
  id: string;
  title: string;
  section: string;
  score: number;
  snippet: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  sources?: RagSource[];
  toolsUsed?: string[];
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  status?: string;
  sources?: RagSource[];
  tools_used?: string[];
}

export interface FlightStatusItem {
  flightNumber: string;
  airlineName: string;
  airlineCode: string;
  route: string;
  scheduledDeparture: string;
  estimatedDeparture: string;
  scheduledArrival: string;
  gate: string;
  terminal: string;
  status: 'On Time' | 'Delayed' | 'Boarding' | 'Departed';
  delayMinutes?: number;
  aircraft: string;
}

export interface BookingRequest {
  flightId: string;

  // Individual passenger details
  passengers: PassengerDetails[];

  // Shared booking contact details
  passengerName: string;
  passengerEmail: string;
  passengerPhone: string;

  passengersCount: number;
  seatPreference: SeatPreference;
  totalPrice?: number;
  currency?: string;
  paymentMethod?: string;
  paymentStatus?: string;
  bookingSessionId?: string;
}

export interface OtpSendResult {
  bookingSessionId: string;
  email: string;
  expiresInSeconds: number;
  resendCooldownSeconds: number;
  resendCount: number;
  resendsRemaining: number;
  devOtp?: string | null;
  message: string;
}

export interface TicketBooking {
  bookingRef: string;
  createdAt: string;
  isTestBooking: boolean;
  status?: string;
  flight: Flight;

  // Individual passenger details
  passengers?: PassengerDetails[];

  // Booking contact details
  passengerName: string;
  passengerEmail: string;
  passengerPhone?: string;

  seatPreference: SeatPreference;
  passengersCount: number;
  totalPrice: number;
  currency?: string;
  paymentMethod?: string;
  paymentStatus?: string;
  ticketPath?: string;
  emailStatus?: string;
}

export interface ToastAlert {
  id: string;
  type: 'error' | 'success' | 'info';
  message: string;
}
