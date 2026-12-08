from app.modules.auth.rate_limit import RateLimiter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_allows_up_to_the_limit_then_blocks():
    limiter = RateLimiter(max_attempts=3, window_seconds=60, clock=FakeClock())
    assert [limiter.allow("k") for _ in range(4)] == [True, True, True, False]


def test_keys_are_independent():
    limiter = RateLimiter(max_attempts=1, window_seconds=60, clock=FakeClock())
    assert limiter.allow("a") is True
    assert limiter.allow("b") is True
    assert limiter.allow("a") is False


def test_attempts_expire_after_the_window():
    clock = FakeClock()
    limiter = RateLimiter(max_attempts=2, window_seconds=60, clock=clock)
    assert limiter.allow("k") and limiter.allow("k")
    assert limiter.allow("k") is False
    clock.now += 61
    assert limiter.allow("k") is True
