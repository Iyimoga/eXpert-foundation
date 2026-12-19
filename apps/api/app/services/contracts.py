"""Provider-neutral contracts for the evidence-first request lifecycle."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class Evidence:
    source_id: str
    chunk_id: str
    title: str
    content: str
    url: str | None = None
    score: float = 0.0
    citation_id: str | None = None

    @property
    def reference_id(self) -> str:
        return self.citation_id or self.source_id


@dataclass(frozen=True)
class GenerationRequest:
    question: str
    evidence: Sequence[Evidence]
    language: str = "en"
    max_output_tokens: int = 500


@dataclass(frozen=True)
class GenerationResult:
    answer: str
    cited_source_ids: tuple[str, ...] = ()
    abstained: bool = False
    provider: str = ""
    model: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMProvider(Protocol):
    """Server-side text generation; implementations must never be used in browser code."""

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...


@dataclass(frozen=True)
class IngestionRequest:
    organization_id: str
    chatbot_id: str
    source_id: str
    language: str = "en"


@dataclass(frozen=True)
class IngestionResult:
    content_hash: str
    chunks_created: int
    status: str
    error: str | None = None


class DocumentIngestor(Protocol):
    async def ingest(self, request: IngestionRequest) -> IngestionResult: ...


@dataclass(frozen=True)
class RetrievalRequest:
    organization_id: str
    chatbot_id: str
    query: str
    language: str = "en"
    limit: int = 5


class Retriever(Protocol):
    async def retrieve(self, request: RetrievalRequest) -> Sequence[Evidence]: ...


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    question: str
    expected_behavior: str
    required_source_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class EvaluationResult:
    case_id: str
    passed: bool
    notes: tuple[str, ...] = field(default_factory=tuple)


class Evaluator(Protocol):
    async def evaluate(self, case: EvaluationCase) -> EvaluationResult: ...


@dataclass(frozen=True)
class HandoffNotification:
    organization_id: str
    recipient_email: str
    organization_name: str
    question: str
    reason: str
    dashboard_url: str | None = None


class HandoffNotifier(Protocol):
    """Notify a configured organization contact without leaking secrets or excess data."""

    async def notify(self, notification: HandoffNotification) -> None: ...
