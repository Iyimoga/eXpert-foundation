"""Policy-enforcing entry point for external platform connectors."""

from dataclasses import replace
from urllib.parse import urlsplit

from app.integrations.contracts import (
    Capability,
    ConnectionContext,
    ExternalContent,
    PlatformConnector,
)
from app.integrations.registry import ConnectorRegistry

MAX_PUBLIC_ITEMS_PER_SYNC = 500
MAX_EXTERNAL_ID_LENGTH = 512
MAX_TITLE_LENGTH = 500
MAX_CONTENT_LENGTH = 100_000


class ConnectorError(RuntimeError):
    """Base error for a failed connector operation."""


class UnsupportedCapabilityError(ConnectorError):
    """Raised when a caller requests an operation the connector did not declare."""


class InvalidConnectorContentError(ConnectorError):
    """Raised when a connector returns malformed or unsafe public content."""


class ConnectorService:
    """Resolve connectors and enforce capability and public-content rules centrally."""

    def __init__(self, registry: ConnectorRegistry) -> None:
        self._registry = registry

    async def verify_connection(self, platform: str, context: ConnectionContext) -> bool:
        connector = self._connector_with_capability(platform, Capability.VERIFY_CONNECTION)
        return await connector.verify_connection(context)

    async def sync_public_content(
        self, platform: str, context: ConnectionContext
    ) -> tuple[ExternalContent, ...]:
        connector = self._connector_with_capability(platform, Capability.SYNC_PUBLIC_CONTENT)
        items = await connector.list_public_content(context)
        if not isinstance(items, list):
            raise InvalidConnectorContentError("Connector content must be returned as a list")
        if len(items) > MAX_PUBLIC_ITEMS_PER_SYNC:
            raise InvalidConnectorContentError("Connector returned more items than the sync limit")

        public_items: list[ExternalContent] = []
        seen_ids: set[str] = set()
        for item in items:
            if not isinstance(item, ExternalContent):
                raise InvalidConnectorContentError("Connector returned an invalid content record")
            if not isinstance(item.visibility, str):
                raise InvalidConnectorContentError("Connector content has no visibility value")
            if item.visibility.strip().casefold() != "public":
                continue
            self._validate_public_item(item)
            external_id = item.external_id.strip()
            if external_id in seen_ids:
                raise InvalidConnectorContentError("Connector returned a duplicate external ID")
            seen_ids.add(external_id)
            public_items.append(
                replace(
                    item,
                    external_id=external_id,
                    title=item.title.strip(),
                    content=item.content.strip(),
                    visibility="public",
                )
            )
        return tuple(public_items)

    def _connector_with_capability(self, platform: str, capability: Capability) -> PlatformConnector:
        connector = self._registry.get(platform)
        if capability not in connector.capabilities:
            raise UnsupportedCapabilityError(
                f"Connector '{platform}' does not support '{capability.value}'"
            )
        return connector

    @staticmethod
    def _validate_public_item(item: ExternalContent) -> None:
        if not all(isinstance(value, str) for value in (item.external_id, item.title, item.content)):
            raise InvalidConnectorContentError("Public content fields must be text")
        external_id = item.external_id.strip()
        title = item.title.strip()
        content = item.content.strip()
        if not external_id or len(external_id) > MAX_EXTERNAL_ID_LENGTH:
            raise InvalidConnectorContentError("Public content has an invalid external ID")
        if not title or len(title) > MAX_TITLE_LENGTH:
            raise InvalidConnectorContentError("Public content has an invalid title")
        if not content or len(content) > MAX_CONTENT_LENGTH:
            raise InvalidConnectorContentError("Public content has an invalid body")
        if item.canonical_url is not None:
            if not isinstance(item.canonical_url, str):
                raise InvalidConnectorContentError("Public content URL must be text")
            try:
                url = urlsplit(item.canonical_url)
            except ValueError as exc:
                raise InvalidConnectorContentError("Public content URL is invalid") from exc
            if (
                url.scheme.casefold() != "https"
                or not url.hostname
                or url.username is not None
                or url.password is not None
            ):
                raise InvalidConnectorContentError("Public content URL must be a safe HTTPS URL")
