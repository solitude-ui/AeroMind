import React, { useEffect, useState } from 'react';
import { CheckCircle2, FlaskConical, ShieldCheck, X } from 'lucide-react';
import {
  BookingRequest,
  Flight,
  FlightVerificationResult,
  TicketBooking,
} from '../types';
import { verifyFlightOffer } from '../services/api';

interface BookingModalProps {
  flight: Flight | null;
  passengersCount: number;
  isOpen: boolean;
  onClose: () => void;
  onConfirmBooking: (flight: Flight, payload: BookingRequest) => Promise<TicketBooking>;
}

export const BookingModal: React.FC<BookingModalProps> = ({
  flight,
  passengersCount,
  isOpen,
  onClose,
  onConfirmBooking,
}) => {
  const [passengerName, setPassengerName] = useState('Alex Mercer');
  const [passengerEmail, setPassengerEmail] = useState('alex.mercer@example.com');
  const [passengerPhone, setPassengerPhone] = useState('+1 555-0148');
  const [seatPreference, setSeatPreference] = useState<'Window' | 'Aisle' | 'Any'>('Window');
  const [submitting, setSubmitting] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verification, setVerification] = useState<FlightVerificationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmedTicket, setConfirmedTicket] = useState<TicketBooking | null>(null);

  useEffect(() => {
    if (!isOpen || !flight) {
      setVerification(null);
      return;
    }

    let cancelled = false;
    setVerifying(true);
    setError(null);
    verifyFlightOffer(flight, passengersCount)
      .then((res) => {
        if (!cancelled) {
          setVerification(res);
          if (!res.available) {
            setError('This flight offer is no longer available.');
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : 'Unable to verify current offer price.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setVerifying(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, flight, passengersCount]);

  if (!isOpen || !flight) return null;

  const activeUnitPrice = verification?.verifiedPrice ?? flight.price;
  const totalPrice = activeUnitPrice * passengersCount;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!passengerName.trim() || !passengerEmail.trim()) {
      setError('Please enter passenger name and email.');
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const ticket = await onConfirmBooking(flight, {
        flightId: flight.id,
        passengerName: passengerName.trim(),
        passengerEmail: passengerEmail.trim(),
        passengerPhone: passengerPhone.trim(),
        seatPreference,
        passengersCount,
      });
      setConfirmedTicket(ticket);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to complete test booking.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleClose = () => {
    setConfirmedTicket(null);
    setError(null);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="booking-modal-title"
    >
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2">
            <h2 id="booking-modal-title" className="text-base font-bold text-slate-900">
              {confirmedTicket ? 'Booking Confirmed' : 'Passenger Details'}
            </h2>
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700">
              <FlaskConical className="h-3 w-3" />
              Test Booking
            </span>
          </div>
          <button
            type="button"
            onClick={handleClose}
            className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close booking modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {confirmedTicket ? (
          <div className="space-y-4 p-5">
            <div className="flex items-center gap-3 rounded-xl bg-emerald-50 p-3.5 text-emerald-800">
              <CheckCircle2 className="h-6 w-6 shrink-0 text-emerald-600" />
              <div>
                <div className="text-sm font-bold">
                  Test Booking Reference: {confirmedTicket.bookingRef}
                </div>
                <div className="text-xs text-emerald-700">
                  Saved to My Tickets (simulated reservation — no real charge).
                </div>
              </div>
            </div>

            <div className="space-y-2 rounded-xl border border-slate-200 bg-[#F8FAFC] p-3.5 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">Flight</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.flight.airlineName} · {confirmedTicket.flight.flightNumber}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Route</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.flight.departureIata} → {confirmedTicket.flight.arrivalIata}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Passenger</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.passengerName} ({confirmedTicket.passengersCount})
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Seat Preference</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.seatPreference}
                </span>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2">
                <span className="font-semibold text-slate-700">Total Paid (Test)</span>
                <span className="font-bold text-[#0F6B5D]">
                  ${confirmedTicket.totalPrice}
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={handleClose}
              className="w-full rounded-xl bg-[#0F6B5D] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0C574B]"
            >
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4 p-5">
            {/* Compact Flight Summary + Offer Verification */}
            <div className="space-y-2 rounded-xl border border-slate-200 bg-[#F8FAFC] px-3.5 py-2.5 text-xs">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-semibold text-slate-900">
                    {flight.departureIata} → {flight.arrivalIata} · {flight.flightNumber}
                  </div>
                  <div className="text-slate-500">
                    {flight.departureTime} – {flight.arrivalTime} · {flight.cabin}
                  </div>
                </div>
                <div className="text-right font-bold text-[#0F6B5D]">
                  ${totalPrice}
                </div>
              </div>

              <div className="flex items-center gap-1.5 border-t border-slate-200/80 pt-2 text-[11px]">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#0F6B5D]" />
                {verifying ? (
                  <span className="text-slate-500">
                    Verifying live price &amp; seat availability...
                  </span>
                ) : verification ? (
                  <span className="text-emerald-700">{verification.message}</span>
                ) : (
                  <span className="text-slate-500">Offer check pending</span>
                )}
              </div>
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Full Name (as on passport)
              </label>
              <input
                type="text"
                required
                value={passengerName}
                onChange={(e) => setPassengerName(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Email
                </label>
                <input
                  type="email"
                  required
                  value={passengerEmail}
                  onChange={(e) => setPassengerEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Phone
                </label>
                <input
                  type="tel"
                  value={passengerPhone}
                  onChange={(e) => setPassengerPhone(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Seat Preference
              </label>
              <div className="grid grid-cols-3 gap-2">
                {(['Window', 'Aisle', 'Any'] as const).map((pref) => (
                  <button
                    key={pref}
                    type="button"
                    onClick={() => setSeatPreference(pref)}
                    className={`rounded-xl border px-3 py-2 text-xs font-medium transition ${
                      seatPreference === pref
                        ? 'border-[#0F6B5D] bg-[#E6F2F0] text-[#0F6B5D]'
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {pref}
                  </button>
                ))}
              </div>
            </div>

            <p className="text-[11px] text-slate-400">
              This is a simulated <strong>Test Booking</strong> requiring explicit confirmation. No real ticket is issued.
            </p>

            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={handleClose}
                className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || verifying || verification?.available === false}
                className="flex-1 rounded-xl bg-[#0F6B5D] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0C574B] disabled:opacity-60"
              >
                {submitting ? 'Confirming...' : 'Confirm Test Booking'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
