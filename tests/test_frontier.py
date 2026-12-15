

from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


def make_candidate(url, depth=0, order=0, priority=0.5):
    return URLCandidate(
        url=url,
        depth=depth,
        discovery_order=order,
        priority_score=priority,
    )


def test_add_candidate():
    frontier = URLFrontier()

    result = frontier.add(
        make_candidate("https://example.com")
    )

    assert result is True
    assert frontier.get_stats()["pending"] == 1


def test_duplicate_detection():
    frontier = URLFrontier()

    assert frontier.add(
        make_candidate("https://example.com/page#one")
    )

    assert not frontier.add(
        make_candidate("https://example.com/page#two")
    )

    assert frontier.get_stats()["pending"] == 1


def test_bfs_selects_shallowest():
    frontier = URLFrontier()

    frontier.add(
        make_candidate("https://example.com/deep", depth=3, order=1)
    )

    frontier.add(
        make_candidate("https://example.com/shallow", depth=1, order=2)
    )

    result = frontier.claim(TraversalStrategy.BFS)

    assert result.depth == 1


def test_dfs_selects_latest_discovery():
    frontier = URLFrontier()

    frontier.add(
        make_candidate("https://example.com/first", order=1)
    )

    frontier.add(
        make_candidate("https://example.com/last", order=2)
    )

    result = frontier.claim(TraversalStrategy.DFS)

    assert result.url == "https://example.com/last"


def test_best_first_selects_highest_priority():
    frontier = URLFrontier()

    frontier.add(
        make_candidate("https://example.com/low", priority=0.2)
    )

    frontier.add(
        make_candidate("https://example.com/high", priority=0.9)
    )

    result = frontier.claim(TraversalStrategy.BEST_FIRST)

    assert result.priority_score == 0.9


def test_complete_candidate():
    frontier = URLFrontier()

    frontier.add(make_candidate("https://example.com"))

    candidate = frontier.claim(TraversalStrategy.BFS)

    assert frontier.complete(candidate.url)

    stats = frontier.get_stats()

    assert stats["pending"] == 0
    assert stats["claimed"] == 0
    assert stats["visited"] == 1


def test_release_candidate():
    frontier = URLFrontier()

    frontier.add(make_candidate("https://example.com"))

    candidate = frontier.claim(TraversalStrategy.BFS)

    assert frontier.release(candidate.url)

    assert frontier.get_stats()["pending"] == 1
    assert frontier.get_stats()["claimed"] == 0


def test_failed_candidate_cannot_be_added_again():
    frontier = URLFrontier()

    frontier.add(make_candidate("https://example.com"))

    candidate = frontier.claim(TraversalStrategy.BFS)

    assert frontier.fail(candidate.url)

    assert not frontier.add(
        make_candidate("https://example.com")
    )


def test_frontier_capacity():
    frontier = URLFrontier(max_pending=1)

    assert frontier.add(
        make_candidate("https://example.com/one")
    )

    assert not frontier.add(
        make_candidate("https://example.com/two")
    )


def test_empty_frontier():
    frontier = URLFrontier()

    assert frontier.claim(TraversalStrategy.BFS) is None


def test_claimed_url_cannot_be_claimed_twice():
    frontier = URLFrontier()

    frontier.add(make_candidate("https://example.com"))

    first = frontier.claim(TraversalStrategy.BFS)
    second = frontier.claim(TraversalStrategy.DFS)

    assert first is not None
    assert second is None

def test_priority_update_invalidates_old_heap_entry():
    frontier = URLFrontier()

    first = URLCandidate(
        url="https://example.com/first",
        discovery_order=1,
        priority_score=0.9,
    )

    second = URLCandidate(
        url="https://example.com/second",
        discovery_order=2,
        priority_score=0.5,
    )

    assert frontier.add(first)
    assert frontier.add(second)

    # Reduce the first URL's priority.
    assert frontier.update_priority(
        "https://example.com/first",
        0.1,
    )

    # The second URL should now win.
    result = frontier.claim(
        TraversalStrategy.BEST_FIRST
    )

    assert result is not None
    assert result.url == "https://example.com/second"
