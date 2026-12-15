
import pytest

from crawler.hatc.algorithms.adaptive_scheduler import (
    AdaptiveScheduler,
)
from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


def create_frontier(number_of_urls=6):
    frontier = URLFrontier()

    for i in range(number_of_urls):
        frontier.add(
            URLCandidate(
                url=f"https://example.com/page-{i}",
                depth=1,
                discovery_order=i + 1,
                priority_score=0.5,
            )
        )

    return frontier


def test_scheduler_explores_all_strategies_initially():

    frontier = create_frontier()
    scheduler = AdaptiveScheduler()

    selected_strategies = []

    for _ in range(3):
        result = scheduler.select_next(frontier)

        assert result is not None

        candidate, strategy = result
        selected_strategies.append(strategy)

    assert selected_strategies == [
        TraversalStrategy.BFS,
        TraversalStrategy.DFS,
        TraversalStrategy.BEST_FIRST,
    ]


def test_scheduler_prefers_highest_reward_strategy():

    frontier = create_frontier()
    scheduler = AdaptiveScheduler(
        exploration_interval=100,
    )

    # Initial exploration.
    for _ in range(3):
        scheduler.select_next(frontier)

    scheduler.record_outcome(
        strategy=TraversalStrategy.BFS,
        pages_processed=10,
        relevant_pages=1,
        links_discovered=2,
    )

    scheduler.record_outcome(
        strategy=TraversalStrategy.DFS,
        pages_processed=10,
        relevant_pages=9,
        links_discovered=18,
    )

    scheduler.record_outcome(
        strategy=TraversalStrategy.BEST_FIRST,
        pages_processed=10,
        relevant_pages=3,
        links_discovered=5,
    )

    result = scheduler.select_next(frontier)

    assert result is not None

    candidate, strategy = result

    assert strategy == TraversalStrategy.DFS


def test_scheduler_calculates_reward():

    scheduler = AdaptiveScheduler()

    reward = scheduler.record_outcome(
        strategy=TraversalStrategy.BFS,
        pages_processed=10,
        relevant_pages=5,
        links_discovered=10,
    )

    expected_reward = (
        0.7 * 0.5
        + 0.3 * 0.5
    )

    assert reward == pytest.approx(expected_reward)


def test_scheduler_updates_reward_using_ewma():

    scheduler = AdaptiveScheduler(
        reward_alpha=0.5,
    )

    first_reward = scheduler.record_outcome(
        strategy=TraversalStrategy.BFS,
        pages_processed=10,
        relevant_pages=10,
        links_discovered=20,
    )

    second_reward = scheduler.record_outcome(
        strategy=TraversalStrategy.BFS,
        pages_processed=10,
        relevant_pages=0,
        links_discovered=0,
    )

    assert first_reward == pytest.approx(1.0)
    assert second_reward == pytest.approx(0.5)


def test_scheduler_returns_none_for_empty_frontier():

    scheduler = AdaptiveScheduler()
    frontier = URLFrontier()

    result = scheduler.select_next(frontier)

    assert result is None


def test_scheduler_rejects_invalid_reward_input():

    scheduler = AdaptiveScheduler()

    with pytest.raises(ValueError):
        scheduler.record_outcome(
            strategy=TraversalStrategy.BFS,
            pages_processed=0,
            relevant_pages=0,
            links_discovered=0,
        )


def test_scheduler_rejects_invalid_exploration_interval():

    with pytest.raises(ValueError):
        AdaptiveScheduler(exploration_interval=0)
