import React from 'react';
import { FlaskConical, Plane, Ticket } from 'lucide-react';
import { TicketBooking } from '../types';

interface MyTicketsPageProps {
  tickets: TicketBooking[];
  onGoToBookings: () => void;
}

export const MyTicketsPage: React.FC<MyTicketsPageProps> = ({
  tickets,
  onGoToBookings,
}) => {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2">
          <Ticket className="h-4 w-4 text-[#0F6B5D]" />
          <h1 className="text-base font-semibold text-slate-900">My Tickets</h1>
        </div>
        <span className="text-xs text-slate-500">
          {tickets.length} {tickets.length === 1 ? 'reservation' : 'reservations'}
        </span>
      </div>

      {tickets.length === 0 ? (
        <div className="rounded-2xl border border-slate-200/80 bg-white p-8 text-center shadow-sm">
          <Plane className="mx-auto mb-3 h-8 w-8 text-slate-300" />
          <p className="text-sm font-semibold text-slate-800">
            No test tickets booked yet
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Select a flight in Bookings and click Choose Flight to create a Test Booking.
          </p>
          <button
            type="button"
            onClick={onGoToBookings}
            className="mt-4 rounded-xl bg-[#0F6B5D] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0C574B]"
          >
            Browse Flights
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {tickets.map((t) => (
            <div
              key={t.bookingRef}
              className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <span className="rounded-lg bg-[#E6F2F0] px-2.5 py-1 font-mono text-xs font-bold text-[#0F6B5D]">
                    {t.bookingRef}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700">
                    <FlaskConical className="h-3 w-3" />
                    Test Booking
                  </span>
                </div>
                <span className="text-sm font-bold text-slate-900">
                  ${t.totalPrice}
                </span>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <div className="text-slate-400">Flight</div>
                  <div className="font-semibold text-slate-900">
                    {t.flight.airlineName} · {t.flight.flightNumber}
                  </div>
                </div>
                <div>
                  <div className="text-slate-400">Route</div>
                  <div className="font-semibold text-slate-900">
                    {t.flight.departureIata} → {t.flight.arrivalIata}
                  </div>
                </div>
                <div>
                  <div className="text-slate-400">Passenger</div>
                  <div className="font-semibold text-slate-900">
                    {t.passengerName} ({t.passengersCount})
                  </div>
                </div>
                <div>
                  <div className="text-slate-400">Seat / Cabin</div>
                  <div className="font-semibold text-slate-900">
                    {t.seatPreference} · {t.flight.cabin}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
