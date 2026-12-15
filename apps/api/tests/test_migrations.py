from pathlib import Path

MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "db"
    / "migrations"
    / "202612150001_azure_postgres_tenant_foundation.sql"
)


def test_foundation_migration_covers_all_tenant_tables_and_rls() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    for table in (
        "organizations",
        "memberships",
        "chatbots",
        "knowledge_sources",
        "document_chunks",
        "conversations",
        "messages",
        "usage_events",
        "evaluation_runs",
    ):
        assert f"create table public.{table}" in sql
        assert f"alter table public.{table} enable row level security" in sql


def test_foundation_migration_uses_no_public_chatbot_access_policy() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "public_chatbot" not in sql
    assert "app.user_sub" in sql
    assert "auth.uid()" not in sql


def test_runtime_role_does_not_bypass_rls() -> None:
    role_setup = (
        Path(__file__).resolve().parents[3]
        / "db"
        / "migrations"
        / "202612150002_azure_app_role.sql"
    ).read_text(encoding="utf-8")
    assert "nobypassrls" in role_setup
    assert "nosuperuser" in role_setup
