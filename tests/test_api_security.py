
import runpy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.responses import Response

from app.api.v1.routers import system
from app.core.config import settings
from app.core.security_headers import (
    SECURITY_HEADERS,
    add_security_headers,
)
from app.main import app


def build_test_app(monkeypatch, environment, origins):
    """Build a separate app with controlled security settings."""

    monkeypatch.setattr(
        settings,
        "app_env",
        environment,
    )
    monkeypatch.setattr(
        settings,
        "cors_origins",
        origins,
    )

    main_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "main.py"
    )

    return runpy.run_path(str(main_path))["app"]


def test_security_headers_function():
    """All configured security headers should be applied."""

    response = Response()

    add_security_headers(response)

    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


@pytest.mark.parametrize(
    ("path", "expected_status"),
    [
        ("/health", 200),
        ("/nonexistent-endpoint", 404),
    ],
)
def test_security_headers_on_http_responses(
    client,
    path,
    expected_status,
):
    """Normal and expected-error responses should be protected."""

    response = client.get(path)

    assert response.status_code == expected_status

    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value

    assert "X-Request-ID" in response.headers


def test_security_headers_on_unexpected_error(monkeypatch):
    """Unexpected server errors should retain security headers."""

    def failing_check(_db):
        raise RuntimeError("Internal test exception")

    monkeypatch.setattr(
        system,
        "is_database_ready",
        failing_check,
    )

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/ready")

    assert response.status_code == 500

    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value

    assert "X-Request-ID" in response.headers
    assert "Internal test exception" not in response.text


def test_cors_rejects_unapproved_origin(monkeypatch):
    """Unapproved browser origins should fail preflight."""

    test_app = build_test_app(
        monkeypatch,
        environment="development",
        origins=[],
    )

    with TestClient(test_app) as client:
        response = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "POST",
            },
        )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_cors_allows_configured_origin(monkeypatch):
    """Approved origins should pass browser preflight."""

    allowed_origin = "http://localhost:5173"

    test_app = build_test_app(
        monkeypatch,
        environment="development",
        origins=[allowed_origin],
    )

    with TestClient(test_app) as client:
        response = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": allowed_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": (
                    "authorization,content-type"
                ),
            },
        )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == allowed_origin
    )

    assert "authorization" in (
        response.headers[
            "access-control-allow-headers"
        ].lower()
    )


def test_production_disables_api_documentation(monkeypatch):
    """Production should not expose interactive API docs."""

    test_app = build_test_app(
        monkeypatch,
        environment="production",
        origins=[],
    )

    assert test_app.debug is False

    with TestClient(test_app) as client:
        for path in (
            "/docs",
            "/redoc",
            "/openapi.json",
        ):
            response = client.get(path)
            assert response.status_code == 404

        # Regular API endpoints remain available.
        health_response = client.get("/health")

    assert health_response.status_code == 200
