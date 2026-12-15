

from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


class DFSAlgorithm:
    """
    Depth-First Search traversal controller.

    Selects the most recently discovered candidate first.

    Supports:
    - Maximum depth restriction.
    - Branch-aware traversal metadata.
    - Backtracking through the shared frontier.
    """

    name = "dfs"

    def __init__(self, max_depth: int = 10):

        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")

        self.max_depth = max_depth

    def select_next(
        self,
        frontier: URLFrontier,
    ) -> URLCandidate | None:
        """
        Select the next URL using DFS ordering.

        The frontier prioritizes the latest discovered URL.
        """

        while True:

            candidate = frontier.claim(
                TraversalStrategy.DFS
            )

            if candidate is None:
                return None

            if candidate.depth > self.max_depth:
                frontier.complete(candidate.url)
                continue

            return candidate

    def can_expand(
        self,
        candidate: URLCandidate,
    ) -> bool:
        """Check whether a candidate can be expanded."""

        return candidate.depth < self.max_depth
