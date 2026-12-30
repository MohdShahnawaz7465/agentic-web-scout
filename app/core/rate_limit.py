"""Simple thread-safe sliding-window per-IP rate limiter."""

import threading
import time


class SlidingWindowRateLimiter:
    """Tracks request timestamps per client key inside a rolling window."""

    def __init__(self, limit_per_minute: int = 60, window_seconds: int = 60):
        self.limit = limit_per_minute
        self.window = window_seconds
        self._lock = threading.RLock()
        self._hits: dict[str, list[float]] = {}

    def allow(self, client_key: str) -> tuple[bool, int]:
        """Returns (allowed, retry_after_seconds)."""
        if self.limit <= 0:
            return True, 0
        with self._lock:
            now = time.monotonic()
            cutoff = now - self.window
            timestamps = [t for t in self._hits.get(client_key, []) if t > cutoff]
            if len(timestamps) >= self.limit:
                retry_after = max(1, int(self.window - (now - timestamps[0])) + 1)
                self._hits[client_key] = timestamps
                return False, retry_after
            timestamps.append(now)
            self._hits[client_key] = timestamps
            if len(self._hits) > 2000:
                stale = [k for k, ts in self._hits.items() if not ts or ts[-1] <= cutoff]
                for k in stale:
                    self._hits.pop(k, None)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
