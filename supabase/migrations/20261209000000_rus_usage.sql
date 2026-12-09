-- Durable RUS-owned token accounting per authenticated user (and one guest pool).
create table if not exists public.rus_usage (
  account_key text primary key,
  input_tokens bigint not null default 0 check (input_tokens >= 0),
  output_tokens bigint not null default 0 check (output_tokens >= 0),
  requests bigint not null default 0 check (requests >= 0),
  updated_at timestamptz not null default now()
);

alter table public.rus_usage enable row level security;
revoke all on public.rus_usage from anon, authenticated;
grant all on public.rus_usage to service_role;

create or replace function public.increment_rus_usage(
  p_account_key text,
  p_input_tokens bigint,
  p_output_tokens bigint
) returns void
language sql
security definer
set search_path = public
as $$
  insert into public.rus_usage(account_key, input_tokens, output_tokens, requests, updated_at)
  values (p_account_key, greatest(p_input_tokens, 0), greatest(p_output_tokens, 0), 1, now())
  on conflict (account_key) do update set
    input_tokens = public.rus_usage.input_tokens + excluded.input_tokens,
    output_tokens = public.rus_usage.output_tokens + excluded.output_tokens,
    requests = public.rus_usage.requests + 1,
    updated_at = now();
$$;

revoke all on function public.increment_rus_usage(text, bigint, bigint) from public, anon, authenticated;
grant execute on function public.increment_rus_usage(text, bigint, bigint) to service_role;
