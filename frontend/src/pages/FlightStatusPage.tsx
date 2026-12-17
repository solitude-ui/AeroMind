import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw, Search } from 'lucide-react';
import { FlightStatusItem } from '../types';
import { getFlightStatus } from '../services/api';

interface FlightStatusPageProps {
  onError: (msg: string) => void;
}

const STATUS_STYLE: Record<FlightStatusItem['status'], string> = {
  'On Time': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Boarding: 'bg-[#E6F2F0] text-[#0F6B5D] border-[#B8DDD6]',
  Delayed: 'bg-rose-50 text-rose-700 border-rose-200',
  Departed: 'bg-slate-100 text-slate-600 border-slate-200',
};

export const FlightStatusPage: React.FC<FlightStatusPageProps> = ({ onError }) => {
  const [query, setQuery] = useState('');
  const [items, setItems] = useState<FlightStatusItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadStatuses = async (searchText = query) => {
    setLoading(true);
    try {
      const data = await getFlightStatus(searchText);
      setItems(data);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to load flight status.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStatuses('');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void loadStatuses(query);
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#0F6B5D]" />
            <h1 className="text-base font-semibold text-slate-900">
              Live Flight Status
            </h1>
          </div>
          <button
            type="button"
            onClick={() => void loadStatuses(query)}
            className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by flight number, airline, or route (e.g. BA 178)..."
              className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-9 pr-3 text-sm text-slate-800 outline-none focus:border-[#0F6B5D] focus:bg-white"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-[#0F6B5D] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0C574B]"
          >
            Check
          </button>
        </form>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-24 animate-pulse rounded-2xl border border-slate-200 bg-white p-4"
            />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No flights matched &quot;{query}&quot;.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.flightNumber}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-xs font-bold text-slate-700">
                  {item.airlineCode}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-slate-900">
                      {item.flightNumber}
                    </span>
                    <span className="text-xs text-slate-500">
                      {item.airlineName}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500">
                    {item.route} · {item.aircraft}
                  </div>
                </div>
              </div>

              <div className="flex w-full flex-wrap items-center gap-x-4 gap-y-2 text-xs sm:w-auto sm:gap-5">
                <div>
                  <div className="text-slate-400">Departure</div>
                  <div className="font-semibold text-slate-900">
                    {item.estimatedDeparture}
                    {item.delayMinutes ? (
                      <span className="ml-1 text-rose-600">
                        (+{item.delayMinutes}m)
                      </span>
                    ) : null}
                  </div>
                </div>
                <div>
                  <div className="text-slate-400">Terminal / Gate</div>
                  <div className="font-semibold text-slate-900">
                    {item.terminal} · {item.gate}
                  </div>
                </div>
                <span
                  className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold ${
                    STATUS_STYLE[item.status]
                  }`}
                >
                  {item.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
