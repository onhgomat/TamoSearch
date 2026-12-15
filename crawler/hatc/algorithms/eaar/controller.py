
import math
from dataclasses import dataclass

from crawler.hatc.algorithms.eaar.coverage import CoverageReport


@dataclass(frozen=True, slots=True)
class RetrievalDecision:
    """Decision produced by the adaptive retrieval controller."""

    should_retrieve: bool
    reason: str
    current_coverage: float
    evidence_deficit: float
    missing_aspects: tuple[str, ...]
    follow_up_queries: tuple[str, ...]
    current_round: int


class AdaptiveRetrievalController:
    """
    Decides whether additional retrieval is required.

    The controller uses:
    - Current evidence coverage.
    - Missing query aspects.
    - A configurable coverage target.
    - A maximum number of additional retrieval rounds.

    It produces follow-up queries but does not fetch documents itself.
    """

    def __init__(
        self,
        target_coverage: float = 0.85,
        max_rounds: int = 3,
    ):
        if (
            isinstance(target_coverage, bool)
            or not isinstance(target_coverage, (int, float))
            or not math.isfinite(target_coverage)
            or not 0.0 <= target_coverage <= 1.0
        ):
            raise ValueError(
                "target_coverage must be a finite number between 0 and 1"
            )

        if (
            isinstance(max_rounds, bool)
            or not isinstance(max_rounds, int)
            or max_rounds < 0
        ):
            raise ValueError(
                "max_rounds must be a non-negative integer"
            )

        self.target_coverage = float(target_coverage)
        self.max_rounds = max_rounds

    @staticmethod
    def _build_follow_up_queries(
        report: CoverageReport,
    ) -> tuple[str, ...]:
        """Build targeted queries from uncovered aspect terms."""

        queries = []

        for aspect in report.aspect_results:
            if not aspect.missing_terms:
                continue

            query = " ".join(aspect.missing_terms)

            if query and query not in queries:
                queries.append(query)

        return tuple(queries)

    def decide(
        self,
        report: CoverageReport,
        current_round: int = 0,
    ) -> RetrievalDecision:
        """
        Decide whether another retrieval round should be performed.

        current_round is the number of additional rounds already completed.
        The initial retrieval is not counted as an additional round.
        """

        if not isinstance(report, CoverageReport):
            raise TypeError("report must be a CoverageReport")

        if (
            isinstance(current_round, bool)
            or not isinstance(current_round, int)
            or current_round < 0
        ):
            raise ValueError(
                "current_round must be a non-negative integer"
            )

        if (
            not math.isfinite(report.overall_coverage)
            or not 0.0 <= report.overall_coverage <= 1.0
        ):
            raise ValueError("report contains invalid overall coverage")

        if (
            not math.isfinite(report.evidence_deficit)
            or not 0.0 <= report.evidence_deficit <= 1.0
        ):
            raise ValueError("report contains an invalid evidence deficit")

        missing_aspects = report.missing_aspects

        follow_up_queries = self._build_follow_up_queries(report)

        if report.overall_coverage >= self.target_coverage:
            should_retrieve = False
            reason = "target_coverage_reached"

        elif current_round >= self.max_rounds:
            should_retrieve = False
            reason = "maximum_rounds_reached"

        elif not follow_up_queries:
            should_retrieve = False
            reason = "no_retrievable_missing_terms"

        else:
            should_retrieve = True
            reason = "evidence_gaps_detected"

        return RetrievalDecision(
            should_retrieve=should_retrieve,
            reason=reason,
            current_coverage=report.overall_coverage,
            evidence_deficit=report.evidence_deficit,
            missing_aspects=missing_aspects,
            follow_up_queries=(
                follow_up_queries if should_retrieve else ()
            ),
            current_round=current_round,
        )
