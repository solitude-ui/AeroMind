-- AeroMind Supabase schema for guest booking + email OTP verification.
-- Run this in the Supabase SQL editor once.
--
-- Security notes:
-- * Row Level Security (RLS) is enabled on both tables.
-- * There are NO policies for the `anon` or `authenticated` roles, so the
--   public Supabase API key cannot read OTP hashes or change records.
-- * The FastAPI backend uses the server-side secret / service role key
--   (SUPABASE_KEY or SUPABASE_SERVICE_ROLE_KEY in backend/.env) and bypasses RLS.
--   Never expose that key in the frontend.

-- ---------- Email verifications ----------
create table if not exists public.email_verifications (
  id uuid primary key default gen_random_uuid(),
  booking_session_id text not null unique,
  email text not null,
  otp_hash text,
  expires_at timestamptz,
  verified boolean not null default false,
  consumed boolean not null default false,
  attempts integer not null default 0,
  resend_count integer not null default 0,
  last_sent_at timestamptz,
  verified_at timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists idx_email_verifications_email
  on public.email_verifications (email);

create index if not exists idx_email_verifications_expires_at
  on public.email_verifications (expires_at);

alter table public.email_verifications enable row level security;
-- No permissive policies: anon/authenticated cannot read or write this table.

-- ---------- Bookings ----------
-- Keeps compatibility with the existing bookings table (booking_ref column).
create table if not exists public.bookings (
  booking_id uuid primary key default gen_random_uuid(),
  booking_ref text not null unique,
  booking_reference text,
  flight_id text,
  passenger_name text not null,
  passenger_email text not null,
  passenger_phone text,
  passengers jsonb not null default '[]'::jsonb,
  seat_preference text,
  passengers_count integer not null default 1,
  total_price numeric,
  currency text not null default 'USD',
  payment_method text default 'mock_qr',
  payment_status text default 'PAID_MOCK',
  booking_status text not null default 'CONFIRMED',
  ticket_path text,
  created_at timestamptz not null default now()
);

-- If the bookings table already exists, add missing columns:
alter table public.bookings add column if not exists booking_id uuid default gen_random_uuid();
alter table public.bookings add column if not exists booking_reference text;
alter table public.bookings add column if not exists flight_id text;
alter table public.bookings add column if not exists passenger_name text;
alter table public.bookings add column if not exists passenger_email text;
alter table public.bookings add column if not exists passenger_phone text;
alter table public.bookings add column if not exists passengers jsonb default '[]'::jsonb;
alter table public.bookings add column if not exists seat_preference text;
alter table public.bookings add column if not exists passengers_count integer default 1;
alter table public.bookings add column if not exists total_price numeric;
alter table public.bookings add column if not exists currency text default 'USD';
alter table public.bookings add column if not exists payment_method text default 'mock_qr';
alter table public.bookings add column if not exists payment_status text default 'PAID_MOCK';
alter table public.bookings add column if not exists booking_status text default 'CONFIRMED';
alter table public.bookings add column if not exists ticket_path text;
alter table public.bookings add column if not exists created_at timestamptz default now();

create index if not exists idx_bookings_passenger_email
  on public.bookings (passenger_email);

create index if not exists idx_bookings_flight_id
  on public.bookings (flight_id);

alter table public.bookings enable row level security;
-- No permissive policies: anon/authenticated cannot read or write bookings directly.

-- ---------- Privileges ----------
-- Tables created in the SQL editor do not always get grants automatically.
-- The backend uses the service_role key, so grant only service_role access.
-- anon / authenticated get no access at all.
revoke all on table public.email_verifications from anon, authenticated;
revoke all on table public.bookings from anon, authenticated;
grant select, insert, update, delete on table public.email_verifications to service_role;
grant select, insert, update, delete on table public.bookings to service_role;
