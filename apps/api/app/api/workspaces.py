"""Organization and first-assistant setup endpoints."""

import logging
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import Error as PostgresError
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.core.database import database_pool
from app.core.identity import AuthenticatedPrincipal, require_authenticated_principal

router = APIRouter(tags=["workspace"])
logger = logging.getLogger("expert.workspace")


class WorkspaceCreate(BaseModel):
    organization_name: str = Field(min_length=1, max_length=120)
    assistant_name: str = Field(min_length=1, max_length=120)

    @field_validator("organization_name", "assistant_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value


def _slugify(name: str) -> str:
    ascii_name = name.encode("ascii", "ignore").decode("ascii").lower()
    stem = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "organization"
    return f"{stem[:100].rstrip('-')}-{uuid4().hex[:10]}"


@router.get("/workspaces")
async def list_workspaces(
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, list[dict[str, object]]]:
    """List the signed-in user's organizations and their draft/active assistants."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute(
                "select set_config('app.user_sub', %s, true)", (principal.subject,)
            )
            cursor = await connection.execute(
                """
                select o.id, o.name, c.id, c.public_id, c.name, c.status
                from public.organizations o
                join public.memberships m on m.organization_id = o.id
                left join public.chatbots c on c.organization_id = o.id
                where m.identity_subject = %s
                order by o.created_at, c.created_at
                """,
                (principal.subject,),
            )
            rows = await cursor.fetchall()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not load workspaces") from exc

    workspaces: dict[str, dict[str, object]] = {}
    for organization_id, organization_name, assistant_id, public_id, name, state in rows:
        key = str(organization_id)
        workspace = workspaces.setdefault(
            key,
            {"organization": {"id": key, "name": organization_name}, "assistants": []},
        )
        if assistant_id is not None:
            workspace["assistants"].append(
                {
                    "id": str(assistant_id),
                    "public_id": str(public_id),
                    "name": name,
                    "status": state,
                }
            )
    return {"workspaces": list(workspaces.values())}


@router.post("/workspaces", status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, object]:
    """Create an organization, owner membership, and first draft assistant atomically."""
    if not settings.database_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured",
        )

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute(
                "select set_config('app.user_sub', %s, true)", (principal.subject,)
            )
            cursor = await connection.execute(
                "select * from public.create_organization_workspace(%s, %s, %s)",
                (
                    payload.organization_name.strip(),
                    _slugify(payload.organization_name),
                    payload.assistant_name.strip(),
                ),
            )
            created = await cursor.fetchone()
    except PostgresError as exc:
        logger.exception("workspace_creation_failed", extra={"sqlstate": exc.sqlstate})
        detail = (
            f"Local database error ({exc.sqlstate}): {exc}"
            if settings.app_env == "development"
            else "Could not save the workspace. Check the database setup and retry."
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
        ) from exc

    if created is None:
        raise HTTPException(status_code=500, detail="Workspace creation returned no result")
    organization_id, assistant_id, public_id = created
    return {
        "organization": {
            "id": str(organization_id),
            "name": payload.organization_name.strip(),
        },
        "assistant": {
            "id": str(assistant_id),
            "public_id": str(public_id),
            "name": payload.assistant_name.strip(),
            "status": "draft",
        },
    }
