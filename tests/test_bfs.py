
import pytest

from crawler.hatc.algorithms.bfs import BFSAlgorithm
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.models import URLCandidate


def test_bfs_selects_shallowest_candidate():

    frontier = URLFrontier()
    bfs = BFSAlgorithm()

    frontier.add(
        URLCandidate(
            url="https://example.com/deep",
            depth=2,
            discovery_order=1,
        )
    )

    frontier.add(
        URLCandidate(
            url="https://example.com/shallow",
            depth=1,
            discovery_order=2,
        )
    )

    result = bfs.select_next(frontier)

    assert result.url == "https://example.com/shallow"


def test_bfs_preserves_discovery_order_at_same_depth():

    frontier = URLFrontier()
    bfs = BFSAlgorithm()

    frontier.add(
        URLCandidate(
            url="https://example.com/first",
            depth=1,
            discovery_order=1,
        )
    )

    frontier.add(
        URLCandidate(
            url="https://example.com/second",
            depth=1,
            discovery_order=2,
        )
    )

    result = bfs.select_next(frontier)

    assert result.url == "https://example.com/first"


def test_bfs_respects_max_depth():

    frontier = URLFrontier()
    bfs = BFSAlgorithm(max_depth=2)

    frontier.add(
        URLCandidate(
            url="https://example.com/page",
            depth=3,
            discovery_order=1,
        )
    )

    result = bfs.select_next(frontier)

    assert result is None

    assert frontier.get_stats()["visited"] == 1


def test_bfs_can_expand():

    bfs = BFSAlgorithm(max_depth=2)

    shallow = URLCandidate(
        url="https://example.com/shallow",
        depth=1,
    )

    deepest = URLCandidate(
        url="https://example.com/deepest",
        depth=2,
    )

    assert bfs.can_expand(shallow)
    assert not bfs.can_expand(deepest)


def test_bfs_rejects_negative_max_depth():

    with pytest.raises(ValueError):
        BFSAlgorithm(max_depth=-1)
