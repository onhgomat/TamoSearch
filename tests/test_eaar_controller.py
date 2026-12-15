
import pytest

from crawler.hatc.algorithms.eaar.controller import (
    AdaptiveRetrievalController,
)
from crawler.hatc.algorithms.eaar.coverage import (
    AspectCoverage,
    CoverageReport,
)


@pytest.fixture
def controller():
    return AdaptiveRetrievalController(
        target_coverage=0.85,
        max_rounds=3,
    )


def make_report(
    coverage=0.5,
    deficit=0.5,
    missing_terms=("security",),
):
    return CoverageReport(
        aspect_results=(
            AspectCoverage(
                aspect_name="security",
                matched_terms=(),
                missing_terms=missing_terms,
                supporting_document_indices=(),
                coverage_score=0.0,
            ),
            AspectCoverage(
                aspect_name="performance",
                matched_terms=("performance",),
                missing_terms=(),
                supporting_document_indices=(0,),
                coverage_score=1.0,
            ),
        ),
        overall_coverage=coverage,
        evidence_deficit=deficit,
    )


def test_requests_more_retrieval_for_missing_evidence(controller):
    decision = controller.decide(make_report())

    assert decision.should_retrieve is True
    assert decision.reason == "evidence_gaps_detected"


def test_generates_follow_up_queries(controller):
    decision = controller.decide(make_report())

    assert decision.follow_up_queries == ("security",)


def test_stops_when_target_coverage_is_reached(controller):
    report = make_report(
        coverage=0.90,
        deficit=0.10,
    )

    decision = controller.decide(report)

    assert decision.should_retrieve is False
    assert decision.reason == "target_coverage_reached"
    assert decision.follow_up_queries == ()


def test_stops_when_maximum_rounds_are_reached(controller):
    decision = controller.decide(
        make_report(),
        current_round=3,
    )

    assert decision.should_retrieve is False
    assert decision.reason == "maximum_rounds_reached"


def test_allows_retrieval_before_maximum_round(controller):
    decision = controller.decide(
        make_report(),
        current_round=2,
    )

    assert decision.should_retrieve is True


def test_zero_maximum_rounds_disables_additional_retrieval():
    controller = AdaptiveRetrievalController(max_rounds=0)

    decision = controller.decide(make_report())

    assert decision.should_retrieve is False
    assert decision.reason == "maximum_rounds_reached"


def test_extracts_multiple_missing_aspects(controller):
    report = CoverageReport(
        aspect_results=(
            AspectCoverage(
                aspect_name="security",
                matched_terms=(),
                missing_terms=("security", "privacy"),
                supporting_document_indices=(),
                coverage_score=0.0,
            ),
            AspectCoverage(
                aspect_name="cost",
                matched_terms=(),
                missing_terms=("pricing",),
                supporting_document_indices=(),
                coverage_score=0.0,
            ),
        ),
        overall_coverage=0.0,
        evidence_deficit=1.0,
    )

    decision = controller.decide(report)

    assert decision.follow_up_queries == (
        "security privacy",
        "pricing",
    )


def test_does_not_duplicate_follow_up_queries(controller):
    report = CoverageReport(
        aspect_results=(
            AspectCoverage(
                aspect_name="security",
                matched_terms=(),
                missing_terms=("security",),
                supporting_document_indices=(),
                coverage_score=0.0,
            ),
            AspectCoverage(
                aspect_name="privacy",
                matched_terms=(),
                missing_terms=("security",),
                supporting_document_indices=(),
                coverage_score=0.0,
            ),
        ),
        overall_coverage=0.0,
        evidence_deficit=1.0,
    )

    decision = controller.decide(report)

    assert decision.follow_up_queries == ("security",)


def test_rejects_invalid_report(controller):
    with pytest.raises(TypeError):
        controller.decide("invalid")


@pytest.mark.parametrize(
    "coverage",
    [-0.1, 1.1, float("nan"), float("inf")],
)
def test_rejects_invalid_target_coverage(coverage):
    with pytest.raises(ValueError):
        AdaptiveRetrievalController(target_coverage=coverage)


@pytest.mark.parametrize("rounds", [-1, 1.5, True])
def test_rejects_invalid_max_rounds(rounds):
    with pytest.raises(ValueError):
        AdaptiveRetrievalController(max_rounds=rounds)


@pytest.mark.parametrize("round_number", [-1, 1.5, True])
def test_rejects_invalid_current_round(controller, round_number):
    with pytest.raises(ValueError):
        controller.decide(
            make_report(),
            current_round=round_number,
        )


def test_rejects_invalid_report_coverage(controller):
    report = make_report(
        coverage=1.5,
        deficit=-0.5,
    )

    with pytest.raises(ValueError):
        controller.decide(report)


def test_rejects_invalid_report_deficit(controller):
    report = make_report(
        coverage=0.5,
        deficit=1.5,
    )

    with pytest.raises(ValueError):
        controller.decide(report)


def test_decision_preserves_current_round(controller):
    decision = controller.decide(
        make_report(),
        current_round=2,
    )

    assert decision.current_round == 2


def test_decision_reports_missing_aspects(controller):
    decision = controller.decide(make_report())

    assert decision.missing_aspects == ("security",)
