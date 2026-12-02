import React from 'react';
import { AlertCircle, PlaneTakeoff, RefreshCw } from 'lucide-react';
import { Flight, SearchParams } from '../types';
import { DATE_STRIP_OPTIONS } from '../services/api';
import { SearchCard } from '../components/SearchCard';
import { DateStrip } from '../components/DateStrip';
import { FlightCard } from '../components/FlightCard';
import { ComparePanel } from '../components/ComparePanel';

interface BookingsPageProps {
  searchParams: SearchParams;
  flights: Flight[];
  selectedFlight: Flight | null;
  comparedFlights: Flight[];
  flightsLoading: boolean;
  flightsError: string | null;
  onSearchParamsChange: (next: SearchParams) => void;
  onSwapAirports: () => void;
  onSearch: () => void;
  onSelectDate: (isoDate: string) => void;
  onSelectFlight: (flight: Flight) => void;
  onToggleCompare: (flight: Flight) => void;
  onRemoveCompare: (flightId: string) => void;
  onClearCompare: () => void;
}

export const BookingsPage: React.FC<BookingsPageProps> = ({
  searchParams,
  flights,
  selectedFlight,
  comparedFlights,
  flightsLoading,
  flightsError,
  onSearchParamsChange,
  onSwapAirports,
  onSearch,
  onSelectDate,
  onSelectFlight,
  onToggleCompare,
  onRemoveCompare,
  onClearCompare,
}) => {
  return (
    <>
      <SearchCard
        params={searchParams}
        isLoading={flightsLoading}
        onChange={onSearchParamsChange}
        onSwapAirports={onSwapAirports}
        onSearch={onSearch}
      />

      <DateStrip
        dates={DATE_STRIP_OPTIONS}
        selectedDate={searchParams.departDate}
        onSelectDate={onSelectDate}
      />

      {/* Side-by-side comparison matrix (2–3 flights) */}
      <ComparePanel
        flights={comparedFlights}
        onRemove={onRemoveCompare}
        onClear={onClearCompare}
        onSelectFlight={onSelectFlight}
      />

      {/* Inline Error Alert */}
      {flightsError && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{flightsError}</span>
          </div>
          <button
            type="button"
            onClick={onSearch}
            className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-semibold text-rose-700 shadow-sm hover:bg-rose-100"
          >
            <RefreshCw className="h-3 w-3" />
            Retry
          </button>
        </div>
      )}

      {/* Results Header */}
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
          <PlaneTakeoff className="h-4 w-4 text-[#0F6B5D]" />
          <span>
            {flightsLoading
              ? 'Searching best routes...'
              : `${flights.length} flights found · ${searchParams.cabin}`}
          </span>
        </div>
        <span className="text-[11px] text-slate-400">
          Delay risk uses historical estimates
        </span>
      </div>

      {/* Flight Result Cards */}
      {flightsLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-36 animate-pulse rounded-2xl border border-slate-200 bg-white p-4"
            />
          ))}
        </div>
      ) : flights.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 shadow-sm">
          No flights found for this route. Try adjusting your airports or date.
        </div>
      ) : (
        <div className="space-y-3 pb-4">
          {flights.map((flight) => (
            <FlightCard
              key={flight.id}
              flight={flight}
              isSelected={selectedFlight?.id === flight.id}
              isCompared={comparedFlights.some((c) => c.id === flight.id)}
              onSelect={onSelectFlight}
              onToggleCompare={onToggleCompare}
            />
          ))}
        </div>
      )}
    </>
  );
};
