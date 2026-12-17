-- Resolve a public assistant only by its public ID, active status, and exact allowed origin.
-- The fixed SECURITY DEFINER query avoids exposing chatbot rows through broad RLS exceptions.
create or replace function public.resolve_public_widget_assistant(
  target_public_id uuid,
  target_origin text
)
returns table (organization_id uuid, assistant_id uuid, assistant_name text)
language sql stable security definer
set search_path = pg_catalog, public
as $$
  select chatbot.organization_id, chatbot.id, chatbot.name
  from public.chatbots chatbot
  where chatbot.public_id = target_public_id
    and chatbot.status = 'active'
    and target_origin = any(chatbot.allowed_origins);
$$;

revoke all on function public.resolve_public_widget_assistant(uuid, text) from public;
grant execute on function public.resolve_public_widget_assistant(uuid, text) to expert_app;

drop function if exists public.reserve_widget_message(uuid, uuid, integer, integer);
create function public.reserve_widget_message(
  target_organization_id uuid,
  target_chatbot_id uuid,
  target_origin text,
  requests_per_minute integer,
  requests_per_day integer
)
returns table (reservation_id uuid, permitted boolean, reason text)
language plpgsql security definer
set search_path = pg_catalog, public
as $$
declare
  checked_at timestamptz;
  minute_count bigint;
  day_count bigint;
  new_reservation_id uuid;
begin
  if not exists (
    select 1 from public.chatbots chatbot
    where chatbot.organization_id = target_organization_id
      and chatbot.id = target_chatbot_id
      and chatbot.status = 'active'
      and target_origin = any(chatbot.allowed_origins)
  ) then
    return query select null::uuid, false, 'assistant_unavailable'::text;
    return;
  end if;

  perform pg_advisory_xact_lock(hashtextextended(target_chatbot_id::text, 0));
  checked_at := clock_timestamp();

  select count(*) into minute_count
  from public.usage_events event
  where event.organization_id = target_organization_id
    and event.chatbot_id = target_chatbot_id
    and event.event_type = 'widget_message'
    and event.occurred_at >= checked_at - interval '1 minute';

  if minute_count >= greatest(requests_per_minute, 1) then
    return query select null::uuid, false, 'minute_limit'::text;
    return;
  end if;

  select count(*) into day_count
  from public.usage_events event
  where event.organization_id = target_organization_id
    and event.chatbot_id = target_chatbot_id
    and event.event_type = 'widget_message'
    and event.occurred_at >= date_trunc('day', checked_at at time zone 'UTC') at time zone 'UTC';

  if day_count >= greatest(requests_per_day, 1) then
    return query select null::uuid, false, 'daily_limit'::text;
    return;
  end if;

  insert into public.usage_events (organization_id, chatbot_id, event_type, metadata)
  values (
    target_organization_id,
    target_chatbot_id,
    'widget_message',
    jsonb_build_object('status', 'reserved')
  )
  returning id into new_reservation_id;

  return query select new_reservation_id, true, null::text;
end;
$$;

drop function if exists public.complete_widget_message(uuid, uuid, uuid, text, text, integer, integer, boolean);
create function public.complete_widget_message(
  target_reservation_id uuid,
  target_organization_id uuid,
  target_chatbot_id uuid,
  target_origin text,
  selected_provider text,
  selected_model text,
  used_input_tokens integer,
  used_output_tokens integer,
  did_abstain boolean
)
returns boolean
language plpgsql security definer
set search_path = pg_catalog, public
as $$
begin
  if not exists (
    select 1 from public.chatbots chatbot
    where chatbot.organization_id = target_organization_id
      and chatbot.id = target_chatbot_id
      and chatbot.status = 'active'
      and target_origin = any(chatbot.allowed_origins)
  ) then
    return false;
  end if;

  update public.usage_events event
  set input_tokens = used_input_tokens,
      output_tokens = used_output_tokens,
      metadata = jsonb_build_object(
        'status', 'completed',
        'provider', left(selected_provider, 100),
        'model', left(selected_model, 200),
        'abstained', did_abstain
      )
  where event.id = target_reservation_id
    and event.organization_id = target_organization_id
    and event.chatbot_id = target_chatbot_id
    and event.event_type = 'widget_message';

  return found;
end;
$$;

revoke all on function public.reserve_widget_message(uuid, uuid, text, integer, integer) from public;
revoke all on function public.complete_widget_message(uuid, uuid, uuid, text, text, text, integer, integer, boolean) from public;
grant execute on function public.reserve_widget_message(uuid, uuid, text, integer, integer) to expert_app;
grant execute on function public.complete_widget_message(uuid, uuid, uuid, text, text, text, integer, integer, boolean) to expert_app;
