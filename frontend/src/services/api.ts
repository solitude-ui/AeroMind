import {
  BookingRequest,
  ChatResponse,
  DateOption,
  DelayRisk,
  DelayRiskLevel,
  Flight,
  FlightStatusItem,
  FlightVerificationResult,
  OtpSendResult,
  RagSource,
  SearchParams,
  TicketBooking,
} from '../types';

/**
 * Configure VITE_API_BASE_URL in `.env` (e.g. http://localhost:8000) to connect
 * to the FastAPI backend. When empty, clean mock data is used automatically.
 */
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/$/, '');
const FALLBACK_API_BASE_URL = (import.meta.env.VITE_FALLBACK_API_BASE_URL ?? '').trim().replace(/\/$/, '');

const API_TIMEOUT_MS = 8000;
const CHAT_TIMEOUT_MS = 22000;
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));


// Generate date strip dynamically from departure date
export function getDateStripOptions(selectedDate: string): DateOption[] {
  if (!selectedDate) return [];

  const [year, month, day] = selectedDate.split('-').map(Number);
  const startDate = new Date(year, month - 1, day);

  if (
    !Number.isFinite(startDate.getTime()) ||
    startDate.getFullYear() !== year ||
    startDate.getMonth() !== month - 1 ||
    startDate.getDate() !== day
  ) {
    return [];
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
      minPrice: 0,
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

export const DELAY_DISCLAIMER =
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

  const baseFlights: Array<any> = [];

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

const MOCK_FLIGHT_STATUSES: FlightStatusItem[] = [];

async function fetchWithTimeout(
  url: string,
  options: RequestInit,
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Calls the primary API. On timeout or error status, tries the fallback API
 * (VITE_FALLBACK_API_BASE_URL) when it is set.
 */
async function apiFetch<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = API_TIMEOUT_MS
): Promise<T> {
  const bases = [API_BASE_URL, FALLBACK_API_BASE_URL].filter(Boolean);
  if (!bases.length) {
    throw new Error('No API base URL is configured.');
  }

  const requestOptions: RequestInit = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers ?? {}),
    },
  };

  let lastError: unknown = new Error('API request failed.');
  for (const base of bases) {
    try {
      const response = await fetchWithTimeout(
        `${base}${path}`,
        requestOptions,
        timeoutMs
      );
      if (!response.ok) {
        const text = await response.text().catch(() => '');
        let message = text || `Request failed with status ${response.status}`;
        try {
          const parsed = JSON.parse(text);
          if (parsed && typeof parsed.detail === 'string') {
            message = parsed.detail;
          }
        } catch {
          // Keep raw text when the body is not JSON.
        }
        throw new Error(message);
      }
      return (await response.json()) as T;
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError;
}

/** Calls the API when configured. Uses local mock data if it fails or times out. */
async function withOfflineFallback<T>(
  remote: () => Promise<T>,
  local: () => T | Promise<T>
): Promise<T> {
  if (!API_BASE_URL && !FALLBACK_API_BASE_URL) {
    return local();
  }
  try {
    return await remote();
  } catch (err) {
    console.warn('AeroMind API unavailable; using offline fallback.', err);
    return local();
  }
}

function localSearchFlights(params: SearchParams): Flight[] {
  const fromIata = extractIata(params.from, '');
  const toIata = extractIata(params.to, '');
  if (fromIata && toIata && fromIata === toIata) {
    throw new Error('Origin and destination airports cannot be the same.');
  }
  return buildMockFlights(params);
}

/** GET /api/flights/search */
export async function searchFlights(params: SearchParams): Promise<Flight[]> {
  const query = new URLSearchParams({
    from: extractIata(params.from, 'JFK'),
    to: extractIata(params.to, 'LHR'),
    depart_date: params.departDate,
    passengers: String(params.passengers),
    cabin: params.cabin,
    ...(params.hasReturn && params.returnDate ? { return_date: params.returnDate } : {}),
  });

  return withOfflineFallback(
    () => apiFetch<Flight[]>(`/api/flights/search?${query.toString()}`),
    () => localSearchFlights(params)
  );
}

/** POST /api/flights/verify — Rechecks price & availability before booking */
export async function verifyFlightOffer(
  flight: Flight,
  passengersCount: number
): Promise<FlightVerificationResult> {
  const fallback = (): FlightVerificationResult => ({
    flightId: flight.id,
    available: true,
    verifiedPrice: flight.price,
    currency: flight.currency,
    seatsRemaining: flight.seatsAvailable ?? 7,
    verifiedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    message: `Fare verified at $${flight.price}/passenger (${flight.seatsAvailable ?? 7} seats left).`,
  });

  return withOfflineFallback(
    () =>
      apiFetch<FlightVerificationResult>('/api/flights/verify', {
        method: 'POST',
        body: JSON.stringify({
          flight_id: flight.id,
          expected_price: flight.price,
          passengers_count: passengersCount,
        }),
      }),
    async () => {
      await sleep(260);
      return fallback();
    }
  );
}

interface DelayApiPrediction {
  flight_id?: string | null;
  delay_probability: number;
  delay_percent: number;
  base_rate_percent: number;
  vs_average_pp: number;
  risk_tier: 'Low' | 'Medium' | 'High';
  top_factors: Array<{ factor: string; effect: string; impact_pct_points: number }>;
  estimator_version?: string;
  disclaimer: string;
}

const DELAY_RISK_LEVEL: Record<string, DelayRiskLevel> = {
  Low: 'low',
  Medium: 'moderate',
  High: 'elevated',
};

/** Build the local departure datetime (YYYY-MM-DDTHH:MM:00) for the delay model. */
function flightDepartureDateTime(flight: Flight): string | null {
  if (!flight.date || !flight.departureTime) return null;
  const match = /^(\d{1,2}):(\d{2})/.exec(flight.departureTime.trim());
  if (!match) return null;
  return `${flight.date}T${match[1].padStart(2, '0')}:${match[2]}:00`;
}

function toDelayRisk(p: DelayApiPrediction): DelayRisk {
  return {
    level: DELAY_RISK_LEVEL[p.risk_tier] ?? 'low',
    probabilityPct: p.delay_percent,
    label: `${p.risk_tier} Risk - ${p.delay_percent}%`,
    disclaimer: p.disclaimer || DELAY_DISCLAIMER,
    modelVersion: p.estimator_version,
    riskTier: p.risk_tier,
    vsAveragePp: p.vs_average_pp,
    baseRatePct: p.base_rate_percent,
    topFactors: p.top_factors,
  };
}

/** POST /api/prediction/delay — ML delay risk for one flight */
export async function predictDelay(flight: Flight): Promise<DelayRisk> {
  const departureDatetime = flightDepartureDateTime(flight);
  if (!departureDatetime) return flight.delayRisk;
  return withOfflineFallback(
    async () => {
      const res = await apiFetch<DelayApiPrediction>('/api/prediction/delay', {
        method: 'POST',
        body: JSON.stringify({
          flight_id: flight.id,
          airline: flight.airlineName || flight.airlineCode,
          origin: flight.departureIata,
          destination: flight.arrivalIata,
          departure_datetime: departureDatetime,
        }),
      });
      return toDelayRisk(res);
    },
    async () => {
      await sleep(240);
      return flight.delayRisk;
    }
  );
}

/** POST /api/prediction/delay/batch — ML delay risk for a list of flights */
export async function predictDelayBatch(
  flights: Flight[]
): Promise<Record<string, DelayRisk>> {
  const risks: Record<string, DelayRisk> = {};
  if (!flights.length || (!API_BASE_URL && !FALLBACK_API_BASE_URL)) return risks;

  const payload = flights
    .map((flight) => {
      const departureDatetime = flightDepartureDateTime(flight);
      if (!departureDatetime) return null;
      return {
        flight_id: flight.id,
        airline: flight.airlineName || flight.airlineCode,
        origin: flight.departureIata,
        destination: flight.arrivalIata,
        departure_datetime: departureDatetime,
      };
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);
  if (!payload.length) return risks;

  try {
    const res = await apiFetch<{ predictions: DelayApiPrediction[] }>(
      '/api/prediction/delay/batch',
      {
        method: 'POST',
        body: JSON.stringify({ flights: payload }),
      },
      12000
    );
    for (const prediction of res.predictions ?? []) {
      if (prediction.flight_id) {
        risks[prediction.flight_id] = toDelayRisk(prediction);
      }
    }
  } catch (err) {
    console.warn('Delay model unavailable; keeping default delay risk.', err);
  }
  return risks;
}

/** GET /api/flights/status */
export async function getFlightStatus(query = ''): Promise<FlightStatusItem[]> {
  const qs = query.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';

  return withOfflineFallback(
    () => apiFetch<FlightStatusItem[]>(`/api/flights/status${qs}`, undefined, 6000),
    async () => {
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
  );
}

/** POST /api/booking/otp/send — sends a 6-digit code to the passenger email */
export async function sendBookingOtp(
  email: string,
  passengerName: string,
  bookingSessionId?: string
): Promise<OtpSendResult> {
  return withOfflineFallback(
    async () => {
      const res = await apiFetch<{
        booking_session_id: string;
        email: string;
        expires_in_seconds: number;
        resend_cooldown_seconds: number;
        resend_count: number;
        resends_remaining: number;
        dev_otp?: string | null;
        message: string;
      }>('/api/booking/otp/send', {
        method: 'POST',
        body: JSON.stringify({
          email,
          passenger_name: passengerName,
          booking_session_id: bookingSessionId,
        }),
      });
      return {
        bookingSessionId: res.booking_session_id,
        email: res.email,
        expiresInSeconds: res.expires_in_seconds,
        resendCooldownSeconds: res.resend_cooldown_seconds,
        resendCount: res.resend_count,
        resendsRemaining: res.resends_remaining,
        devOtp: res.dev_otp,
        message: res.message,
      };
    },
    async () => {
      await sleep(320);
      return {
        bookingSessionId: bookingSessionId ?? `local-${Date.now()}`,
        email,
        expiresInSeconds: 300,
        resendCooldownSeconds: 30,
        resendCount: bookingSessionId ? 1 : 0,
        resendsRemaining: 4,
        devOtp: null,
        message: `Offline mode: use any 6-digit code for ${email}.`,
      };
    }
  );
}

/** POST /api/booking/otp/verify — verifies the code on the backend */
export async function verifyBookingOtp(
  email: string,
  otp: string,
  bookingSessionId: string
): Promise<{ verified: boolean; message: string }> {
  return withOfflineFallback(
    async () => {
      const res = await apiFetch<{
        verified: boolean;
        booking_session_id: string;
        message: string;
      }>('/api/booking/otp/verify', {
        method: 'POST',
        body: JSON.stringify({
          email,
          otp,
          booking_session_id: bookingSessionId,
        }),
      });
      return { verified: res.verified, message: res.message };
    },
    async () => {
      await sleep(260);
      return { verified: true, message: 'Offline mode: email verified.' };
    }
  );
}

/** POST /api/booking/create */
export async function createBooking(
  flight: Flight,
  payload: BookingRequest
): Promise<TicketBooking> {
  return withOfflineFallback(
    () =>
      apiFetch<TicketBooking>('/api/booking/create', {
        method: 'POST',
        body: JSON.stringify({
          flight_id: flight.id,
          flight,
          passenger_name: payload.passengerName,
          passenger_email: payload.passengerEmail,
          passenger_phone: payload.passengerPhone,
          seat_preference: payload.seatPreference,
          passengers: payload.passengers,
          passengers_count: payload.passengersCount,
          total_price: flight.price * payload.passengersCount,
          currency: flight.currency,
          booking_session_id: payload.bookingSessionId,
        }),
      }),
    async () => {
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
  );
}

/** GET /api/booking/{reference} */
export async function getBookingByReference(
  reference: string
): Promise<TicketBooking | null> {
  if (API_BASE_URL || FALLBACK_API_BASE_URL) {
    try {
      return await apiFetch<TicketBooking>(
        `/api/booking/${encodeURIComponent(reference)}`
      );
    } catch (err) {
      console.warn('Booking lookup failed; using offline fallback.', err);
    }
  }
  return null;
}

/** POST /api/rag/retrieve — Direct RAG knowledge retrieval endpoint */
export async function retrieveTravelDocs(
  query: string,
  topK = 3
): Promise<RagSource[]> {
  const fallback = (): RagSource[] => [];

  return withOfflineFallback(
    async () => {
      const res = await apiFetch<{ sources: RagSource[] }>('/api/rag/retrieve', {
        method: 'POST',
        body: JSON.stringify({ query, top_k: topK }),
      });
      return res.sources;
    },
    async () => {
      await sleep(220);
      return fallback();
    }
  );
}

/** Build the selected-flight context sent with each chat request. */
function buildFlightContext(selectedFlight: Flight | null | undefined) {
  if (!selectedFlight) return undefined;
  const risk = selectedFlight.delayRisk;
  return {
    flight_id: selectedFlight.id,
    airline: selectedFlight.airlineName,
    flight_number: selectedFlight.flightNumber,
    route: `${selectedFlight.departureIata}-${selectedFlight.arrivalIata}`,
    origin_city: selectedFlight.departureCity,
    destination_city: selectedFlight.arrivalCity,
    departure_date: selectedFlight.date,
    departure_time: selectedFlight.departureTime,
    arrival_time: selectedFlight.arrivalTime,
    cabin: selectedFlight.cabin,
    price: `${selectedFlight.currency} ${selectedFlight.price}`,
    stops: selectedFlight.stops === 0 ? 'Non-stop' : `${selectedFlight.stops} stop(s)`,
    delay_risk: risk
      ? `${risk.label} (${risk.probabilityPct}%${risk.riskTier ? `, tier ${risk.riskTier}` : ''})`
      : undefined,
    refund_policy: selectedFlight.refundPolicy
      ? `${selectedFlight.refundPolicy.label}: ${selectedFlight.refundPolicy.details}`
      : undefined,
    carry_on: selectedFlight.amenities?.carryOn,
    checked_bag: selectedFlight.amenities?.checkedBag,
  };
}

/** POST /api/chat/stream — stream reply tokens as they arrive (SSE) */
export async function streamChatMessage(
  message: string,
  sessionId: string,
  selectedFlight: Flight | null | undefined,
  onToken: (text: string) => void
): Promise<ChatResponse> {
  const base = API_BASE_URL || FALLBACK_API_BASE_URL;
  if (!base) {
    throw new Error('No API base URL is configured.');
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), CHAT_TIMEOUT_MS * 3);
  try {
    const response = await fetch(`${base}/api/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({
        message,
        session_id: sessionId,
        context: buildFlightContext(selectedFlight),
      }),
    });
    if (!response.ok || !response.body) {
      throw new Error(`Chat stream failed with status ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let final: ChatResponse | null = null;
    let streamed = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary = buffer.indexOf('\n\n');
      while (boundary >= 0) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf('\n\n');
        for (const line of frame.split('\n')) {
          if (!line.startsWith('data:')) continue;
          const data = line.slice(5).trim();
          if (!data) continue;
          let event: any;
          try {
            event = JSON.parse(data);
          } catch {
            continue;
          }
          if (event.type === 'token' && typeof event.text === 'string') {
            streamed += event.text;
            onToken(event.text);
          } else if (event.type === 'done') {
            final = {
              session_id: event.session_id ?? sessionId,
              reply: event.reply ?? streamed,
              status: event.status,
              sources: event.sources ?? [],
              tools_used: event.tools_used ?? [],
            };
          }
        }
      }
    }

    if (final) return final;
    if (streamed.trim()) {
      return { session_id: sessionId, reply: streamed, status: 'success' };
    }
    throw new Error('Chat stream ended without a reply.');
  } finally {
    clearTimeout(timer);
  }
}

/** POST /api/chat — Agentic RAG (LangGraph + ChromaDB + Tools) */
export async function sendChatMessage(
  message: string,
  sessionId: string,
  selectedFlight?: Flight | null
): Promise<ChatResponse> {
  if (API_BASE_URL || FALLBACK_API_BASE_URL) {
    try {
      return await apiFetch<ChatResponse>(
        '/api/chat',
        {
          method: 'POST',
          body: JSON.stringify({
            message,
            session_id: sessionId,
            context: buildFlightContext(selectedFlight),
          }),
        },
        CHAT_TIMEOUT_MS
      );
    } catch (err) {
      console.warn('Chat API unavailable; using offline fallback.', err);
    }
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

