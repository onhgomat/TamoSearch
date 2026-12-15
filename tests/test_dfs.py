
import pytest

from crawler.hatc.algorithms.dfs import DFSAlgorithm
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.models import URLCandidate


def test_dfs_selects_latest_discovered_candidate():

    frontier = URLFrontier()
    dfs = DFSAlgorithm()

    frontier.add(
        URLCandidate(
            url="https://example.com/first",
            depth=1,
            discovery_order=1,
        )
    )

    frontier.add(
        URLCandidate(
            url="https://example.com/latest",
            depth=1,
            discovery_order=2,
        )
    )

    result = dfs.select_next(frontier)

    assert result is not None
    assert result.url == "https://example.com/latest"


def test_dfs_respects_max_depth():

    frontier = URLFrontier()
    dfs = DFSAlgorithm(max_depth=2)

    frontier.add(
        URLCandidate(
            url="https://example.com/deep",
            depth=3,
            discovery_order=1,
        )
    )

    result = dfs.select_next(frontier)

    assert result is None
    assert frontier.get_stats()["visited"] == 1


def test_dfs_can_expand_shallow_candidate():

    dfs = DFSAlgorithm(max_depth=3)

    candidate = URLCandidate(
        url="https://example.com/page",
        depth=2,
    )

    assert dfs.can_expand(candidate)


def test_dfs_cannot_expand_at_max_depth():

    dfs = DFSAlgorithm(max_depth=3)

    candidate = URLCandidate(
        url="https://example.com/page",
        depth=3,
    )

    assert not dfs.can_expand(candidate)


def test_dfs_rejects_negative_max_depth():

    with pytest.raises(ValueError):
        DFSAlgorithm(max_depth=-1)
