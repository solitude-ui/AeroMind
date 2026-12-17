
import React, { useEffect, useState } from 'react';
import { CheckCircle2, FlaskConical, ShieldCheck, X } from 'lucide-react';
import {
  BookingRequest,
  Flight,
  FlightVerificationResult,
  OtpSendResult,
  PassengerDetails,
  PassengerType,
  SeatPreference,
  TicketBooking,
} from '../types';
import {
  sendBookingOtp,
  verifyBookingOtp,
  verifyFlightOffer,
} from '../services/api';

interface BookingModalProps {
  flight: Flight | null;
  passengersCount: number;
  adultCount: number;
  childCount: number;
  infantCount: number;
  isOpen: boolean;
  onClose: () => void;
  onConfirmBooking: (
    flight: Flight,
    payload: BookingRequest
  ) => Promise<TicketBooking>;
}

const createPassengers = (
  adults: number,
  children: number,
  infants: number
): PassengerDetails[] => {
  const types: PassengerType[] = [
    ...Array(adults).fill('Adult'),
    ...Array(children).fill('Child'),
    ...Array(infants).fill('Infant'),
  ];

  return types.map((type, index) => ({
    id: index + 1,
    name: '',
    type,
    seatPreference: 'Any',
  }));
};

export const BookingModal: React.FC<BookingModalProps> = ({
  flight,
  passengersCount,
  adultCount,
  childCount,
  infantCount,
  isOpen,
  onClose,
  onConfirmBooking,
}) => {
  const [passengers, setPassengers] = useState<PassengerDetails[]>(() =>
    createPassengers(adultCount, childCount, infantCount)
  );

  const [passengerEmail, setPassengerEmail] = useState('');
  const [passengerPhone, setPassengerPhone] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verification, setVerification] =
    useState<FlightVerificationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmedTicket, setConfirmedTicket] =
    useState<TicketBooking | null>(null);

  // OTP verification step
  const [step, setStep] = useState<'details' | 'otp'>('details');
  const [otp, setOtp] = useState('');
  const [otpSession, setOtpSession] = useState<OtpSendResult | null>(null);
  const [otpError, setOtpError] = useState<string | null>(null);
  const [otpInfo, setOtpInfo] = useState<string | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [sendingOtp, setSendingOtp] = useState(false);
  const [verifyingOtp, setVerifyingOtp] = useState(false);

  // Countdown timers for OTP expiry and resend cooldown.
  useEffect(() => {
    if (!isOpen) return;
    const timer = setInterval(() => {
      setSecondsLeft((s) => (s > 0 ? s - 1 : 0));
      setResendCooldown((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [isOpen]);

  // Generate passenger forms whenever passenger counts change.
  useEffect(() => {
    setPassengers(createPassengers(adultCount, childCount, infantCount));
  }, [adultCount, childCount, infantCount]);

  // Verify flight offer.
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
            err instanceof Error
              ? err.message
              : 'Unable to verify current offer price.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setVerifying(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, flight, passengersCount]);

  if (!isOpen || !flight) return null;

  const activeUnitPrice = verification?.verifiedPrice ?? flight.price;
  const totalPrice = activeUnitPrice * passengersCount;

  const updatePassengerName = (id: number, name: string) => {
    setPassengers((prev) =>
      prev.map((p) => (p.id === id ? { ...p, name } : p))
    );
  };

  const updateSeatPreference = (
    id: number,
    preference: SeatPreference
  ) => {
    setPassengers((prev) =>
      prev.map((p) =>
        p.id === id ? { ...p, seatPreference: preference } : p
      )
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (passengers.length !== passengersCount) {
      setError('Passenger count does not match the selected booking.');
      return;
    }

    if (passengers.some((p) => !p.name.trim())) {
      setError('Please enter the name of every passenger.');
      return;
    }

    if (!passengerEmail.trim()) {
      setError('Please enter your email address.');
      return;
    }

    setError(null);
    setSubmitting(true);

    try {
      // Step 2: send a 6-digit OTP to the passenger email.
      const session = await sendBookingOtp(
        passengerEmail.trim(),
        passengers[0]?.name.trim() || 'traveler'
      );
      setOtpSession(session);
      setOtp('');
      setOtpError(null);
      setOtpInfo(session.message);
      setSecondsLeft(session.expiresInSeconds);
      setResendCooldown(session.resendCooldownSeconds);
      setStep('otp');
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to send the verification email.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendOtp = async () => {
    if (!otpSession || resendCooldown > 0 || sendingOtp) return;
    setOtpError(null);
    setSendingOtp(true);
    try {
      const session = await sendBookingOtp(
        passengerEmail.trim(),
        passengers[0]?.name.trim() || 'traveler',
        otpSession.bookingSessionId
      );
      setOtpSession(session);
      setOtp('');
      setOtpInfo(session.message);
      setSecondsLeft(session.expiresInSeconds);
      setResendCooldown(session.resendCooldownSeconds);
    } catch (err) {
      setOtpError(
        err instanceof Error ? err.message : 'Unable to resend the code.'
      );
    } finally {
      setSendingOtp(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otpSession) return;
    if (!/^\d{6}$/.test(otp.trim())) {
      setOtpError('Please enter the 6-digit code.');
      return;
    }

    setOtpError(null);
    setVerifyingOtp(true);

    try {
      // Step 3: verify the OTP on the backend.
      await verifyBookingOtp(
        passengerEmail.trim(),
        otp.trim(),
        otpSession.bookingSessionId
      );

      // Step 4: complete the booking with the verified session id.
      const passengerList = passengers.map((p) => ({
        ...p,
        name: p.name.trim(),
      }));

      const ticket = await onConfirmBooking(flight, {
        flightId: flight.id,
        passengers: passengerList,
        passengerEmail: passengerEmail.trim(),
        passengerPhone: passengerPhone.trim(),
        passengersCount,

        // Compatibility fields for existing booking components.
        passengerName: passengerList[0]?.name ?? '',
        seatPreference: passengerList[0]?.seatPreference ?? 'Any',
        bookingSessionId: otpSession.bookingSessionId,
      });

      setConfirmedTicket(ticket);
    } catch (err) {
      setOtpError(
        err instanceof Error
          ? err.message
          : 'Unable to verify the code or complete the booking.'
      );
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleClose = () => {
    setConfirmedTicket(null);
    setError(null);
    setStep('details');
    setOtp('');
    setOtpSession(null);
    setOtpError(null);
    setOtpInfo(null);
    setSecondsLeft(0);
    setResendCooldown(0);
    onClose();
  };

  const formatCountdown = (totalSeconds: number) => {
    const m = Math.floor(totalSeconds / 60);
    const s = totalSeconds % 60;
    return `${m}:${String(s).padStart(2, '0')}`;
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-2 backdrop-blur-[1px] sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="booking-modal-title"
    >
      <div className="thin-scrollbar max-h-[92dvh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-xl sm:max-h-[90vh]">

        {/* Header */}
        <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-white px-4 py-3.5 sm:px-5 sm:py-4">
          <div className="flex items-center gap-2">
            <h2
              id="booking-modal-title"
              className="text-base font-bold text-slate-900"
            >
              {confirmedTicket
                ? 'Booking Confirmed'
                : step === 'otp'
                  ? 'Verify Your Email'
                  : 'Passenger Details'}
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

        {/* Booking Confirmation */}
        {confirmedTicket ? (
          <div className="space-y-4 p-4 sm:p-5">
            <div className="flex items-center gap-3 rounded-xl bg-emerald-50 p-3.5 text-emerald-800">
              <CheckCircle2 className="h-6 w-6 shrink-0 text-emerald-600" />

              <div>
                <div className="text-sm font-bold">
                  Test Booking Reference: {confirmedTicket.bookingRef}
                </div>

                <div className="text-xs text-emerald-700">
                  Your PDF ticket was {confirmedTicket.emailStatus === 'FAILED'
                    ? 'generated, but the confirmation email failed to send.'
                    : `emailed to ${confirmedTicket.passengerEmail}.`}
              </div>
              </div>
            </div>

            <div className="space-y-3 rounded-xl border border-slate-200 bg-[#F8FAFC] p-3.5 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">Flight</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.flight.airlineName} ·{' '}
                  {confirmedTicket.flight.flightNumber}
                </span>
              </div>

              <div className="flex justify-between">
                <span className="text-slate-500">Route</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.flight.departureIata} →{' '}
                  {confirmedTicket.flight.arrivalIata}
                </span>
              </div>

              <div className="border-t border-slate-200 pt-3">
                <div className="mb-2 font-bold text-slate-800">
                  Passengers ({confirmedTicket.passengersCount})
                </div>

                {(confirmedTicket.passengers ?? []).map((p) => (
                  <div
                    key={p.id}
                    className="mb-2 flex items-center justify-between gap-2"
                  >
                    <span className="font-medium text-slate-800">
                      {p.name}
                      <span className="ml-1 text-slate-400">
                        ({p.type})
                      </span>
                    </span>

                    <span className="text-slate-500">
                      {p.seatPreference}
                    </span>
                  </div>
                ))}

                {!confirmedTicket.passengers?.length && (
                  <div className="font-medium text-slate-800">
                    {confirmedTicket.passengerName}
                  </div>
                )}
              </div>

              <div className="flex justify-between border-t border-slate-200 pt-3">
                <span className="text-slate-500">Email</span>
                <span className="font-semibold text-slate-900">
                  {confirmedTicket.passengerEmail}
                </span>
              </div>

              <div className="flex justify-between border-t border-slate-200 pt-3">
                <span className="font-semibold text-slate-700">
                  Total Price (Test)
                </span>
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
        ) : step === 'otp' && otpSession ? (
          <form onSubmit={handleVerifyOtp} className="space-y-4 p-4 sm:p-5">
            <div className="rounded-xl border border-slate-200 bg-[#F8FAFC] px-3.5 py-3 text-xs">
              <div className="font-semibold text-slate-900">
                Enter the 6-digit code sent to
              </div>
              <div className="mt-0.5 font-medium text-[#0F6B5D]">
                {passengerEmail.trim()}
              </div>
            </div>

            {otpInfo && !otpError && (
              <div className="rounded-xl border border-[#9ED0C8] bg-[#E6F2F0] px-3 py-2 text-xs text-[#0F6B5D]">
                {otpInfo}
              </div>
            )}

            {otpSession.devOtp && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-700">
                Dev mode (no email provider configured). Code:{' '}
                <span className="font-mono font-bold">
                  {otpSession.devOtp}
                </span>
              </div>
            )}

            {otpError && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {otpError}
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Verification code
              </label>
              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={otp}
                onChange={(e) =>
                  setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))
                }
                placeholder="000000"
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-3 text-center font-mono text-2xl tracking-[0.4em] text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
                autoFocus
              />
            </div>

            <div className="flex items-center justify-between text-xs">
              <span className={secondsLeft > 0 ? 'text-slate-500' : 'text-rose-600'}>
                {secondsLeft > 0
                  ? `Code expires in ${formatCountdown(secondsLeft)}`
                  : 'Code expired. Request a new one.'}
              </span>
              <button
                type="button"
                onClick={handleResendOtp}
                disabled={resendCooldown > 0 || sendingOtp || otpSession.resendsRemaining <= 0}
                className="font-semibold text-[#0F6B5D] transition hover:underline disabled:cursor-not-allowed disabled:text-slate-400 disabled:no-underline"
              >
                {sendingOtp
                  ? 'Sending...'
                  : resendCooldown > 0
                    ? `Resend in ${resendCooldown}s`
                    : otpSession.resendsRemaining <= 0
                      ? 'Resend limit reached'
                      : 'Resend code'}
              </button>
            </div>

            <p className="text-[11px] text-slate-400">
              Enter the code to verify your email. Your booking is confirmed only after verification.
            </p>

            <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row">
              <button
                type="button"
                onClick={() => {
                  setStep('details');
                  setOtpError(null);
                }}
                disabled={verifyingOtp}
                className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-slate-50 disabled:opacity-60"
              >
                Back
              </button>
              <button
                type="submit"
                disabled={verifyingOtp || otp.length !== 6 || secondsLeft === 0}
                className="flex-1 rounded-xl bg-[#0F6B5D] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0C574B] disabled:opacity-60"
              >
                {verifyingOtp ? 'Verifying...' : 'Verify & Book'}
              </button>
            </div>
          </form>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4 p-4 sm:p-5">

            {/* Flight Summary */}
            <div className="space-y-2 rounded-xl border border-slate-200 bg-[#F8FAFC] px-3.5 py-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="font-semibold text-slate-900">
                    {flight.departureIata} → {flight.arrivalIata} ·{' '}
                    {flight.flightNumber}
                  </div>

                  <div className="text-slate-500">
                    {flight.departureTime} – {flight.arrivalTime} ·{' '}
                    {flight.cabin}
                  </div>

                  <div className="mt-1 text-slate-500">
                    {adultCount} Adult · {childCount} Child · {infantCount} Infant
                  </div>
                </div>

                <div className="text-right font-bold text-[#0F6B5D]">
                  ${totalPrice}
                  <div className="text-[10px] font-normal text-slate-400">
                    Estimated total
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1.5 border-t border-slate-200/80 pt-2 text-[11px]">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#0F6B5D]" />

                {verifying ? (
                  <span className="text-slate-500">
                    Verifying live price and seat availability...
                  </span>
                ) : verification ? (
                  <span className="text-emerald-700">
                    {verification.message}
                  </span>
                ) : (
                  <span className="text-slate-500">
                    Offer check pending
                  </span>
                )}
              </div>
            </div>

            {/* Error */}
            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            {/* Individual Passenger Details */}
            <div>
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900">
                  Passenger Information
                </h3>

                <span className="text-xs text-slate-500">
                  {passengersCount} passengers
                </span>
              </div>

              <div className="space-y-3">
                {passengers.map((passenger, index) => (
                  <div
                    key={passenger.id}
                    className="space-y-3 rounded-xl border border-slate-200 p-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-800">
                        Passenger {index + 1}
                      </span>

                      <span className="rounded-full bg-[#E6F2F0] px-2.5 py-1 text-[10px] font-semibold text-[#0F6B5D]">
                        {passenger.type}
                      </span>
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Full Name (as on passport)
                      </label>

                      <input
                        type="text"
                        required
                        value={passenger.name}
                        onChange={(e) =>
                          updatePassengerName(
                            passenger.id,
                            e.target.value
                          )
                        }
                        placeholder={`Enter ${passenger.type.toLowerCase()}'s name`}
                        className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
                      />
                    </div>

                    <div>
                      <label className="mb-2 block text-xs font-medium text-slate-700">
                        Seat Preference
                      </label>

                      <div className="grid grid-cols-3 gap-2">
                        {(
                          ['Window', 'Aisle', 'Any'] as SeatPreference[]
                        ).map((pref) => (
                          <button
                            key={pref}
                            type="button"
                            onClick={() =>
                              updateSeatPreference(passenger.id, pref)
                            }
                            className={`rounded-lg border px-2 py-2 text-xs font-medium transition ${
                              passenger.seatPreference === pref
                                ? 'border-[#0F6B5D] bg-[#E6F2F0] text-[#0F6B5D]'
                                : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                            }`}
                          >
                            {pref}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Shared Contact Details */}
            <div className="rounded-xl border border-slate-200 p-3">
              <h3 className="mb-3 text-sm font-bold text-slate-900">
                Contact Information
              </h3>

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
                    placeholder="your@email.com"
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
                    placeholder="Phone number"
                    className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm text-slate-900 outline-none focus:border-[#0F6B5D] focus:bg-white"
                  />
                </div>
              </div>

              <p className="mt-2 text-[10px] text-slate-400">
                Contact details are shared for this entire booking.
              </p>
            </div>

            <p className="text-[11px] text-slate-400">
              We will email a 6-digit verification code to your address. After
              verification, your booking is confirmed and a PDF ticket is
              emailed to you.
            </p>

            {/* Actions */}
            <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row">
              <button
                type="button"
                onClick={handleClose}
                className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-slate-50"
              >
                Cancel
              </button>

              <button
                type="submit"
                disabled={
                  submitting ||
                  verifying ||
                  verification?.available === false
                }
                className="flex-1 rounded-xl bg-[#0F6B5D] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0C574B] disabled:opacity-60"
              >
                {submitting ? 'Sending code...' : 'Send Verification Code'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
