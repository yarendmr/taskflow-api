
import asyncio
import json
import logging
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest
from starlette.requests import Request

from app.core import logging_config
from app.core.logging_config import (
    JsonFormatter,
    configure_logging,
)
from app.main import log_http_requests, logger


def test_json_formatter_basic():
    """Log records should contain standard JSON fields."""

    record = logging.LogRecord(
        name="taskflow",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="logging_initialized",
        args=(),
        exc_info=None,
    )

    data = json.loads(JsonFormatter().format(record))

    assert data["level"] == "INFO"
    assert data["event"] == "logging_initialized"
    assert data["timestamp"].endswith("Z")

    assert set(data) == {
        "timestamp",
        "level",
        "event",
    }


def test_json_formatter_optional_fields():
    """Only approved metadata should appear in logs."""

    record = logging.LogRecord(
        name="taskflow",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request_completed",
        args=(),
        exc_info=None,
    )

    record.request_id = "test-request-id"
    record.method = "GET"
    record.path = "/health"
    record.status_code = 200
    record.duration_ms = 4.5

    # Sensitive, unexpected metadata must not be copied.
    record.authorization = "Bearer secret-token"

    data = json.loads(JsonFormatter().format(record))

    assert data["request_id"] == "test-request-id"
    assert data["method"] == "GET"
    assert data["path"] == "/health"
    assert data["status_code"] == 200
    assert data["duration_ms"] == 4.5

    assert "authorization" not in data
    assert "secret-token" not in json.dumps(data)



def test_configure_logging_avoids_duplicate_handlers(
    monkeypatch,
):
    """Repeated configuration must not create duplicate handlers."""

    isolated_logger = logging.Logger("isolated_taskflow")  # noqa: LOG001

    # Replace logging only inside our configuration module.
    # Do not modify Python's global logging.getLogger.
    isolated_logging = SimpleNamespace(
        getLogger=lambda name: isolated_logger,
        INFO=logging.INFO,
        StreamHandler=logging.StreamHandler,
    )

    monkeypatch.setattr(
        logging_config,
        "logging",
        isolated_logging,
    )

    configure_logging()
    configure_logging()

    assert isolated_logger.level == logging.INFO
    assert isolated_logger.propagate is False

    assert len(isolated_logger.handlers) == 1

    handler = isolated_logger.handlers[0]

    assert isinstance(
        handler.formatter,
        JsonFormatter,
    )

    handler.close()

def test_health_request_has_request_id_and_log(
    client,
    monkeypatch,
):
    """Successful requests should be logged with a request ID."""

    log_mock = Mock()
    monkeypatch.setattr(logger, "info", log_mock)

    response = client.get("/health")

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    assert UUID(request_id).version == 4

    log_mock.assert_called_once()

    assert log_mock.call_args.args[0] == (
        "http_request_completed"
    )

    metadata = log_mock.call_args.kwargs["extra"]

    assert metadata["request_id"] == request_id
    assert metadata["method"] == "GET"
    assert metadata["path"] == "/health"
    assert metadata["status_code"] == 200
    assert metadata["duration_ms"] >= 0


def test_request_ids_are_unique(client):
    """Different requests must receive different identifiers."""

    first = client.get("/health")
    second = client.get("/health")

    assert first.status_code == 200
    assert second.status_code == 200

    assert (
        first.headers["X-Request-ID"]
        != second.headers["X-Request-ID"]
    )


def test_unknown_route_is_logged_safely(
    client,
    monkeypatch,
):
    """Unmatched paths must not expose query parameters."""

    log_mock = Mock()
    monkeypatch.setattr(logger, "info", log_mock)

    response = client.get(
        "/unknown-resource?password=top-secret"
    )

    assert response.status_code == 404
    assert "X-Request-ID" in response.headers

    metadata = log_mock.call_args.kwargs["extra"]

    assert metadata["status_code"] == 404
    assert metadata["path"] == "<unmatched>"

    assert "top-secret" not in str(log_mock.call_args)


def test_unhandled_exception_is_logged_safely(
    monkeypatch,
):
    """Unexpected exceptions should be logged and re-raised."""

    log_mock = Mock()
    monkeypatch.setattr(logger, "info", log_mock)

    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/private/123",
            "headers": [],
            "query_string": b"password=top-secret",
            "route": SimpleNamespace(
                path="/private/{item_id}"
            ),
        }
    )

    async def failing_endpoint(_request):
        raise RuntimeError("Sensitive internal error")

    with pytest.raises(
        RuntimeError,
        match="Sensitive internal error",
    ):
        asyncio.run(
            log_http_requests(
                request,
                failing_endpoint,
            )
        )

    log_mock.assert_called_once()

    assert log_mock.call_args.args[0] == (
        "http_request_failed"
    )

    metadata = log_mock.call_args.kwargs["extra"]

    assert metadata["method"] == "GET"
    assert metadata["path"] == "/private/{item_id}"
    assert metadata["status_code"] == 500
    assert metadata["duration_ms"] >= 0

    assert "top-secret" not in str(log_mock.call_args)
    assert "Sensitive internal error" not in str(
        log_mock.call_args
    )
