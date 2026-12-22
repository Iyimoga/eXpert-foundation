import pytest

from app.services.contracts import Evidence, GenerationRequest
from app.services.mock_provider import MockLLMProvider


@pytest.mark.asyncio
@pytest.mark.parametrize(("question", "content", "expected"), [
    ("Where are you based?", "Our address is in Lafia.", "Lafia"),
    ("Contact email", "Contact email: help@example.com", "help@example.com"),
    ("Who is the vice chancellor?", "The Vice Chancellor is Professor Ada Musa.", "Ada Musa"),
    ("Is remote learning available?", "Online learning is available.", "Online learning"),
    ("What are the entry requirements?", "Entry requirements include five credits.", "five credits"),
])
async def test_supported_topics(question, content, expected):
    evidence = [Evidence("source", "chunk", "Information", content)]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert not result.abstained
    assert expected in result.answer
    assert result.cited_source_ids == ("source",)


@pytest.mark.asyncio
async def test_unrelated_information_is_not_an_answer():
    evidence = [Evidence("source", "chunk", "Location", "Our office is in Lafia.")]
    result = await MockLLMProvider().generate(GenerationRequest("Who is the founder?", evidence))
    assert result.abstained
