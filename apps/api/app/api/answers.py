"""Authenticated answer testing endpoint for a workspace assistant."""

from collections.abc import Sequence
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from psycopg import Error as PostgresError

from app.core.config import settings
from app.core.database import database_pool
from app.core.identity import AuthenticatedPrincipal, require_authenticated_principal
from app.services.answer_generation import EvidenceBackedAnswerGenerator
from app.services.contracts import RetrievalRequest
from app.services.openrouter_provider import ProviderResponseError
from app.services.postgres_retriever import PostgresFullTextRetriever
from app.services.provider_factory import create_llm_provider

router = APIRouter(tags=["answers"])


class AnswerQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Enter a question with at least 3 characters.")
        return value


class Citation(BaseModel):
    title: str
    url: str | None


class AnswerResponse(BaseModel):
    answer: str
    abstained: bool
    citations: Sequence[Citation]


@router.post(
    "/organizations/{organization_id}/assistants/{assistant_id}/answers",
    response_model=AnswerResponse,
)
async def ask_assistant(
    organization_id: UUID,
    assistant_id: UUID,
    payload: AnswerQuestion,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> AnswerResponse:
    """Answer from indexed pages only; return citations only from retrieved evidence."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")

    evidence = []
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await connection.execute("select set_config('app.user_sub', %s, true)", (principal.subject,))
            cursor = await connection.execute(
                """
                select 1 from public.chatbots chatbot
                where chatbot.organization_id = %s and chatbot.id = %s
                  and public.is_organization_member(chatbot.organization_id)
                """,
                (organization_id, assistant_id),
            )
            if await cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Assistant not found")

            retriever = PostgresFullTextRetriever(connection)
            retrieval_request = RetrievalRequest(
                organization_id=str(organization_id),
                chatbot_id=str(assistant_id),
                query=payload.question,
                limit=5,
            )
            evidence = await retriever.retrieve(retrieval_request)
    except HTTPException:
        raise
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not search approved sources") from exc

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

    cited_ids = set(result.cited_source_ids)
    citations_by_id = {
        item.source_id: Citation(title=item.title, url=item.url)
        for item in evidence
        if item.source_id in cited_ids
    }
    return AnswerResponse(
        answer=result.answer,
        abstained=result.abstained,
        citations=list(citations_by_id.values()),
    )
