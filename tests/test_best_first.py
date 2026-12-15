
import pytest

from crawler.hatc.algorithms.best_first import BestFirstAlgorithm
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.models import URLCandidate


def test_best_first_selects_highest_priority():

    frontier = URLFrontier()
    algorithm = BestFirstAlgorithm()

    frontier.add(
        URLCandidate(
            url="https://example.com/low",
            priority_score=0.2,
            discovery_order=1,
        )
    )

    frontier.add(
        URLCandidate(
            url="https://example.com/high",
            priority_score=0.9,
            discovery_order=2,
        )
    )

    result = algorithm.select_next(frontier)

    assert result is not None
    assert result.url == "https://example.com/high"


def test_best_first_handles_equal_priorities():

    frontier = URLFrontier()
    algorithm = BestFirstAlgorithm()

    frontier.add(
        URLCandidate(
            url="https://example.com/first",
            priority_score=0.8,
            discovery_order=1,
        )
    )

    frontier.add(
        URLCandidate(
            url="https://example.com/second",
            priority_score=0.8,
            discovery_order=2,
        )
    )

    result = algorithm.select_next(frontier)

    assert result is not None
    assert result.url == "https://example.com/first"


def test_best_first_respects_max_depth():

    frontier = URLFrontier()
    algorithm = BestFirstAlgorithm(max_depth=2)

    frontier.add(
        URLCandidate(
            url="https://example.com/deep",
            depth=3,
            priority_score=0.9,
        )
    )

    result = algorithm.select_next(frontier)

    assert result is None
    assert frontier.get_stats()["visited"] == 1


def test_best_first_can_expand():

    algorithm = BestFirstAlgorithm(max_depth=3)

    candidate = URLCandidate(
        url="https://example.com/page",
        depth=2,
    )

    assert algorithm.can_expand(candidate)


def test_best_first_rejects_negative_max_depth():

    with pytest.raises(ValueError):
        BestFirstAlgorithm(max_depth=-1)
