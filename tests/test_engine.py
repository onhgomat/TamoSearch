
import pytest
import requests

from crawler.hatc.core.discovery import URLDiscovery
from crawler.hatc.core.engine import CrawlEngine
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.graph import WebGraph
from crawler.hatc.fetching.fetcher import FetchResult


class FakeFetcher:
    """Mock fetcher that avoids real network requests."""

    def __init__(self, responses=None, error=None):
        self.responses = responses or {}
        self.error = error
        self.closed = False

    def fetch(self, url):
        if self.error:
            raise self.error

        return self.responses[url]

    def close(self):
        self.closed = True


class FakeRobotsManager:
    """Deterministic robots manager for engine tests."""

    def __init__(self, allowed=True, delay=None):
        self.allowed = allowed
        self.delay = delay
        self.checked_urls = []

    def can_fetch(self, url):
        self.checked_urls.append(url)
        return self.allowed

    def crawl_delay(self, url):
        return self.delay


class FakeRateLimiter:
    """Rate limiter spy that does not actually sleep."""

    def __init__(self):
        self.calls = []

    def wait(self, url, delay=None):
        self.calls.append((url, delay))
        return 0.0


class FakePageStorage:
    """Mock page storage for engine tests."""

    def __init__(self, error=None):
        self.saved_pages = []
        self.error = error

    def save_parsed_page(self, **kwargs):
        if self.error:
            raise self.error

        self.saved_pages.append(kwargs)
        return True


def create_engine(
    fetcher,
    robots_manager=None,
    rate_limiter=None,
    page_storage=None,
):
    frontier = URLFrontier()
    graph = WebGraph()

    discovery = URLDiscovery(
        frontier=frontier,
        graph=graph,
    )

    discovery.register_seed("https://example.com/")

    engine = CrawlEngine(
        discovery=discovery,
        fetcher=fetcher,
        robots_manager=robots_manager or FakeRobotsManager(),
        rate_limiter=rate_limiter or FakeRateLimiter(),
        page_storage=page_storage,
    )

    return engine, frontier, graph


def make_html_result(html):
    content = html.encode("utf-8")

    return FetchResult(
        url="https://example.com/",
        status_code=200,
        content=content,
        content_type="text/html",
        content_length=len(content),
        elapsed_seconds=0.1,
        encoding="utf-8",
    )


def test_engine_crawls_html_page():

    html = """
    <html>
        <head>
            <title>TamoSearch Home</title>
        </head>
        <body>
            <h1>Welcome</h1>
            <a href="/about">About</a>
            <a href="/contact">Contact</a>
        </body>
    </html>
    """

    fetcher = FakeFetcher({
        "https://example.com/": make_html_result(html)
    })

    robots = FakeRobotsManager(allowed=True, delay=2.0)
    limiter = FakeRateLimiter()

    engine, frontier, graph = create_engine(
        fetcher,
        robots_manager=robots,
        rate_limiter=limiter,
    )

    result = engine.crawl_one()

    assert result is not None
    assert result.status == "completed"
    assert result.title == "TamoSearch Home"
    assert result.links_discovered == 2

    assert robots.checked_urls == ["https://example.com/"]
    assert limiter.calls == [("https://example.com/", 2.0)]

    assert frontier.get_stats()["visited"] == 1
    assert frontier.contains("https://example.com/about")
    assert graph.has_node("https://example.com/about")

    engine.close()


def test_engine_blocks_url_disallowed_by_robots():

    fetcher = FakeFetcher()
    robots = FakeRobotsManager(allowed=False)
    limiter = FakeRateLimiter()

    engine, frontier, graph = create_engine(
        fetcher,
        robots_manager=robots,
        rate_limiter=limiter,
    )

    result = engine.crawl_one()

    assert result is not None
    assert result.status == "blocked_by_robots"

    assert frontier.get_stats()["visited"] == 1
    assert frontier.get_stats()["failed"] == 0

    # The page must not be fetched or rate-limited.
    assert limiter.calls == []

    engine.close()


def test_engine_handles_non_html_page():

    response = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=b"PDF DATA",
        content_type="application/pdf",
        content_length=8,
        elapsed_seconds=0.1,
    )

    fetcher = FakeFetcher({
        "https://example.com/": response
    })

    engine, frontier, graph = create_engine(fetcher)

    result = engine.crawl_one()

    assert result.status == "completed_non_html"
    assert frontier.get_stats()["visited"] == 1

    engine.close()


def test_engine_handles_fetch_failure():

    fetcher = FakeFetcher(
        error=requests.ConnectionError("Connection failed")
    )

    engine, frontier, graph = create_engine(fetcher)

    result = engine.crawl_one()

    assert result.status == "failed"
    assert "Connection failed" in result.error
    assert frontier.get_stats()["failed"] == 1

    engine.close()


def test_engine_returns_none_for_empty_frontier():

    frontier = URLFrontier()

    discovery = URLDiscovery(
        frontier=frontier,
        graph=WebGraph(),
    )

    engine = CrawlEngine(
        discovery,
        fetcher=FakeFetcher(),
    )

    assert engine.crawl_one() is None

    engine.close()


def test_engine_runs_multiple_pages():

    html = """
    <html>
        <head><title>Home</title></head>
        <body><a href="/about">About</a></body>
    </html>
    """

    about_html = """
    <html>
        <head><title>About</title></head>
        <body>About page</body>
    </html>
    """

    fetcher = FakeFetcher({
        "https://example.com/": make_html_result(html),
        "https://example.com/about": FetchResult(
            url="https://example.com/about",
            status_code=200,
            content=about_html.encode(),
            content_type="text/html",
            content_length=len(about_html.encode()),
            elapsed_seconds=0.1,
            encoding="utf-8",
        ),
    })

    engine, frontier, graph = create_engine(fetcher)

    results = engine.run(max_pages=2)

    assert len(results) == 2
    assert all(result.status == "completed" for result in results)

    engine.close()


def test_engine_rejects_invalid_page_limit():

    discovery = URLDiscovery(
        frontier=URLFrontier(),
        graph=WebGraph(),
    )

    engine = CrawlEngine(
        discovery,
        fetcher=FakeFetcher(),
    )

    with pytest.raises(ValueError):
        engine.run(max_pages=0)

    with pytest.raises(ValueError):
        engine.run(max_pages=True)

    engine.close()


def test_engine_closes_fetcher():

    discovery = URLDiscovery(
        frontier=URLFrontier(),
        graph=WebGraph(),
    )

    fetcher = FakeFetcher()

    engine = CrawlEngine(
        discovery,
        fetcher=fetcher,
    )

    engine.close()

    assert fetcher.closed is True


def test_engine_rejects_crawling_after_close():

    discovery = URLDiscovery(
        frontier=URLFrontier(),
        graph=WebGraph(),
    )

    engine = CrawlEngine(
        discovery,
        fetcher=FakeFetcher(),
    )

    engine.close()

    with pytest.raises(RuntimeError):
        engine.crawl_one()


def test_engine_saves_parsed_page():

    html = """
    <html>
        <head>
            <title>TamoSearch Storage Test</title>
            <meta name="description" content="Testing storage">
        </head>
        <body>
            <h1>Storage Integration</h1>
        </body>
    </html>
    """

    fetcher = FakeFetcher({
        "https://example.com/": make_html_result(html)
    })

    storage = FakePageStorage()

    engine, frontier, graph = create_engine(
        fetcher,
        page_storage=storage,
    )

    result = engine.crawl_one()

    assert result.status == "completed"
    assert len(storage.saved_pages) == 1

    saved_page = storage.saved_pages[0]

    assert saved_page["url"] == "https://example.com/"
    assert saved_page["parsed_page"].title == "TamoSearch Storage Test"
    assert saved_page["parsed_page"].description == "Testing storage"
    assert saved_page["depth"] == 0
    assert saved_page["status_code"] == 200
    assert saved_page["content_type"] == "text/html"

    engine.close()


def test_engine_handles_storage_failure():

    html = """
    <html>
        <head><title>Storage Failure</title></head>
        <body>Test page</body>
    </html>
    """

    fetcher = FakeFetcher({
        "https://example.com/": make_html_result(html)
    })

    storage = FakePageStorage(
        error=RuntimeError("Database unavailable")
    )

    engine, frontier, graph = create_engine(
        fetcher,
        page_storage=storage,
    )

    result = engine.crawl_one()

    assert result.status == "storage_failed"
    assert "Database unavailable" in result.error
    assert frontier.get_stats()["failed"] == 1

    engine.close()


def test_engine_does_not_store_non_html_pages():

    response = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=b"PDF DATA",
        content_type="application/pdf",
        content_length=8,
        elapsed_seconds=0.1,
    )

    fetcher = FakeFetcher({
        "https://example.com/": response
    })

    storage = FakePageStorage()

    engine, frontier, graph = create_engine(
        fetcher,
        page_storage=storage,
    )

    result = engine.crawl_one()

    assert result.status == "completed_non_html"
    assert storage.saved_pages == []

    engine.close()
