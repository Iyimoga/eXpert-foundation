"""Deterministic local provider for tests and offline development."""

from app.services.contracts import GenerationRequest, GenerationResult


class MockLLMProvider:
    provider_name = "mock"
    model_name = "deterministic-evidence-v1"

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        if not request.evidence:
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider=self.provider_name,
                model=self.model_name,
            )

        first = request.evidence[0]
        return GenerationResult(
            answer=f"According to {first.title}: {first.content}",
            cited_source_ids=(first.source_id,),
            provider=self.provider_name,
            model=self.model_name,
        )
