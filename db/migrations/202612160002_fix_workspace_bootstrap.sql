-- Disambiguate the public_id output variable from the chatbots.public_id column.
create or replace function public.create_organization_workspace(
  organization_name text,
  organization_slug text,
  assistant_name text
)
returns table (organization_id uuid, assistant_id uuid, public_id uuid)
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
declare
  trusted_subject text := nullif(current_setting('app.user_sub', true), '');
  new_organization_id uuid;
  new_assistant_id uuid;
  new_public_id uuid;
begin
  if trusted_subject is null then
    raise exception 'Authenticated subject is required' using errcode = '42501';
  end if;

  insert into public.organizations (name, slug)
  values (btrim(organization_name), organization_slug)
  returning id into new_organization_id;

  insert into public.memberships (organization_id, identity_subject, role)
  values (new_organization_id, trusted_subject, 'owner');

  insert into public.chatbots as inserted_chatbot (organization_id, name, status)
  values (new_organization_id, btrim(assistant_name), 'draft')
  returning inserted_chatbot.id, inserted_chatbot.public_id
  into new_assistant_id, new_public_id;

  return query select new_organization_id, new_assistant_id, new_public_id;
end;
$$;
