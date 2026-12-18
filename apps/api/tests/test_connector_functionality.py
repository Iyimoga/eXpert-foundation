import pytest

from app.integrations.contracts import Capability, ConnectionContext, ExternalContent
from app.integrations.registry import ConnectorRegistry
from app.integrations.service import ConnectorService


class SampleCourseConnector:
    platform = "sample_courses"
    capabilities = frozenset({Capability.VERIFY_CONNECTION, Capability.SYNC_PUBLIC_CONTENT})

    def __init__(self, items: list[ExternalContent]) -> None:
        self.items = items

    async def verify_connection(self, context: ConnectionContext) -> bool:
        return context.connection_id == "sample-connection"

    async def list_public_content(self, context: ConnectionContext) -> list[ExternalContent]:
        return self.items


def make_context() -> ConnectionContext:
    return ConnectionContext("sample-organization", "sample-connection", "local-fixture")


@pytest.mark.asyncio
async def test_local_connector_returns_course_content() -> None:
    items = [
        ExternalContent(
            external_id="course-python",
            title="Python Programming",
            content="The course lasts three months.",
            canonical_url="https://example.com/courses/python",
            visibility="public",
        ),
        ExternalContent(
            external_id="course-design",
            title="Graphic Design",
            content="The course lasts two months.",
            canonical_url="https://example.com/courses/design",
            visibility="public",
        ),
    ]
    registry = ConnectorRegistry()
    registry.register(SampleCourseConnector(items))
    service = ConnectorService(registry)
    assert registry.platforms() == ("sample_courses",)
    assert await service.verify_connection("sample_courses", make_context())
    assert await service.sync_public_content("sample_courses", make_context()) == tuple(items)


@pytest.mark.asyncio
async def test_local_connector_handles_empty_catalog() -> None:
    registry = ConnectorRegistry()
    registry.register(SampleCourseConnector([]))
    assert await ConnectorService(registry).sync_public_content(
        "sample_courses", make_context()
    ) == ()


@pytest.mark.asyncio
async def test_local_connector_reports_source_failure() -> None:
    class UnavailableCourseConnector(SampleCourseConnector):
        async def list_public_content(self, context: ConnectionContext) -> list[ExternalContent]:
            raise RuntimeError("Sample catalog unavailable")

    registry = ConnectorRegistry()
    registry.register(UnavailableCourseConnector([]))
    with pytest.raises(RuntimeError, match="Sample catalog unavailable"):
        await ConnectorService(registry).sync_public_content("sample_courses", make_context())
