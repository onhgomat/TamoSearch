
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from crawler.hatc.algorithms.retrieval.benchmark import (
    BenchmarkReport,
    QueryBenchmark,
    RetrievalBenchmark,
)
from crawler.hatc.algorithms.retrieval.engine import (
    TamoSearchEngine,
)
from crawler.hatc.algorithms.retrieval.metrics import (
    RetrievalEvaluator,
)


def make_engine(search_side_effect=None):
    """Create a lightweight engine without a database or index."""

    engine = object.__new__(TamoSearchEngine)
    engine.search = Mock(
        side_effect=search_side_effect or []
    )
    return engine


def make_search_response(document_ids):
    """Create a mock search response with normalized document IDs."""

    results = tuple(
        SimpleNamespace(
            page=SimpleNamespace(normalized_url=document_id)
        )
        for document_id in document_ids
    )

    return SimpleNamespace(results=results)


def test_benchmark_evaluates_multiple_queries():
    engine = make_engine(
        [
            make_search_response(["doc_a", "doc_b"]),
            make_search_response(["doc_c", "doc_d"]),
        ]
    )

    dataset = {
        "first query": {
            "doc_a": 1,
            "doc_b": 0,
        },
        "second query": {
            "doc_c": 1,
            "doc_d": 0,
        },
    }

    benchmark = RetrievalBenchmark(engine, top_k=2)
    report = benchmark.run(dataset)

    assert isinstance(report, BenchmarkReport)
    assert report.query_count == 2
    assert len(report.query_results) == 2

    assert report.mean_precision_at_k == pytest.approx(0.5)
    assert report.mean_recall_at_k == pytest.approx(1.0)
    assert report.mean_f1_at_k == pytest.approx(2 / 3)
    assert report.mean_reciprocal_rank == pytest.approx(1.0)

    assert engine.search.call_count == 2


def test_benchmark_returns_individual_query_results():
    engine = make_engine(
        [
            make_search_response(["doc_a", "doc_b"]),
        ]
    )

    dataset = {
        "sample query": {
            "doc_a": 1,
            "doc_b": 0,
        }
    }

    report = RetrievalBenchmark(engine, top_k=2).run(dataset)

    result = report.query_results[0]

    assert isinstance(result, QueryBenchmark)
    assert result.query == "sample query"
    assert result.retrieved_documents == 2
    assert result.metrics.precision_at_k == pytest.approx(0.5)
    assert result.metrics.recall_at_k == pytest.approx(1.0)


def test_benchmark_calculates_macro_averages():
    engine = make_engine(
        [
            make_search_response(["doc_a"]),
            make_search_response(["doc_b"]),
        ]
    )

    dataset = {
        "query one": {
            "doc_a": 1,
        },
        "query two": {
            "doc_b": 0,
            "doc_c": 1,
        },
    }

    report = RetrievalBenchmark(engine, top_k=1).run(dataset)

    assert report.mean_precision_at_k == pytest.approx(0.5)
    assert report.mean_recall_at_k == pytest.approx(0.5)
    assert report.mean_f1_at_k == pytest.approx(0.5)
    assert report.mean_reciprocal_rank == pytest.approx(0.5)


def test_benchmark_handles_empty_search_results():
    engine = make_engine(
        [
            make_search_response([]),
        ]
    )

    dataset = {
        "unmatched query": {
            "doc_a": 1,
            "doc_b": 0,
        }
    }

    report = RetrievalBenchmark(engine).run(dataset)

    assert report.query_count == 1
    assert report.query_results[0].retrieved_documents == 0
    assert report.mean_precision_at_k == 0.0
    assert report.mean_recall_at_k == 0.0
    assert report.mean_f1_at_k == 0.0
    assert report.mean_reciprocal_rank == 0.0
    assert report.mean_ndcg_at_k == 0.0


def test_benchmark_uses_configured_top_k():
    engine = make_engine(
        [
            make_search_response(["doc_a"]),
        ]
    )

    dataset = {
        "sample query": {
            "doc_a": 1,
        }
    }

    RetrievalBenchmark(engine, top_k=5).run(dataset)

    engine.search.assert_called_once_with(
        "sample query",
        top_k=5,
    )


def test_benchmark_uses_custom_evaluator():
    engine = make_engine(
        [
            make_search_response(["doc_a", "doc_b"]),
        ]
    )

    evaluator = RetrievalEvaluator(relevance_threshold=2)

    dataset = {
        "sample query": {
            "doc_a": 1,
            "doc_b": 3,
        }
    }

    report = RetrievalBenchmark(
        engine,
        evaluator=evaluator,
        top_k=2,
    ).run(dataset)

    assert report.mean_precision_at_k == pytest.approx(0.5)


def test_empty_dataset_is_rejected():
    engine = make_engine()

    benchmark = RetrievalBenchmark(engine)

    with pytest.raises(ValueError):
        benchmark.run({})


def test_invalid_dataset_type_is_rejected():
    engine = make_engine()

    benchmark = RetrievalBenchmark(engine)

    with pytest.raises(TypeError):
        benchmark.run([])


@pytest.mark.parametrize(
    "query",
    ["", "   ", 123, None],
)
def test_invalid_queries_are_rejected(query):
    engine = make_engine()

    benchmark = RetrievalBenchmark(engine)

    with pytest.raises(ValueError):
        benchmark.run({query: {"doc_a": 1}})


def test_invalid_judgment_mapping_is_rejected():
    engine = make_engine()

    benchmark = RetrievalBenchmark(engine)

    with pytest.raises(TypeError):
        benchmark.run({"sample query": [("doc_a", 1)]})


@pytest.mark.parametrize(
    "top_k",
    [0, -1, True, 1.5, "5"],
)
def test_invalid_top_k_is_rejected(top_k):
    engine = make_engine()

    with pytest.raises(ValueError):
        RetrievalBenchmark(engine, top_k=top_k)


def test_invalid_engine_is_rejected():
    with pytest.raises(TypeError):
        RetrievalBenchmark(object())


def test_invalid_evaluator_is_rejected():
    engine = make_engine()

    with pytest.raises(TypeError):
        RetrievalBenchmark(engine, evaluator=object())
