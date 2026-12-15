"""Explicit registry of connector implementations available to the API."""

from app.integrations.contracts import PlatformConnector


class ConnectorRegistry:
    def __init__(self) -> None:
        self._connectors: dict[str, PlatformConnector] = {}

    def register(self, connector: PlatformConnector) -> None:
        key = connector.platform.strip().lower()
        if not key or key in self._connectors:
            raise ValueError("Connector platform name must be unique and non-empty")
        self._connectors[key] = connector

    def get(self, platform: str) -> PlatformConnector:
        try:
            return self._connectors[platform.strip().lower()]
        except KeyError as exc:
            raise LookupError("Connector is not available") from exc

    def platforms(self) -> tuple[str, ...]:
        return tuple(sorted(self._connectors))
