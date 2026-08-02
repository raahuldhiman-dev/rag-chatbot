from app.core.ratelimit import SlidingWindowRateLimiter


class TestRateLimiter:
    def test_allows_within_limit(self):
        limiter = SlidingWindowRateLimiter(limit=3, window_seconds=60)
        assert all(limiter.allow("u1") for _ in range(3))

    def test_rejects_after_limit(self):
        limiter = SlidingWindowRateLimiter(limit=2, window_seconds=60)
        assert limiter.allow("u1")
        assert limiter.allow("u1")
        assert not limiter.allow("u1")

    def test_limit_is_per_key(self):
        limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60)
        assert limiter.allow("u1")
        assert limiter.allow("u2")
        assert not limiter.allow("u1")
