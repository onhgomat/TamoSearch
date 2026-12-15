
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class URLCandidate:
    """
    Represents a URL discovered by the HATC crawler.

    The object stores discovery metadata and scoring
    information used by BFS, DFS and Best-First.
    """

    url: str

    parent_url: str | None = None

    depth: int = 0

    anchor_text: str = ""

    relevance_score: float = 0.0

    anchor_score: float = 0.0

    freshness_score: float = 0.0

    priority_score: float = 0.0

    discovery_order: int = 0

    branch_id: str | None = None

    discovered_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )

    def __post_init__(self):
        if not self.url:
            raise ValueError("URL cannot be empty")

        if self.depth < 0:
            raise ValueError("Depth cannot be negative")

        if self.discovery_order < 0:
            raise ValueError("Discovery order cannot be negative")

        scores = {
            "relevance_score": self.relevance_score,
            "anchor_score": self.anchor_score,
            "freshness_score": self.freshness_score,
            "priority_score": self.priority_score,
        }

        for name, value in scores.items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(
                    f"{name} must be between 0.0 and 1.0"
                )
