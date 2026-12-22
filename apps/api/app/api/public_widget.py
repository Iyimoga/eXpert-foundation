"""Public, origin-scoped website widget endpoints."""

import logging
import re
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
from app.services.contracts import GenerationResult, HandoffNotification, RetrievalRequest
from app.services.conversation_context import ConversationTurn, resolve_follow_up
from app.services.handoff_notifications import create_handoff_notifier
from app.services.openrouter_provider import ProviderResponseError
from app.services.postgres_retriever import PostgresFullTextRetriever
from app.services.provider_factory import create_llm_provider

router = APIRouter(tags=["public widget"])
WIDGET_SCRIPT = Path(__file__).resolve().parents[1] / "static" / "widget.js"
logger = logging.getLogger("expert.widget")


class WidgetMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    previous_turn: ConversationTurn | None = None
    history: list[ConversationTurn] = Field(default_factory=list, max_length=4)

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

    resolved_question, needs_clarification = resolve_follow_up(
        payload.message, payload.previous_turn, payload.history
    )

    evidence = []
    conversation = None
    reservation_id = None
    handoff_contact = None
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
                "select * from public.get_public_widget_handoff_contact(%s, %s, %s)",
                (organization_id, assistant_id, origin),
            )
            handoff_contact = await cursor.fetchone()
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

            conversation = (
                GenerationResult(
                    answer="Which item do you mean? Please tell me its name.",
                    provider="conversation",
                    model="clarification",
                )
                if needs_clarification else conversation_response(payload.message)
            )
            if conversation is None:
                retriever = PostgresFullTextRetriever(connection)
                retrieval_request = RetrievalRequest(
                    organization_id=str(organization_id),
                    chatbot_id=str(assistant_id),
                    query=resolved_question,
                    limit=20 if re.search(
                        r"\b(course|courses|training|program|programs|tuition|fee|fees|price|prices|"
                        r"python|web development|website development|web dev|java|javascript|"
                        r"data science|machine learning|artificial intelligence|graphic design|c\+\+)\b",
                        resolved_question,
                        re.I,
                    ) else 5,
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
        item.reference_id: {"title": item.title, "url": item.url}
        for item in evidence
        if item.reference_id in cited_ids
    }
    return _json_response(
        {
            "assistant": assistant_name,
            "answer": result.answer,
            "resolved_question": resolved_question[:1000],
            "abstained": result.abstained,
            "citations": list(citations_by_id.values()),
            "handoff_available": bool(
                result.abstained
                and handoff_contact
                and handoff_contact[1]
                and settings.support_email_provider != "disabled"
            ),
        },
        origin,
    )


@router.post("/public/assistants/{public_id}/handoffs")
async def request_human_handoff(public_id: UUID, request: Request) -> JSONResponse:
    """Send a visitor's explicitly submitted question to the configured support contact."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    if settings.support_email_provider == "disabled":
        raise HTTPException(status_code=503, detail="Human follow-up is not configured")
    origin = _normalize_origin(request.headers.get("origin"))
    try:
        payload = WidgetMessage.model_validate_json(await request.body())
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Enter a valid question for follow-up.") from exc

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.request_origin', %s, true)", (origin,))
            cursor = await connection.execute(
                "select * from public.create_public_widget_handoff(%s, %s, %s)",
                (public_id, origin, payload.message),
            )
            handoff = await cursor.fetchone()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not save the follow-up request") from exc

    if handoff is None:
        raise HTTPException(status_code=403, detail="This assistant is not available on this website")
    handoff_id, organization_id, assistant_id, organization_name, recipient_email, reason = handoff
    if reason == "assistant_unavailable":
        raise HTTPException(status_code=403, detail="This assistant is not available on this website")
    if reason == "handoff_unavailable":
        raise HTTPException(status_code=409, detail="Human follow-up is not configured for this organization")
    if reason == "rate_limit":
        raise HTTPException(status_code=429, detail="The team has received several follow-up requests. Please try again later.")

    notifier = create_handoff_notifier(settings)
    try:
        await notifier.notify(
            HandoffNotification(
                organization_id=str(organization_id),
                recipient_email=recipient_email,
                organization_name=organization_name,
                question=payload.message,
                reason="The assistant could not verify an answer from approved website information.",
            )
        )
    except (httpx.HTTPError, ValueError):
        await _complete_handoff_delivery(
            handoff_id, organization_id, assistant_id, origin, delivery_status="failed"
        )
        raise HTTPException(
            status_code=502,
            detail="The request was saved, but the email could not be delivered. Please try again later.",
        )

    delivery_status = "simulated" if settings.support_email_provider == "mock" else "sent"
    await _complete_handoff_delivery(
        handoff_id, organization_id, assistant_id, origin, delivery_status=delivery_status
    )
    message = (
        "Your test request was recorded. No email was sent."
        if delivery_status == "simulated"
        else "Your question has been sent to the team."
    )
    return _json_response(
        {"status": delivery_status, "message": message},
        origin,
    )


async def _complete_handoff_delivery(
    handoff_id: UUID,
    organization_id: UUID,
    assistant_id: UUID,
    origin: str,
    *,
    delivery_status: str,
) -> None:
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.request_origin', %s, true)", (origin,))
            await connection.execute(
                "select public.complete_public_widget_handoff(%s, %s, %s, %s, %s)",
                (handoff_id, organization_id, assistant_id, origin, delivery_status),
            )
    except PostgresError:
        logger.exception("widget_handoff_status_update_failed", extra={"assistant_id": str(assistant_id)})
