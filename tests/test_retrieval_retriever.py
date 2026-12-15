
from datetime import UTC, datetime

import pytest

from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.algorithms.retrieval.quality import (
    DocumentQualityScorer,
)
from crawler.hatc.algorithms.retrieval.retriever import (
    BM25Retriever,
    SearchResult,
)
from crawler.hatc.storage.document import CrawledPage


def make_page(url, title="", content="", description="", headings=None):
    now = datetime.now(UTC)

    return CrawledPage(
        url=url,
        title=title,
        description=description,
        headings=headings or [],
        content=content,
        crawled_at=now,
        updated_at=now,
    )


@pytest.fixture
def retriever():
    index = InvertedIndex()

    index.add_documents([
        make_page(
            "https://example.com/python",
            title="Python Search Engine",
            content="Python search engine retrieval",
        ),
        make_page(
            "https://example.com/java",
            title="Java Programming",
            content="Java programming language",
        ),
        make_page(
            "https://example.com/python-guide",
            title="Python Guide",
            content="Python programming tutorial",
        ),
    ])

    return BM25Retriever(index)


def test_search_returns_ranked_results(retriever):
    results = retriever.search("python search")

    assert len(results) == 2
    assert all(isinstance(item, SearchResult) for item in results)
    assert results[0].score >= results[1].score


def test_search_returns_original_pages(retriever):
    results = retriever.search("python")

    assert results
    assert all(isinstance(item.page, CrawledPage) for item in results)


def test_search_assigns_sequential_ranks(retriever):
    results = retriever.search("python")

    assert [item.rank for item in results] == list(
        range(1, len(results) + 1)
    )


def test_top_k_limits_results(retriever):
    results = retriever.search("python", top_k=1)

    assert len(results) == 1
    assert results[0].rank == 1


def test_unmatched_query_returns_empty_results(retriever):
    assert retriever.search("quantum spaceship") == []


def test_stop_word_only_query_returns_empty_results(retriever):
    assert retriever.search("the and is") == []


def test_empty_index_returns_empty_results():
    retriever = BM25Retriever(InvertedIndex())

    assert retriever.search("python") == []


@pytest.mark.parametrize("top_k", [0, -1, True, 1.5, "10"])
def test_invalid_top_k_is_rejected(retriever, top_k):
    with pytest.raises(ValueError):
        retriever.search("python", top_k=top_k)


def test_non_string_query_is_rejected(retriever):
    with pytest.raises(TypeError):
        retriever.search(123)


def test_invalid_index_is_rejected():
    with pytest.raises(TypeError):
        BM25Retriever(None)


def test_scorer_must_use_same_index():
    from crawler.hatc.algorithms.retrieval.bm25 import BM25Scorer

    first_index = InvertedIndex()
    second_index = InvertedIndex()

    scorer = BM25Scorer(second_index)

    with pytest.raises(ValueError):
        BM25Retriever(first_index, scorer)


def test_search_exposes_individual_scores(retriever):
    results = retriever.search("python")

    assert results

    for result in results:
        assert result.bm25_score > 0
        assert 0.0 <= result.quality_score <= 1.0
        assert 0.0 <= result.coverage_score <= 1.0
        assert 0.0 <= result.proximity_score <= 1.0
        assert 0.0 <= result.score <= 1.0


def test_hybrid_score_uses_configured_weights():
    index = InvertedIndex()

    page = make_page(
        "https://example.com/python",
        title="Python Programming",
        content="Python programming tutorial examples.",
    )

    index.add_document(page)

    retriever = BM25Retriever(
        index,
        relevance_weight=1.0,
    )

    result = retriever.search("python")[0]

    assert result.score == pytest.approx(1.0)


def test_zero_relevance_weight_uses_quality_score():
    index = InvertedIndex()

    page = make_page(
        "https://example.com/python",
        title="Python Programming",
        content="Python programming tutorial examples.",
    )

    index.add_document(page)

    retriever = BM25Retriever(
        index,
        relevance_weight=0.0,
    )

    result = retriever.search("python")[0]

    assert result.score == pytest.approx(result.quality_score)


@pytest.mark.parametrize(
    "weight",
    [-0.1, 1.1, True, float("inf"), float("nan")],
)
def test_invalid_relevance_weight_is_rejected(weight):
    with pytest.raises((TypeError, ValueError)):
        BM25Retriever(
            InvertedIndex(),
            relevance_weight=weight,
        )


def test_custom_quality_scorer_is_supported():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python Programming",
            content="Python programming tutorial.",
        )
    )

    quality_scorer = DocumentQualityScorer()

    retriever = BM25Retriever(
        index,
        quality_scorer=quality_scorer,
    )

    assert retriever.quality_scorer is quality_scorer


def test_adjacent_query_terms_have_maximum_proximity():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/adjacent",
            title="Python Search Engine",
        )
    )

    retriever = BM25Retriever(index)
    result = retriever.search("python search")[0]

    assert result.proximity_score == pytest.approx(1.0)


def test_distant_query_terms_have_lower_proximity():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/distant",
            title="Python useful search engine",
        )
    )

    retriever = BM25Retriever(index)
    result = retriever.search("python search")[0]

    assert 0.0 < result.proximity_score < 1.0


def test_query_terms_in_separate_fields_have_zero_proximity():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/separate",
            title="Python programming",
            content="Search engine development",
        )
    )

    retriever = BM25Retriever(index)
    result = retriever.search("python search")[0]

    assert result.proximity_score == 0.0


def test_document_missing_one_query_term_has_zero_proximity():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python programming",
            content="Learn Python development",
        )
    )

    retriever = BM25Retriever(index)
    result = retriever.search("python search")[0]

    assert result.proximity_score == 0.0


def test_single_term_query_has_maximum_proximity():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python programming",
        )
    )

    retriever = BM25Retriever(index)
    result = retriever.search("python")[0]

    assert result.proximity_score == pytest.approx(1.0)


def test_retriever_default_weights():
    retriever = BM25Retriever(InvertedIndex())

    assert retriever.relevance_weight == pytest.approx(0.95)
    assert retriever.coverage_weight == pytest.approx(0.25)
    assert retriever.proximity_weight == pytest.approx(0.10)


def test_custom_proximity_weight_is_supported():
    retriever = BM25Retriever(
        InvertedIndex(),
        proximity_weight=0.20,
    )

    assert retriever.proximity_weight == pytest.approx(0.20)


@pytest.mark.parametrize(
    "weight",
    [-0.1, 1.1, True, float("inf"), float("nan")],
)
def test_invalid_proximity_weight_is_rejected(weight):
    with pytest.raises((TypeError, ValueError)):
        BM25Retriever(
            InvertedIndex(),
            proximity_weight=weight,
        )


@pytest.mark.parametrize(
    ("coverage_weight", "proximity_weight"),
    [
        (0.75, 0.30),
        (1.0, 0.01),
        (0.60, 0.50),
    ],
)
def test_combined_coverage_and_proximity_weights_cannot_exceed_one(
    coverage_weight,
    proximity_weight,
):
    with pytest.raises(ValueError):
        BM25Retriever(
            InvertedIndex(),
            coverage_weight=coverage_weight,
            proximity_weight=proximity_weight,
        )


def test_coverage_and_proximity_weights_can_sum_to_one():
    retriever = BM25Retriever(
        InvertedIndex(),
        coverage_weight=0.60,
        proximity_weight=0.40,
    )

    assert retriever.coverage_weight == pytest.approx(0.60)
    assert retriever.proximity_weight == pytest.approx(0.40)


def test_zero_proximity_weight_preserves_previous_formula():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python Search Engine",
            content="Python search engine development",
        )
    )

    retriever = BM25Retriever(
        index,
        relevance_weight=0.90,
        coverage_weight=0.25,
        proximity_weight=0.0,
    )

    result = retriever.search("python search")[0]

    expected_relevance = (
        0.75 * 1.0
        + 0.25 * result.coverage_score
    )

    expected_score = (
        0.90 * expected_relevance
        + 0.10 * result.quality_score
    )

    assert result.score == pytest.approx(expected_score)


def test_proximity_weight_contributes_to_final_score():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python Search",
            content="Python search engine development",
        )
    )

    retriever = BM25Retriever(
        index,
        relevance_weight=1.0,
        coverage_weight=0.25,
        proximity_weight=0.25,
    )

    result = retriever.search("python search")[0]

    expected_score = (
        0.50 * 1.0
        + 0.25 * result.coverage_score
        + 0.25 * result.proximity_score
    )

    assert result.score == pytest.approx(expected_score)


def test_title_matches_receive_full_coverage():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/title",
            title="Python programming",
            content="General tutorial information.",
        )
    )

    retriever = BM25Retriever(index)
    document_id = next(iter(index.get_postings("python", "title")))

    coverage = retriever._calculate_query_coverage(
        ["python", "programming"],
        document_id,
    )

    assert coverage == pytest.approx(1.0)


def test_body_only_matches_receive_lower_coverage():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/body",
            title="General tutorial",
            content="Python programming.",
        )
    )

    retriever = BM25Retriever(index)
    document_id = next(iter(index.get_postings("python", "content")))

    coverage = retriever._calculate_query_coverage(
        ["python", "programming"],
        document_id,
    )

    assert coverage == pytest.approx(1.0 / 3.0)


def test_heading_matches_receive_intermediate_coverage():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/headings",
            title="General tutorial",
            headings=["Python programming"],
            content="General information.",
        )
    )

    retriever = BM25Retriever(index)
    document_id = next(iter(index.get_postings("python", "headings")))

    coverage = retriever._calculate_query_coverage(
        ["python", "programming"],
        document_id,
    )

    assert coverage == pytest.approx(2.0 / 3.0)


def test_empty_query_coverage_is_zero():
    retriever = BM25Retriever(InvertedIndex())

    assert retriever._calculate_query_coverage(
        [],
        "missing-document",
    ) == 0.0


def test_repeated_query_terms_are_counted_once():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/python",
            title="Python programming",
        )
    )

    retriever = BM25Retriever(index)
    document_id = next(iter(index.get_postings("python", "title")))

    coverage = retriever._calculate_query_coverage(
        ["python", "python", "programming"],
        document_id,
    )

    assert coverage == pytest.approx(1.0)
