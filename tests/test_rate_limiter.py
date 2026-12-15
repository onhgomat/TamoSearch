
import pytest

from crawler.hatc.fetching.rate_limiter import RateLimiter


class FakeClock:
    def __init__(self):
        self.current = 100.0
        self.sleeps = []

    def monotonic(self):
        return self.current

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.current += seconds


def create_limiter(default_delay=1.0):
    clock = FakeClock()

    limiter = RateLimiter(
        default_delay=default_delay,
        clock=clock.monotonic,
        sleeper=clock.sleep,
    )

    return limiter, clock


def test_first_request_does_not_wait():
    limiter, clock = create_limiter()

    wait = limiter.wait("https://example.com/page")

    assert wait == 0
    assert clock.sleeps == []


def test_same_origin_requests_respect_delay():
    limiter, clock = create_limiter(default_delay=2.0)

    limiter.wait("https://example.com/page1")
    wait = limiter.wait("https://example.com/page2")

    assert wait == 2.0
    assert clock.sleeps == [2.0]


def test_different_origins_have_independent_schedules():
    limiter, clock = create_limiter(default_delay=2.0)

    limiter.wait("https://example.com/page")
    limiter.wait("https://another.com/page")

    assert clock.sleeps == []


def test_custom_delay_overrides_default():
    limiter, clock = create_limiter(default_delay=1.0)

    limiter.wait(
        "https://example.com/page1",
        delay=5.0,
    )

    wait = limiter.wait(
        "https://example.com/page2",
        delay=5.0,
    )

    assert wait == 5.0
    assert clock.sleeps == [5.0]


def test_zero_delay_does_not_sleep():
    limiter, clock = create_limiter(default_delay=1.0)

    limiter.wait("https://example.com/page1", delay=0)
    wait = limiter.wait("https://example.com/page2", delay=0)

    assert wait == 0
    assert clock.sleeps == []


def test_reset_one_origin():
    limiter, clock = create_limiter(default_delay=2.0)

    limiter.wait("https://example.com/page1")
    limiter.wait("https://example.com/page2")

    limiter.reset("https://example.com/page")

    wait = limiter.wait("https://example.com/page3")

    assert wait == 0
    assert clock.sleeps == [2.0]


def test_reset_all_origins():
    limiter, clock = create_limiter(default_delay=2.0)

    limiter.wait("https://example.com/page")
    limiter.wait("https://another.com/page")

    limiter.reset()

    assert limiter.wait("https://example.com/page") == 0
    assert limiter.wait("https://another.com/page") == 0


@pytest.mark.parametrize(
    "url",
    [
        "",
        "ftp://example.com/page",
        "https:///missing-host",
        "https://user:password@example.com/page",
    ],
)
def test_rejects_invalid_urls(url):
    limiter, _ = create_limiter()

    with pytest.raises(ValueError):
        limiter.wait(url)


def test_rejects_negative_default_delay():
    with pytest.raises(ValueError):
        RateLimiter(default_delay=-1)


def test_rejects_negative_custom_delay():
    limiter, _ = create_limiter()

    with pytest.raises(ValueError):
        limiter.wait(
            "https://example.com/page",
            delay=-1,
        )


def test_normalizes_default_ports():
    assert RateLimiter._get_origin(
        "https://EXAMPLE.com:443/page"
    ) == "https://example.com"

    assert RateLimiter._get_origin(
        "http://example.com:8080/page"
    ) == "http://example.com:8080"
