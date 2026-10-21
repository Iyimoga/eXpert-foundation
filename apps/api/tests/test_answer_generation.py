import pytest
from app.services.answer_generation import EvidenceBackedAnswerGenerator
from app.services.contracts import Evidence, GenerationRequest, GenerationResult, RetrievalRequest
from app.services.mock_provider import MockLLMProvider


class EmptyRetriever:
    async def retrieve(self, _: RetrievalRequest) -> list[Evidence]:
        return []


class SingleEvidenceRetriever:
    async def retrieve(self, _: RetrievalRequest) -> list[Evidence]:
        return [
            Evidence(
                source_id="source-1",
                chunk_id="chunk-1",
                title="Admissions guide",
                content="Bring your completed application form.",
            )
        ]


class InventedCitationProvider:
    async def generate(self, _: GenerationRequest) -> GenerationResult:
        return GenerationResult(answer="Invented", cited_source_ids=("not-retrieved",))


@pytest.mark.asyncio
async def test_mock_provider_abstains_without_evidence() -> None:
    result = await MockLLMProvider().generate(GenerationRequest(question="When is the deadline?", evidence=[]))
    assert result.abstained is True
    assert result.cited_source_ids == ()


@pytest.mark.asyncio
async def test_answer_generator_returns_only_retrieved_citations() -> None:
    generator = EvidenceBackedAnswerGenerator(SingleEvidenceRetriever(), MockLLMProvider())
    result = await generator.answer(RetrievalRequest("org-1", "bot-1", "What should I bring?"))
    assert result.abstained is False
    assert result.cited_source_ids == ("source-1",)


@pytest.mark.asyncio
async def test_answer_generator_rejects_invented_citations() -> None:
    generator = EvidenceBackedAnswerGenerator(SingleEvidenceRetriever(), InventedCitationProvider())
    result = await generator.answer(RetrievalRequest("org-1", "bot-1", "What should I bring?"))
    assert result.abstained is True
    assert result.provider == "policy"


@pytest.mark.asyncio
async def test_answer_generator_abstains_before_calling_provider() -> None:
    generator = EvidenceBackedAnswerGenerator(EmptyRetriever(), MockLLMProvider())
    result = await generator.answer(RetrievalRequest("org-1", "bot-1", "What is the deadline?"))
    assert result.abstained is True
