
from unittest.mock import Mock

import pytest
import requests

from crawler.hatc.fetching.robots import RobotsManager


class FakeFetchResult:
    def __init__(self, content, status_code=200):
        self.content = content.encode("utf-8")
        self.status_code = status_code
        self.is_success = 200 <= status_code < 300

    def text(self):
        return self.content.decode("utf-8")


class FakeFetcher:
    """Fake HTTPFetcher for isolated robots manager tests."""

    def __init__(self, responses=None, exception=None):
        self.responses = responses or {}
        self.exception = exception
        self.calls = []
        self.close = Mock()

    def fetch(self, url):
        self.calls.append(url)

        if self.exception:
            raise self.exception

        response = self.responses.get(url)

        if isinstance(response, Exception):
            raise response

        if response is None:
            raise requests.ConnectionError("Connection failed")

        if response.status_code >= 400:
            error = requests.HTTPError(
                f"HTTP {response.status_code}"
            )
            error.response = Mock()
            error.response.status_code = response.status_code
            raise error

        return response


ROBOTS_URL = "https://example.com/robots.txt"


def make_manager(content, **kwargs):
    fetcher = FakeFetcher({
        ROBOTS_URL: FakeFetchResult(content)
    })

    manager = RobotsManager(
        fetcher=fetcher,
        **kwargs,
    )

    return manager, fetcher


def test_allows_url_when_no_rules_exist():
    manager, _ = make_manager("")

    assert manager.can_fetch("https://example.com/page")


def test_disallows_blocked_path():
    manager, _ = make_manager(
        """
User-agent: *
Disallow: /private/
"""
    )

    assert not manager.can_fetch(
        "https://example.com/private/data"
    )

    assert manager.can_fetch(
        "https://example.com/public/data"
    )


def test_allows_specific_path():
    manager, _ = make_manager(
        """
User-agent: *
Disallow: /
Allow: /public/
"""
    )

    assert manager.can_fetch(
        "https://example.com/public/page"
    )

    assert not manager.can_fetch(
        "https://example.com/private/page"
    )


def test_matches_specific_user_agent():
    manager, _ = make_manager(
        """
User-agent: *
Disallow: /

User-agent: TamoSearchBot
Disallow: /temporary/
Allow: /
"""
    )

    assert manager.can_fetch(
        "https://example.com/home"
    )

    assert not manager.can_fetch(
        "https://example.com/temporary/page"
    )


def test_reads_crawl_delay():
    manager, _ = make_manager(
        """
User-agent: *
Crawl-delay: 3
Disallow: /private/
"""
    )

    assert manager.crawl_delay(
        "https://example.com/page"
    ) == 3.0


def test_returns_none_when_crawl_delay_is_missing():
    manager, _ = make_manager(
        """
User-agent: *
Disallow: /private/
"""
    )

    assert manager.crawl_delay(
        "https://example.com/page"
    ) is None


def test_fetches_robots_file_only_once_when_cached():
    manager, fetcher = make_manager(
        """
User-agent: *
Disallow: /private/
"""
    )

    manager.can_fetch("https://example.com/page1")
    manager.can_fetch("https://example.com/page2")

    assert len(fetcher.calls) == 1


@pytest.mark.parametrize("status_code", [404, 410, 400])
def test_allows_crawling_when_robots_file_is_unavailable(
    status_code,
):
    fetcher = FakeFetcher({
        ROBOTS_URL: FakeFetchResult("", status_code)
    })

    manager = RobotsManager(fetcher=fetcher)

    assert manager.can_fetch(
        "https://example.com/page"
    )


@pytest.mark.parametrize("status_code", [401, 403, 429, 500, 503])
def test_temporarily_blocks_when_robots_fetch_fails(
    status_code,
):
    error = requests.HTTPError(
        f"HTTP {status_code}"
    )
    error.response = Mock()
    error.response.status_code = status_code

    fetcher = FakeFetcher(exception=error)

    manager = RobotsManager(
        fetcher=fetcher,
        failure_ttl=60,
    )

    assert not manager.can_fetch(
        "https://example.com/page"
    )


def test_blocks_when_network_request_fails():
    fetcher = FakeFetcher(
        exception=requests.ConnectionError(
            "Network unavailable"
        )
    )

    manager = RobotsManager(fetcher=fetcher)

    assert not manager.can_fetch(
        "https://example.com/page"
    )


def test_cache_can_be_cleared():
    manager, fetcher = make_manager(
        """
User-agent: *
Disallow: /private/
"""
    )

    manager.can_fetch("https://example.com/page1")

    manager.clear_cache()

    manager.can_fetch("https://example.com/page2")

    assert len(fetcher.calls) == 2


def test_different_origins_have_separate_cache_entries():
    fetcher = FakeFetcher({
        "https://example.com/robots.txt": FakeFetchResult(
            "User-agent: *\nDisallow: /"
        ),
        "https://another.com/robots.txt": FakeFetchResult(
            "User-agent: *\nAllow: /"
        ),
    })

    manager = RobotsManager(fetcher=fetcher)

    assert not manager.can_fetch(
        "https://example.com/page"
    )

    assert manager.can_fetch(
        "https://another.com/page"
    )

    assert len(fetcher.calls) == 2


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
    manager = RobotsManager(fetcher=FakeFetcher())

    assert not manager.can_fetch(url)


def test_closes_fetcher():
    fetcher = FakeFetcher()
    manager = RobotsManager(fetcher=fetcher)

    manager.close()

    fetcher.close.assert_called_once()


def test_normalizes_origin_and_default_port():
    assert RobotsManager._get_origin(
        "https://EXAMPLE.com:443/page"
    ) == "https://example.com"

    assert RobotsManager._get_origin(
        "http://example.com:8080/page"
    ) == "http://example.com:8080"
