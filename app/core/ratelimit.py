"""Tiny in-process sliding-window rate limiter.

Per-process/per-worker counters. Good enough to stop a single user from
hammering paid LLM calls or churning uploads; not a distributed limiter.
"""

import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            dq = self._hits[key]
            while dq and now - dq[0] >= self._window:
                dq.popleft()
            if len(dq) >= self._limit:
                return False
            dq.append(now)
            return True


# 20 chat calls / minute, 10 uploads / minute per user.
chat_limiter = SlidingWindowRateLimiter(limit=20, window_seconds=60)
upload_limiter = SlidingWindowRateLimiter(limit=10, window_seconds=60)
