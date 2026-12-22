import pytest
from bs4 import BeautifulSoup

from app.services.contracts import Evidence, GenerationRequest
from app.services.mock_provider import MockLLMProvider
from app.services.page_structure import structured_page_text
from app.services.public_web_ingestion import chunk_text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("question", "heading", "items"),
    [
        ("List of faculties", "Faculties and Colleges", ["Faculty of Engineering", "Faculty of Science"]),
        ("List of products", "Products", ["Desk lamp", "Reading light"]),
        ("Services available", "Services", ["Delivery", "Installation"]),
    ],
)
async def test_lists_from_different_page_types(question, heading, items):
    html = f"<h2>{heading}</h2><ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"
    content = structured_page_text(BeautifulSoup(html, "html.parser"))
    evidence = [Evidence("source", "chunk", heading, content)]
    result = await MockLLMProvider().generate(GenerationRequest(question, evidence))
    assert not result.abstained
    assert all(item in result.answer for item in items)
    assert result.cited_source_ids == ("source",)


@pytest.mark.asyncio
async def test_faculties_named_in_prose():
    evidence = [Evidence(
        "university", "chunk", "Faculties and Colleges",
        "The Faculty of Education is at one campus. The Faculty of Engineering is at another.",
    )]
    result = await MockLLMProvider().generate(GenerationRequest("List of faculty in ATBU", evidence))
    assert "Faculty of Education" in result.answer
    assert "Faculty of Engineering" in result.answer


@pytest.mark.asyncio
async def test_portal_link_and_unrelated_overview():
    evidence = [Evidence(
        "university", "chunk", "Admissions", "Link: Online Screening Portal — https://example.edu/portal",
    )]
    result = await MockLLMProvider().generate(GenerationRequest("Screening portal", evidence))
    assert "https://example.edu/portal" in result.answer
    overview = [Evidence("university", "chunk", "Faculties", "The university offers courses in many areas.")]
    result = await MockLLMProvider().generate(GenerationRequest("List of courses offered", overview))
    assert result.abstained


def test_chunks_keep_heading_for_long_lists():
    content = "## Products\n" + "\n".join(f"• Product {i}" for i in range(200))
    chunks = chunk_text(content)
    assert len(chunks) > 1
    assert all(chunk.startswith("## Products") for chunk in chunks)
