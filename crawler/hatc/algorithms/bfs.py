

from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


class BFSAlgorithm:
    """
    Breadth-First Search traversal controller.

    Selects URLs in increasing depth order.
    URLs at the same depth are selected in
    discovery order.
    """

    name = "bfs"

    def __init__(self, max_depth: int = 10):

        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")

        self.max_depth = max_depth

    def select_next(
        self,
        frontier: URLFrontier,
    ) -> URLCandidate | None:
        """
        Select the next URL using BFS ordering.
        """

        while True:

            candidate = frontier.claim(
                TraversalStrategy.BFS
            )

            if candidate is None:
                return None

            # Do not expand candidates beyond the depth limit.
            if candidate.depth > self.max_depth:
                frontier.complete(candidate.url)
                continue

            return candidate

    def can_expand(
        self,
        candidate: URLCandidate,
    ) -> bool:
        """
        Check whether a candidate can discover deeper URLs.
        """

        return candidate.depth < self.max_depth
