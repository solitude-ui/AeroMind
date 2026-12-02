import React from 'react';
import { DateOption } from '../types';

interface DateStripProps {
  dates: DateOption[];
  selectedDate: string;
  onSelectDate: (isoDate: string) => void;
}

export const DateStrip: React.FC<DateStripProps> = ({
  dates,
  selectedDate,
  onSelectDate,
}) => {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-2 shadow-sm">
      <div className="thin-scrollbar flex items-center gap-1.5 overflow-x-auto">
        {dates.map((item) => {
          const isActive = item.iso === selectedDate;
          return (
            <button
              key={item.iso}
              type="button"
              onClick={() => onSelectDate(item.iso)}
              className={`flex min-w-[82px] flex-1 flex-col items-center rounded-xl px-3 py-2 text-center transition-all ${
                isActive
                  ? 'bg-[#0F6B5D] text-white shadow-sm'
                  : 'bg-transparent text-slate-600 hover:bg-slate-100'
              }`}
            >
              <span
                className={`text-[11px] font-medium ${
                  isActive ? 'text-white/80' : 'text-slate-400'
                }`}
              >
                {item.dayName}
              </span>
              <span className="text-xs font-semibold">{item.label}</span>
              <span
                className={`mt-0.5 text-[11px] font-medium ${
                  isActive ? 'text-emerald-100' : 'text-slate-500'
                }`}
              >
                ${item.minPrice}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
};
