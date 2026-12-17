import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    """Small structured formatter that deliberately excludes request bodies and secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in (
            "request_id",
            "method",
            "path",
            "status_code",
            "public_id",
            "assistant_id",
            "request_origin",
            "reason",
        ):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        return json.dumps(payload)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("expert")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
