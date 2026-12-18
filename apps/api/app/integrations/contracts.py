"""Capability declarations for external platform connectors.

Connectors are server-side adapters. A capability declaration never grants
authorization by itself; the tenant configuration and server policy must agree.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Capability(StrEnum):
    VERIFY_CONNECTION = "verify_connection"
    DISCOVER_PUBLIC_SOURCES = "discover_public_sources"
    SYNC_PUBLIC_CONTENT = "sync_public_content"
    RECEIVE_VERIFIED_EVENTS = "receive_verified_events"


@dataclass(frozen=True)
class ExternalContent:
    external_id: str
    title: str
    content: str
    canonical_url: str | None
    visibility: str
    updated_at: str | None = None


@dataclass(frozen=True)
class ConnectionContext:
    """Tenant-scoped context; credential_reference is an opaque vault key, never a token."""

    organization_id: str
    connection_id: str
    credential_reference: str


class PlatformConnector(Protocol):
    platform: str
    capabilities: frozenset[Capability]

    async def verify_connection(self, context: ConnectionContext) -> bool: ...

    async def list_public_content(
        self, context: ConnectionContext
    ) -> list[ExternalContent]: ...
