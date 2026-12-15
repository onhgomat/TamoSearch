
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import requests

from crawler.hatc.algorithms.adaptive_scheduler import AdaptiveScheduler
from crawler.hatc.core.discovery import URLDiscovery
from crawler.hatc.core.frontier import TraversalStrategy
from crawler.hatc.fetching.fetcher import HTTPFetcher
from crawler.hatc.fetching.rate_limiter import RateLimiter
from crawler.hatc.fetching.robots import RobotsManager
from crawler.hatc.processing.html_parser import HTMLParser, ParsedPage
from crawler.hatc.processing.link_processor import LinkProcessor
from crawler.hatc.storage.page_storage import PageStorage


@dataclass(frozen=True, slots=True)
class CrawlStepResult:
    """Result of processing one URL."""

    url: str
    strategy: TraversalStrategy
    status: str
    title: str = ""
    links_discovered: int = 0
    error: str | None = None


class CrawlEngine:
    """
    Coordinates the complete HATC crawling pipeline.

    Pipeline:
        Adaptive Scheduler
            -> URL Frontier
            -> Robots Manager
            -> Rate Limiter
            -> HTTP Fetcher
            -> HTML Parser
            -> Page Storage
            -> Link Processor
            -> URL Discovery
            -> Frontier Update
    """

    def __init__(
        self,
        discovery: URLDiscovery,
        scheduler: AdaptiveScheduler | None = None,
        fetcher: HTTPFetcher | None = None,
        parser: HTMLParser | None = None,
        link_processor: LinkProcessor | None = None,
        relevance_checker: Callable[[ParsedPage], bool] | None = None,
        robots_manager: RobotsManager | None = None,
        rate_limiter: RateLimiter | None = None,
        page_storage: PageStorage | None = None,
    ) -> None:
        if not isinstance(discovery, URLDiscovery):
            raise TypeError("discovery must be a URLDiscovery instance")

        self.discovery = discovery

        self.scheduler = scheduler or AdaptiveScheduler()
        self.fetcher = fetcher or HTTPFetcher()
        self.parser = parser or HTMLParser()
        self.link_processor = link_processor or LinkProcessor()

        self.robots_manager = (
            robots_manager
            if robots_manager is not None
            else RobotsManager(fetcher=self.fetcher)
        )

        self._owns_robots_manager = robots_manager is None

        self.rate_limiter = (
            rate_limiter
            if rate_limiter is not None
            else RateLimiter(default_delay=1.0)
        )

        self.relevance_checker = relevance_checker
        self.page_storage = page_storage

        self._closed = False

    def _record_outcome(
        self,
        strategy: TraversalStrategy,
        relevant_pages: int = 0,
        links_discovered: int = 0,
    ) -> None:
        """Record processing statistics for the adaptive scheduler."""

        self.scheduler.record_outcome(
            strategy=strategy,
            pages_processed=1,
            relevant_pages=relevant_pages,
            links_discovered=links_discovered,
        )

    def _complete_candidate(
        self,
        url: str,
        strategy: TraversalStrategy,
    ) -> None:
        """Mark a candidate as completed and update scheduler statistics."""

        self.discovery.frontier.complete(url)
        self._record_outcome(strategy)

    def _fail_candidate(
        self,
        url: str,
        strategy: TraversalStrategy,
    ) -> None:
        """Mark a candidate as failed and update scheduler statistics."""

        self.discovery.frontier.fail(url)
        self._record_outcome(strategy)

    def crawl_one(self) -> CrawlStepResult | None:
        """
        Crawl and process one URL.

        Returns None when no URL is available in the frontier.
        """

        if self._closed:
            raise RuntimeError("CrawlEngine is closed")

        selection = self.scheduler.select_next(
            self.discovery.frontier
        )

        if selection is None:
            return None

        candidate, strategy = selection

        try:
            # Step 1: Check robots.txt permissions.
            if not self.robots_manager.can_fetch(candidate.url):
                self._complete_candidate(candidate.url, strategy)

                return CrawlStepResult(
                    url=candidate.url,
                    strategy=strategy,
                    status="blocked_by_robots",
                )

            # Step 2: Respect the website's crawl delay.
            crawl_delay = self.robots_manager.crawl_delay(
                candidate.url
            )

            self.rate_limiter.wait(
                candidate.url,
                delay=crawl_delay,
            )

            # Step 3: Download the webpage.
            fetch_result = self.fetcher.fetch(candidate.url)

            # Step 4: Ignore non-HTML resources.
            if not fetch_result.is_html:
                self._complete_candidate(candidate.url, strategy)

                return CrawlStepResult(
                    url=candidate.url,
                    strategy=strategy,
                    status="completed_non_html",
                )

            # Step 5: Parse the downloaded HTML.
            parsed_page = self.parser.parse(
                fetch_result.text()
            )

            # Step 6: Persist the parsed webpage.
            if self.page_storage is not None:
                try:
                    self.page_storage.save_parsed_page(
                        url=fetch_result.url,
                        parsed_page=parsed_page,
                        depth=candidate.depth,
                        parent_url=candidate.parent_url,
                        status_code=fetch_result.status_code,
                        content_type=fetch_result.content_type,
                    )

                except Exception as exc:
                    self._fail_candidate(candidate.url, strategy)

                    return CrawlStepResult(
                        url=candidate.url,
                        strategy=strategy,
                        status="storage_failed",
                        title=parsed_page.title,
                        error=str(exc),
                    )

            # Step 7: Process extracted links.
            processed_links = self.link_processor.process(
                candidate.url,
                parsed_page.links,
            )

            # Step 8: Discover and register accepted links.
            discovery_stats = self.discovery.discover_links(
                candidate.url,
                (
                    (link.href, link.anchor_text)
                    for link in processed_links.accepted
                ),
            )

            links_discovered = discovery_stats["new_nodes"]

            # Step 9: Evaluate page relevance when configured.
            is_relevant = (
                self.relevance_checker(parsed_page)
                if self.relevance_checker is not None
                else False
            )

            # Step 10: Mark the current URL as completed.
            self.discovery.frontier.complete(candidate.url)

            # Step 11: Update scheduler statistics.
            self._record_outcome(
                strategy=strategy,
                relevant_pages=int(bool(is_relevant)),
                links_discovered=links_discovered,
            )

            return CrawlStepResult(
                url=candidate.url,
                strategy=strategy,
                status="completed",
                title=parsed_page.title,
                links_discovered=links_discovered,
            )

        except (requests.RequestException, ValueError) as exc:
            self._fail_candidate(candidate.url, strategy)

            return CrawlStepResult(
                url=candidate.url,
                strategy=strategy,
                status="failed",
                error=str(exc),
            )

    def run(
        self,
        max_pages: int = 100,
    ) -> list[CrawlStepResult]:
        """
        Run the crawler until the page limit is reached
        or the URL frontier becomes empty.
        """

        if (
            isinstance(max_pages, bool)
            or not isinstance(max_pages, int)
            or max_pages <= 0
        ):
            raise ValueError(
                "max_pages must be a positive integer"
            )

        if self._closed:
            raise RuntimeError("CrawlEngine is closed")

        results: list[CrawlStepResult] = []

        for _ in range(max_pages):
            result = self.crawl_one()

            if result is None:
                break

            results.append(result)

        return results

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of crawler statistics."""

        return {
            "frontier": self.discovery.frontier.get_stats(),
            "graph": self.discovery.graph.get_stats(),
            "scheduler": self.scheduler.get_stats(),
        }

    def close(self) -> None:
        """Release crawler resources safely."""

        if self._closed:
            return

        try:
            if self._owns_robots_manager:
                self.robots_manager.clear_cache()
        finally:
            self.fetcher.close()
            self._closed = True

    def __enter__(self) -> "CrawlEngine":
        if self._closed:
            raise RuntimeError("CrawlEngine is closed")

        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: Any,
    ) -> None:
        self.close()
