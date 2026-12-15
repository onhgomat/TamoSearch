
from unittest.mock import Mock

import pytest

from crawler.hatc.algorithms.retrieval.engine import (
    SearchResponse,
    TamoSearchEngine,
)
from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.algorithms.retrieval.page_indexer import (
    PageStorageIndexer,
)
from crawler.hatc.storage.document import CrawledPage


@pytest.fixture
def pages():
    return [
        CrawledPage(
            url="https://example.com/python",
            title="Python programming tutorial",
            content="Learn Python programming with practical examples.",
        ),
        CrawledPage(
            url="https://example.com/java",
            title="Java programming tutorial",
            content="Learn Java programming with practical examples.",
        ),
    ]


@pytest.fixture
def indexer(pages):
    mock = Mock(spec=PageStorageIndexer)
    index = InvertedIndex()
    index.add_documents(pages)
    mock.build_index.return_value = index
    return mock


@pytest.fixture
def engine(indexer):
    return TamoSearchEngine(indexer)


def test_engine_rejects_invalid_indexer():
    with pytest.raises(TypeError):
        TamoSearchEngine("invalid")


def test_engine_is_not_ready_before_refresh(engine):
    assert engine.is_ready is False


def test_search_requires_refresh(engine):
    with pytest.raises(RuntimeError):
        engine.search("Python")


def test_refresh_builds_index(engine, indexer):
    count = engine.refresh()

    assert count == 2
    assert engine.is_ready
    assert engine.indexed_documents == 2
    indexer.build_index.assert_called_once_with(max_pages=None)


def test_refresh_passes_max_pages(engine, indexer):
    engine.refresh(max_pages=1)

    indexer.build_index.assert_called_once_with(max_pages=1)


def test_search_returns_search_response(engine):
    engine.refresh()

    response = engine.search("Python")

    assert isinstance(response, SearchResponse)
    assert response.query == "Python"
    assert response.result_count >= 1
    assert response.indexed_documents == 2


def test_search_returns_ranked_results(engine):
    engine.refresh()

    response = engine.search("Python programming")

    assert response.results
    assert response.results[0].page.title == (
        "Python programming tutorial"
    )


def test_refresh_preserves_previous_index_on_failure(engine, indexer):
    engine.refresh()
    previous_retriever = engine.retriever

    indexer.build_index.side_effect = RuntimeError("Storage unavailable")

    with pytest.raises(RuntimeError):
        engine.refresh()

    assert engine.retriever is previous_retriever
    assert engine.is_ready


def test_search_rejects_non_string_query(engine):
    engine.refresh()

    with pytest.raises(TypeError):
        engine.search(123)


def test_search_respects_top_k(engine):
    engine.refresh()

    response = engine.search("programming", top_k=1)

    assert response.result_count == 1


def test_engine_exposes_hybrid_scores(engine):
    engine.refresh()

    response = engine.search("Python programming")

    assert response.results

    for result in response.results:
        assert result.bm25_score > 0
        assert 0.0 <= result.quality_score <= 1.0
        assert 0.0 <= result.coverage_score <= 1.0
        assert 0.0 <= result.proximity_score <= 1.0
        assert 0.0 <= result.score <= 1.0


def test_engine_accepts_custom_relevance_weight(indexer):
    engine = TamoSearchEngine(
        indexer,
        relevance_weight=1.0,
    )

    engine.refresh()

    response = engine.search("Python")

    assert response.results
    assert all(
        result.score == pytest.approx(1.0)
        for result in response.results
    )


def test_engine_rejects_invalid_relevance_weight(indexer):
    with pytest.raises(ValueError):
        TamoSearchEngine(
            indexer,
            relevance_weight=1.5,
        )


def test_engine_default_coverage_and_proximity_weights(engine):
    assert engine.relevance_weight == pytest.approx(0.95)
    assert engine.coverage_weight == pytest.approx(0.25)
    assert engine.proximity_weight == pytest.approx(0.10)


def test_engine_accepts_custom_coverage_weight(indexer):
    engine = TamoSearchEngine(
        indexer,
        coverage_weight=0.40,
    )

    assert engine.coverage_weight == pytest.approx(0.40)


def test_engine_accepts_custom_proximity_weight(indexer):
    engine = TamoSearchEngine(
        indexer,
        proximity_weight=0.20,
    )

    assert engine.proximity_weight == pytest.approx(0.20)


def test_engine_accepts_combined_weights_equal_to_one(indexer):
    engine = TamoSearchEngine(
        indexer,
        coverage_weight=0.60,
        proximity_weight=0.40,
    )

    assert engine.coverage_weight + engine.proximity_weight == pytest.approx(
        1.0
    )


@pytest.mark.parametrize(
    ("coverage_weight", "proximity_weight"),
    [
        (0.75, 0.30),
        (1.0, 0.01),
        (0.60, 0.50),
    ],
)
def test_engine_rejects_combined_weights_above_one(
    indexer,
    coverage_weight,
    proximity_weight,
):
    with pytest.raises(ValueError):
        TamoSearchEngine(
            indexer,
            coverage_weight=coverage_weight,
            proximity_weight=proximity_weight,
        )


@pytest.mark.parametrize(
    "weight",
    [-0.1, 1.1, True, float("inf"), float("nan")],
)
def test_engine_rejects_invalid_coverage_weight(indexer, weight):
    with pytest.raises((TypeError, ValueError)):
        TamoSearchEngine(
            indexer,
            coverage_weight=weight,
        )


@pytest.mark.parametrize(
    "weight",
    [-0.1, 1.1, True, float("inf"), float("nan")],
)
def test_engine_rejects_invalid_proximity_weight(indexer, weight):
    with pytest.raises((TypeError, ValueError)):
        TamoSearchEngine(
            indexer,
            proximity_weight=weight,
        )


def test_refresh_passes_all_weights_to_retriever(indexer):
    engine = TamoSearchEngine(
        indexer,
        relevance_weight=0.85,
        coverage_weight=0.35,
        proximity_weight=0.15,
    )

    engine.refresh()

    assert engine.retriever is not None
    assert engine.retriever.relevance_weight == pytest.approx(0.85)
    assert engine.retriever.coverage_weight == pytest.approx(0.35)
    assert engine.retriever.proximity_weight == pytest.approx(0.15)


def test_custom_weights_affect_search_results(indexer):
    engine = TamoSearchEngine(
        indexer,
        relevance_weight=0.95,
        coverage_weight=0.25,
        proximity_weight=0.10,
    )

    engine.refresh()

    response = engine.search("Python programming")

    assert response.results

    max_bm25_score = max(
        item.bm25_score for item in response.results
    )

    for result in response.results:
        normalized_bm25 = result.bm25_score / max_bm25_score

        combined_relevance = (
            0.65 * normalized_bm25
            + 0.25 * result.coverage_score
            + 0.10 * result.proximity_score
        )

        expected_score = (
            0.95 * combined_relevance
            + 0.05 * result.quality_score
        )

        assert result.score == pytest.approx(expected_score)
