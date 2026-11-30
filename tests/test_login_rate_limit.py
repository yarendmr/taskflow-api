
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.v1.routers import auth
from app.core import rate_limiter
from app.core.rate_limiter import SlidingWindowRateLimiter

LOGIN_URL = "/api/v1/auth/login"

INVALID_CREDENTIALS = {
    "username": "unknown@example.com",
    "password": "WrongPassword123!",
}


@pytest.fixture
def isolated_limiter(monkeypatch):
    """Give each test a fresh limiter and controlled clock."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=5,
        window_seconds=60,
    )

    monkeypatch.setattr(
        auth,
        "login_rate_limiter",
        limiter,
    )

    return current_time


def test_login_blocks_sixth_request(
    client,
    isolated_limiter,
):
    """The sixth login attempt should return HTTP 429."""

    for _ in range(5):
        response = client.post(
            LOGIN_URL,
            data=INVALID_CREDENTIALS,
        )

        assert response.status_code == 401

    response = client.post(
        LOGIN_URL,
        data=INVALID_CREDENTIALS,
    )

    assert response.status_code == 429

    assert response.json() == {
        "detail": (
            "Too many login attempts. "
            "Please try again later."
        )
    }

    assert response.headers["Retry-After"] == "60"
    assert "X-Request-ID" in response.headers


def test_login_allowed_after_window_expires(
    client,
    isolated_limiter,
):
    """Login requests should resume after the window expires."""

    for _ in range(5):
        response = client.post(
            LOGIN_URL,
            data=INVALID_CREDENTIALS,
        )

        assert response.status_code == 401

    blocked = client.post(
        LOGIN_URL,
        data=INVALID_CREDENTIALS,
    )

    assert blocked.status_code == 429

    isolated_limiter[0] = 160.0

    response = client.post(
        LOGIN_URL,
        data=INVALID_CREDENTIALS,
    )

    assert response.status_code == 401


def make_login_request(client_ip):
    """Build a request with a controlled client address."""

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": LOGIN_URL,
            "headers": [],
            "client": (
                (client_ip, 50000)
                if client_ip is not None
                else None
            ),
        }
    )


def test_login_limits_clients_independently(
    isolated_limiter,
):
    """One client's requests must not block another client."""

    first_client = make_login_request("192.0.2.1")
    second_client = make_login_request("192.0.2.2")

    for _ in range(5):
        auth.enforce_login_rate_limit(first_client)

    with pytest.raises(HTTPException) as exc_info:
        auth.enforce_login_rate_limit(first_client)

    assert exc_info.value.status_code == 429

    # Another client still has its own allowance.
    assert auth.enforce_login_rate_limit(
        second_client
    ) is None


def test_login_handles_missing_client_address(
    isolated_limiter,
):
    """Requests without a client address should be handled."""

    request = make_login_request(None)

    for _ in range(5):
        assert auth.enforce_login_rate_limit(
            request
        ) is None

    with pytest.raises(HTTPException) as exc_info:
        auth.enforce_login_rate_limit(request)

    assert exc_info.value.status_code == 429
    assert exc_info.value.headers["Retry-After"] == "60"
