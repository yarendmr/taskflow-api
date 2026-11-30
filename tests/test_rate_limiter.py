
from app.core import rate_limiter
from app.core.rate_limiter import SlidingWindowRateLimiter


def test_allows_five_requests_and_blocks_sixth(monkeypatch):
    """Allow five requests and block the next one."""

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: 100.0,
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=5,
        window_seconds=60,
    )

    results = [
        limiter.check("192.0.2.1")
        for _ in range(6)
    ]

    assert results == [0, 0, 0, 0, 0, 60]


def test_requests_are_allowed_after_window_expires(monkeypatch):
    """Expired attempts must no longer count."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=10,
    )

    assert limiter.check("192.0.2.1") == 0
    assert limiter.check("192.0.2.1") == 0
    assert limiter.check("192.0.2.1") == 10

    current_time[0] = 110.0

    assert limiter.check("192.0.2.1") == 0


def test_different_clients_have_separate_limits(monkeypatch):
    """One client's limit must not affect another client."""

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: 100.0,
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=1,
        window_seconds=60,
    )

    assert limiter.check("192.0.2.1") == 0
    assert limiter.check("192.0.2.2") == 0

    assert limiter.check("192.0.2.1") == 60
    assert limiter.check("192.0.2.2") == 60


def test_sliding_window_removes_only_expired_attempts(
    monkeypatch,
):
    """Keep recent attempts while removing older ones."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=10,
    )

    assert limiter.check("192.0.2.1") == 0

    current_time[0] = 105.0
    assert limiter.check("192.0.2.1") == 0

    current_time[0] = 110.0
    assert limiter.check("192.0.2.1") == 0

    # The request at 105 seconds still counts.
    assert limiter.check("192.0.2.1") == 5


def test_retry_after_decreases_as_time_passes(monkeypatch):
    """Retry-After must reflect the remaining window."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=1,
        window_seconds=60,
    )

    assert limiter.check("192.0.2.1") == 0

    current_time[0] = 115.0
    assert limiter.check("192.0.2.1") == 45

    current_time[0] = 150.0
    assert limiter.check("192.0.2.1") == 10


def test_cleanup_removes_expired_clients(monkeypatch):
    """Remove inactive clients after their window expires."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=60,
    )

    assert limiter.check("192.0.2.1") == 0
    assert "192.0.2.1" in limiter._attempts

    # Advance beyond the expiration window.
    current_time[0] = 160.0

    # A new request triggers periodic cleanup.
    assert limiter.check("192.0.2.2") == 0

    assert "192.0.2.1" not in limiter._attempts
    assert "192.0.2.2" in limiter._attempts


def test_cleanup_preserves_active_clients(monkeypatch):
    """Cleanup must not delete clients with recent requests."""

    current_time = [100.0]

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time[0],
    )

    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=60,
    )

    # First client becomes inactive.
    assert limiter.check("192.0.2.1") == 0

    # Second client makes a more recent request.
    current_time[0] = 120.0
    assert limiter.check("192.0.2.2") == 0

    # Trigger cleanup at 160 seconds.
    current_time[0] = 160.0
    assert limiter.check("192.0.2.3") == 0

    # Expired client is removed.
    assert "192.0.2.1" not in limiter._attempts

    # Active clients remain in memory.
    assert "192.0.2.2" in limiter._attempts
    assert "192.0.2.3" in limiter._attempts