"""Organization and first-assistant setup endpoints."""

import ipaddress
import logging
import re
from urllib.parse import urlsplit
from uuid import UUID, uuid4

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


class AssistantPublishSettings(BaseModel):
    allowed_origins: list[str] = Field(default_factory=list, max_length=10)
    published: bool

    @field_validator("allowed_origins")
    @classmethod
    def validate_origins(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            parsed = urlsplit(value.strip())
            if (
                parsed.scheme not in {"https", "http"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Enter website origins only, such as https://example.com")
            allow_development_http = settings.app_env == "development" and _is_development_host(
                parsed.hostname
            )
            if parsed.scheme == "http" and not allow_development_http:
                raise ValueError("Use HTTPS for website origins; HTTP is allowed only for local testing")
            try:
                parsed.port
            except ValueError as exc:
                raise ValueError("Website origin has an invalid port") from exc
            scheme = parsed.scheme.lower()
            host = parsed.hostname.rstrip(".").lower()
            if ":" in host:
                host = f"[{host}]"
            else:
                host = host.encode("idna").decode("ascii")
            port = parsed.port
            if port == (443 if scheme == "https" else 80):
                port = None
            origin = f"{scheme}://{host}{f':{port}' if port else ''}"
            if origin not in normalized:
                normalized.append(origin)
        if settings.app_env == "development":
            for origin in tuple(normalized):
                parsed = urlsplit(origin)
                port = f":{parsed.port}" if parsed.port else ""
                if parsed.hostname == "localhost":
                    alias = f"{parsed.scheme}://127.0.0.1{port}"
                elif parsed.hostname == "127.0.0.1":
                    alias = f"{parsed.scheme}://localhost{port}"
                else:
                    continue
                if alias not in normalized:
                    normalized.append(alias)
        return normalized

    @field_validator("published")
    @classmethod
    def require_origin_when_published(cls, value: bool, info) -> bool:
        if value and not info.data.get("allowed_origins"):
            raise ValueError("Add at least one allowed website origin before publishing")
        return value


class SupportEmailSettings(BaseModel):
    support_email: str | None = Field(default=None, max_length=320)

    @field_validator("support_email")
    @classmethod
    def validate_support_email(cls, value: str | None) -> str | None:
        value = value.strip() if value else None
        if not value:
            return None
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid support email address")
        return value


def _is_development_host(host: str) -> bool:
    if host in {"localhost", "127.0.0.1"}:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or (
        address.version == 4 and address.is_private and not address.is_link_local
    )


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
                select o.id, o.name, o.support_email,
                       c.id, c.public_id, c.name, c.status, c.allowed_origins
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
    for organization_id, organization_name, support_email, assistant_id, public_id, name, state, allowed_origins in rows:
        key = str(organization_id)
        workspace = workspaces.setdefault(
            key,
            {
                "organization": {
                    "id": key,
                    "name": organization_name,
                    "support_email": support_email,
                },
                "assistants": [],
            },
        )
        if assistant_id is not None:
            workspace["assistants"].append(
                {
                    "id": str(assistant_id),
                    "public_id": str(public_id),
                    "name": name,
                    "status": state,
                    "allowed_origins": allowed_origins or [],
                }
            )
    return {"workspaces": list(workspaces.values())}


@router.put("/organizations/{organization_id}/support-contact")
async def update_support_contact(
    organization_id: UUID,
    payload: SupportEmailSettings,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, str | None]:
    """Set the address that receives visitor requests for a human follow-up."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.user_sub', %s, true)", (principal.subject,))
            cursor = await connection.execute(
                "select * from public.update_organization_support_email(%s, %s)",
                (organization_id, payload.support_email),
            )
            updated = await cursor.fetchone()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not save the support contact") from exc
    if updated is None or not updated[1]:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return {"support_email": updated[0]}


@router.get("/organizations/{organization_id}/assistants/{assistant_id}/handoffs")
async def list_handoffs(
    organization_id: UUID,
    assistant_id: UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, list[dict[str, object]]]:
    """List recent visitor requests for a workspace manager."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.user_sub', %s, true)", (principal.subject,))
            cursor = await connection.execute(
                """
                select id, question, delivery_status, created_at
                from public.widget_handoffs
                where organization_id = %s and chatbot_id = %s
                  and public.can_manage_organization(organization_id)
                order by created_at desc limit 50
                """,
                (organization_id, assistant_id),
            )
            rows = await cursor.fetchall()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not load follow-up requests") from exc
    return {
        "handoffs": [
            {
                "id": str(row[0]),
                "question": row[1],
                "delivery_status": row[2],
                "created_at": row[3].isoformat(),
            }
            for row in rows
        ]
    }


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


@router.put("/organizations/{organization_id}/assistants/{assistant_id}/publish-settings")
async def update_publish_settings(
    organization_id: UUID,
    assistant_id: UUID,
    payload: AssistantPublishSettings,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, object]:
    """Set an assistant's allowed website origins and draft/active state."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.user_sub', %s, true)", (principal.subject,))
            if payload.published:
                cursor = await connection.execute(
                    """
                    select 1 from public.knowledge_sources
                    where organization_id = %s and chatbot_id = %s and status = 'ready'
                    limit 1
                    """,
                    (organization_id, assistant_id),
                )
                if await cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=409,
                        detail="Index at least one approved website source before publishing.",
                    )
            cursor = await connection.execute(
                """
                update public.chatbots
                set allowed_origins = %s,
                    status = case when %s then 'active'::public.chatbot_status
                                  else 'draft'::public.chatbot_status end,
                    updated_at = now()
                where organization_id = %s and id = %s
                  and public.can_manage_organization(organization_id)
                returning public_id, status, allowed_origins
                """,
                (payload.allowed_origins, payload.published, organization_id, assistant_id),
            )
            updated = await cursor.fetchone()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not update publish settings") from exc
    if updated is None:
        raise HTTPException(status_code=404, detail="Assistant not found")
    return {
        "public_id": str(updated[0]),
        "status": updated[1],
        "allowed_origins": updated[2] or [],
    }


@router.get("/organizations/{organization_id}/assistants/{assistant_id}/usage")
async def get_assistant_usage(
    organization_id: UUID,
    assistant_id: UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, int]:
    """Return public widget request and token totals for an organization member."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.user_sub', %s, true)", (principal.subject,))
            cursor = await connection.execute(
                """
                select 1 from public.chatbots
                where organization_id = %s and id = %s
                  and public.is_organization_member(organization_id)
                """,
                (organization_id, assistant_id),
            )
            if await cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Assistant not found")
            cursor = await connection.execute(
                """
                select
                  count(*) filter (where occurred_at >= date_trunc('day', now() at time zone 'UTC') at time zone 'UTC'),
                  count(*) filter (where occurred_at >= now() - interval '1 minute'),
                  count(*) filter (where occurred_at >= now() - interval '30 days'),
                  coalesce(sum(input_tokens) filter (where occurred_at >= now() - interval '30 days'), 0),
                  coalesce(sum(output_tokens) filter (where occurred_at >= now() - interval '30 days'), 0)
                from public.usage_events
                where organization_id = %s and chatbot_id = %s and event_type = 'widget_message'
                """,
                (organization_id, assistant_id),
            )
            row = await cursor.fetchone()
    except HTTPException:
        raise
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not load assistant usage") from exc
    return {
        "requests_today": row[0],
        "requests_per_day_limit": settings.widget_requests_per_day,
        "requests_last_minute": row[1],
        "requests_per_minute_limit": settings.widget_requests_per_minute,
        "messages_30d": row[2],
        "input_tokens_30d": row[3],
        "output_tokens_30d": row[4],
    }
