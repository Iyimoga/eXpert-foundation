import pytest

from app.services.contracts import Evidence, GenerationRequest, RetrievalRequest
from app.services.conversation_context import ConversationTurn, resolve_follow_up
from app.services.mock_provider import MockLLMProvider
from app.services.postgres_retriever import PostgresFullTextRetriever


@pytest.mark.asyncio
async def test_catalog_uses_all_fragments_without_inventing_a_single_course():
    evidence = [
        Evidence("s", "a", "Training", "Three months Python Programming Learn Python."),
        Evidence("s", "b", "Training", "Two months Graphic Design Learn design."),
        Evidence("s", "c", "Training", "C++ Programming is mentioned in the navigation."),
    ]
    result = await MockLLMProvider().generate(GenerationRequest("List of courses offered", evidence))
    assert "Python Programming" in result.answer and "Graphic Design" in result.answer
    assert "C++" not in result.answer
    result = await MockLLMProvider().generate(GenerationRequest("List of courses offered", evidence[2:]))
    assert result.abstained


@pytest.mark.asyncio
async def test_organization_qualified_catalog_uses_sibling_pages():
    evidence = [
        Evidence("hub", "a", "Ace Tech Hub", "## Training\nOur training options."),
        Evidence("hub", "b", "Accounting", "## Accounting\nDuration: Three months"),
        Evidence("hub", "c", "Statistics", "## Statistics\nDuration: Two months"),
    ]
    result = await MockLLMProvider().generate(GenerationRequest("List of courses at Ace Tech Hub", evidence))
    assert "Accounting" in result.answer and "Statistics" in result.answer


@pytest.mark.asyncio
async def test_faculties_exclude_adjacent_departments():
    evidence = [Evidence(
        "s", "a", "Faculties and Colleges",
        "The Faculty of Engineering Department of Civil Engineering Department of Computing. "
        "The Faculty of Science Department of Biology.",
    )]
    result = await MockLLMProvider().generate(GenerationRequest("List of faculty", evidence))
    assert "Faculty of Engineering" in result.answer and "Faculty of Science" in result.answer
    assert "Department" not in result.answer


@pytest.mark.asyncio
async def test_one_word_faculties_query_returns_a_list():
    evidence = [Evidence(
        "s", "a", "Faculties and Colleges",
        "The Faculty of Education is at one campus. The Faculty of Engineering is at another.",
    )]
    result = await MockLLMProvider().generate(GenerationRequest("faculties", evidence))
    assert "Faculty of Education" in result.answer and "Faculty of Engineering" in result.answer
    assert "##" not in result.answer


@pytest.mark.asyncio
@pytest.mark.parametrize(("target", "title", "items"), [
    ("products", "Products", ["Desk lamp", "Reading light"]),
    ("services", "Services", ["Delivery", "Installation"]),
    ("courses", "Courses", ["Accounting", "Statistics"]),
])
async def test_lists_merge_across_page_fragments(target, title, items):
    evidence = [Evidence("s", str(i), title, f"## {title}\n• {item}") for i, item in enumerate(items)]
    result = await MockLLMProvider().generate(GenerationRequest(f"List of {target}", evidence))
    assert all(item in result.answer for item in items)


@pytest.mark.asyncio
async def test_indexed_navigation_link_is_a_direct_destination():
    evidence = [Evidence("s", "a", "Online Screening Portal",
                         "Link listed on University: Online Screening Portal. Destination: https://example.edu/screening")]
    result = await MockLLMProvider().generate(GenerationRequest("Screening portal", evidence))
    assert "https://example.edu/screening" in result.answer


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "other", "amount"), [
    ("Accounting", "Statistics", "₦120,000"),
    ("Desk lamp", "Reading light", "$35"),
])
async def test_price_uses_the_named_section(name, other, amount):
    evidence = [Evidence("s", "a", "Catalog", f"## {other}\nPrice $90\n## {name}\nPrice {amount}")]
    result = await MockLLMProvider().generate(GenerationRequest(f"How much is {name}?", evidence))
    assert amount in result.answer and "$90" not in result.answer


def test_ambiguous_follow_up_asks_for_an_item():
    turn = ConversationTurn(question="List of courses", answer="Courses:\n• Accounting\n• Statistics")
    _, clarify = resolve_follow_up("How much is this course?", turn)
    assert clarify


def test_single_item_follow_up_resolves():
    turn = ConversationTurn(question="List of courses", answer="Courses:\n• Accounting")
    question, clarify = resolve_follow_up("How much is this course?", turn)
    assert not clarify and "Accounting" in question


def test_retriever_expands_best_page_for_lists():
    class Cursor:
        def __init__(self, rows):
            self.rows = rows

        async def fetchall(self):
            return self.rows

    class Connection:
        def __init__(self):
            self.calls = 0
            self.expansion_params = None

        async def execute(self, query, params):
            self.calls += 1
            if self.calls == 1:
                return Cursor([("s", "a", "Products", "## Products\n• Lamp", "https://example.com/products", 1)])
            self.expansion_params = params
            assert query.count("%s") == len(params)
            return Cursor([("s", "a", "Products", "## Products\n• Lamp", "https://example.com/products", 0),
                           ("s", "b", "Products", "## Products\n• Desk", "https://example.com/products", 0)])

    import asyncio

    connection = Connection()
    result = asyncio.run(PostgresFullTextRetriever(connection).retrieve(RetrievalRequest("org", "bot", "List of products")))
    assert connection.calls == 2 and len(result) == 2
