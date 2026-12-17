import React from 'react';
import { Clock, Info, Scale } from 'lucide-react';
import { DelayRiskLevel, Flight } from '../types';

interface FlightCardProps {
  flight: Flight;
  isSelected: boolean;
  isCompared?: boolean;
  onSelect: (flight: Flight) => void;
  onToggleCompare?: (flight: Flight) => void;
}

const RISK_STYLES: Record<
  DelayRiskLevel,
  { badge: string; dot: string }
> = {
  low: {
    badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  moderate: {
    badge: 'bg-amber-50 text-amber-700 border-amber-200',
    dot: 'bg-amber-500',
  },
  elevated: {
    badge: 'bg-rose-50 text-rose-700 border-rose-200',
    dot: 'bg-rose-500',
  },
};

export const FlightCard: React.FC<FlightCardProps> = ({
  flight,
  isSelected,
  isCompared = false,
  onSelect,
  onToggleCompare,
}) => {
  const riskStyle = RISK_STYLES[flight.delayRisk.level];

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => onSelect(flight)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect(flight);
        }
      }}
      className={`cursor-pointer rounded-2xl border bg-white p-3.5 transition-all sm:p-4 ${
        isSelected
          ? 'border-2 border-[#0F6B5D] shadow-md ring-2 ring-[#0F6B5D]/10'
          : 'border-slate-200/80 shadow-sm hover:border-slate-300 hover:shadow'
      }`}
    >
      {/* Top Row: Airline + Badges + Price */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          {/* Airline Logo */}
          <div
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-xs font-bold text-white shadow-sm"
            style={{ backgroundColor: flight.airlineColor }}
            aria-hidden="true"
          >
            {flight.airlineCode}
          </div>

          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-900">
                {flight.airlineName}
              </span>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                {flight.flightNumber}
              </span>
              <span
                className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                  flight.cabin === 'Business'
                    ? 'bg-[#E6F2F0] text-[#0F6B5D]'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                {flight.cabin}
              </span>
            </div>

            {/* Delay Risk Badge + Historical Estimate Disclaimer */}
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <span
                title={flight.delayRisk.disclaimer}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium ${riskStyle.badge}`}
              >
                <span className={`h-1.5 w-1.5 rounded-full ${riskStyle.dot}`} />
                Delay Risk: {flight.delayRisk.label}
              </span>
              <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                <Info className="h-3 w-3 shrink-0" />
                <span>Historical estimate</span>
              </span>
            </div>
          </div>
        </div>

        {/* Price + Compare Toggle */}
        <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:justify-end">
          {onToggleCompare && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onToggleCompare(flight);
              }}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                isCompared
                  ? 'border-[#0F6B5D] bg-[#E6F2F0] text-[#0F6B5D]'
                  : 'border-slate-200 bg-[#F8FAFC] text-slate-600 hover:border-slate-300'
              }`}
            >
              <Scale className="h-3 w-3" />
              <span>{isCompared ? 'Comparing' : '+ Compare'}</span>
            </button>
          )}
          <div className="text-right">
            <div className="text-lg font-bold text-slate-900">
              {flight.currency === "INR" ? "₹" : "$"}{flight.price}
            </div>
            <div className="text-[11px] text-slate-400">per passenger</div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Times & Timeline */}
      <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3.5 sm:gap-4">
        <div>
          <div className="text-base font-bold text-slate-900">
            {flight.departureTime}
          </div>
          <div className="text-xs font-semibold text-slate-500">
            {flight.departureIata}
          </div>
        </div>

        <div className="flex flex-1 flex-col items-center px-2">
          <div className="flex items-center gap-1 text-[11px] font-medium text-slate-500">
            <Clock className="h-3 w-3 text-slate-400" />
            <span>{flight.duration}</span>
          </div>
          <div className="relative my-1.5 flex w-full items-center">
            <span className="h-2 w-2 rounded-full border-2 border-[#0F6B5D] bg-white" />
            <div className="h-[1.5px] flex-1 bg-slate-200" />
            {flight.stops > 0 && (
              <span className="mx-1 h-2 w-2 rounded-full bg-amber-400" />
            )}
            <div className="h-[1.5px] flex-1 bg-slate-200" />
            <span className="h-2 w-2 rounded-full bg-[#0F6B5D]" />
          </div>
          <div className="text-[11px] font-medium text-slate-500">
            {flight.stopLabel}
          </div>
        </div>

        <div className="text-right">
          <div className="text-base font-bold text-slate-900">
            {flight.arrivalTime}
          </div>
          <div className="text-xs font-semibold text-slate-500">
            {flight.arrivalIata}
          </div>
        </div>
      </div>
    </div>
  );
};
