import {
  BookingRequest,
  ChatResponse,
  DateOption,
  DelayRisk,
  Flight,
  FlightStatusItem,
  FlightVerificationResult,
  RagSource,
  SearchParams,
  TicketBooking,
} from '../types';

/**
 * Configure VITE_API_BASE_URL in `.env` (e.g. http://localhost:8000) to connect
 * to the FastAPI backend. When empty, clean mock data is used automatically.
 */
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/$/, '');

const SIMULATED_DELAY_MS = 320;
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export const DATE_STRIP_OPTIONS: DateOption[] = [
  { iso: '2026-08-06', label: '06 Aug', dayName: 'Thu', minPrice: 420 },
  { iso: '2026-08-07', label: '07 Aug', dayName: 'Fri', minPrice: 465 },
  { iso: '2026-08-08', label: '08 Aug', dayName: 'Sat', minPrice: 510 },
  { iso: '2026-08-09', label: '09 Aug', dayName: 'Sun', minPrice: 485 },
  { iso: '2026-08-10', label: '10 Aug', dayName: 'Mon', minPrice: 398 },
  { iso: '2026-08-11', label: '11 Aug', dayName: 'Tue', minPrice: 412 },
  { iso: '2026-08-12', label: '12 Aug', dayName: 'Wed', minPrice: 430 },
  { iso: '2026-08-13', label: '13 Aug', dayName: 'Thu', minPrice: 445 },
];


// Generate date strip dynamically from departure date
export function getDateStripOptions(selectedDate: string): DateOption[] {
  const [year, month, day] = selectedDate.split('-').map(Number);

  const startDate = new Date(year, month - 1, day);

  // Validate selected date
  if (
    !selectedDate ||
    !Number.isFinite(startDate.getTime()) ||
    startDate.getFullYear() !== year ||
    startDate.getMonth() !== month - 1 ||
    startDate.getDate() !== day
  ) {
    return DATE_STRIP_OPTIONS;
  }

  return Array.from({ length: 8 }, (_, index) => {
    const date = new Date(startDate);
    date.setDate(startDate.getDate() + index);

    const iso = [
      date.getFullYear(),
      String(date.getMonth() + 1).padStart(2, '0'),
      String(date.getDate()).padStart(2, '0'),
    ].join('-');

    return {
      iso,
      label: date.toLocaleDateString('en-US', {
        day: '2-digit',
        month: 'short',
      }),
      dayName: date.toLocaleDateString('en-US', {
        weekday: 'short',
      }),
      // Demo prices; replace with real daily fare data when available.
      minPrice: DATE_STRIP_OPTIONS[index].minPrice,
    };
  });
}

export const AIRPORT_DIRECTORY: Record<string, { city: string; airport: string }> = {
  JFK: { city: 'New York', airport: 'John F. Kennedy Intl' },
  LHR: { city: 'London', airport: 'Heathrow Airport' },
  SFO: { city: 'San Francisco', airport: 'San Francisco Intl' },
  DXB: { city: 'Dubai', airport: 'Dubai International' },
  SIN: { city: 'Singapore', airport: 'Changi Airport' },
  CDG: { city: 'Paris', airport: 'Charles de Gaulle' },
  FRA: { city: 'Frankfurt', airport: 'Frankfurt Airport' },
  BOS: { city: 'Boston', airport: 'Logan International' },
  KEF: { city: 'Reykjavik', airport: 'Keflavik International' },
};

function extractIata(value: string, fallback: string): string {
  const match = value.trim().toUpperCase().match(/\b([A-Z]{3})\b/);
  return match ? match[1] : fallback;
}

function getAirportMeta(iata: string) {
  return (
    AIRPORT_DIRECTORY[iata] ?? {
      city: iata,
      airport: `${iata} International Airport`,
    }
  );
}

const DELAY_DISCLAIMER =
  'Historical ML estimate based on airline, route, and departure window; not live ATC.';

function buildMockFlights(params: SearchParams): Flight[] {
  const fromIata = extractIata(params.from, 'JFK');
  const toIata = extractIata(params.to, 'LHR');
  const fromMeta = getAirportMeta(fromIata);
  const toMeta = getAirportMeta(toIata);

  const [year, month, day] = params.departDate.split('-').map(Number);

const selectedDate = new Date(year, month - 1, day)
  .toLocaleDateString('en-US', {
    day: '2-digit',
    month: 'short',
  });

const dateShift = (day % 4) * 18;

  const isBusiness = params.cabin === 'Business';
  const cabinMultiplier = isBusiness ? 2.45 : 1;

  const baseFlights: Array<{
    id: string;
    airlineName: string;
    airlineCode: string;
    airlineColor: string;
    flightNumber: string;
    departureTime: string;
    arrivalTime: string;
    duration: string;
    stops: number;
    stopLabel: string;
    seatsAvailable: number;
    transitIata?: string;
    transitLayover?: string;
    basePrice: number;
    delayRisk: DelayRisk;
    refundable: boolean;
    refundLabel: string;
    refundDetails: string;
    wifi: boolean;
    meals: string;
  }> = [
    {
      id: `am-${fromIata}-${toIata}-104`,
      airlineName: 'British Airways',
      airlineCode: 'BA',
      airlineColor: '#1E3A8A',
      flightNumber: 'BA 178',
      departureTime: '08:15',
      arrivalTime: '20:05',
      duration: '6h 50m',
      stops: 0,
      stopLabel: 'Nonstop',
      seatsAvailable: 9,
      basePrice: 448,
      delayRisk: {
        level: 'low',
        probabilityPct: 11,
        label: 'Low Risk · 11%',
        disclaimer: DELAY_DISCLAIMER,
        modelVersion: 'xgb-delay-v1-placeholder',
      },
      refundable: true,
      refundLabel: 'Flexible Refundable',
      refundDetails: 'Free changes up to 24h before departure; 90% refund on cancellation.',
      wifi: true,
      meals: '2 hot meals & drinks',
    },
    {
      id: `am-${fromIata}-${toIata}-218`,
      airlineName: 'Virgin Atlantic',
      airlineCode: 'VS',
      airlineColor: '#991B1B',
      flightNumber: 'VS 046',
      departureTime: '11:30',
      arrivalTime: '23:25',
      duration: '6h 55m',
      stops: 0,
      stopLabel: 'Nonstop',
      seatsAvailable: 6,
      basePrice: 418,
      delayRisk: {
        level: 'low',
        probabilityPct: 14,
        label: 'Low Risk · 14%',
        disclaimer: DELAY_DISCLAIMER,
        modelVersion: 'xgb-delay-v1-placeholder',
      },
      refundable: false,
      refundLabel: 'Standard Change Fee',
      refundDetails: '$75 change fee + fare difference; 24h risk-free cancellation.',
      wifi: true,
      meals: 'Hot meal & snack service',
    },
    {
      id: `am-${fromIata}-${toIata}-309`,
      airlineName: 'Delta Air Lines',
      airlineCode: 'DL',
      airlineColor: '#0F4C81',
      flightNumber: 'DL 002',
      departureTime: '14:40',
      arrivalTime: '05:10',
      duration: '9h 30m',
      stops: 1,
      stopLabel: '1 stop · BOS',
      seatsAvailable: 4,
      transitIata: 'BOS',
      transitLayover: '1h 35m layover',
      basePrice: 398,
      delayRisk: {
        level: 'moderate',
        probabilityPct: 26,
        label: 'Moderate · 26%',
        disclaimer: DELAY_DISCLAIMER,
        modelVersion: 'xgb-delay-v1-placeholder',
      },
      refundable: false,
      refundLabel: 'Credit Voucher Eligible',
      refundDetails: 'Cancel anytime before departure for full eCredit valid 12 months.',
      wifi: true,
      meals: 'Bistro meal & beverages',
    },
    {
      id: `am-${fromIata}-${toIata}-412`,
      airlineName: 'Lufthansa',
      airlineCode: 'LH',
      airlineColor: '#0B1F44',
      flightNumber: 'LH 401',
      departureTime: '17:55',
      arrivalTime: '09:45',
      duration: '10h 50m',
      stops: 1,
      stopLabel: '1 stop · FRA',
      seatsAvailable: 5,
      transitIata: 'FRA',
      transitLayover: '2h 05m layover',
      basePrice: 462,
      delayRisk: {
        level: 'elevated',
        probabilityPct: 38,
        label: 'Elevated · 38%',
        disclaimer: DELAY_DISCLAIMER,
        modelVersion: 'xgb-delay-v1-placeholder',
      },
      refundable: true,
      refundLabel: 'Full Refundable',
      refundDetails: '100% refundable up to 6h prior to departure; priority rebooking.',
      wifi: true,
      meals: 'Multi-course dining',
    },
    {
      id: `am-${fromIata}-${toIata}-519`,
      airlineName: 'Icelandair',
      airlineCode: 'FI',
      airlineColor: '#0369A1',
      flightNumber: 'FI 614',
      departureTime: '20:30',
      arrivalTime: '11:40',
      duration: '10h 10m',
      stops: 1,
      stopLabel: '1 stop · KEF',
      seatsAvailable: 11,
      transitIata: 'KEF',
      transitLayover: '1h 20m layover',
      basePrice: 389,
      delayRisk: {
        level: 'moderate',
        probabilityPct: 22,
        label: 'Moderate · 22%',
        disclaimer: DELAY_DISCLAIMER,
        modelVersion: 'xgb-delay-v1-placeholder',
      },
      refundable: false,
      refundLabel: 'Basic Fare Rules',
      refundDetails: 'Non-refundable after 24h; date change available for $95 fee.',
      wifi: false,
      meals: 'Complimentary soft drinks',
    },
  ];

  return baseFlights.map((item) => {
    const price = Math.round((item.basePrice + dateShift) * cabinMultiplier);
    const transitMeta = item.transitIata ? getAirportMeta(item.transitIata) : null;

    const timeline = [
      {
        type: 'departure' as const,
        time: item.departureTime,
        date: selectedDate,
        iata: fromIata,
        city: fromMeta.city,
        airport: fromMeta.airport,
        terminal: 'Terminal 4',
      },
      ...(item.transitIata && transitMeta
        ? [
            {
              type: 'transit' as const,
              time: item.stops === 1 ? '16:15' : '18:00',
              date: selectedDate,
              iata: item.transitIata,
              city: transitMeta.city,
              airport: transitMeta.airport,
              terminal: 'Terminal 2',
              layoverDuration: item.transitLayover,
            },
          ]
        : []),
      {
        type: 'arrival' as const,
        time: item.arrivalTime,
        date: item.departureTime > item.arrivalTime ? 'Next day' : selectedDate,
        iata: toIata,
        city: toMeta.city,
        airport: toMeta.airport,
        terminal: 'Terminal 5',
      },
    ];

    return {
      id: `${item.id}-${params.departDate}-${params.cabin}`,
      airlineName: item.airlineName,
      airlineCode: item.airlineCode,
      airlineColor: item.airlineColor,
      flightNumber: item.flightNumber,
      cabin: params.cabin,
      departureTime: item.departureTime,
      departureIata: fromIata,
      departureCity: fromMeta.city,
      arrivalTime: item.arrivalTime,
      arrivalIata: toIata,
      arrivalCity: toMeta.city,
      duration: item.duration,
      stops: item.stops,
      stopLabel: item.stopLabel,
      price,
      currency: 'USD',
      date: params.departDate,
      seatsAvailable: item.seatsAvailable,
      delayRisk: item.delayRisk,
      refundPolicy: {
        label: item.refundLabel,
        refundable: item.refundable,
        details: item.refundDetails,
      },
      amenities: {
        carryOn: isBusiness ? '2 × 10 kg cabin bags' : '1 × 8 kg cabin bag',
        checkedBag: isBusiness ? '2 × 32 kg included' : '1 × 23 kg included',
        wifi: item.wifi,
        meals: item.meals,
        power: true,
      },
      timeline,
    };
  });
}

const MOCK_FLIGHT_STATUSES: FlightStatusItem[] = [
  {
    flightNumber: 'BA 178',
    airlineName: 'British Airways',
    airlineCode: 'BA',
    route: 'JFK → LHR',
    scheduledDeparture: '08:15',
    estimatedDeparture: '08:15',
    scheduledArrival: '20:05',
    gate: 'B22',
    terminal: 'T7',
    status: 'On Time',
    aircraft: 'Boeing 777-300ER',
  },
  {
    flightNumber: 'VS 046',
    airlineName: 'Virgin Atlantic',
    airlineCode: 'VS',
    route: 'JFK → LHR',
    scheduledDeparture: '11:30',
    estimatedDeparture: '11:40',
    scheduledArrival: '23:25',
    gate: 'A14',
    terminal: 'T4',
    status: 'Boarding',
    aircraft: 'Airbus A350-1000',
  },
  {
    flightNumber: 'LH 401',
    airlineName: 'Lufthansa',
    airlineCode: 'LH',
    route: 'JFK → FRA',
    scheduledDeparture: '17:55',
    estimatedDeparture: '18:35',
    scheduledArrival: '07:50',
    gate: 'C08',
    terminal: 'T1',
    status: 'Delayed',
    delayMinutes: 40,
    aircraft: 'Boeing 747-8i',
  },
  {
    flightNumber: 'DL 002',
    airlineName: 'Delta Air Lines',
    airlineCode: 'DL',
    route: 'BOS → LHR',
    scheduledDeparture: '19:10',
    estimatedDeparture: '19:10',
    scheduledArrival: '06:45',
    gate: 'E04',
    terminal: 'T4',
    status: 'Departed',
    aircraft: 'Airbus A330-900neo',
  },
];

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    const text = await response.text().catch(() => '');
    throw new Error(text || `Request failed with status ${response.status}`);
  }

  return (await response.json()) as T;
}

/** GET /api/flights/search */
export async function searchFlights(params: SearchParams): Promise<Flight[]> {
  if (API_BASE_URL) {
    const query = new URLSearchParams({
      from: extractIata(params.from, 'JFK'),
      to: extractIata(params.to, 'LHR'),
      depart_date: params.departDate,
      passengers: String(params.passengers),
      cabin: params.cabin,
      ...(params.hasReturn && params.returnDate ? { return_date: params.returnDate } : {}),
    });
    return apiFetch<Flight[]>(`/api/flights/search?${query.toString()}`);
  }

  await sleep(SIMULATED_DELAY_MS);
  const fromIata = extractIata(params.from, '');
  const toIata = extractIata(params.to, '');
  if (fromIata && toIata && fromIata === toIata) {
    throw new Error('Origin and destination airports cannot be the same.');
  }
  return buildMockFlights(params);
}

/** POST /api/flights/verify — Rechecks price & availability before booking */
export async function verifyFlightOffer(
  flight: Flight,
  passengersCount: number
): Promise<FlightVerificationResult> {
  if (API_BASE_URL) {
    return apiFetch<FlightVerificationResult>('/api/flights/verify', {
      method: 'POST',
      body: JSON.stringify({
        flight_id: flight.id,
        expected_price: flight.price,
        passengers_count: passengersCount,
      }),
    });
  }

  await sleep(260);
  return {
    flightId: flight.id,
    available: true,
    verifiedPrice: flight.price,
    currency: flight.currency,
    seatsRemaining: flight.seatsAvailable ?? 7,
    verifiedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    message: `Fare verified at $${flight.price}/passenger (${flight.seatsAvailable ?? 7} seats left).`,
  };
}

/** POST /api/prediction/delay — ML delay risk inference endpoint */
export async function predictDelay(flight: Flight): Promise<DelayRisk> {
  if (API_BASE_URL) {
    return apiFetch<DelayRisk>('/api/prediction/delay', {
      method: 'POST',
      body: JSON.stringify({
        flight_id: flight.id,
        airline_code: flight.airlineCode,
        origin: flight.departureIata,
        destination: flight.arrivalIata,
        departure_time: flight.departureTime,
        date: flight.date,
      }),
    });
  }

  await sleep(240);
  return flight.delayRisk;
}

/** GET /api/flights/status */
export async function getFlightStatus(query = ''): Promise<FlightStatusItem[]> {
  if (API_BASE_URL) {
    const qs = query.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';
    return apiFetch<FlightStatusItem[]>(`/api/flights/status${qs}`);
  }

  await sleep(250);
  const q = query.trim().toLowerCase();
  if (!q) return MOCK_FLIGHT_STATUSES;
  return MOCK_FLIGHT_STATUSES.filter(
    (item) =>
      item.flightNumber.toLowerCase().includes(q) ||
      item.airlineName.toLowerCase().includes(q) ||
      item.route.toLowerCase().includes(q)
  );
}

/** POST /api/booking/create */
export async function createBooking(
  flight: Flight,
  payload: BookingRequest
): Promise<TicketBooking> {
  if (API_BASE_URL) {
    return apiFetch<TicketBooking>('/api/booking/create', {
      method: 'POST',
      body: JSON.stringify({
        flight_id: flight.id,
        passenger_name: payload.passengerName,
        passenger_email: payload.passengerEmail,
        passenger_phone: payload.passengerPhone,
        seat_preference: payload.seatPreference,
        passengers_count: payload.passengersCount,
      }),
    });
  }

  await sleep(420);
  const randomCode = Math.random().toString(36).substring(2, 7).toUpperCase();
  return {
    bookingRef: `AM-${randomCode}`,
    createdAt: new Date().toISOString(),
    isTestBooking: true,
    status: 'CONFIRMED_TEST',
    flight,
    passengerName: payload.passengerName,
    passengerEmail: payload.passengerEmail,
    seatPreference: payload.seatPreference,
    passengersCount: payload.passengersCount,
    totalPrice: flight.price * payload.passengersCount,
  };
}

/** GET /api/booking/{reference} */
export async function getBookingByReference(
  reference: string
): Promise<TicketBooking | null> {
  if (API_BASE_URL) {
    return apiFetch<TicketBooking>(`/api/booking/${encodeURIComponent(reference)}`);
  }
  return null;
}

/** POST /api/rag/retrieve — Direct RAG knowledge retrieval endpoint */
export async function retrieveTravelDocs(
  query: string,
  topK = 3
): Promise<RagSource[]> {
  if (API_BASE_URL) {
    const res = await apiFetch<{ sources: RagSource[] }>('/api/rag/retrieve', {
      method: 'POST',
      body: JSON.stringify({ query, top_k: topK }),
    });
    return res.sources;
  }

  await sleep(220);
  return [
    {
      id: 'src-rag-placeholder',
      title: 'AeroMind Travel Policy Knowledge Base',
      section: 'Retrieved Policy Chunk (Mock)',
      score: 0.91,
      snippet: `Mock RAG result for "${query}". Connect ChromaDB + Gemini Embeddings in backend/app/rag/pipeline.py.`,
    },
  ];
}

/** POST /api/chat — Agentic RAG (LangGraph + ChromaDB + Tools) */
export async function sendChatMessage(
  message: string,
  sessionId: string,
  selectedFlight?: Flight | null
): Promise<ChatResponse> {
  if (API_BASE_URL) {
    return apiFetch<ChatResponse>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId,
        context: selectedFlight
          ? {
              flight_id: selectedFlight.id,
              flight_number: selectedFlight.flightNumber,
              route: `${selectedFlight.departureIata}-${selectedFlight.arrivalIata}`,
              cabin: selectedFlight.cabin,
            }
          : undefined,
      }),
    });
  }

  await sleep(580);
  const lower = message.toLowerCase();
  const flightLabel = selectedFlight
    ? `${selectedFlight.airlineName} **${selectedFlight.flightNumber}** (${selectedFlight.departureIata} → ${selectedFlight.arrivalIata})`
    : 'your selected route';

  if (lower.includes('baggage') || lower.includes('luggage') || lower.includes('carry')) {
    return {
      session_id: sessionId,
      tools_used: ['retrieve_travel_information'],
      reply: `### Baggage Allowance for ${flightLabel}

- **Carry-on:** ${selectedFlight?.amenities.carryOn ?? '1 × 8 kg cabin bag'} plus 1 personal item under the seat.
- **Checked Baggage:** ${selectedFlight?.amenities.checkedBag ?? '1 × 23 kg checked bag included'} (max linear dimensions 158 cm).
- **Overweight Fee:** Bags between 24–32 kg incur a standard €65 / \$75 airport surcharge unless flying **Business**.`,
      sources: [
        {
          id: 'src-bag-1',
          title: 'AeroMind Carrier Baggage Tariff 2026',
          section: 'Section 3.2 · Transatlantic Cabin & Checked Rules',
          score: 0.94,
          snippet:
            'Economy Standard transatlantic fares include 1 cabin bag (8 kg) and 1 checked bag (23 kg). Business fares expand allowance to 2 × 32 kg checked bags.',
        },
        {
          id: 'src-bag-2',
          title: 'IATA Cabin Size & Lithium Battery Guide',
          section: 'Section 1.4 · Carry-On Dimensions',
          score: 0.87,
          snippet:
            'Maximum cabin dimensions are 55 × 40 × 23 cm. Power banks under 100Wh must remain in carry-on luggage.',
        },
      ],
    };
  }

  if (lower.includes('delay') || lower.includes('risk') || lower.includes('on-time')) {
    const riskText = selectedFlight
      ? `**${selectedFlight.delayRisk.label}**`
      : '**Low Risk · ~14%**';
    return {
      session_id: sessionId,
      tools_used: ['predict_delay', 'retrieve_travel_information'],
      reply: `### Historical Delay Assessment

For ${flightLabel}, our historical ML model estimates ${riskText}.

- **Key drivers:** Morning departures out of East Coast hubs avoid afternoon convective weather buildup.
- **Buffer advice:** ${
        selectedFlight && selectedFlight.stops > 0
          ? 'Because this itinerary includes a transit stop, keep at least 75 minutes between gates.'
          : 'Nonstop routing eliminates missed-connection risk.'
      }

*Note: Historical ML estimate — not a guaranteed real-time flight outcome.*`,
      sources: [
        {
          id: 'src-dly-1',
          title: 'DOT & Eurocontrol 12-Month Punctuality Dataset',
          section: 'North Atlantic Corridor · Q3 Historical Aggregates',
          score: 0.92,
          snippet:
            'Morning transatlantic departures before 12:00 local show an 86–89% on-time arrival rate within 15 minutes of schedule.',
        },
      ],
    };
  }

  if (lower.includes('refund') || lower.includes('cancel') || lower.includes('policy')) {
    return {
      session_id: sessionId,
      tools_used: ['retrieve_travel_information'],
      reply: `### Refund & Change Policy

For ${flightLabel}, the fare policy is **${
      selectedFlight?.refundPolicy.label ?? 'Standard Change Fee'
    }**:

- **Details:** ${
      selectedFlight?.refundPolicy.details ??
      'Changes permitted prior to departure; 24-hour risk-free cancellation applies to all US-origin bookings.'
    }
- **24-Hour Rule:** Bookings made at least 7 days before departure can be voided within 24 hours for a 100% refund.`,
      sources: [
        {
          id: 'src-pol-1',
          title: 'Fare Rules & US DOT 24-Hour Cancellation Policy',
          section: 'Clause 4.1 · Voluntary Changes & Refunds',
          score: 0.96,
          snippet:
            'Passengers may cancel reservations within 24 hours of ticketing without penalty provided booking occurs 7+ days prior to departure.',
        },
      ],
    };
  }

  return {
    session_id: sessionId,
    tools_used: ['search_flights', 'retrieve_travel_information'],
    reply: `Here is a quick summary for ${flightLabel}:

- **Cabin & Price:** ${selectedFlight ? `${selectedFlight.cabin} · $${selectedFlight.price}` : 'Economy & Business options available'}
- **Routing:** ${selectedFlight ? `${selectedFlight.duration} (${selectedFlight.stopLabel})` : 'Nonstop and 1-stop connections'}
- **Refund Policy:** ${selectedFlight?.refundPolicy.label ?? 'Flexible options available'}

Ask me about **baggage allowances**, **delay risk factors**, or **refund/change policies** for specific citations.`,
    sources: [
      {
        id: 'src-gen-1',
        title: 'AeroMind Travel Policy Knowledge Base',
        section: 'Overview · Fare & Itinerary Guide',
        score: 0.89,
        snippet:
          'AeroMind aggregates carrier fare rules, historical punctuality signals, and baggage tariffs into verified policy citations.',
      },
    ],
  };
}
