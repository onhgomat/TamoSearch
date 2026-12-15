
import threading
from collections.abc import Iterable
from urllib.parse import urljoin

from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.graph import WebGraph
from crawler.hatc.core.models import URLCandidate
from crawler.hatc.core.url_utils import normalize_url


class URLDiscovery:
    """
    Coordinates URL discovery, graph registration,
    and frontier submission.
    """

    def __init__(
        self,
        frontier: URLFrontier,
        graph: WebGraph,
        max_depth: int = 10,
        max_links_per_page: int = 500,
        existing_urls: Iterable[str] | None = None,
    ):
        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")

        if max_links_per_page <= 0:
            raise ValueError(
                "max_links_per_page must be positive"
            )

        self.frontier = frontier
        self.graph = graph
        self.max_depth = max_depth
        self.max_links_per_page = max_links_per_page

        self._existing_urls = set()

        if existing_urls is not None:
            for url in existing_urls:
                try:
                    normalized = normalize_url(url)
                    if normalized:
                        self._existing_urls.add(normalized)
                except (ValueError, TypeError):
                    continue

        self._discovery_order = 0
        self._lock = threading.Lock()

    def _next_order(self) -> int:
        """Generate a thread-safe discovery sequence number."""

        with self._lock:
            self._discovery_order += 1
            return self._discovery_order

    def register_seed(self, url: str) -> bool:
        """Register an initial seed URL."""

        normalized = normalize_url(url)

        candidate = URLCandidate(
            url=normalized,
            depth=0,
            discovery_order=self._next_order(),
            branch_id=f"seed:{normalized}",
        )

        self.graph.add_node(candidate)

        # Seeds are deliberately allowed through, even if stored.
        # Fetching them lets the crawler discover fresh outgoing links.
        return self.frontier.add(candidate)

    def discover_links(
        self,
        parent_url: str,
        links: Iterable[tuple[str, str]],
    ) -> dict:
        """
        Discover links from a parent webpage.

        Each link is represented as:
            (href, anchor_text)

        Already-stored pages are registered in the graph but
        are not added to the crawl frontier.
        """

        parent = normalize_url(parent_url)
        parent_node = self.graph.get_node(parent)

        if parent_node is None:
            raise ValueError(
                f"Parent URL is not registered: {parent}"
            )

        parent_candidate = parent_node.candidate

        stats = {
            "examined": 0,
            "new_nodes": 0,
            "new_edges": 0,
            "queued": 0,
            "already_stored": 0,
            "rejected": 0,
        }

        if parent_candidate.depth >= self.max_depth:
            return stats

        for href, anchor_text in links:

            if stats["examined"] >= self.max_links_per_page:
                break

            stats["examined"] += 1

            if not isinstance(href, str) or not href.strip():
                stats["rejected"] += 1
                continue

            try:
                absolute_url = urljoin(parent, href)
                normalized = normalize_url(absolute_url)

            except (ValueError, TypeError):
                stats["rejected"] += 1
                continue

            clean_anchor = (
                anchor_text.strip()[:500]
                if isinstance(anchor_text, str)
                else ""
            )

            candidate = URLCandidate(
                url=normalized,
                parent_url=parent,
                depth=parent_candidate.depth + 1,
                anchor_text=clean_anchor,
                discovery_order=self._next_order(),
                branch_id=parent_candidate.branch_id,
            )

            node_added = self.graph.add_node(candidate)

            if node_added:
                stats["new_nodes"] += 1

            edge_added = self.graph.add_edge(
                parent,
                normalized,
            )

            if edge_added:
                stats["new_edges"] += 1

            if normalized in self._existing_urls:
                stats["already_stored"] += 1
                continue

            if self.frontier.add(candidate):
                stats["queued"] += 1

        return stats
