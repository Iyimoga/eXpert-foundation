alter table public.organizations
  add column if not exists support_email text;

do $$ begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'organizations_support_email_valid'
      and conrelid = 'public.organizations'::regclass
  ) then
    alter table public.organizations
      add constraint organizations_support_email_valid check (
        support_email is null or (
          support_email = btrim(support_email)
          and support_email ~* '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
        )
      );
  end if;
end $$;

create table public.widget_handoffs (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  question text not null check (char_length(question) between 1 and 1000),
  delivery_status text not null default 'pending'
    check (delivery_status in ('pending', 'sent', 'failed')),
  delivery_error text,
  created_at timestamptz not null default now(),
  delivered_at timestamptz,
  foreign key (organization_id, chatbot_id)
    references public.chatbots(organization_id, id) on delete cascade
);

create index widget_handoffs_manager_list_idx
  on public.widget_handoffs (organization_id, chatbot_id, created_at desc);

alter table public.widget_handoffs enable row level security;

create policy widget_handoffs_manager_read
  on public.widget_handoffs for select
  using (public.can_manage_organization(organization_id));

create or replace function public.update_organization_support_email(
  target_organization_id uuid,
  target_support_email text
)
returns table (support_email text, updated boolean)
language plpgsql security definer
set search_path = pg_catalog, public
as $$
begin
  if not public.can_manage_organization(target_organization_id) then
    return query select null::text, false;
    return;
  end if;
  update public.organizations organization
  set support_email = target_support_email, updated_at = now()
  where organization.id = target_organization_id;
  return query select target_support_email, found;
end;
$$;

create or replace function public.get_public_widget_handoff_contact(
  target_organization_id uuid,
  target_chatbot_id uuid,
  target_origin text
)
returns table (organization_name text, recipient_email text)
language sql stable security definer
set search_path = pg_catalog, public
as $$
  select organization.name, organization.support_email
  from public.chatbots chatbot
  join public.organizations organization on organization.id = chatbot.organization_id
  where chatbot.organization_id = target_organization_id
    and chatbot.id = target_chatbot_id
    and chatbot.status = 'active'
    and target_origin = any(chatbot.allowed_origins)
    and organization.support_email is not null;
$$;

create or replace function public.create_public_widget_handoff(
  target_public_id uuid,
  target_origin text,
  visitor_question text
)
returns table (
  handoff_id uuid,
  organization_id uuid,
  chatbot_id uuid,
  organization_name text,
  recipient_email text,
  reason text
)
language plpgsql security definer
set search_path = pg_catalog, public
as $$
declare
  selected_organization_id uuid;
  selected_chatbot_id uuid;
  selected_organization_name text;
  selected_recipient_email text;
  requests_last_hour bigint;
  new_handoff_id uuid;
begin
  if visitor_question is null or char_length(btrim(visitor_question)) not between 1 and 1000 then
    raise exception 'A valid question is required' using errcode = '22023';
  end if;

  select chatbot.organization_id, chatbot.id, organization.name, organization.support_email
    into selected_organization_id, selected_chatbot_id,
         selected_organization_name, selected_recipient_email
  from public.chatbots chatbot
  join public.organizations organization on organization.id = chatbot.organization_id
  where chatbot.public_id = target_public_id
    and chatbot.status = 'active'
    and target_origin = any(chatbot.allowed_origins);

  if selected_chatbot_id is null then
    return query select null::uuid, null::uuid, null::uuid, null::text, null::text,
      'assistant_unavailable'::text;
    return;
  end if;
  if selected_recipient_email is null then
    return query select null::uuid, selected_organization_id, selected_chatbot_id,
      selected_organization_name, null::text, 'handoff_unavailable'::text;
    return;
  end if;

  perform pg_advisory_xact_lock(hashtextextended(selected_chatbot_id::text, 7));
  select count(*) into requests_last_hour
  from public.widget_handoffs handoff
  where handoff.chatbot_id = selected_chatbot_id
    and handoff.created_at >= now() - interval '1 hour';

  if requests_last_hour >= 5 then
    return query select null::uuid, selected_organization_id, selected_chatbot_id,
      selected_organization_name, selected_recipient_email, 'rate_limit'::text;
    return;
  end if;

  insert into public.widget_handoffs (organization_id, chatbot_id, question)
  values (selected_organization_id, selected_chatbot_id, btrim(visitor_question))
  returning id into new_handoff_id;

  return query select new_handoff_id, selected_organization_id, selected_chatbot_id,
    selected_organization_name, selected_recipient_email, null::text;
end;
$$;

create or replace function public.complete_public_widget_handoff(
  target_handoff_id uuid,
  target_organization_id uuid,
  target_chatbot_id uuid,
  target_origin text,
  delivery_succeeded boolean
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

  update public.widget_handoffs handoff
  set delivery_status = case when delivery_succeeded then 'sent' else 'failed' end,
      delivery_error = case when delivery_succeeded then null else 'Email delivery failed' end,
      delivered_at = case when delivery_succeeded then now() else null end
  where handoff.id = target_handoff_id
    and handoff.organization_id = target_organization_id
    and handoff.chatbot_id = target_chatbot_id;
  return found;
end;
$$;

revoke all on function public.get_public_widget_handoff_contact(uuid, uuid, text) from public;
revoke all on function public.update_organization_support_email(uuid, text) from public;
revoke all on function public.create_public_widget_handoff(uuid, text, text) from public;
revoke all on function public.complete_public_widget_handoff(uuid, uuid, uuid, text, boolean) from public;
grant execute on function public.get_public_widget_handoff_contact(uuid, uuid, text) to expert_app;
grant execute on function public.update_organization_support_email(uuid, text) to expert_app;
grant execute on function public.create_public_widget_handoff(uuid, text, text) to expert_app;
grant execute on function public.complete_public_widget_handoff(uuid, uuid, uuid, text, boolean) to expert_app;
