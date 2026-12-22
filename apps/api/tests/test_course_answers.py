import pytest

from app.services.contracts import Evidence, GenerationRequest
from app.services.mock_provider import MockLLMProvider


@pytest.mark.asyncio
@pytest.mark.parametrize("question", ["Give me list of courses", "Courses offered at Ace Tech Hub"])
async def test_course_list_phrasings(question: str) -> None:
    evidence = [Evidence(
        source_id="catalog", chunk_id="catalog-1", title="Ace Tech Hub",
        content="Three months Python Programming Learn Python. Two months Graphic Design Learn design.",
    )]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert not result.abstained
    assert "Python Programming" in result.answer
    assert "Graphic Design" in result.answer
    assert result.cited_source_ids == ("catalog",)


@pytest.mark.asyncio
async def test_course_list_does_not_substitute_unrelated_organization() -> None:
    evidence = [Evidence(
        source_id="catalog", chunk_id="catalog-1", title="Ace Tech Hub",
        content="Three months Python Programming Learn Python.",
    )]
    result = await MockLLMProvider().generate(GenerationRequest("Courses offered at Other University", evidence))
    assert result.abstained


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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What will Python set me back?", "₦200,000"),
        ("What is the cost of Python?", "₦200,000"),
        ("How long does Python take?", "three months"),
        ("I want to learn building websites", "Web Development"),
        ("Where are you based?", "Lagos"),
    ],
)
async def test_common_paraphrases(question: str, expected: str) -> None:
    evidence = [
        Evidence(
            source_id="catalog",
            chunk_id="catalog-1",
            title="Courses and location",
            content=(
                "Three months Python Programming Learn Python fundamentals. Fee ₦200,000. "
                "Four months Web Development Learn to create websites. Fee ₦250,000. "
                "Our address is in Lagos."
            ),
        )
    ]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert not result.abstained
    assert expected in result.answer
    assert result.cited_source_ids == ("catalog",)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question",
    [
        "Do you offer a scholarship for Python?",
        "Is there a discount for Python?",
        "Is employment guaranteed after Python?",
        "What is the start date for the next cohort?",
    ],
)
async def test_course_details_require_specific_evidence(question: str) -> None:
    evidence = [
        Evidence(
            source_id="catalog",
            chunk_id="catalog-1",
            title="Course catalog",
            content="Three months Python Programming Learn Python fundamentals. Fee ₦200,000.",
        )
    ]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert result.abstained
    assert not result.cited_source_ids
