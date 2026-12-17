"""Public, origin-scoped website widget endpoints."""

import logging
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError, field_validator
from psycopg import Error as PostgresError

from app.core.config import settings
from app.core.database import database_pool
from app.services.answer_generation import EvidenceBackedAnswerGenerator, conversation_response
from app.services.contracts import RetrievalRequest
from app.services.openrouter_provider import ProviderResponseError
from app.services.postgres_retriever import PostgresFullTextRetriever
from app.services.provider_factory import create_llm_provider

router = APIRouter(tags=["public widget"])
WIDGET_SCRIPT = Path(__file__).resolve().parents[1] / "static" / "widget.js"
logger = logging.getLogger("expert.widget")


class WidgetMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

    @field_validator("message")
    @classmethod
    def trim_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a message.")
        return value


def _normalize_origin(value: str | None) -> str:
    if not value:
        raise HTTPException(status_code=403, detail="Website origin is required")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise HTTPException(status_code=403, detail="Invalid website origin")
    try:
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid website origin") from exc
    scheme = parsed.scheme.lower()
    host = parsed.hostname.rstrip(".").lower()
    if ":" in host:
        host = f"[{host}]"
    else:
        host = host.encode("idna").decode("ascii")
    if port == (443 if scheme == "https" else 80):
        port = None
    return f"{scheme}://{host}{f':{port}' if port else ''}"


def _json_response(payload: dict[str, object], origin: str) -> JSONResponse:
    response = JSONResponse(payload)
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/widget.js", include_in_schema=False)
async def widget_script() -> FileResponse:
    return FileResponse(
        WIDGET_SCRIPT,
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.post("/public/assistants/{public_id}/messages")
async def widget_message(public_id: UUID, request: Request) -> JSONResponse:
    """Resolve an active assistant against the exact configured browser origin."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    origin = _normalize_origin(request.headers.get("origin"))
    try:
        body = await request.body()
        payload = WidgetMessage.model_validate_json(body)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Enter a valid message.") from exc

    evidence = []
    conversation = None
    reservation_id = None
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.request_origin', %s, true)", (origin,))
            cursor = await connection.execute(
                "select * from public.resolve_public_widget_assistant(%s, %s)",
                (public_id, origin),
            )
            assistant = await cursor.fetchone()
            if assistant is None:
                logger.warning(
                    "widget_assistant_origin_rejected",
                    extra={
                        "public_id": str(public_id),
                        "request_origin": origin,
                        "reason": "no_active_assistant_for_origin",
                    },
                )
                raise HTTPException(status_code=403, detail="This assistant is not available on this website")

            organization_id, assistant_id, assistant_name = assistant
            cursor = await connection.execute(
                """
                select reservation_id, permitted, reason
                from public.reserve_widget_message(%s, %s, %s, %s, %s)
                """,
                (
                    organization_id,
                    assistant_id,
                    origin,
                    settings.widget_requests_per_minute,
                    settings.widget_requests_per_day,
                ),
            )
            reservation_id, permitted, reason = await cursor.fetchone()
            if not permitted:
                logger.warning(
                    "widget_message_not_reserved",
                    extra={
                        "assistant_id": str(assistant_id),
                        "request_origin": origin,
                        "reason": reason,
                    },
                )
                if reason == "minute_limit":
                    detail = "This assistant is receiving many messages. Please wait a minute and try again."
                elif reason == "daily_limit":
                    detail = "This assistant has reached its message limit for today. Please try again tomorrow."
                else:
                    detail = "This assistant is not available on this website."
                raise HTTPException(status_code=429 if reason != "assistant_unavailable" else 403, detail=detail)

            conversation = conversation_response(payload.message)
            if conversation is None:
                retriever = PostgresFullTextRetriever(connection)
                retrieval_request = RetrievalRequest(
                    organization_id=str(organization_id),
                    chatbot_id=str(assistant_id),
                    query=payload.message,
                    limit=5,
                )
                evidence = await retriever.retrieve(retrieval_request)
    except HTTPException:
        raise
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not search approved sources") from exc

    if conversation is not None:
        result = conversation
    else:
        provider = create_llm_provider(settings)
        try:
            result = await EvidenceBackedAnswerGenerator(retriever, provider).answer_with_evidence(
                retrieval_request, evidence
            )
        except (httpx.HTTPError, ProviderResponseError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The answer provider is temporarily unavailable. Please try again.",
            ) from exc
        finally:
            close_provider = getattr(provider, "aclose", None)
            if close_provider is not None:
                await close_provider()

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.request_origin', %s, true)", (origin,))
            await connection.execute(
                """
                select public.complete_widget_message(%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    reservation_id,
                    organization_id,
                    assistant_id,
                    origin,
                    result.provider,
                    result.model,
                    result.input_tokens,
                    result.output_tokens,
                    result.abstained,
                ),
            )
    except PostgresError:
        logger.exception("widget_usage_completion_failed", extra={"assistant_id": str(assistant_id)})

    cited_ids = set(result.cited_source_ids)
    citations_by_id = {
        item.source_id: {"title": item.title, "url": item.url}
        for item in evidence
        if item.source_id in cited_ids
    }
    return _json_response(
        {
            "assistant": assistant_name,
            "answer": result.answer,
            "abstained": result.abstained,
            "citations": list(citations_by_id.values()),
        },
        origin,
    )
