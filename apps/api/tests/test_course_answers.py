import pytest

from app.services.contracts import Evidence, GenerationRequest
from app.services.mock_provider import MockLLMProvider


@pytest.mark.asyncio
@pytest.mark.parametrize("question", ["Python", "I want to learn Python", "Python Programming"])
async def test_short_course_queries_return_matching_details(question: str) -> None:
    evidence = [
        Evidence(
            source_id="catalog",
            chunk_id="catalog-1",
            title="Course catalog",
            content=(
                "Three months Python Programming Learn Python fundamentals. Fee ₦200,000. "
                "Two months Graphic Design Learn visual design. Fee ₦150,000."
            ),
        )
    ]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert not result.abstained
    assert "Python Programming" in result.answer
    assert "three months" in result.answer
    assert "₦200,000" in result.answer
    assert "Graphic Design" not in result.answer
    assert result.cited_source_ids == ("catalog",)
