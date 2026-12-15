create extension if not exists pgcrypto;
create table if not exists public.prism_records (
  owner uuid not null references auth.users(id) on delete cascade,
  kind text not null check(kind in ('key','image')),
  name text not null, payload jsonb not null,
  created_at timestamptz default now(),
  primary key(owner,kind,name)
);
alter table public.prism_records enable row level security;
revoke all on public.prism_records from anon, authenticated;
grant select,insert,update,delete on public.prism_records to service_role;
