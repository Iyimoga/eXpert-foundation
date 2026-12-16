-- Azure PostgreSQL foundation schema. Allowlist the vector extension before applying.
-- The API sets app.user_sub transaction-locally only after validating an Entra External ID token.

create extension if not exists pgcrypto;
create extension if not exists vector;

create type public.membership_role as enum ('owner', 'admin', 'editor', 'viewer');
create type public.chatbot_status as enum ('draft', 'active', 'paused', 'archived');
create type public.source_kind as enum ('website', 'pdf', 'document', 'text');
create type public.source_status as enum ('pending', 'processing', 'ready', 'failed', 'stale', 'disabled');
create type public.message_role as enum ('visitor', 'assistant', 'system');
create type public.evaluation_status as enum ('queued', 'running', 'completed', 'failed');

create table public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 120),
  slug text not null unique check (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
  default_language text not null default 'en' check (default_language ~ '^[a-z]{2,3}(?:-[A-Z]{2})?$'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.memberships (
  organization_id uuid not null references public.organizations(id) on delete cascade,
  identity_subject text not null,
  role public.membership_role not null default 'viewer',
  created_at timestamptz not null default now(),
  primary key (organization_id, identity_subject)
);

create table public.chatbots (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  public_id uuid not null unique default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 120),
  status public.chatbot_status not null default 'draft',
  language text not null default 'en' check (language ~ '^[a-z]{2,3}(?:-[A-Z]{2})?$'),
  allowed_origins text[] not null default '{}',
  settings jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (organization_id, id)
);

create table public.embedding_indexes (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  provider text not null check (char_length(provider) between 1 and 100),
  model text not null check (char_length(model) between 1 and 200),
  dimensions integer not null check (dimensions between 1 and 16384),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade,
  unique (organization_id, id)
);

create table public.knowledge_sources (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  kind public.source_kind not null,
  status public.source_status not null default 'pending',
  title text not null check (char_length(title) between 1 and 500),
  canonical_url text,
  storage_path text,
  content_hash text,
  language text not null default 'en',
  last_checked_at timestamptz,
  last_successful_ingestion_at timestamptz,
  last_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade,
  unique (organization_id, id),
  check (canonical_url is not null or storage_path is not null)
);

create table public.document_chunks (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  source_id uuid not null,
  embedding_index_id uuid not null,
  ordinal integer not null check (ordinal >= 0),
  content text not null check (char_length(content) between 1 and 20000),
  content_hash text not null,
  metadata jsonb not null default '{}'::jsonb,
  embedding vector,
  created_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade,
  foreign key (organization_id, source_id) references public.knowledge_sources(organization_id, id) on delete cascade,
  foreign key (organization_id, embedding_index_id) references public.embedding_indexes(organization_id, id) on delete restrict,
  unique (source_id, ordinal)
);

-- pgvector allows an unbounded vector column. This trigger enforces the configured per-index dimension.
create or replace function public.enforce_chunk_embedding_dimensions()
returns trigger language plpgsql as $$
declare expected_dimensions integer;
begin
  if new.embedding is null then return new; end if;
  select dimensions into expected_dimensions from public.embedding_indexes
    where id = new.embedding_index_id and organization_id = new.organization_id;
  if expected_dimensions is null or vector_dims(new.embedding) <> expected_dimensions then
    raise exception 'embedding dimensions do not match the selected embedding index';
  end if;
  return new;
end;
$$;

create trigger document_chunks_embedding_dimensions
before insert or update of embedding, embedding_index_id on public.document_chunks
for each row execute function public.enforce_chunk_embedding_dimensions();

create table public.conversations (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  visitor_id uuid,
  language text not null default 'en',
  created_at timestamptz not null default now(),
  last_message_at timestamptz,
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade,
  unique (organization_id, id)
);

create table public.messages (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  conversation_id uuid not null,
  role public.message_role not null,
  content text not null check (char_length(content) between 1 and 20000),
  citations jsonb not null default '[]'::jsonb,
  abstained boolean not null default false,
  created_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade,
  foreign key (organization_id, conversation_id) references public.conversations(organization_id, id) on delete cascade
);

create table public.usage_events (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  event_type text not null check (char_length(event_type) between 1 and 100),
  input_tokens integer check (input_tokens is null or input_tokens >= 0),
  output_tokens integer check (output_tokens is null or output_tokens >= 0),
  estimated_cost_usd numeric(12, 6) check (estimated_cost_usd is null or estimated_cost_usd >= 0),
  metadata jsonb not null default '{}'::jsonb,
  occurred_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade
);

create table public.evaluation_runs (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  chatbot_id uuid not null,
  dataset_version text not null,
  status public.evaluation_status not null default 'queued',
  metrics jsonb not null default '{}'::jsonb,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  foreign key (organization_id, chatbot_id) references public.chatbots(organization_id, id) on delete cascade
);

create index document_chunks_source_id_idx on public.document_chunks(source_id);
create index knowledge_sources_chatbot_status_idx on public.knowledge_sources(chatbot_id, status);
create index conversations_chatbot_id_idx on public.conversations(chatbot_id, created_at desc);
create index messages_conversation_id_idx on public.messages(conversation_id, created_at);
create index usage_events_organization_occurred_at_idx on public.usage_events(organization_id, occurred_at desc);

-- RLS is defense in depth. The API must still authenticate and authorize every request server-side.
create or replace function public.is_organization_member(target_organization_id uuid)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.memberships
    where organization_id = target_organization_id and identity_subject = nullif(current_setting('app.user_sub', true), '')
  );
$$;

create or replace function public.can_manage_organization(target_organization_id uuid)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.memberships
    where organization_id = target_organization_id
      and identity_subject = nullif(current_setting('app.user_sub', true), '')
      and role in ('owner', 'admin', 'editor')
  );
$$;

-- First-workspace bootstrap: create the organization, owner membership, and first assistant
-- inside the request transaction. The trusted subject comes only from app.user_sub.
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

revoke all on function public.create_organization_workspace(text, text, text) from public;

alter table public.organizations enable row level security;
alter table public.memberships enable row level security;
alter table public.chatbots enable row level security;
alter table public.embedding_indexes enable row level security;
alter table public.knowledge_sources enable row level security;
alter table public.document_chunks enable row level security;
alter table public.conversations enable row level security;
alter table public.messages enable row level security;
alter table public.usage_events enable row level security;
alter table public.evaluation_runs enable row level security;

create policy organization_members_can_read on public.organizations for select using (public.is_organization_member(id));
create policy membership_users_can_read_own on public.memberships for select using (identity_subject = nullif(current_setting('app.user_sub', true), ''));
create policy membership_admins_can_read on public.memberships for select using (public.can_manage_organization(organization_id));
create policy membership_admins_can_manage on public.memberships for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));

create policy chatbot_members_can_read on public.chatbots for select using (public.is_organization_member(organization_id));
create policy chatbot_managers_can_write on public.chatbots for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));

create policy embedding_index_members_can_read on public.embedding_indexes for select using (public.is_organization_member(organization_id));
create policy embedding_index_managers_can_write on public.embedding_indexes for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));

create policy source_members_can_read on public.knowledge_sources for select using (public.is_organization_member(organization_id));
create policy source_managers_can_write on public.knowledge_sources for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));

create policy chunk_members_can_read on public.document_chunks for select using (public.is_organization_member(organization_id));
create policy chunk_managers_can_write on public.document_chunks for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));

create policy conversation_members_can_read on public.conversations for select using (public.is_organization_member(organization_id));
create policy conversation_managers_can_write on public.conversations for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));
create policy message_members_can_read on public.messages for select using (public.is_organization_member(organization_id));
create policy message_managers_can_write on public.messages for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));
create policy usage_members_can_read on public.usage_events for select using (public.is_organization_member(organization_id));
create policy usage_managers_can_write on public.usage_events for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));
create policy evaluation_members_can_read on public.evaluation_runs for select using (public.is_organization_member(organization_id));
create policy evaluation_managers_can_write on public.evaluation_runs for all using (public.can_manage_organization(organization_id)) with check (public.can_manage_organization(organization_id));


