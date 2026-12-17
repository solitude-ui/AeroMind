import { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { Plane, Sparkles } from 'lucide-react';
import {
  BookingRequest,
  ChatMessage,
  Flight,
  NavSection,
  RightPanelTab,
  SearchParams,
  TicketBooking,
  ToastAlert,
} from './types';
import {
  getDateStripOptions,
  createBooking,
  predictDelayBatch,
  searchFlights,
  sendChatMessage,
  streamChatMessage,
} from './services/api';
import { Sidebar } from './components/Sidebar';
import { ToastContainer } from './components/ToastContainer';
import { ErrorBoundary } from './components/ErrorBoundary';

// Split heavy panels and pages into separate chunks for a faster build and load.
const FlightDetailsPanel = lazy(() =>
  import('./components/FlightDetailsPanel').then((m) => ({ default: m.FlightDetailsPanel }))
);
const BookingModal = lazy(() =>
  import('./components/BookingModal').then((m) => ({ default: m.BookingModal }))
);
const AssistantPanel = lazy(() =>
  import('./chatbot/AssistantPanel').then((m) => ({ default: m.AssistantPanel }))
);
const BookingsPage = lazy(() =>
  import('./pages/BookingsPage').then((m) => ({ default: m.BookingsPage }))
);
const FlightStatusPage = lazy(() =>
  import('./pages/FlightStatusPage').then((m) => ({ default: m.FlightStatusPage }))
);
const MyTicketsPage = lazy(() =>
  import('./pages/MyTicketsPage').then((m) => ({ default: m.MyTicketsPage }))
);

const PanelFallback = () => (
  <div className="flex h-full items-center justify-center p-6 text-xs text-slate-400">
    Loading...
  </div>
);

function createSessionId(): string {
  return `sess_${Math.random().toString(36).slice(2, 10)}`;
}


function formatTimeNow(): string {
  return new Date().toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });
}

const INITIAL_ASSISTANT_MESSAGE: ChatMessage = {
  id: 'welcome-msg',
  role: 'assistant',
  content:
    'Hi! I am **AeroMind AI**. Select any flight or ask me about baggage rules, historical delay risk, or refund policies.',
  timestamp: 'Now',
};

export function App() {
  const [activeNav, setActiveNav] = useState<NavSection>('bookings');
  const [rightTab, setRightTab] = useState<RightPanelTab>('details');
  const [aiFocusTrigger, setAiFocusTrigger] = useState(0);
  const rightPanelRef = useRef<HTMLElement>(null);

  const scrollToPanel = () => {
    if (typeof window === 'undefined') return;
    if (!window.matchMedia('(max-width: 1023px)').matches) return;
    window.setTimeout(() => {
      rightPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 80);
  };

  // Search, flights & comparison state
  const getTodayIso = (): string => {
    const today = new Date();
    return [
      today.getFullYear(),
      String(today.getMonth() + 1).padStart(2, '0'),
      String(today.getDate()).padStart(2, '0'),
    ].join('-');
  };
  const defaultDepart = getTodayIso();
  const defaultDates = getDateStripOptions(defaultDepart);

  const [searchParams, setSearchParams] = useState<SearchParams>({
    from: '',
    to: '',
    departDate: defaultDepart,
    hasReturn: false,
    returnDate: defaultDates[4] ? defaultDates[4].iso : defaultDepart,
    passengers: 1,
    adultCount: 1,
    childCount: 0,
    infantCount: 0,
    cabin: 'Economy',
  });
  const [flights, setFlights] = useState<Flight[]>([]);
  const [selectedFlight, setSelectedFlight] = useState<Flight | null>(null);
  const [comparedFlights, setComparedFlights] = useState<Flight[]>([]);
  const [flightsLoading, setFlightsLoading] = useState(true);
  const [flightsError, setFlightsError] = useState<string | null>(null);

  // Booking modal & tickets state
  const [bookingModalOpen, setBookingModalOpen] = useState(false);
  const [tickets, setTickets] = useState<TicketBooking[]>([]);

  // AI chat state
  const [sessionId, setSessionId] = useState<string>(() => createSessionId());
  const [messages, setMessages] = useState<ChatMessage[]>([
    INITIAL_ASSISTANT_MESSAGE,
  ]);
  const [chatLoading, setChatLoading] = useState(false);

  // Toast alerts
  const [toasts, setToasts] = useState<ToastAlert[]>([]);

  const pushToast = (type: ToastAlert['type'], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  };

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const applyDelayRisks = async (list: Flight[]) => {
    const risks = await predictDelayBatch(list);
    if (!Object.keys(risks).length) return;
    const withRisk = (flight: Flight): Flight =>
      risks[flight.id] ? { ...flight, delayRisk: risks[flight.id] } : flight;
    const ids = new Set(list.map((f) => f.id));
    setFlights((prev) =>
      prev
        .map((f) => (ids.has(f.id) ? withRisk(f) : f))
        .sort((a, b) => a.delayRisk.probabilityPct - b.delayRisk.probabilityPct)
    );
    setSelectedFlight((prev) => (prev && risks[prev.id] ? withRisk(prev) : prev));
    setComparedFlights((prev) => prev.map((f) => (risks[f.id] ? withRisk(f) : f)));
  };

  const runFlightSearch = async (paramsToUse: SearchParams) => {
    setFlightsLoading(true);
    setFlightsError(null);
    try {
      const results = await searchFlights(paramsToUse);
      setFlights(results);
      setComparedFlights([]);
      setSelectedFlight((prev) => {
        if (!results.length) return null;
        return results.find((f) => f.id === prev?.id) ?? results[0];
      });
      void applyDelayRisks(results);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : 'Unable to fetch flights. Please try again.';
      setFlightsError(msg);
      pushToast('error', msg);
    } finally {
      setFlightsLoading(false);
    }
  };

  useEffect(() => {
    void runFlightSearch(searchParams);
    // Initial load only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  
  const handleSelectNav = (nav: NavSection) => {
  setActiveNav(nav);
  if (nav === 'assistant') scrollToPanel();

  if (nav === 'assistant') {
    setRightTab('assistant');
    setAiFocusTrigger((c) => c + 1);
  } else {
    // Close AI Assistant and show Flight Details
    setRightTab('details');
  }
};


  const handleOpenAiAssistant = () => {
    setRightTab('assistant');
    scrollToPanel();
    setAiFocusTrigger((c) => c + 1);
  };

  const handleSwapAirports = () => {
    setSearchParams((prev) => ({
      ...prev,
      from: prev.to,
      to: prev.from,
    }));
  };

  const handleSelectDate = (isoDate: string) => {
    const nextParams = { ...searchParams, departDate: isoDate };
    setSearchParams(nextParams);
    void runFlightSearch(nextParams);
  };

  const handleSelectFlight = (flight: Flight) => {
    scrollToPanel();
    setSelectedFlight(flight);
    setRightTab('details');
  };

  const handleToggleCompare = (flight: Flight) => {
    setComparedFlights((prev) => {
      if (prev.some((f) => f.id === flight.id)) {
        return prev.filter((f) => f.id !== flight.id);
      }
      if (prev.length >= 3) {
        pushToast('info', 'You can compare up to 3 flights at a time.');
        return prev;
      }
      return [...prev, flight];
    });
  };

  const handleConfirmBooking = async (
    flight: Flight,
    payload: BookingRequest
  ): Promise<TicketBooking> => {
    const ticket = await createBooking(flight, payload);
    setTickets((prev) => [ticket, ...prev]);
    pushToast(
      'success',
      `Test Booking ${ticket.bookingRef} confirmed and added to My Tickets.`
    );
    return ticket;
  };

  const handleDeleteTicket = (bookingRef: string) => {
    setTickets((prev) => prev.filter((t) => t.bookingRef !== bookingRef));
    pushToast('info', `Test Booking ${bookingRef} deleted.`);
  };

  const handleSendChat = async (text: string) => {
    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: formatTimeNow(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setChatLoading(true);

    const assistantId = `ai-${Date.now()}`;
    let streamed = '';

    const appendToken = (chunk: string) => {
      streamed += chunk;
      setMessages((prev) => {
        if (prev.some((m) => m.id === assistantId)) {
          return prev.map((m) =>
            m.id === assistantId ? { ...m, content: m.content + chunk } : m
          );
        }
        return [
          ...prev,
          {
            id: assistantId,
            role: 'assistant',
            content: chunk,
            timestamp: formatTimeNow(),
          },
        ];
      });
    };

    try {
      let res;
      try {
        res = await streamChatMessage(text, sessionId, selectedFlight, appendToken);
      } catch (streamErr) {
        console.warn('Chat stream unavailable; using request fallback.', streamErr);
        res = await sendChatMessage(text, sessionId, selectedFlight);
      }
      if (res.session_id && res.session_id !== sessionId) {
        setSessionId(res.session_id);
      }
      setMessages((prev) => {
        if (prev.some((m) => m.id === assistantId)) {
          return prev.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  content: streamed ? streamed : res.reply,
                  sources: res.sources,
                  toolsUsed: res.tools_used,
                }
              : m
          );
        }
        return [
          ...prev,
          {
            id: assistantId,
            role: 'assistant',
            content: res.reply,
            timestamp: formatTimeNow(),
            sources: res.sources,
            toolsUsed: res.tools_used,
          },
        ];
      });
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : 'AeroMind AI failed to respond. Please try again.';
      pushToast('error', msg);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: `**Connection notice:** ${msg}`,
          timestamp: formatTimeNow(),
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleResetSession = () => {
    setSessionId(createSessionId());
    setMessages([INITIAL_ASSISTANT_MESSAGE]);
    pushToast('info', 'Started a fresh AeroMind AI session.');
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#F8FAFC] text-slate-900 lg:flex lg:h-screen lg:overflow-hidden">
      {/* Mobile top header */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 py-2.5 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F6B5D] text-white shadow-sm">
            <Plane className="h-4 w-4 -rotate-12" />
          </div>
          <div className="leading-tight">
            <span className="block text-sm font-bold tracking-tight text-slate-900">AeroMind</span>
            <span className="block text-[10px] font-medium text-slate-400">Travel Copilot</span>
          </div>
        </div>
        <button
          type="button"
          onClick={handleOpenAiAssistant}
          className="inline-flex items-center gap-1.5 rounded-full bg-[#E6F2F0] px-3 py-1.5 text-[11px] font-semibold text-[#0F6B5D]"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Ask AI
        </button>
      </header>

      {/* 1. Left Sidebar */}
      <Sidebar
        activeNav={activeNav}
        ticketCount={tickets.length}
        onSelectNav={handleSelectNav}
        onOpenAiAssistant={handleOpenAiAssistant}
      />

      {/* 2. Center Workspace */}
      <main className="thin-scrollbar min-w-0 flex-1 overflow-y-auto p-3 pb-24 sm:p-5 lg:p-6">
        <div className="mx-auto max-w-3xl space-y-4">
          <ErrorBoundary fallbackTitle="Unable to render this workspace view">
            <Suspense fallback={<PanelFallback />}>
              {activeNav === 'status' ? (
                <FlightStatusPage onError={(msg) => pushToast('error', msg)} />
              ) : activeNav === 'tickets' ? (
                <MyTicketsPage
                  tickets={tickets}
                  onGoToBookings={() => handleSelectNav('bookings')}
                  onDeleteTicket={handleDeleteTicket}
                  onAskAi={handleOpenAiAssistant}
                />
              ) : (
                <BookingsPage
                  searchParams={searchParams}
                  flights={flights}
                  selectedFlight={selectedFlight}
                  comparedFlights={comparedFlights}
                  flightsLoading={flightsLoading}
                  flightsError={flightsError}
                  onSearchParamsChange={setSearchParams}
                  onSwapAirports={handleSwapAirports}
                  onSearch={() => void runFlightSearch(searchParams)}
                  onSelectDate={handleSelectDate}
                  onSelectFlight={handleSelectFlight}
                  onToggleCompare={handleToggleCompare}
                  onRemoveCompare={(id) =>
                    setComparedFlights((prev) => prev.filter((f) => f.id !== id))
                  }
                  onClearCompare={() => setComparedFlights([])}
                />
              )}
            </Suspense>
          </ErrorBoundary>
        </div>
      </main>

      {/* 3. Right Panel (Flight Details & AeroMind AI Chat) */}
      <aside ref={rightPanelRef} className="flex w-full scroll-mt-14 flex-col border-t border-slate-200/80 bg-white lg:h-full lg:w-[370px] lg:shrink-0 lg:scroll-mt-0 lg:border-l lg:border-t-0 xl:w-[400px]">
        <div className="border-b border-slate-200/80 p-3">
          <div className="grid grid-cols-2 rounded-xl bg-[#F8FAFC] p-1">
            <button
              type="button"
              onClick={() => setRightTab('details')}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                rightTab === 'details'
                  ? 'bg-[#0F6B5D] text-white shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Flight Details
            </button>
            <button
              type="button"
              onClick={() => setRightTab('assistant')}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                rightTab === 'assistant'
                  ? 'bg-[#0F6B5D] text-white shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              AI Assistant
            </button>
          </div>
        </div>

        <div className={`min-h-0 flex-1 ${rightTab === 'assistant' ? 'h-[70vh] lg:h-auto' : ''}`}>
          <ErrorBoundary fallbackTitle="Right panel error">
            <Suspense fallback={<PanelFallback />}>
              {rightTab === 'details' ? (
                <FlightDetailsPanel
                  flight={selectedFlight}
                  passengers={searchParams.passengers}
                  onChooseFlight={() => setBookingModalOpen(true)}
                />
              ) : (
                <AssistantPanel
                  messages={messages}
                  sessionId={sessionId}
                  isLoading={chatLoading}
                  selectedFlight={selectedFlight}
                  focusTrigger={aiFocusTrigger}
                  onSendMessage={(text) => void handleSendChat(text)}
                  onResetSession={handleResetSession}
                />
              )}
            </Suspense>
          </ErrorBoundary>
        </div>
      </aside>

      {/* Booking Confirmation Modal (Test Booking) */}
      {bookingModalOpen && (
        <Suspense fallback={null}>
          <BookingModal
            flight={selectedFlight}
            passengersCount={searchParams.passengers}
            adultCount={searchParams.adultCount}
            childCount={searchParams.childCount}
            infantCount={searchParams.infantCount}
            isOpen={bookingModalOpen}
            onClose={() => setBookingModalOpen(false)}
            onConfirmBooking={handleConfirmBooking}
          />
        </Suspense>
      )}

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}

export default App;
