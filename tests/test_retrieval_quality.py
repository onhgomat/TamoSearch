
import pytest

from crawler.hatc.algorithms.retrieval.quality import (
    DocumentQualityScorer,
)
from crawler.hatc.storage.document import CrawledPage


@pytest.fixture
def scorer():
    return DocumentQualityScorer()


@pytest.fixture
def complete_page():
    return CrawledPage(
        url="https://example.com/article",
        title="A Detailed Article",
        description="An informative description.",
        headings=[
            "Introduction",
            "Main Discussion",
            "Conclusion",
        ],
        content=(
            "This article provides useful information about "
            "different concepts and their practical applications. "
            "Each section explains a separate idea with examples. "
            "Readers can understand the subject through detailed "
            "explanations and structured information. "
        ) * 15,
    )


def test_score_returns_normalized_value(scorer, complete_page):
    score = scorer.score(complete_page)

    assert 0.0 <= score <= 1.0


def test_analyze_returns_all_quality_components(
    scorer,
    complete_page,
):
    report = scorer.analyze(complete_page)

    assert set(report) == {
        "content_completeness",
        "metadata_completeness",
        "vocabulary_diversity",
        "heading_structure",
        "overall",
    }


def test_complete_page_has_full_metadata_score(
    scorer,
    complete_page,
):
    report = scorer.analyze(complete_page)

    assert report["metadata_completeness"] == 1.0


def test_missing_metadata_reduces_metadata_score(scorer):
    page = CrawledPage(
        url="https://example.com/minimal",
        content="Some meaningful document content.",
    )

    report = scorer.analyze(page)

    assert report["metadata_completeness"] == 0.0


def test_empty_content_has_zero_content_completeness(scorer):
    page = CrawledPage(
        url="https://example.com/empty",
    )

    report = scorer.analyze(page)

    assert report["content_completeness"] == 0.0
    assert report["vocabulary_diversity"] == 0.0


def test_repeated_content_has_lower_vocabulary_diversity(
    scorer,
):
    repeated = CrawledPage(
        url="https://example.com/repeated",
        content="information " * 100,
    )

    varied = CrawledPage(
        url="https://example.com/varied",
        content=(
            "information retrieval ranking document quality "
            "analysis evidence relevance evaluation"
        ),
    )

    assert (
        scorer.score(varied)
        > scorer.score(repeated)
    )


def test_distinct_headings_improve_heading_structure(scorer):
    page_without_headings = CrawledPage(
        url="https://example.com/no-headings",
        content="Example content.",
    )

    page_with_headings = CrawledPage(
        url="https://example.com/headings",
        headings=["Introduction", "Methods", "Conclusion"],
        content="Example content.",
    )

    assert (
        scorer.analyze(page_with_headings)["heading_structure"]
        > scorer.analyze(page_without_headings)["heading_structure"]
    )


def test_duplicate_headings_reduce_heading_quality(scorer):
    page = CrawledPage(
        url="https://example.com/duplicate-headings",
        headings=["Introduction", "Introduction", "Introduction"],
    )

    report = scorer.analyze(page)

    assert report["heading_structure"] == pytest.approx(1 / 3)


def test_custom_weights_are_supported(complete_page):
    scorer = DocumentQualityScorer(
        weights={
            "content_completeness": 1.0,
            "metadata_completeness": 0.0,
            "vocabulary_diversity": 0.0,
            "heading_structure": 0.0,
        }
    )

    report = scorer.analyze(complete_page)

    assert report["overall"] == report["content_completeness"]


def test_invalid_page_type_is_rejected(scorer):
    with pytest.raises(TypeError):
        scorer.score("not a page")


def test_invalid_target_content_words():
    with pytest.raises(ValueError):
        DocumentQualityScorer(target_content_words=0)


def test_invalid_target_vocabulary_ratio():
    with pytest.raises(ValueError):
        DocumentQualityScorer(target_vocabulary_ratio=0)


def test_invalid_weights_are_rejected():
    with pytest.raises(ValueError):
        DocumentQualityScorer(
            weights={
                "content_completeness": 0,
                "metadata_completeness": 0,
                "vocabulary_diversity": 0,
                "heading_structure": 0,
            }
        )


def test_unknown_weight_name_is_rejected():
    with pytest.raises(ValueError):
        DocumentQualityScorer(
            weights={
                "content_completeness": 1,
                "metadata_completeness": 1,
                "vocabulary_diversity": 1,
                "unknown_signal": 1,
            }
        )
