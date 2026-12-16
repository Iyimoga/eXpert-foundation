"""Evidence assembly policy shared by configured generation adapters."""

from collections.abc import Sequence

from app.services.contracts import (
    Evidence,
    GenerationRequest,
    GenerationResult,
    LLMProvider,
    RetrievalRequest,
    Retriever,
)


class EvidenceBackedAnswerGenerator:
    def __init__(self, retriever: Retriever, provider: LLMProvider, minimum_evidence: int = 1) -> None:
        self.retriever = retriever
        self.provider = provider
        self.minimum_evidence = minimum_evidence

    async def answer(self, request: RetrievalRequest) -> GenerationResult:
        evidence = await self.retriever.retrieve(request)
        return await self.answer_with_evidence(request, evidence)

    async def answer_with_evidence(
        self, request: RetrievalRequest, evidence: Sequence[Evidence]
    ) -> GenerationResult:
        if len(evidence) < self.minimum_evidence:
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider="policy",
                model="evidence-threshold-v1",
            )
        result = await self.provider.generate(
            GenerationRequest(question=request.query, evidence=evidence, language=request.language)
        )
        retrieved_source_ids = {item.source_id for item in evidence}
        if not set(result.cited_source_ids).issubset(retrieved_source_ids):
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider="policy",
                model="citation-validation-v1",
            )
        return result
