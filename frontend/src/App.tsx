import { useEffect, useState } from 'react';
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
  DATE_STRIP_OPTIONS,
  createBooking,
  searchFlights,
  sendChatMessage,
} from './services/api';
import { Sidebar } from './components/Sidebar';
import { FlightDetailsPanel } from './components/FlightDetailsPanel';
import { BookingModal } from './components/BookingModal';
import { ToastContainer } from './components/ToastContainer';
import { ErrorBoundary } from './components/ErrorBoundary';
import { AssistantPanel } from './chatbot/AssistantPanel';
import { BookingsPage } from './pages/BookingsPage';
import { FlightStatusPage } from './pages/FlightStatusPage';
import { MyTicketsPage } from './pages/MyTicketsPage';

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

  // Search, flights & comparison state
  const [searchParams, setSearchParams] = useState<SearchParams>({
  from: 'New York (JFK)',
  to: 'London (LHR)',
  departDate: DATE_STRIP_OPTIONS[0].iso,
  hasReturn: false,
  returnDate: DATE_STRIP_OPTIONS[4].iso,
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

  const handleSendChat = async (text: string) => {
    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: formatTimeNow(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setChatLoading(true);

    try {
      const res = await sendChatMessage(text, sessionId, selectedFlight);
      if (res.session_id && res.session_id !== sessionId) {
        setSessionId(res.session_id);
      }
      const assistantMsg: ChatMessage = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        content: res.reply,
        timestamp: formatTimeNow(),
        sources: res.sources,
        toolsUsed: res.tools_used,
      };
      setMessages((prev) => [...prev, assistantMsg]);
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
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 lg:flex lg:h-screen lg:overflow-hidden">
      {/* 1. Left Sidebar */}
      <Sidebar
        activeNav={activeNav}
        ticketCount={tickets.length}
        onSelectNav={handleSelectNav}
        onOpenAiAssistant={handleOpenAiAssistant}
      />

      {/* 2. Center Workspace */}
      <main className="thin-scrollbar flex-1 overflow-y-auto p-4 sm:p-5 lg:p-6">
        <div className="mx-auto max-w-3xl space-y-4">
          <ErrorBoundary fallbackTitle="Unable to render this workspace view">
            {activeNav === 'status' ? (
              <FlightStatusPage onError={(msg) => pushToast('error', msg)} />
            ) : activeNav === 'tickets' ? (
              <MyTicketsPage
                tickets={tickets}
                onGoToBookings={() => handleSelectNav('bookings')}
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
          </ErrorBoundary>
        </div>
      </main>

      {/* 3. Right Panel (Flight Details & AeroMind AI Chat) */}
      <aside className="flex h-[620px] w-full flex-col border-t border-slate-200/80 bg-white lg:h-full lg:w-[370px] lg:shrink-0 lg:border-l lg:border-t-0 xl:w-[400px]">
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

        <div className="min-h-0 flex-1">
          <ErrorBoundary fallbackTitle="Right panel error">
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
          </ErrorBoundary>
        </div>
      </aside>

      {/* Booking Confirmation Modal (Test Booking) */}
      {/* Booking Confirmation Modal (Test Booking) */}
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

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}

export default App;
