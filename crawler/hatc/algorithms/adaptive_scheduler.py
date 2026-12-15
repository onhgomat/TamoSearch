

from crawler.hatc.algorithms.best_first import BestFirstAlgorithm
from crawler.hatc.algorithms.bfs import BFSAlgorithm
from crawler.hatc.algorithms.dfs import DFSAlgorithm
from crawler.hatc.core.frontier import (
    TraversalStrategy,
    URLFrontier,
)
from crawler.hatc.core.models import URLCandidate


class AdaptiveScheduler:
    """
    Adaptive scheduler for the HATC crawler.

    Initially explores BFS, DFS and Best-First.
    Then selects strategies using observed crawling rewards.

    Periodically explores less-used strategies to maintain
    a balance between exploration and exploitation.
    """

    def __init__(
        self,
        max_depth: int = 10,
        reward_alpha: float = 0.3,
        exploration_interval: int = 5,
        max_links_reference: int = 20,
    ):

        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")

        if not 0 < reward_alpha <= 1:
            raise ValueError(
                "reward_alpha must be greater than 0 and at most 1"
            )

        if exploration_interval <= 0:
            raise ValueError(
                "exploration_interval must be positive"
            )

        if max_links_reference <= 0:
            raise ValueError(
                "max_links_reference must be positive"
            )

        self.strategies = {
            TraversalStrategy.BFS: BFSAlgorithm(max_depth),
            TraversalStrategy.DFS: DFSAlgorithm(max_depth),
            TraversalStrategy.BEST_FIRST: BestFirstAlgorithm(
                max_depth
            ),
        }

        self._strategy_order = [
            TraversalStrategy.BFS,
            TraversalStrategy.DFS,
            TraversalStrategy.BEST_FIRST,
        ]

        self.reward_alpha = reward_alpha
        self.exploration_interval = exploration_interval
        self.max_links_reference = max_links_reference

        self._selection_counts = {
            strategy: 0
            for strategy in self._strategy_order
        }

        self._rewards = {
            strategy: None
            for strategy in self._strategy_order
        }

        self._decision_count = 0

    def _select_strategy(self) -> TraversalStrategy:
        """
        Select a strategy using initial exploration,
        periodic exploration and reward-based exploitation.
        """

        # Phase 1: Try every strategy at least once.
        untested = [
            strategy
            for strategy in self._strategy_order
            if self._selection_counts[strategy] == 0
        ]

        if untested:
            return untested[0]

        # Phase 2: Periodically explore the least-used strategy.
        if (
            (self._decision_count + 1)
            % self.exploration_interval == 0
        ):
            return min(
                self._strategy_order,
                key=lambda strategy: (
                    self._selection_counts[strategy],
                    self._strategy_order.index(strategy),
                ),
            )

        # Phase 3: Exploit the strategy with the highest reward.
        return max(
            self._strategy_order,
            key=lambda strategy: (
                self._rewards[strategy]
                if self._rewards[strategy] is not None
                else 0.0
            ),
        )

    def select_next(
        self,
        frontier: URLFrontier,
    ) -> tuple[URLCandidate, TraversalStrategy] | None:
        """
        Select the next candidate and identify its strategy.

        Returns:
            (URLCandidate, TraversalStrategy), or None
            when no candidate remains.
        """

        strategy = self._select_strategy()

        algorithm = self.strategies[strategy]

        candidate = algorithm.select_next(frontier)

        if candidate is None:
            return None

        self._selection_counts[strategy] += 1
        self._decision_count += 1

        return candidate, strategy

    def record_outcome(
        self,
        strategy: TraversalStrategy,
        pages_processed: int,
        relevant_pages: int,
        links_discovered: int,
    ) -> float:
        """
        Record crawling performance for a strategy.

        Reward calculation:
        70% relevance yield
        30% normalized link discovery yield

        Returns the calculated reward.
        """

        if strategy not in self.strategies:
            raise ValueError("Unsupported traversal strategy")

        if pages_processed <= 0:
            raise ValueError(
                "pages_processed must be positive"
            )

        if not 0 <= relevant_pages <= pages_processed:
            raise ValueError(
                "relevant_pages must be between 0 and pages_processed"
            )

        if links_discovered < 0:
            raise ValueError(
                "links_discovered cannot be negative"
            )

        relevance_yield = (
            relevant_pages / pages_processed
        )

        discovery_yield = min(
            links_discovered / self.max_links_reference,
            1.0,
        )

        reward = (
            0.7 * relevance_yield
            + 0.3 * discovery_yield
        )

        previous_reward = self._rewards[strategy]

        if previous_reward is None:
            updated_reward = reward
        else:
            updated_reward = (
                self.reward_alpha * reward
                + (1 - self.reward_alpha) * previous_reward
            )

        self._rewards[strategy] = updated_reward

        return updated_reward

    def get_stats(self) -> dict:
        """Return scheduler performance statistics."""

        return {
            "decisions": self._decision_count,
            "selection_counts": {
                strategy.value: self._selection_counts[strategy]
                for strategy in self._strategy_order
            },
            "rewards": {
                strategy.value: self._rewards[strategy]
                for strategy in self._strategy_order
            },
        }
