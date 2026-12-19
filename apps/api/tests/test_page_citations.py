import json

import pytest

from app.api.sources import _build_chunk_rows
from app.services.answer_generation import EvidenceBackedAnswerGenerator
from app.services.contracts import Evidence, GenerationRequest, RetrievalRequest
from app.services.mock_provider import MockLLMProvider
from app.services.public_web_ingestion import FetchedPage


def test_page_and_listed_link_destinations_are_preserved() -> None:
    page = FetchedPage(
        url="https://example.edu/",
        title="University",
        text="The university publishes admissions and news information.",
        content_hash="hash",
        links=(
            ("https://example.edu/news/lecture", "University Holds Annual Inaugural Lecture"),
            ("https://apply.example.edu/", "Undergraduate Program"),
        ),
    )
    rows = _build_chunk_rows([page])
    metadata = [json.loads(row[3]) for row in rows]
    assert [item["canonical_url"] for item in metadata] == [
        "https://example.edu/",
        "https://example.edu/news/lecture",
        "https://apply.example.edu/",
    ]


@pytest.mark.asyncio
async def test_mock_cites_page_reference_within_shared_source() -> None:
    evidence = [
        Evidence("shared", "a", "Admissions", "Screening requires an application form.",
                 "https://example.edu/admissions", citation_id="page-a"),
        Evidence("shared", "b", "News", "The university held a lecture.",
                 "https://example.edu/news", citation_id="page-b"),
    ]
    result = await MockLLMProvider().generate(GenerationRequest("Screening application form", evidence))
    assert result.cited_source_ids == ("page-a",)

    class PageRetriever:
        async def retrieve(self, _: RetrievalRequest) -> list[Evidence]:
            return evidence

    generator = EvidenceBackedAnswerGenerator(PageRetriever(), MockLLMProvider())
    answer = await generator.answer(RetrievalRequest("org", "bot", "Screening application form"))
    assert not answer.abstained
    assert answer.cited_source_ids == ("page-a",)
