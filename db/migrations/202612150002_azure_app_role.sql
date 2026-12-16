-- Apply after the tenant schema migration while connected to the application database.
-- Never connect the API as the administrator or schema owner: those roles bypass RLS.

do $$ begin
  if not exists (select 1 from pg_catalog.pg_roles where rolname = 'expert_app') then
    create role expert_app login nosuperuser nocreatedb nocreaterole noinherit nobypassrls;
  end if;
end $$;

do $$ begin
  execute format('grant connect on database %I to expert_app', current_database());
end $$;
grant usage on schema public to expert_app;
grant select, insert, update, delete on all tables in schema public to expert_app;
grant usage, select on all sequences in schema public to expert_app;
grant execute on all functions in schema public to expert_app;
grant execute on function public.create_organization_workspace(text, text, text) to expert_app;

-- Apply as the schema owner so future tables and sequences remain usable by the API role.
alter default privileges in schema public
  grant select, insert, update, delete on tables to expert_app;
alter default privileges in schema public
  grant usage, select on sequences to expert_app;
alter default privileges in schema public
  grant execute on functions to expert_app;
