
import heapq
import threading
from dataclasses import replace
from enum import StrEnum

from crawler.hatc.core.models import URLCandidate
from crawler.hatc.core.url_utils import normalize_url


class TraversalStrategy(StrEnum):
    BFS = "bfs"
    DFS = "dfs"
    BEST_FIRST = "best_first"


class URLFrontier:
    """
    Thread-safe shared URL frontier for HATC.

    Features:
    - BFS, DFS and Best-First scheduling.
    - Duplicate URL prevention.
    - Atomic URL claiming.
    - Generation-based stale-entry protection.
    - Priority updates.
    - Bounded pending capacity.
    """

    def __init__(self, max_pending: int = 100_000):

        if (
            isinstance(max_pending, bool)
            or not isinstance(max_pending, int)
            or max_pending <= 0
        ):
            raise ValueError("max_pending must be a positive integer")

        self.max_pending = max_pending

        self._pending: dict[str, URLCandidate] = {}
        self._pending_generation: dict[str, int] = {}

        self._claimed: dict[str, URLCandidate] = {}

        self._visited: set[str] = set()
        self._failed: set[str] = set()

        self._bfs_heap: list = []
        self._dfs_heap: list = []
        self._priority_heap: list = []

        self._generation_counter = 0

        self._lock = threading.RLock()

    def _next_generation(self) -> int:
        """Generate a unique entry generation."""

        self._generation_counter += 1
        return self._generation_counter

    def _enqueue(self, candidate: URLCandidate) -> None:
        """
        Insert a candidate into all three heaps.

        Every insertion receives a new generation.
        Must be called while holding the lock.
        """

        url = candidate.url
        generation = self._next_generation()

        self._pending[url] = candidate
        self._pending_generation[url] = generation

        heapq.heappush(
            self._bfs_heap,
            (
                candidate.depth,
                candidate.discovery_order,
                generation,
                url,
            ),
        )

        heapq.heappush(
            self._dfs_heap,
            (
                -candidate.discovery_order,
                generation,
                url,
            ),
        )

        heapq.heappush(
            self._priority_heap,
            (
                -candidate.priority_score,
                candidate.discovery_order,
                generation,
                url,
            ),
        )

    def add(self, candidate: URLCandidate) -> bool:
        """Add a new URL candidate to the frontier."""

        normalized = normalize_url(candidate.url)

        normalized_candidate = replace(
            candidate,
            url=normalized,
        )

        with self._lock:

            if normalized in self._pending:
                return False

            if normalized in self._claimed:
                return False

            if normalized in self._visited:
                return False

            if normalized in self._failed:
                return False

            if len(self._pending) >= self.max_pending:
                return False

            self._enqueue(normalized_candidate)

            return True

    def claim(
        self,
        strategy: TraversalStrategy,
    ) -> URLCandidate | None:
        """Atomically claim the next candidate."""

        with self._lock:

            if strategy == TraversalStrategy.BFS:
                heap = self._bfs_heap

            elif strategy == TraversalStrategy.DFS:
                heap = self._dfs_heap

            elif strategy == TraversalStrategy.BEST_FIRST:
                heap = self._priority_heap

            else:
                raise ValueError("Unsupported traversal strategy")

            while heap:

                entry = heapq.heappop(heap)

                generation = entry[-2]
                url = entry[-1]

                candidate = self._pending.get(url)

                current_generation = (
                    self._pending_generation.get(url)
                )

                # Ignore outdated or already-claimed entries.
                if candidate is None:
                    continue

                if current_generation != generation:
                    continue

                self._pending.pop(url)
                self._pending_generation.pop(url)

                self._claimed[url] = candidate

                return candidate

            return None

    def complete(self, url: str) -> bool:
        """Mark a claimed URL as successfully processed."""

        normalized = normalize_url(url)

        with self._lock:

            if normalized not in self._claimed:
                return False

            self._claimed.pop(normalized)
            self._visited.add(normalized)

            return True

    def fail(self, url: str) -> bool:
        """Mark a claimed URL as failed."""

        normalized = normalize_url(url)

        with self._lock:

            if normalized not in self._claimed:
                return False

            self._claimed.pop(normalized)
            self._failed.add(normalized)

            return True

    def release(self, url: str) -> bool:
        """Return a claimed URL to the pending frontier."""

        normalized = normalize_url(url)

        with self._lock:

            candidate = self._claimed.pop(
                normalized,
                None,
            )

            if candidate is None:
                return False

            self._enqueue(candidate)

            return True

    def update_priority(
        self,
        url: str,
        new_priority: float,
    ) -> bool:
        """
        Update the priority of a pending URL.

        A fresh generation invalidates old heap entries.
        """

        normalized = normalize_url(url)

        with self._lock:

            candidate = self._pending.get(normalized)

            if candidate is None:
                return False

            updated_candidate = replace(
                candidate,
                priority_score=new_priority,
            )

            self._enqueue(updated_candidate)

            return True

    def contains(self, url: str) -> bool:
        """Check whether a URL is already known."""

        normalized = normalize_url(url)

        with self._lock:

            return (
                normalized in self._pending
                or normalized in self._claimed
                or normalized in self._visited
                or normalized in self._failed
            )

    def get_stats(self) -> dict:
        """Return a consistent frontier statistics snapshot."""

        with self._lock:

            return {
                "pending": len(self._pending),
                "claimed": len(self._claimed),
                "visited": len(self._visited),
                "failed": len(self._failed),
                "capacity": self.max_pending,
            }
