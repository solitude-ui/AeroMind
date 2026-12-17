
import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  ArrowLeftRight,
  Calendar,
  Search,
  Users,
  Armchair,
  Minus,
  Plus,
  ChevronDown,
  MapPin,
} from 'lucide-react';
import { CabinClass, SearchParams } from '../types';

interface SearchCardProps {
  params: SearchParams;
  isLoading: boolean;
  onChange: (next: SearchParams) => void;
  onSwapAirports: () => void;
  onSearch: () => void;
}

interface Airport {
  code: string;
  city: string;
  originFlights: number;
  destinationFlights: number;
}

const AIRPORTS: Airport[] = [
  { code: 'DEL', city: 'Delhi', originFlights: 26337, destinationFlights: 23642 },
  { code: 'BOM', city: 'Mumbai', originFlights: 20363, destinationFlights: 19368 },
  { code: 'BLR', city: 'Bengaluru', originFlights: 17398, destinationFlights: 16872 },
  { code: 'HYD', city: 'Hyderabad', originFlights: 14461, destinationFlights: 14351 },
  { code: 'MAA', city: 'Chennai', originFlights: 13019, destinationFlights: 13223 },
  { code: 'CCU', city: 'Kolkata', originFlights: 11697, destinationFlights: 11800 },
  { code: 'COK', city: 'Kochi', originFlights: 10184, destinationFlights: 10525 },
  { code: 'AMD', city: 'Ahmedabad', originFlights: 8579, destinationFlights: 9069 },
  { code: 'PBD', city: 'Porbandar', originFlights: 393, destinationFlights: 425 },
  { code: 'IXJ', city: 'Jammu', originFlights: 387, destinationFlights: 410 },
  { code: 'IXY', city: 'Kandla', originFlights: 385, destinationFlights: 400 },
  { code: 'VOPC', city: 'Puducherry', originFlights: 384, destinationFlights: 421 },
  { code: 'IXB', city: 'Bagdogra', originFlights: 382, destinationFlights: 402 },
  { code: 'KUU', city: 'Kullu', originFlights: 382, destinationFlights: 418 },
  { code: 'LEH', city: 'Leh', originFlights: 381, destinationFlights: 378 },
  { code: 'JSA', city: 'Jaisalmer', originFlights: 381, destinationFlights: 395 },
  { code: 'DBR', city: 'Darbhanga', originFlights: 380, destinationFlights: 407 },
  { code: 'BHU', city: 'Bhavnagar', originFlights: 379, destinationFlights: 376 },
  { code: 'JAI', city: 'Jaipur', originFlights: 379, destinationFlights: 387 },
  { code: 'SLV', city: 'Shimla', originFlights: 378, destinationFlights: 385 },
  { code: 'MYQ', city: 'Mysuru', originFlights: 377, destinationFlights: 359 },
  { code: 'IXC', city: 'Chandigarh', originFlights: 377, destinationFlights: 400 },
  { code: 'JGA', city: 'Jamnagar', originFlights: 376, destinationFlights: 412 },
  { code: 'GAY', city: 'Gaya', originFlights: 376, destinationFlights: 372 },
  { code: 'JRH', city: 'Jorhat', originFlights: 375, destinationFlights: 418 },
  { code: 'DIB', city: 'Dibrugarh', originFlights: 373, destinationFlights: 391 },
  { code: 'CJB', city: 'Coimbatore', originFlights: 373, destinationFlights: 456 },
  { code: 'BKB', city: 'Bikaner', originFlights: 372, destinationFlights: 385 },
  { code: 'CNN', city: 'Kannur', originFlights: 371, destinationFlights: 410 },
  { code: 'LKO', city: 'Lucknow', originFlights: 370, destinationFlights: 414 },
  { code: 'JLR', city: 'Jabalpur', originFlights: 368, destinationFlights: 377 },
  { code: 'IXZ', city: 'Port Blair', originFlights: 368, destinationFlights: 395 },
  { code: 'IMF', city: 'Imphal', originFlights: 367, destinationFlights: 395 },
  { code: 'HBX', city: 'Hubballi', originFlights: 367, destinationFlights: 409 },
  { code: 'NDC', city: 'Nanded', originFlights: 367, destinationFlights: 374 },
  { code: 'REW', city: 'Rewa', originFlights: 367, destinationFlights: 402 },
  { code: 'GOP', city: 'Gorakhpur', originFlights: 366, destinationFlights: 394 },
  { code: 'DHM', city: 'Dharamshala', originFlights: 366, destinationFlights: 398 },
  { code: 'GWL', city: 'Gwalior', originFlights: 365, destinationFlights: 385 },
  { code: 'VDY', city: 'Vidyanagar (Ballari)', originFlights: 365, destinationFlights: 386 },
  { code: 'VOBL', city: 'Bengaluru', originFlights: 364, destinationFlights: 399 },
  { code: 'ISK', city: 'Nashik', originFlights: 364, destinationFlights: 383 },
  { code: 'SXR', city: 'Srinagar', originFlights: 362, destinationFlights: 397 },
  { code: 'VGA', city: 'Vijayawada', originFlights: 361, destinationFlights: 376 },
  { code: 'TRV', city: 'Thiruvananthapuram', originFlights: 361, destinationFlights: 385 },
  { code: 'RPR', city: 'Raipur', originFlights: 361, destinationFlights: 402 },
  { code: 'ATQ', city: 'Amritsar', originFlights: 360, destinationFlights: 377 },
  { code: 'BDQ', city: 'Vadodara', originFlights: 359, destinationFlights: 444 },
  { code: 'SXV', city: 'Salem', originFlights: 358, destinationFlights: 388 },
  { code: 'PNQ', city: 'Pune', originFlights: 357, destinationFlights: 375 },
  { code: 'PAT', city: 'Patna', originFlights: 357, destinationFlights: 406 },
  { code: 'AKD', city: 'Akola', originFlights: 357, destinationFlights: 380 },
  { code: 'DIU', city: 'Diu', originFlights: 356, destinationFlights: 398 },
  { code: 'UDR', city: 'Udaipur', originFlights: 355, destinationFlights: 372 },
  { code: 'IXW', city: 'Jamshedpur', originFlights: 355, destinationFlights: 391 },
  { code: 'JDH', city: 'Jodhpur', originFlights: 354, destinationFlights: 407 },
  { code: 'IXD', city: 'Prayagraj', originFlights: 354, destinationFlights: 378 },
  { code: 'TIR', city: 'Tirupati', originFlights: 353, destinationFlights: 385 },
  { code: 'IXU', city: 'Aurangabad', originFlights: 353, destinationFlights: 422 },
  { code: 'GOI', city: 'Goa', originFlights: 353, destinationFlights: 417 },
  { code: 'AJL', city: 'Aizawl', originFlights: 351, destinationFlights: 442 },
  { code: 'VOPN', city: 'Puttaparthi', originFlights: 351, destinationFlights: 443 },
  { code: 'DED', city: 'Dehradun', originFlights: 350, destinationFlights: 422 },
  { code: 'DMU', city: 'Dimapur', originFlights: 350, destinationFlights: 414 },
  { code: 'RAJ', city: 'Rajkot', originFlights: 350, destinationFlights: 371 },
  { code: 'TCR', city: 'Thoothukudi', originFlights: 349, destinationFlights: 418 },
  { code: 'IXM', city: 'Madurai', originFlights: 347, destinationFlights: 433 },
  { code: 'STV', city: 'Surat', originFlights: 345, destinationFlights: 390 },
  { code: 'IXE', city: 'Mangaluru', originFlights: 344, destinationFlights: 419 },
  { code: 'BBI', city: 'Bhubaneswar', originFlights: 343, destinationFlights: 396 },
  { code: 'IXR', city: 'Ranchi', originFlights: 341, destinationFlights: 361 },
  { code: 'IDR', city: 'Indore', originFlights: 341, destinationFlights: 437 },
  { code: 'VNS', city: 'Varanasi', originFlights: 339, destinationFlights: 386 },
  { code: 'GAU', city: 'Guwahati', originFlights: 339, destinationFlights: 407 },
  { code: 'IXG', city: 'Belagavi', originFlights: 337, destinationFlights: 418 },
  { code: 'BHJ', city: 'Bhuj', originFlights: 334, destinationFlights: 368 },
  { code: 'BHO', city: 'Bhopal', originFlights: 334, destinationFlights: 408 },
  { code: 'VTZ', city: 'Visakhapatnam', originFlights: 333, destinationFlights: 395 },
  { code: 'RDP', city: 'Durgapur', originFlights: 331, destinationFlights: 392 },
  { code: 'TRZ', city: 'Tiruchirappalli', originFlights: 329, destinationFlights: 414 },
  { code: 'AGR', city: 'Agra', originFlights: 326, destinationFlights: 414 },
  { code: 'IXA', city: 'Agartala', originFlights: 326, destinationFlights: 411 },
  { code: 'SHL', city: 'Shillong', originFlights: 325, destinationFlights: 353 },
  { code: 'NAG', city: 'Nagpur', originFlights: 325, destinationFlights: 397 },
  { code: 'KNU', city: 'Kanpur', originFlights: 309, destinationFlights: 419 },
];

const MAX_PASSENGERS = 9;

// Format today's date using the user's local timezone (not UTC).
const getTodayLocalDate = () => {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, '0');
  const day = String(today.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

const airportLabel = (airport: Airport) =>
  `${airport.city} (${airport.code})`;

interface AirportSelectProps {
  label: string;
  value: string;
  airports: Airport[];
  excludeValue: string;
  onSelect: (value: string) => void;
}

const AirportSelect: React.FC<AirportSelectProps> = ({
  label,
  value,
  airports,
  excludeValue,
  onSelect,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');

  const [dropdownPosition, setDropdownPosition] = useState({
    top: 0,
    left: 0,
    width: 0,
    maxHeight: 288,
  });

  const wrapperRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const filteredAirports = airports.filter((airport) => {
    const searchText = query.trim().toLowerCase();

    const matches =
      !searchText ||
      airport.city.toLowerCase().includes(searchText) ||
      airport.code.toLowerCase().includes(searchText);

    return matches && airportLabel(airport) !== excludeValue;
  });

  const updateDropdownPosition = () => {
    if (!inputRef.current) return;

    const rect = inputRef.current.getBoundingClientRect();

    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const spaceAbove = rect.top - 12;

    const showBelow = spaceBelow >= 180 || spaceBelow >= spaceAbove;

    const maxHeight = Math.max(
      120,
      Math.min(288, showBelow ? spaceBelow : spaceAbove)
    );

    // The dropdown needs more room than the airport input so city names,
    // departure counts, and airport codes never overlap or create a
    // horizontal scrollbar. Keep it inside the viewport on smaller screens.
    const viewportPadding = 8;
    const desiredWidth = Math.max(rect.width, 280);
    const width = Math.min(
      desiredWidth,
      Math.max(220, window.innerWidth - viewportPadding * 2)
    );
    const left = Math.min(
      Math.max(viewportPadding, rect.left),
      window.innerWidth - width - viewportPadding
    );

    setDropdownPosition({
      left,
      width,
      maxHeight,
      top: showBelow
        ? rect.bottom + 8
        : Math.max(8, rect.top - maxHeight - 8),
    });
  };

  const openDropdown = () => {
    setQuery('');
    setIsOpen(true);
    requestAnimationFrame(updateDropdownPosition);
  };

  const selectAirport = (airport: Airport) => {
    onSelect(airportLabel(airport));
    setQuery('');
    setIsOpen(false);
  };

  useEffect(() => {
    if (!isOpen) return;

    updateDropdownPosition();

    const handleOutsideClick = (event: MouseEvent) => {
      const target = event.target as Node;

      if (
        wrapperRef.current?.contains(target) ||
        dropdownRef.current?.contains(target)
      ) {
        return;
      }

      setIsOpen(false);
      setQuery('');
    };

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
        setQuery('');
      }
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleEscape);

    window.addEventListener('resize', updateDropdownPosition);
    window.addEventListener('scroll', updateDropdownPosition, true);

    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleEscape);

      window.removeEventListener('resize', updateDropdownPosition);
      window.removeEventListener('scroll', updateDropdownPosition, true);
    };
  }, [isOpen]);

  return (
    <div className="relative min-w-0 flex-1" ref={wrapperRef}>
      <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
        {label}
      </label>

      <div className="relative">
        <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />

        <input
          ref={inputRef}
          type="text"
          value={isOpen ? query : value}
          onFocus={openDropdown}
          onClick={() => {
            if (!isOpen) openDropdown();
          }}
          onChange={(e) => {
            setQuery(e.target.value);
            setIsOpen(true);
            requestAnimationFrame(updateDropdownPosition);
          }}
          onKeyDown={(e) => {
            if (
              e.key === 'Enter' &&
              isOpen &&
              filteredAirports.length > 0
            ) {
              e.preventDefault();
              selectAirport(filteredAirports[0]);
            }
          }}
          placeholder={`Search ${label.toLowerCase()} city or code`}
          autoComplete="off"
          aria-label={`${label} airport`}
          aria-expanded={isOpen}
          className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-9 pr-3 text-sm font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
        />
      </div>

      {isOpen &&
        createPortal(
          <div
            ref={dropdownRef}
            style={{
              position: 'fixed',
              top: dropdownPosition.top,
              left: dropdownPosition.left,
              width: dropdownPosition.width,
              maxHeight: dropdownPosition.maxHeight,
              zIndex: 999999,
            }}
            className="overflow-x-hidden overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-2xl"
          >
            <p className="px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Indian Airports
            </p>

            {filteredAirports.length > 0 ? (
              filteredAirports.map((airport) => (
                <button
                  key={airport.code}
                  type="button"
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => selectAirport(airport)}
                  className="flex w-full min-w-0 items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left transition hover:bg-emerald-50"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-800">
                      {airport.city}
                    </p>
                    <p className="truncate text-[11px] text-slate-400">
                      {airport.originFlights.toLocaleString()} departures
                    </p>
                  </div>

                  <span className="shrink-0 rounded-md bg-slate-100 px-2 py-1 text-xs font-bold text-[#0F6B5D]">
                    {airport.code}
                  </span>
                </button>
              ))
            ) : (
              <p className="px-3 py-4 text-center text-xs text-slate-400">
                No matching airport found
              </p>
            )}
          </div>,
          document.body
        )}
    </div>
  );
};

export const SearchCard: React.FC<SearchCardProps> = ({
  params,
  isLoading,
  onChange,
  onSwapAirports,
  onSearch,
}) => {
  const [adults, setAdults] = useState(
    Math.max(1, params.adultCount ?? params.passengers ?? 1)
  );

  const [children, setChildren] = useState(params.childCount ?? 0);
  const [infants, setInfants] = useState(params.infantCount ?? 0);

  const [showPassengerPicker, setShowPassengerPicker] = useState(false);
  const [airportError, setAirportError] = useState('');

  const passengerRef = useRef<HTMLDivElement>(null);
  const today = getTodayLocalDate();

  // If no departure date was provided by the parent, initialize it to today.
  useEffect(() => {
    if (!params.departDate) {
      onChange({ ...params, departDate: today });
    }
  }, [params, params.departDate, onChange, today]);

  useEffect(() => {
    setAdults(Math.max(1, params.adultCount ?? params.passengers ?? 1));
    setChildren(params.childCount ?? 0);
    setInfants(params.infantCount ?? 0);
  }, [
    params.adultCount,
    params.childCount,
    params.infantCount,
    params.passengers,
  ]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        passengerRef.current &&
        !passengerRef.current.contains(event.target as Node)
      ) {
        setShowPassengerPicker(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  const totalPassengers = adults + children + infants;

  const passengerLabel = [
    `${adults} ${adults === 1 ? 'Adult' : 'Adults'}`,
    children > 0
      ? `${children} ${children === 1 ? 'Child' : 'Children'}`
      : '',
    infants > 0
      ? `${infants} ${infants === 1 ? 'Infant' : 'Infants'}`
      : '',
  ]
    .filter(Boolean)
    .join(', ');

  const updatePassengers = (
    nextAdults: number,
    nextChildren: number,
    nextInfants: number
  ) => {
    setAdults(nextAdults);
    setChildren(nextChildren);
    setInfants(nextInfants);

    onChange({
      ...params,
      passengers: nextAdults + nextChildren + nextInfants,
      adultCount: nextAdults,
      childCount: nextChildren,
      infantCount: nextInfants,
    });
  };

  const changePassenger = (
    type: 'adults' | 'children' | 'infants',
    increment: number
  ) => {
    let nextAdults = adults;
    let nextChildren = children;
    let nextInfants = infants;

    if (type === 'adults') nextAdults += increment;
    if (type === 'children') nextChildren += increment;
    if (type === 'infants') nextInfants += increment;

    if (nextAdults < 1) return;
    if (nextInfants > nextAdults) return;

    if (nextAdults + nextChildren + nextInfants > MAX_PASSENGERS) {
      return;
    }

    updatePassengers(nextAdults, nextChildren, nextInfants);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const fromAirport = AIRPORTS.find(
      (airport) => airportLabel(airport) === params.from
    );

    const toAirport = AIRPORTS.find(
      (airport) => airportLabel(airport) === params.to
    );

    if (!fromAirport || !toAirport) {
      setAirportError(
        'Please select valid departure and destination airports from the list.'
      );
      return;
    }

    if (fromAirport.code === toAirport.code) {
      setAirportError(
        'Departure and destination airports cannot be the same.'
      );
      return;
    }

    if (
      params.hasReturn &&
      params.returnDate &&
      params.returnDate < params.departDate
    ) {
      setAirportError(
        'Return date cannot be earlier than departure date.'
      );
      return;
    }

    setAirportError('');
    onSearch();
  };

  const Counter = ({
    label,
    description,
    count,
    type,
    canDecrease,
    canIncrease,
  }: {
    label: string;
    description: string;
    count: number;
    type: 'adults' | 'children' | 'infants';
    canDecrease: boolean;
    canIncrease: boolean;
  }) => (
    <div className="flex items-center justify-between gap-3 py-3">
      <div>
        <p className="text-sm font-semibold text-slate-800">{label}</p>
        <p className="text-[11px] text-slate-400">{description}</p>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          disabled={!canDecrease}
          onClick={() => changePassenger(type, -1)}
          aria-label={`Decrease ${label}`}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-500 transition hover:border-[#0F6B5D] hover:bg-emerald-50 hover:text-[#0F6B5D] disabled:cursor-not-allowed disabled:opacity-30"
        >
          <Minus size={15} />
        </button>

        <span className="w-5 text-center text-sm font-semibold text-slate-800">
          {count}
        </span>

        <button
          type="button"
          disabled={!canIncrease}
          onClick={() => changePassenger(type, 1)}
          aria-label={`Increase ${label}`}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-[#0F6B5D] transition hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-30"
        >
          <Plus size={15} />
        </button>
      </div>
    </div>
  );

  return (
    <form
      onSubmit={handleSubmit}
      className="relative z-40 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-base font-semibold text-slate-900">
          Search Flights
        </h1>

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

      <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
        {/* From and To */}
        <div className="relative z-10 flex flex-col gap-2 sm:flex-row sm:items-end md:col-span-5">
          <AirportSelect
            label="From"
            value={params.from}
            airports={AIRPORTS}
            excludeValue={params.to}
            onSelect={(value) => {
              onChange({ ...params, from: value });
              setAirportError('');
            }}
          />

          <button
            type="button"
            onClick={onSwapAirports}
            title="Swap From and To"
            aria-label="Swap From and To airports"
            className="mx-auto flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-500 transition hover:border-[#0F6B5D] hover:text-[#0F6B5D] sm:mb-0.5"
          >
            <ArrowLeftRight className="h-4 w-4" />
          </button>

          <AirportSelect
            label="To"
            value={params.to}
            airports={AIRPORTS}
            excludeValue={params.from}
            onSelect={(value) => {
              onChange({ ...params, to: value });
              setAirportError('');
            }}
          />
        </div>

        {/* Dates */}
        <div
          className={`grid gap-2 ${
            params.hasReturn
              ? 'grid-cols-2 md:col-span-3'
              : 'grid-cols-1 md:col-span-2'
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
                value={params.departDate || today}
                min={today}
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
                min={params.departDate || today}
                onChange={(e) =>
                  onChange({ ...params, returnDate: e.target.value })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] px-2.5 py-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              />
            </div>
          )}
        </div>

        {/* Passengers and Cabin */}
        <div
          className={`grid grid-cols-2 gap-2 ${
            params.hasReturn ? 'md:col-span-2' : 'md:col-span-3'
          }`}
        >
          <div className="relative" ref={passengerRef}>
            <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Passengers
            </label>

            <button
              type="button"
              onClick={() =>
                setShowPassengerPicker(!showPassengerPicker)
              }
              aria-expanded={showPassengerPicker}
              className={`flex w-full items-center gap-2 rounded-xl border bg-[#F8FAFC] px-2.5 py-2 text-xs font-medium text-slate-800 outline-none transition hover:border-[#0F6B5D] ${
                showPassengerPicker
                  ? 'border-[#0F6B5D] bg-white'
                  : 'border-slate-200'
              }`}
            >
              <Users className="h-3.5 w-3.5 shrink-0 text-slate-400" />

              <span className="min-w-0 flex-1 truncate text-left">
                {passengerLabel}
              </span>

              <ChevronDown
                className={`h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform ${
                  showPassengerPicker ? 'rotate-180' : ''
                }`}
              />
            </button>

            {showPassengerPicker && (
              <div className="absolute left-0 top-full z-50 mt-2 w-[320px] max-w-[calc(100vw-2rem)] rounded-2xl border border-slate-200 bg-white p-4 shadow-xl sm:left-auto sm:right-0">
                <div className="mb-2 flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">
                      Select Passengers
                    </h3>

                    <p className="mt-0.5 text-[11px] text-slate-400">
                      Choose the number of travellers
                    </p>
                  </div>

                  <div className="rounded-lg bg-emerald-50 px-2 py-1 text-xs font-semibold text-[#0F6B5D]">
                    {totalPassengers} Total
                  </div>
                </div>

                <div className="divide-y divide-slate-100">
                  <Counter
                    label="Adults"
                    description="Aged 12+ yrs"
                    count={adults}
                    type="adults"
                    canDecrease={adults > 1 && adults - 1 >= infants}
                    canIncrease={totalPassengers < MAX_PASSENGERS}
                  />

                  <Counter
                    label="Children"
                    description="Aged 2–12 yrs"
                    count={children}
                    type="children"
                    canDecrease={children > 0}
                    canIncrease={totalPassengers < MAX_PASSENGERS}
                  />

                  <Counter
                    label="Infants"
                    description="Below 2 yrs"
                    count={infants}
                    type="infants"
                    canDecrease={infants > 0}
                    canIncrease={
                      totalPassengers < MAX_PASSENGERS &&
                      infants < adults
                    }
                  />
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3">
                  <span className="text-[11px] text-slate-400">
                    Maximum 9 passengers
                  </span>

                  <button
                    type="button"
                    onClick={() => setShowPassengerPicker(false)}
                    className="rounded-lg bg-[#0F6B5D] px-5 py-2 text-xs font-semibold text-white transition hover:bg-[#0C574B]"
                  >
                    Done
                  </button>
                </div>
              </div>
            )}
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
                  onChange({
                    ...params,
                    cabin: e.target.value as CabinClass,
                  })
                }
                className="w-full rounded-xl border border-slate-200 bg-[#F8FAFC] py-2 pl-8 pr-2 text-xs font-medium text-slate-800 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
              >
                <option value="Economy">Economy</option>
                <option value="Business">Business</option>
              </select>
            </div>
          </div>
        </div>

        {/* Search */}
        <div className="flex items-end md:col-span-2">
          <button
            type="submit"
            disabled={isLoading}
            className="flex h-10 w-full items-center justify-center gap-1.5 rounded-xl bg-[#0F6B5D] px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0C574B] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Search className="h-4 w-4" />
            <span>{isLoading ? 'Searching' : 'Search'}</span>
          </button>
        </div>
      </div>

      {airportError && (
        <p className="mt-3 text-xs font-medium text-red-600" role="alert">
          {airportError}
        </p>
      )}
    </form>
  );
};
