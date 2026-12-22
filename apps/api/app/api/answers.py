"""Authenticated answer testing endpoint for a workspace assistant."""

import re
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
from app.services.contracts import GenerationResult
from app.services.conversation_context import ConversationTurn, resolve_follow_up
from app.services.openrouter_provider import ProviderResponseError
from app.services.postgres_retriever import PostgresFullTextRetriever
from app.services.provider_factory import create_llm_provider

router = APIRouter(tags=["answers"])


def _answer_retrieval_limit(question: str) -> int:
    """Retrieve more approved page chunks for course catalog questions."""
    if re.search(
        r"\b(course|courses|training|program|programs|tuition|fee|fees|price|prices|"
        r"python|web development|website development|web dev|java|javascript|"
        r"data science|machine learning|artificial intelligence|graphic design|c\+\+)\b",
        question,
        re.I,
    ):
        return 20
    return 5


class AnswerQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    previous_turn: ConversationTurn | None = None
    history: list[ConversationTurn] = Field(default_factory=list, max_length=4)

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a message.")
        return value


class Citation(BaseModel):
    title: str
    url: str | None


class AnswerResponse(BaseModel):
    answer: str
    abstained: bool
    citations: Sequence[Citation]
    resolved_question: str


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
    resolved_question, needs_clarification = resolve_follow_up(
        payload.question, payload.previous_turn, payload.history
    )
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
                query=resolved_question,
                limit=_answer_retrieval_limit(resolved_question),
            )
            evidence = await retriever.retrieve(retrieval_request)
    except HTTPException:
        raise
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not search approved sources") from exc

    provider = create_llm_provider(settings)
    try:
        result = (
            GenerationResult(
                answer="Which item do you mean? Please tell me its name.",
                provider="conversation",
                model="clarification",
            )
            if needs_clarification else
            await EvidenceBackedAnswerGenerator(retriever, provider).answer_with_evidence(
                retrieval_request, evidence
            )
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
        item.reference_id: Citation(title=item.title, url=item.url)
        for item in evidence
        if item.reference_id in cited_ids
    }
    return AnswerResponse(
        answer=result.answer,
        abstained=result.abstained,
        citations=list(citations_by_id.values()),
        resolved_question=resolved_question[:1000],
    )
