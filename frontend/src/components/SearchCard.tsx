import React from 'react';
import { ArrowLeftRight, Calendar, Search, Users, Armchair } from 'lucide-react';
import { CabinClass, SearchParams } from '../types';

interface SearchCardProps {
  params: SearchParams;
  isLoading: boolean;
  onChange: (next: SearchParams) => void;
  onSwapAirports: () => void;
  onSearch: () => void;
}

const AIRPORT_SUGGESTIONS = [
  'New York (JFK)',
  'London (LHR)',
  'San Francisco (SFO)',
  'Paris (CDG)',
  'Dubai (DXB)',
  'Singapore (SIN)',
];

export const SearchCard: React.FC<SearchCardProps> = ({
  params,
  isLoading,
  onChange,
  onSwapAirports,
  onSearch,
}) => {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSearch();
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-base font-semibold text-slate-900">Search Flights</h1>
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-600">
          <input
            type="checkbox"
            checked={params.hasReturn}
            onChange={(e) =>
              onChange({ ...params, hasReturn: e.target.checked })
            }
            className="h-3.5 w-3.5 rounded border-slate-300 text-[#0F6B5D] focus:ring-[#0F6B5D]"
          />
          <span>Return?</span>
        </label>
      </div>

      <datalist id="aeromind-airports">
        {AIRPORT_SUGGESTIONS.map((airport) => (
          <option key={airport} value={airport} />
        ))}
      </datalist>

      {/* Route + Dates + Options */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
        {/* From + Swap + To */}
        <div className="relative flex flex-col gap-2 sm:flex-row sm:items-end md:col-span-5">
          <div className="flex-1">
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              From
            </label>
            <input
              type="text"
              list="aeromind-airports"
              value={params.from}
              onChange={(e) => onChange({ ...params, from: e.target.value })}
              placeholder="New York (JFK)"
              className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
            />
          </div>

          <button
            type="button"
            onClick={onSwapAirports}
            title="Swap From and To"
            aria-label="Swap From and To airports"
            className="mx-auto flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-500 transition hover:border-[#0F6B5D] hover:text-[#0F6B5D] sm:mb-0.5"
          >
            <ArrowLeftRight className="h-4 w-4" />
          </button>

          <div className="flex-1">
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              To
            </label>
            <input
              type="text"
              list="aeromind-airports"
              value={params.to}
              onChange={(e) => onChange({ ...params, to: e.target.value })}
              placeholder="London (LHR)"
              className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-sm font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
            />
          </div>
        </div>

        {/* Depart (& Return if toggled) */}
        <div
          className={`grid gap-2 ${
            params.hasReturn ? 'grid-cols-2 md:col-span-3' : 'grid-cols-1 md:col-span-2'
          }`}
        >
          <div>
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Depart
            </label>
            <div className="relative">
              <Calendar className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="date"
                value={params.departDate}
                onChange={(e) =>
                  onChange({ ...params, departDate: e.target.value })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-8 pr-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              />
            </div>
          </div>

          {params.hasReturn && (
            <div>
              <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
                Return
              </label>
              <input
                type="date"
                value={params.returnDate}
                min={params.departDate}
                onChange={(e) =>
                  onChange({ ...params, returnDate: e.target.value })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-2.5 py-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              />
            </div>
          )}
        </div>

        {/* Passenger & Class */}
        <div
          className={`grid grid-cols-2 gap-2 ${
            params.hasReturn ? 'md:col-span-2' : 'md:col-span-3'
          }`}
        >
          <div>
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Passenger
            </label>
            <div className="relative">
              <Users className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <select
                value={params.passengers}
                onChange={(e) =>
                  onChange({ ...params, passengers: Number(e.target.value) })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-8 pr-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              >
                {[1, 2, 3, 4].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? 'Adult' : 'Adults'}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Class
            </label>
            <div className="relative">
              <Armchair className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <select
                value={params.cabin}
                onChange={(e) =>
                  onChange({ ...params, cabin: e.target.value as CabinClass })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-8 pr-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              >
                <option value="Economy">Economy</option>
                <option value="Business">Business</option>
              </select>
            </div>
          </div>
        </div>

        {/* Search Button */}
        <div className="flex items-end md:col-span-2">
          <button
            type="submit"
            disabled={isLoading}
            className="flex h-[38px] w-full items-center justify-center gap-1.5 rounded-xl bg-[#0F6B5D] px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0C574B] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Search className="h-4 w-4" />
            <span>{isLoading ? 'Searching' : 'Search'}</span>
          </button>
        </div>
      </div>
    </form>
  );
};
