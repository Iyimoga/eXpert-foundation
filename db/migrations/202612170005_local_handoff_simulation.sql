alter table public.widget_handoffs
  drop constraint if exists widget_handoffs_delivery_status_check;

alter table public.widget_handoffs
  add constraint widget_handoffs_delivery_status_check
  check (delivery_status in ('pending', 'sent', 'failed', 'simulated'));

drop function if exists public.complete_public_widget_handoff(uuid, uuid, uuid, text, boolean);

create function public.complete_public_widget_handoff(
  target_handoff_id uuid,
  target_organization_id uuid,
  target_chatbot_id uuid,
  target_origin text,
  selected_delivery_status text
)
returns boolean
language plpgsql security definer
set search_path = pg_catalog, public
as $$
begin
  if selected_delivery_status not in ('sent', 'failed', 'simulated') then
    raise exception 'Invalid handoff delivery status' using errcode = '22023';
  end if;

  if not exists (
    select 1 from public.chatbots chatbot
    where chatbot.organization_id = target_organization_id
      and chatbot.id = target_chatbot_id
      and chatbot.status = 'active'
      and target_origin = any(chatbot.allowed_origins)
  ) then
    return false;
  end if;

  update public.widget_handoffs handoff
  set delivery_status = selected_delivery_status,
      delivery_error = case when selected_delivery_status = 'failed'
        then 'Email delivery failed' else null end,
      delivered_at = case when selected_delivery_status = 'sent' then now() else null end
  where handoff.id = target_handoff_id
    and handoff.organization_id = target_organization_id
    and handoff.chatbot_id = target_chatbot_id;
  return found;
end;
$$;

revoke all on function public.complete_public_widget_handoff(uuid, uuid, uuid, text, text) from public;
grant execute on function public.complete_public_widget_handoff(uuid, uuid, uuid, text, text) to expert_app;
