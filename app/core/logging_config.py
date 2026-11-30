
import json
import logging
import sys
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    """Format application log records as structured JSON."""

    OPTIONAL_FIELDS = (
        "request_id",
        "method",
        "path",
        "status_code",
        "duration_ms",
    )

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(
            record.created,
            tz=UTC,
        ).isoformat().replace("+00:00", "Z")

        log_data = {
            "timestamp": timestamp,
            "level": record.levelname,
            "event": record.getMessage(),
        }

        for field in self.OPTIONAL_FIELDS:
            value = getattr(record, field, None)

            if value is not None:
                log_data[field] = value

        return json.dumps(
            log_data,
            ensure_ascii=False,
        )


def configure_logging() -> None:
    """Configure the TaskFlow application logger."""

    logger = logging.getLogger("taskflow")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    # Prevent duplicate handlers.
    if logger.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    logger.addHandler(handler)
