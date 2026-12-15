
import pytest

from crawler.hatc.algorithms.retrieval.metrics import (
    EvaluationMetrics,
    RetrievalEvaluator,
)


@pytest.fixture
def evaluator():
    return RetrievalEvaluator()


@pytest.fixture
def judgments():
    return {
        "document_a": 3,
        "document_b": 2,
        "document_c": 0,
        "document_d": 1,
    }


def test_precision_at_k(evaluator, judgments):
    ranked = ["document_c", "document_a", "document_b"]

    assert evaluator.precision_at_k(
        ranked, judgments, 3
    ) == pytest.approx(2 / 3)


def test_recall_at_k(evaluator, judgments):
    ranked = ["document_c", "document_a", "document_b"]

    assert evaluator.recall_at_k(
        ranked, judgments, 3
    ) == pytest.approx(2 / 3)


def test_f1_at_k(evaluator, judgments):
    ranked = ["document_c", "document_a", "document_b"]

    assert evaluator.f1_at_k(
        ranked, judgments, 3
    ) == pytest.approx(2 / 3)


def test_reciprocal_rank(evaluator, judgments):
    ranked = ["document_c", "document_a", "document_b"]

    assert evaluator.mean_reciprocal_rank(
        ranked, judgments
    ) == pytest.approx(0.5)


def test_ndcg_at_k(evaluator, judgments):
    ranked = [
        "document_a",
        "document_b",
        "document_d",
        "document_c",
    ]

    assert evaluator.ndcg_at_k(
        ranked, judgments, 4
    ) == pytest.approx(1.0)


def test_ndcg_penalizes_poor_ranking(evaluator, judgments):
    ideal = [
        "document_a",
        "document_b",
        "document_d",
        "document_c",
    ]

    poor = [
        "document_c",
        "document_d",
        "document_b",
        "document_a",
    ]

    ideal_score = evaluator.ndcg_at_k(
        ideal, judgments, 4
    )

    poor_score = evaluator.ndcg_at_k(
        poor, judgments, 4
    )

    assert ideal_score == pytest.approx(1.0)
    assert poor_score < ideal_score


def test_evaluate_returns_all_metrics(evaluator, judgments):
    ranked = [
        "document_a",
        "document_b",
        "document_c",
    ]

    result = evaluator.evaluate(
        ranked, judgments, 3
    )

    assert isinstance(result, EvaluationMetrics)
    assert result.precision_at_k == pytest.approx(2 / 3)
    assert result.recall_at_k == pytest.approx(2 / 3)
    assert result.f1_at_k == pytest.approx(2 / 3)
    assert result.reciprocal_rank == pytest.approx(1.0)
    assert result.ndcg_at_k == pytest.approx(
        0.9467676761267002
    )


def test_empty_ranked_results(evaluator, judgments):
    assert evaluator.precision_at_k([], judgments, 5) == 0.0
    assert evaluator.recall_at_k([], judgments, 5) == 0.0
    assert evaluator.f1_at_k([], judgments, 5) == 0.0
    assert evaluator.mean_reciprocal_rank([], judgments) == 0.0
    assert evaluator.ndcg_at_k([], judgments, 5) == 0.0


def test_no_relevant_documents(evaluator):
    judgments = {
        "document_a": 0,
        "document_b": 0,
    }

    ranked = ["document_a", "document_b"]

    assert evaluator.precision_at_k(ranked, judgments, 2) == 0.0
    assert evaluator.recall_at_k(ranked, judgments, 2) == 0.0
    assert evaluator.f1_at_k(ranked, judgments, 2) == 0.0
    assert evaluator.mean_reciprocal_rank(ranked, judgments) == 0.0
    assert evaluator.ndcg_at_k(ranked, judgments, 2) == 0.0


def test_custom_relevance_threshold(judgments):
    evaluator = RetrievalEvaluator(relevance_threshold=2)

    ranked = [
        "document_a",
        "document_b",
        "document_d",
    ]

    assert evaluator.precision_at_k(
        ranked, judgments, 3
    ) == pytest.approx(2 / 3)


def test_duplicate_ranked_ids_are_counted_once(evaluator, judgments):
    ranked = [
        "document_a",
        "document_a",
        "document_b",
    ]

    assert evaluator.precision_at_k(
        ranked, judgments, 3
    ) == pytest.approx(2 / 3)


@pytest.mark.parametrize(
    "top_k",
    [0, -1, True, 1.5, "5"],
)
def test_invalid_top_k_is_rejected(
    evaluator, judgments, top_k
):
    with pytest.raises((TypeError, ValueError)):
        evaluator.precision_at_k(
            ["document_a"], judgments, top_k
        )


@pytest.mark.parametrize(
    "ranked",
    [
        "document_a",
        b"document_a",
        [123],
        [""],
        ["   "],
    ],
)
def test_invalid_ranked_document_ids_are_rejected(
    evaluator, judgments, ranked
):
    with pytest.raises((TypeError, ValueError)):
        evaluator.precision_at_k(
            ranked, judgments, 1
        )


def test_invalid_judgments_type_is_rejected(evaluator):
    with pytest.raises(TypeError):
        evaluator.precision_at_k(
            ["document_a"], [], 1
        )


@pytest.mark.parametrize(
    "relevance",
    [
        -1,
        float("inf"),
        float("-inf"),
        float("nan"),
        True,
    ],
)
def test_invalid_relevance_values_are_rejected(
    evaluator, relevance
):
    with pytest.raises((TypeError, ValueError)):
        evaluator.precision_at_k(
            ["document_a"],
            {"document_a": relevance},
            1,
        )


def test_invalid_relevance_threshold_is_rejected():
    with pytest.raises(ValueError):
        RetrievalEvaluator(relevance_threshold=-1)

    with pytest.raises(ValueError):
        RetrievalEvaluator(
            relevance_threshold=float("nan")
        )

    with pytest.raises(TypeError):
        RetrievalEvaluator(
            relevance_threshold=True
        )
