
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1.routers import system
from app.main import app, logger


def test_unexpected_error_returns_safe_response(monkeypatch):
    """Unexpected errors must return a safe 500 response."""

    def failing_database_check(_db):
        raise RuntimeError("Sensitive internal database error")

    monkeypatch.setattr(
        system,
        "is_database_ready",
        failing_database_check,
    )

    log_mock = Mock()

    monkeypatch.setattr(
        logger,
        "info",
        log_mock,
    )

    # Return the HTTP 500 response instead of raising
    # the original server exception in the test.
    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:
        response = test_client.get("/ready")

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Internal server error.",
    }

    request_id = response.headers["X-Request-ID"]

    assert UUID(request_id).version == 4

    log_mock.assert_called_once()

    assert log_mock.call_args.args[0] == (
        "http_request_failed"
    )

    metadata = log_mock.call_args.kwargs["extra"]

    assert metadata["request_id"] == request_id
    assert metadata["method"] == "GET"
    assert metadata["path"] == "/ready"
    assert metadata["status_code"] == 500
    assert metadata["duration_ms"] >= 0

    assert "Sensitive internal database error" not in (
        response.text
    )

    assert "Sensitive internal database error" not in (
        str(log_mock.call_args)
    )
