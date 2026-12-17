-- Permit public widget reads only for active assistants on their configured origins.
create or replace function public.is_public_chatbot(target_organization_id uuid, target_chatbot_id uuid)
returns boolean
language sql stable security definer
set search_path = pg_catalog, public
as $$
  select exists (
    select 1
    from public.chatbots chatbot
    where chatbot.organization_id = target_organization_id
      and chatbot.id = target_chatbot_id
      and chatbot.status = 'active'
      and nullif(current_setting('app.request_origin', true), '') = any(chatbot.allowed_origins)
  );
$$;

revoke all on function public.is_public_chatbot(uuid, uuid) from public;
grant execute on function public.is_public_chatbot(uuid, uuid) to expert_app;

create policy public_chatbot_can_be_resolved
  on public.chatbots for select
  using (public.is_public_chatbot(organization_id, id));

create policy public_sources_can_be_read
  on public.knowledge_sources for select
  using (status = 'ready' and public.is_public_chatbot(organization_id, chatbot_id));

create policy public_chunks_can_be_read
  on public.document_chunks for select
  using (public.is_public_chatbot(organization_id, chatbot_id));
