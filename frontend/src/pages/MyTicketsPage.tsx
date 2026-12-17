import React, { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import {
  ArrowLeftRight,
  Check,
  FlaskConical,
  Plane,
  Sparkles,
  Ticket,
  Trash2,
  X,
} from 'lucide-react';
import { TicketBooking } from '../types';

interface MyTicketsPageProps {
  tickets: TicketBooking[];
  onGoToBookings: () => void;
  onDeleteTicket: (bookingRef: string) => void;
  onAskAi?: () => void;
}

const CURRENCY_SYMBOLS: Record<string, string> = {
  USD: '$',
  EUR: '€',
  GBP: '£',
};

const formatTicketDate = (iso: string): string => {
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return iso;
  const month = date.toLocaleDateString('en-US', { month: 'short' });
  const weekday = date.toLocaleDateString('en-US', { weekday: 'short' });
  return `${month} ${date.getDate()}, ${weekday}`;
};

const TicketQrCode: React.FC<{ value: string }> = ({ value }) => (
  <div className="flex justify-center">
    <QRCodeSVG
      value={value}
      size={112}
      level="M"
      bgColor="#FFFFFF"
      fgColor="#0F172A"
      aria-label={`QR code for booking ${value}`}
    />
  </div>
);

export const MyTicketsPage: React.FC<MyTicketsPageProps> = ({
  tickets,
  onGoToBookings,
  onDeleteTicket,
  onAskAi,
}) => {
  const [confirmingRef, setConfirmingRef] = useState<string | null>(null);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5">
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
        <div className="space-y-5">
          {tickets.map((t) => {
            const { flight } = t;
            const currency = flight.currency || t.currency || 'USD';
            const priceSymbol = CURRENCY_SYMBOLS[currency] ?? `${currency} `;
            const passengerNames =
              (t.passengers ?? [])
                .map((p) => p.name.trim())
                .filter(Boolean)
                .join(', ') || t.passengerName;
            const isConfirming = confirmingRef === t.bookingRef;

            return (
              <article
                key={t.bookingRef}
                className="relative mx-auto flex w-full max-w-2xl flex-col overflow-hidden rounded-3xl bg-white shadow-[0_10px_30px_-12px_rgba(15,23,42,0.25)] ring-1 ring-slate-100 sm:flex-row"
              >
                {/* Left: main ticket info */}
                <div className="min-w-0 flex-1 p-5 sm:p-6">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-lg bg-[#E6F2F0] px-2.5 py-1 font-mono text-xs font-bold text-[#0F6B5D]">
                        {t.bookingRef}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700">
                        <FlaskConical className="h-3 w-3" />
                        Test Booking
                      </span>
                    </div>

                    {isConfirming ? (
                      <div className="flex shrink-0 items-center gap-1">
                        <span className="text-[11px] font-medium text-slate-600">
                          Delete?
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmingRef(null);
                            onDeleteTicket(t.bookingRef);
                          }}
                          aria-label={`Confirm delete ${t.bookingRef}`}
                          className="rounded-full bg-rose-600 p-1.5 text-white transition hover:bg-rose-700"
                        >
                          <Check className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmingRef(null)}
                          aria-label="Cancel delete"
                          className="rounded-full bg-slate-100 p-1.5 text-slate-500 transition hover:bg-slate-200"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmingRef(t.bookingRef)}
                        aria-label={`Delete ticket ${t.bookingRef}`}
                        title="Delete ticket"
                        className="shrink-0 rounded-full p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>

                  {/* Route header */}
                  <div className="mt-4 text-center">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-3xl font-medium tracking-wide text-[#0F6B5D]">
                        {flight.departureIata}
                      </span>
                      <div className="flex flex-1 items-center gap-1 text-[#0F6B5D]">
                        <span className="h-px flex-1 border-t border-dashed border-[#9ED0C8]" />
                        <Plane className="h-4 w-4 shrink-0 -rotate-45" />
                        <span className="h-px flex-1 border-t border-dashed border-[#9ED0C8]" />
                      </div>
                      <span className="text-3xl font-medium tracking-wide text-[#0F6B5D]">
                        {flight.arrivalIata}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-400">
                      {flight.duration}
                    </div>

                    <div className="mt-2 flex items-center justify-center gap-1.5 text-sm font-semibold text-slate-900">
                      <span>{flight.departureCity}</span>
                      <ArrowLeftRight className="h-3.5 w-3.5 text-slate-500" />
                      <span>{flight.arrivalCity}</span>
                    </div>
                  </div>

                  {/* Info boxes */}
                  <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <div className="min-w-0 rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
                      <div className="text-[11px] text-slate-500">
                        {t.passengersCount > 1
                          ? 'Passenger names'
                          : 'Passenger name'}
                      </div>
                      <div className="break-words text-sm font-medium text-slate-900">
                        {passengerNames}
                      </div>
                    </div>
                    <div className="min-w-0 rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
                      <div className="text-[11px] text-slate-500">
                        Date for {t.passengersCount}{' '}
                        {t.passengersCount === 1 ? 'ticket' : 'tickets'}
                      </div>
                      <div className="break-words text-sm font-medium text-slate-900">
                        {formatTicketDate(flight.date)} · {flight.airlineName}{' '}
                        {flight.flightNumber}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Perforation: horizontal on small screens, vertical on wide screens */}
                <div className="relative sm:w-0">
                  <div className="relative border-t border-dashed border-slate-200 sm:hidden">
                    <span className="absolute -left-3 -top-3 h-6 w-6 rounded-full bg-[#F8FAFC]" />
                    <span className="absolute -right-3 -top-3 h-6 w-6 rounded-full bg-[#F8FAFC]" />
                  </div>
                  <div className="relative hidden h-full sm:block">
                    <div className="h-full border-l border-dashed border-slate-200" />
                    <span className="absolute -left-3 top-1/2 h-6 w-6 -translate-y-1/2 rounded-full bg-[#F8FAFC]" />
                  </div>
                </div>

                {/* Right: price + QR stub */}
                <div className="flex w-full shrink-0 flex-col justify-between gap-3 p-5 sm:w-52 sm:p-6">
                  <div>
                    <div className="text-xs text-slate-400">
                      {flight.cabin} · {flight.stopLabel}
                    </div>
                    <div className="mt-1 flex items-end justify-between gap-2 sm:block">
                      <span className="text-xs font-medium text-slate-700">
                        Price for {t.passengersCount}{' '}
                        {t.passengersCount === 1 ? 'ticket' : 'tickets'}
                      </span>
                      <div className="text-2xl font-semibold text-[#0F6B5D] sm:mt-1">
                        {priceSymbol}
                        {t.totalPrice}
                      </div>
                    </div>
                  </div>

                  {onAskAi && (
                    <button
                      type="button"
                      onClick={onAskAi}
                      className="inline-flex items-center justify-center gap-1.5 rounded-full bg-[#E6F2F0] px-3 py-1.5 text-xs font-semibold text-[#0F6B5D] transition hover:bg-[#D5EAE6]"
                    >
                      Ask AI a question
                      <Sparkles className="h-3.5 w-3.5" />
                    </button>
                  )}

                  <div>
                    <div className="mb-1.5 text-center text-xs font-medium text-slate-700">
                      Scan QR code
                    </div>
                    <TicketQrCode value={t.bookingRef} />
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
