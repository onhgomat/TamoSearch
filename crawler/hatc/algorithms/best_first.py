

from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


class BestFirstAlgorithm:
    """
    Best-First Search traversal controller.

    Selects candidates according to their priority scores.

    Higher priority_score means a candidate is more
    important to crawl.
    """

    name = "best_first"

    def __init__(self, max_depth: int = 10):

        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")

        self.max_depth = max_depth

    def select_next(
        self,
        frontier: URLFrontier,
    ) -> URLCandidate | None:
        """
        Select the highest-priority eligible URL.
        """

        while True:

            candidate = frontier.claim(
                TraversalStrategy.BEST_FIRST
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
