
import React, { useState, useEffect } from 'react';
import { AlertCircle, PlaneTakeoff, RefreshCw } from 'lucide-react';
import { Flight, SearchParams } from '../types';
import { getDateStripOptions } from '../services/api';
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

// Convert JavaScript Date to YYYY-MM-DD
const formatLocalDate = (date: Date): string => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
};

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

  
  // First date displayed in the date strip
  const [stripStartDate, setStripStartDate] = useState(
    searchParams.departDate
  );

  // Generate 8 dates from the current starting date
  const dateOptions = getDateStripOptions(stripStartDate);

  // Keep the selected date visible when the Depart
  // input is changed manually
  useEffect(() => {
    if (!searchParams.departDate || dateOptions.length === 0) {
      return;
    }

    const firstDate = dateOptions[0].iso;
    const lastDate = dateOptions[dateOptions.length - 1].iso;

    if (
      searchParams.departDate < firstDate ||
      searchParams.departDate > lastDate
    ) {
      setStripStartDate(searchParams.departDate);
    }
  }, [searchParams.departDate, stripStartDate]);

  // Handle date selection and bidirectional sliding
  const handleDateSelection = (isoDate: string) => {

    const clickedIndex = dateOptions.findIndex(
      (date) => date.iso === isoDate
    );

    // Update selected departure date
    onSelectDate(isoDate);

    // If the first date is clicked,
    // shift one day backward.
    if (clickedIndex === 0) {
      const previousStart = new Date(
        `${stripStartDate}T00:00:00`
      );

      previousStart.setDate(previousStart.getDate() - 1);

      setStripStartDate(formatLocalDate(previousStart));
    }

    // If the last date is clicked,
    // shift one day forward.
    else if (clickedIndex === dateOptions.length - 1) {
      const nextStart = new Date(
        `${stripStartDate}T00:00:00`
      );

      nextStart.setDate(nextStart.getDate() + 1);

      setStripStartDate(formatLocalDate(nextStart));
    }

    // Clicking any middle date does not shift the strip.
  };

  return (
    <>
      {/* Flight Search Form */}
      <SearchCard
        params={searchParams}
        isLoading={flightsLoading}
        onChange={onSearchParamsChange}
        onSwapAirports={onSwapAirports}
        onSearch={onSearch}
      />

      {/* Dynamic Sliding Date Strip */}
      <DateStrip
        dates={dateOptions}
        selectedDate={searchParams.departDate}
        onSelectDate={handleDateSelection}
      />

      {/* Flight Comparison Panel */}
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
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-1">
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
              isCompared={comparedFlights.some(
                (c) => c.id === flight.id
              )}
              onSelect={onSelectFlight}
              onToggleCompare={onToggleCompare}
            />
          ))}
        </div>
      )}
    </>
  );
};
