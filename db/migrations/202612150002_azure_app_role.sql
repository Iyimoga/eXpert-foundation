-- Run once as the PostgreSQL administrator after the schema migration, connected to the
-- application database (not the default `postgres` maintenance database unless that is the target).
-- Then set the password interactively with: \password expert_app
-- Never connect the API as the administrator or schema owner: those roles bypass RLS.

create role expert_app login nosuperuser nocreatedb nocreaterole noinherit nobypassrls;
select format('grant connect on database %I to expert_app', current_database()) \gexec
grant usage on schema public to expert_app;
grant select, insert, update, delete on all tables in schema public to expert_app;
grant usage, select on all sequences in schema public to expert_app;
grant execute on all functions in schema public to expert_app;

-- Apply as the schema owner so future tables and sequences remain usable by the API role.
alter default privileges in schema public
  grant select, insert, update, delete on tables to expert_app;
alter default privileges in schema public
  grant usage, select on sequences to expert_app;
alter default privileges in schema public
  grant execute on functions to expert_app;
