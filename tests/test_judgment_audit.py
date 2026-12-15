
import pytest

from benchmark.judgment_audit import BenchmarkJudgmentAudit


def make_data():
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Java memory management",
                        "candidates": [
                            {"url": "https://example.com/1"},
                            {"url": "https://example.com/2"},
                            {"url": "https://example.com/3"},
                        ],
                    }
                ],
            }
        ]
    }

    judgments = {
        "queries": {
            "programming::Java memory management": {
                "documents": {
                    "https://example.com/1": {
                        "relevance_grade": 3
                    },
                    "https://example.com/2": {
                        "relevance_grade": 0
                    },
                }
            }
        }
    }

    return candidates, judgments


def test_audit_calculates_review_coverage():
    candidates, judgments = make_data()

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    summary = report["summary"]

    assert report["valid"] is True
    assert summary["total_candidates"] == 3
    assert summary["total_judged"] == 2
    assert summary["total_relevant"] == 1
    assert summary["overall_coverage"] == pytest.approx(2 / 3)


def test_audit_identifies_partially_reviewed_query():
    candidates, judgments = make_data()

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    assert report["queries"][0]["status"] == "partially_reviewed"


def test_audit_identifies_fully_reviewed_query():
    candidates, judgments = make_data()

    judgments["queries"][
        "programming::Java memory management"
    ]["documents"]["https://example.com/3"] = {
        "relevance_grade": 1
    }

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    assert report["queries"][0]["status"] == "fully_reviewed"
    assert report["summary"]["overall_coverage"] == 1.0


def test_audit_detects_invalid_relevance_grade():
    candidates, judgments = make_data()

    judgments["queries"][
        "programming::Java memory management"
    ]["documents"]["https://example.com/1"]["relevance_grade"] = 5

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    assert report["valid"] is False
    assert any("invalid relevance grade" in error for error in report["errors"])


def test_audit_detects_unknown_document_url():
    candidates, judgments = make_data()

    judgments["queries"][
        "programming::Java memory management"
    ]["documents"]["https://unknown.com/"] = {
        "relevance_grade": 2
    }

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    assert report["valid"] is False
    assert any("unknown candidate URL" in error for error in report["errors"])


def test_audit_does_not_count_unjudged_documents_as_irrelevant():
    candidates, judgments = make_data()

    report = BenchmarkJudgmentAudit(
        candidates,
        judgments,
    ).audit()

    assert report["summary"]["total_judged"] == 2
    assert report["summary"]["total_candidates"] == 3
    assert report["summary"]["total_relevant"] == 1


def test_audit_rejects_duplicate_candidate_queries():
    candidates, judgments = make_data()

    candidates["categories"][0]["queries"].append(
        candidates["categories"][0]["queries"][0]
    )

    with pytest.raises(ValueError, match="Duplicate candidate query"):
        BenchmarkJudgmentAudit(candidates, judgments).audit()
