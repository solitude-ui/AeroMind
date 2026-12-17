import React from 'react';
import {
  Briefcase,
  Luggage,
  Wifi,
  Utensils,
  Zap,
  ShieldCheck,
  Plane,
  AlertCircle,
} from 'lucide-react';
import { Flight } from '../types';

interface FlightDetailsPanelProps {
  flight: Flight | null;
  passengers: number;
  onChooseFlight: (flight: Flight) => void;
}

export const FlightDetailsPanel: React.FC<FlightDetailsPanelProps> = ({
  flight,
  passengers,
  onChooseFlight,
}) => {
  if (!flight) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center text-slate-400">
        <Plane className="mb-2 h-8 w-8 text-slate-300" />
        <p className="text-sm font-medium text-slate-600">No flight selected</p>
        <p className="mt-1 text-xs">
          Click any flight card to view route details, baggage &amp; policy rules.
        </p>
      </div>
    );
  }

  const totalPrice = flight.price * passengers;

  return (
    <div className="flex h-full flex-col justify-between">
      <div className="thin-scrollbar space-y-4 overflow-y-auto p-4">
        {/* Compact Route Summary / Map Placeholder */}
        <div className="relative overflow-hidden rounded-2xl border border-slate-200/80 bg-gradient-to-br from-[#F8FAFC] to-[#E6F2F0]/60 p-4">
          <div className="mb-2 flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-800">
              {flight.airlineName} · {flight.flightNumber}
            </span>
            <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0F6B5D] shadow-sm">
              {flight.cabin}
            </span>
          </div>

          {/* Clean SVG Route Arc */}
          <div className="relative my-2 flex items-center justify-between px-1">
            <div>
              <div className="text-lg font-bold text-slate-900">
                {flight.departureIata}
              </div>
              <div className="text-[11px] text-slate-500">
                {flight.departureCity}
              </div>
            </div>

            <div className="mx-3 flex-1">
              <svg
                viewBox="0 0 180 42"
                className="h-10 w-full"
                aria-hidden="true"
              >
                <path
                  d="M 10 34 Q 90 2 170 34"
                  fill="none"
                  stroke="#0F6B5D"
                  strokeWidth="2"
                  strokeDasharray="4 4"
                />
                <circle cx="10" cy="34" r="3.5" fill="#0F6B5D" />
                <circle cx="170" cy="34" r="3.5" fill="#0F6B5D" />
                {flight.stops > 0 && (
                  <circle cx="90" cy="18" r="3.5" fill="#F59E0B" />
                )}
              </svg>
              <div className="-mt-1 text-center text-[11px] font-medium text-slate-500">
                {flight.duration} · {flight.stopLabel}
              </div>
            </div>

            <div className="text-right">
              <div className="text-lg font-bold text-slate-900">
                {flight.arrivalIata}
              </div>
              <div className="text-[11px] text-slate-500">
                {flight.arrivalCity}
              </div>
            </div>
          </div>
        </div>

        {/* Baggage & Amenity Icons */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-3.5">
          <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Baggage &amp; Amenities
          </h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs text-slate-700">
            <div className="flex items-center gap-2 rounded-xl bg-[#F8FAFC] p-2">
              <Briefcase className="h-4 w-4 shrink-0 text-[#0F6B5D]" />
              <span className="truncate">{flight.amenities.carryOn}</span>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-[#F8FAFC] p-2">
              <Luggage className="h-4 w-4 shrink-0 text-[#0F6B5D]" />
              <span className="truncate">{flight.amenities.checkedBag}</span>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-[#F8FAFC] p-2">
              <Wifi
                className={`h-4 w-4 shrink-0 ${
                  flight.amenities.wifi ? 'text-[#0F6B5D]' : 'text-slate-300'
                }`}
              />
              <span>{flight.amenities.wifi ? 'In-flight Wi-Fi' : 'No Wi-Fi'}</span>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-[#F8FAFC] p-2">
              <Utensils className="h-4 w-4 shrink-0 text-[#0F6B5D]" />
              <span className="truncate">{flight.amenities.meals}</span>
            </div>
            {flight.amenities.power && (
              <div className="col-span-2 flex items-center gap-2 rounded-xl bg-[#F8FAFC] p-2">
                <Zap className="h-4 w-4 shrink-0 text-[#0F6B5D]" />
                <span>In-seat USB &amp; AC power available</span>
              </div>
            )}
          </div>
        </div>

        {/* Vertical Timeline (Departure -> Transit -> Arrival) */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-3.5">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Itinerary Timeline
          </h3>
          <div className="space-y-4">
            {flight.timeline.map((stop, idx) => {
              const isLast = idx === flight.timeline.length - 1;
              return (
                <div key={`${stop.iata}-${stop.type}`} className="relative flex gap-3">
                  {/* Connector line */}
                  {!isLast && (
                    <div className="absolute left-[7px] top-5 h-[calc(100%+4px)] w-[1.5px] bg-slate-200" />
                  )}

                  {/* Dot */}
                  <div
                    className={`relative z-10 mt-1 h-4 w-4 shrink-0 rounded-full border-2 ${
                      stop.type === 'transit'
                        ? 'border-amber-500 bg-amber-50'
                        : 'border-[#0F6B5D] bg-[#E6F2F0]'
                    }`}
                  />

                  <div className="flex-1">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
                      <span className="text-xs font-bold text-slate-900">
                        {stop.time} · {stop.iata} ({stop.city})
                      </span>
                      <span className="text-[11px] font-medium text-slate-400">
                        {stop.date}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500">
                      {stop.airport}
                      {stop.terminal ? ` · ${stop.terminal}` : ''}
                    </p>
                    {stop.layoverDuration && (
                      <span className="mt-1 inline-block rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                        Transit · {stop.layoverDuration}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* ML Delay Risk (XGBoost estimate) */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-3.5">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Delay Risk (ML estimate)
            </h3>
            <span
              className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                flight.delayRisk.level === 'low'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : flight.delayRisk.level === 'moderate'
                    ? 'border-amber-200 bg-amber-50 text-amber-700'
                    : 'border-rose-200 bg-rose-50 text-rose-700'
              }`}
            >
              {flight.delayRisk.label}
            </span>
          </div>
          {typeof flight.delayRisk.vsAveragePp === 'number' && (
            <p className="text-[11px] text-slate-500">
              {flight.delayRisk.vsAveragePp > 0 ? '+' : ''}
              {flight.delayRisk.vsAveragePp} points vs model average
              {typeof flight.delayRisk.baseRatePct === 'number'
                ? ` (${flight.delayRisk.baseRatePct}%)`
                : ''}
            </p>
          )}
          {flight.delayRisk.topFactors && flight.delayRisk.topFactors.length > 0 && (
            <ul className="mt-2 space-y-1 text-[11px] text-slate-600">
              {flight.delayRisk.topFactors.map((factor) => (
                <li key={factor.factor} className="flex items-start gap-1.5">
                  <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-[#0F6B5D]" />
                  <span>
                    {factor.factor}: {factor.effect} ({factor.impact_pct_points} pp)
                  </span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
            {flight.delayRisk.disclaimer}
          </p>
          {flight.delayRisk.modelVersion && (
            <p className="mt-1 text-[10px] text-slate-400">
              Model version {flight.delayRisk.modelVersion}
            </p>
          )}
        </div>

        {/* Refund / Policy Badge */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-3.5">
          <div className="flex items-start gap-2.5">
            {flight.refundPolicy.refundable ? (
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            )}
            <div>
              <span
                className={`inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  flight.refundPolicy.refundable
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-amber-50 text-amber-700'
                }`}
              >
                {flight.refundPolicy.label}
              </span>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                {flight.refundPolicy.details}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Total Price + Choose Flight CTA */}
      <div className="border-t border-slate-200/80 bg-white p-4">
        <div className="mb-3 flex items-baseline justify-between">
          <div>
            <span className="text-xs font-medium text-slate-500">Total Price</span>
            <span className="block text-[11px] text-slate-400">
              {passengers} {passengers === 1 ? 'passenger' : 'passengers'} · taxes included
            </span>
          </div>
          <span className="text-xl font-bold text-slate-900">${totalPrice}</span>
        </div>

        <button
          type="button"
          onClick={() => onChooseFlight(flight)}
          className="w-full rounded-xl bg-[#0F6B5D] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0C574B]"
        >
          Choose Flight
        </button>
      </div>
    </div>
  );
};
