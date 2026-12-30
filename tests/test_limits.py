from handbook_assistant.limits import RateLimiter


def test_limits_each_visitor_and_recovers():
    now = [0.0]  # a fake clock, so the test doesn't have to wait
    limiter = RateLimiter(((60, 2),), clock=lambda: now[0])

    assert limiter.allow("a")
    assert limiter.allow("a")
    assert not limiter.allow("a")  # third request within a minute
    assert limiter.allow("b")  # another visitor is unaffected

    now[0] = 61
    assert limiter.allow("a")


def test_longer_window_still_applies():
    now = [0.0]
    limiter = RateLimiter(((60, 5), (86400, 2)), clock=lambda: now[0])

    assert limiter.allow("a")
    assert limiter.allow("a")
    now[0] = 3600
    assert not limiter.allow("a")  # the daily limit is used up
