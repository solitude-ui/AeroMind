import React from 'react';
import { Scale, X } from 'lucide-react';
import { Flight } from '../types';

interface ComparePanelProps {
  flights: Flight[];
  onRemove: (flightId: string) => void;
  onClear: () => void;
  onSelectFlight: (flight: Flight) => void;
}

export const ComparePanel: React.FC<ComparePanelProps> = ({
  flights,
  onRemove,
  onClear,
  onSelectFlight,
}) => {
  if (flights.length === 0) return null;

  const lowestPrice = Math.min(...flights.map((f) => f.price));
  const lowestRisk = Math.min(...flights.map((f) => f.delayRisk.probabilityPct));

  return (
    <div className="rounded-2xl border border-[#B8DDD6] bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-[#0F6B5D]" />
          <h2 className="text-sm font-semibold text-slate-900">
            Flight Comparison ({flights.length}/3)
          </h2>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="text-xs font-medium text-slate-500 hover:text-slate-800"
        >
          Clear all
        </button>
      </div>

      {flights.length < 2 ? (
        <p className="text-xs text-slate-500">
          Select at least one more flight using <strong>+ Compare</strong> to view a side-by-side comparison.
        </p>
      ) : (
        <div className="thin-scrollbar overflow-x-auto">
          <table className="w-full min-w-[460px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">Metric</th>
                {flights.map((f) => (
                  <th key={f.id} className="px-2 py-2 font-semibold text-slate-900">
                    <div className="flex items-center justify-between gap-1">
                      <span>
                        {f.airlineCode} · {f.flightNumber}
                      </span>
                      <button
                        type="button"
                        onClick={() => onRemove(f.id)}
                        aria-label={`Remove ${f.flightNumber} from comparison`}
                        className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              <tr>
                <td className="py-2 pr-3 font-medium text-slate-500">Price</td>
                {flights.map((f) => (
                  <td key={f.id} className="px-2 py-2 font-bold text-slate-900">
                    {f.currency === "INR" ? "₹" : "$"}{f.price}
                    {f.price === lowestPrice && (
                      <span className="ml-1.5 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                        Lowest
                      </span>
                    )}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 pr-3 font-medium text-slate-500">Duration</td>
                {flights.map((f) => (
                  <td key={f.id} className="px-2 py-2 text-slate-700">
                    {f.duration} ({f.stopLabel})
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 pr-3 font-medium text-slate-500">Schedule</td>
                {flights.map((f) => (
                  <td key={f.id} className="px-2 py-2 text-slate-700">
                    {f.departureTime} → {f.arrivalTime}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 pr-3 font-medium text-slate-500">
                  Delay Risk <span className="text-[10px] text-slate-400">(est.)</span>
                </td>
                {flights.map((f) => (
                  <td key={f.id} className="px-2 py-2 text-slate-700">
                    {f.delayRisk.label}
                    {f.delayRisk.probabilityPct === lowestRisk && (
                      <span className="ml-1.5 rounded bg-[#E6F2F0] px-1.5 py-0.5 text-[10px] font-semibold text-[#0F6B5D]">
                        Best
                      </span>
                    )}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 pr-3 font-medium text-slate-500">Refund Policy</td>
                {flights.map((f) => (
                  <td key={f.id} className="px-2 py-2 text-slate-700">
                    {f.refundPolicy.label}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 pr-3" />
                {flights.map((f) => (
                  <td key={f.id} className="px-2 pt-2.5">
                    <button
                      type="button"
                      onClick={() => onSelectFlight(f)}
                      className="rounded-lg bg-[#0F6B5D] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#0C574B]"
                    >
                      Inspect
                    </button>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
