import React from 'react';
import {
  Plane,
  Sparkles,
  Activity,
  Ticket,
  Briefcase,
  ArrowRight,
} from 'lucide-react';
import { NavSection } from '../types';

interface SidebarProps {
  activeNav: NavSection;
  ticketCount: number;
  onSelectNav: (nav: NavSection) => void;
  onOpenAiAssistant: () => void;
}

const NAV_ITEMS: Array<{
  id: NavSection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: 'bookings', label: 'Bookings', icon: Briefcase },
  { id: 'assistant', label: 'AI Assistant', icon: Sparkles },
  { id: 'status', label: 'Flight Status', icon: Activity },
  { id: 'tickets', label: 'My Tickets', icon: Ticket },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeNav,
  ticketCount,
  onSelectNav,
  onOpenAiAssistant,
}) => {
  return (
    <aside className="flex h-full w-full flex-col justify-between border-b border-slate-200/80 bg-white p-4 lg:w-60 lg:shrink-0 lg:border-b-0 lg:border-r lg:p-5">
      <div>
        {/* Brand Logo */}
        <div className="mb-6 flex items-center gap-2.5 px-1">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F6B5D] text-white shadow-sm">
            <Plane className="h-5 w-5 -rotate-12" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight text-slate-900">
              AeroMind
            </span>
            <span className="block text-[11px] font-medium text-slate-400">
              Travel Copilot
            </span>
          </div>
        </div>

        {/* Primary Navigation */}
        <nav aria-label="Primary Navigation" className="grid grid-cols-2 gap-1.5 lg:grid-cols-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const isActive = activeNav === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectNav(id)}
                className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-[#0F6B5D] text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </span>
                {id === 'tickets' && ticketCount > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[11px] font-semibold ${
                      isActive
                        ? 'bg-white/20 text-white'
                        : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {ticketCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom AI Trigger Card */}
      <div className="mt-5 hidden rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4 lg:block">
        <div className="mb-2.5 inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#E6F2F0] text-[#0F6B5D]">
          <Sparkles className="h-4 w-4" />
        </div>
        <p className="text-xs font-semibold leading-relaxed text-slate-800">
          Plan &amp; check policies with AeroMind AI
        </p>
        <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
          Instant baggage rules, delay insights &amp; fare comparisons.
        </p>
        <button
          type="button"
          onClick={onOpenAiAssistant}
          className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-[#0F6B5D] px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0C574B]"
        >
          <span>Try Now</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </aside>
  );
};
