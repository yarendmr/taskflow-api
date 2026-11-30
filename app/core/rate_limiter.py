
from collections import deque
from math import ceil
from threading import Lock
from time import monotonic


class SlidingWindowRateLimiter:
    """Limit requests within a rolling time window."""

    def __init__(
        self,
        max_requests: int = 5,
        window_seconds: int = 60,
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds

        self._attempts: dict[str, deque[float]] = {}
        self._lock = Lock()
        self._last_cleanup: float | None = None

    def _remove_expired_clients(
        self,
        cutoff: float,
    ) -> None:
        """Remove clients whose latest request has expired."""

        expired_keys = [
            key
            for key, attempts in self._attempts.items()
            if attempts[-1] <= cutoff
        ]

        for key in expired_keys:
            del self._attempts[key]

    def check(self, key: str) -> int:
        """
        Record an allowed request.

        Return 0 when the request is allowed.
        Otherwise return seconds until retry.
        """

        with self._lock:
            now = monotonic()
            cutoff = now - self.window_seconds

            # Periodically remove inactive clients.
            if (
                self._last_cleanup is None
                or now - self._last_cleanup >= self.window_seconds
            ):
                self._remove_expired_clients(cutoff)
                self._last_cleanup = now

            attempts = self._attempts.setdefault(
                key,
                deque(),
            )

            # Remove expired attempts for this client.
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()

            # Reject requests exceeding the limit.
            if len(attempts) >= self.max_requests:
                retry_after = ceil(
                    self.window_seconds
                    - (now - attempts[0])
                )

                return max(1, retry_after)

            attempts.append(now)

            return 0
