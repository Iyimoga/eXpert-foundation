"""Apply local migrations and configure a non-owner application database role."""

from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import OperationalError
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "db" / "migrations"


def main() -> None:
    import os

    local_env = dotenv_values(ROOT / ".env")
    admin_url = os.environ.get("DATABASE_ADMIN_URL") or local_env.get("DATABASE_ADMIN_URL", "")
    app_password = os.environ.get("DATABASE_APP_PASSWORD") or local_env.get("DATABASE_APP_PASSWORD", "")
    app_url = os.environ.get("DATABASE_URL") or local_env.get("DATABASE_URL", "")
    if not admin_url or not app_password:
        raise SystemExit("Set DATABASE_ADMIN_URL and DATABASE_APP_PASSWORD in .env first.")

    try:
        connection = psycopg.connect(admin_url, autocommit=True)
    except OperationalError as exc:
        raise SystemExit(
            "Could not connect to the local PostgreSQL database. Start it first with "
            "'docker compose up -d postgres', wait for it to become healthy, then rerun "
            "this script. Original error: " + str(exc).splitlines()[0]
        ) from exc

    with connection:
        connection.execute(
            """
            create table if not exists public.expert_schema_migrations (
                version text primary key,
                applied_at timestamptz not null default now()
            )
            """
        )
        for migration_path in sorted(MIGRATIONS.glob("*.sql")):
            version = migration_path.name.split("_", 1)[0]
            applied = connection.execute(
                "select 1 from public.expert_schema_migrations where version = %s", (version,)
            ).fetchone()
            if applied:
                print(f"Already applied {migration_path.name}")
                continue
            print(f"Applying {migration_path.name}")
            with connection.transaction():
                connection.execute(migration_path.read_text(encoding="utf-8"), prepare=False)
                connection.execute(
                    "insert into public.expert_schema_migrations (version) values (%s)",
                    (version,),
                )
        connection.execute(sql.SQL("alter role expert_app password {}").format(sql.Literal(app_password)))

    with psycopg.connect(app_url) as connection:
        row = connection.execute(
            "select current_user, rolbypassrls from pg_roles where rolname = current_user"
        ).fetchone()
        if row != ("expert_app", False):
            raise SystemExit("The API connection did not use the restricted expert_app role.")
    print("Local database is ready; API role is expert_app with row-level security enforced.")


if __name__ == "__main__":
    main()
