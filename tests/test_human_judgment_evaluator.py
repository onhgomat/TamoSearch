
import pytest

from benchmark.human_judgment_evaluator import (
    HumanJudgmentBenchmarkEvaluator,
)


@pytest.fixture
def evaluator():
    return HumanJudgmentBenchmarkEvaluator(top_k=3)


def test_evaluates_fully_reviewed_query(evaluator):
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Python memory management",
                        "candidates": [
                            {"url": "https://example.com/a"},
                            {"url": "https://example.com/b"},
                            {"url": "https://example.com/c"},
                        ],
                    }
                ],
            }
        ]
    }

    judgments = {
        "queries": {
            "programming::Python memory management": {
                "documents": {
                    "https://example.com/a": {"relevance_grade": 3},
                    "https://example.com/b": {"relevance_grade": 0},
                    "https://example.com/c": {"relevance_grade": 2},
                }
            }
        }
    }

    report = evaluator.evaluate(candidates, judgments)

    assert report["valid"] is True
    assert report["summary"]["evaluated_queries"] == 1
    assert report["queries"][0]["status"] == "fully_reviewed"
    assert report["queries"][0]["metrics"] is not None
    assert report["queries"][0]["metrics"]["precision_at_k"] == pytest.approx(
        2 / 3
    )


def test_excludes_partially_reviewed_query_from_averages(evaluator):
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Python",
                        "candidates": [
                            {"url": "https://example.com/a"},
                            {"url": "https://example.com/b"},
                        ],
                    }
                ],
            }
        ]
    }

    judgments = {
        "queries": {
            "programming::Python": {
                "documents": {
                    "https://example.com/a": {"relevance_grade": 3}
                }
            }
        }
    }

    report = evaluator.evaluate(candidates, judgments)

    assert report["summary"]["evaluated_queries"] == 0
    assert report["summary"]["partially_reviewed_queries"] == 1
    assert report["queries"][0]["status"] == "partially_reviewed"
    assert report["queries"][0]["metrics"] is None
    assert (
        report["summary"]["metric_averages"]["precision_at_k"] is None
    )


def test_identifies_query_without_candidates(evaluator):
    candidates = {
        "categories": [
            {
                "category": "mathematics",
                "queries": [
                    {
                        "query": "Eigenvalues",
                        "candidates": [],
                    }
                ],
            }
        ]
    }

    judgments = {"queries": {}}

    report = evaluator.evaluate(candidates, judgments)

    assert report["queries"][0]["status"] == "no_candidates"
    assert report["summary"]["no_candidate_queries"] == 1
    assert report["summary"]["evaluated_queries"] == 0


def test_preserves_unknown_judgment_url_as_stale(evaluator):
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Python",
                        "candidates": [
                            {"url": "https://example.com/a"},
                        ],
                    }
                ],
            }
        ]
    }

    judgments = {
        "queries": {
            "programming::Python": {
                "documents": {
                    "https://unknown.com/page": {
                        "relevance_grade": 2,
                    }
                }
            }
        }
    }

    report = evaluator.evaluate(candidates, judgments)

    assert report["valid"] is True
    assert report["summary"]["stale_judgments_excluded"] == 1
    assert report["summary"]["evaluated_queries"] == 0
    assert report["queries"][0]["status"] == "unreviewed"
    assert report["queries"][0]["stale_judgment_count"] == 1
    assert any(
        "stale judgment" in warning
        for warning in report["warnings"]
    )


def test_detects_invalid_relevance_grade(evaluator):
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Python",
                        "candidates": [
                            {"url": "https://example.com/a"},
                        ],
                    }
                ],
            }
        ]
    }

    judgments = {
        "queries": {
            "programming::Python": {
                "documents": {
                    "https://example.com/a": {
                        "relevance_grade": 5,
                    }
                }
            }
        }
    }

    report = evaluator.evaluate(candidates, judgments)

    assert report["valid"] is False
    assert any(
        "invalid relevance grade" in error
        for error in report["errors"]
    )


def test_rejects_duplicate_candidate_urls(evaluator):
    candidates = {
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Python",
                        "candidates": [
                            {"url": "https://example.com/a"},
                            {"url": "https://example.com/a"},
                        ],
                    }
                ],
            }
        ]
    }

    with pytest.raises(ValueError, match="Duplicate candidate URL"):
        evaluator.evaluate(candidates, {"queries": {}})


def test_rejects_invalid_top_k():
    with pytest.raises(ValueError):
        HumanJudgmentBenchmarkEvaluator(top_k=0)
