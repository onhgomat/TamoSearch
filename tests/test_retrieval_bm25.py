
from datetime import UTC, datetime

import pytest

from crawler.hatc.algorithms.retrieval.bm25 import BM25Scorer
from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.storage.document import CrawledPage


def make_page(url, title="", description="", headings=None, content=""):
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


def build_index():
    index = InvertedIndex()

    pages = [
        make_page(
            "https://example.com/python",
            title="Python Search Engine",
            description="Python retrieval system",
            headings=["BM25 ranking"],
            content="Python search engine retrieval ranking",
        ),
        make_page(
            "https://example.com/java",
            title="Java Programming",
            content="Java programming language",
        ),
        make_page(
            "https://example.com/database",
            title="Database Systems",
            content="Database indexing and query optimization",
        ),
    ]

    index.add_documents(pages)

    return index, pages


def test_relevant_document_has_positive_score():
    index, pages = build_index()
    scorer = BM25Scorer(index)

    score = scorer.score(
        "python search engine",
        pages[0].normalized_url,
    )

    assert score > 0


def test_unrelated_document_has_zero_score():
    index, pages = build_index()
    scorer = BM25Scorer(index)

    score = scorer.score(
        "python search engine",
        pages[1].normalized_url,
    )

    assert score == 0


def test_title_match_receives_higher_weight():
    index = InvertedIndex()

    title_page = make_page(
        "https://example.com/title",
        title="python",
    )

    body_page = make_page(
        "https://example.com/body",
        content="python",
    )

    index.add_documents([title_page, body_page])

    scorer = BM25Scorer(index)

    title_score = scorer.score(
        "python",
        title_page.normalized_url,
    )

    body_score = scorer.score(
        "python",
        body_page.normalized_url,
    )

    assert title_score > body_score


def test_score_all_returns_every_document():
    index, pages = build_index()
    scorer = BM25Scorer(index)

    scores = scorer.score_all("python")

    assert len(scores) == len(pages)
    assert all(isinstance(value, float) for value in scores.values())


def test_empty_query_returns_zero_scores():
    index, pages = build_index()
    scorer = BM25Scorer(index)

    scores = scorer.score_all("the and is")

    assert len(scores) == len(pages)
    assert all(score == 0 for score in scores.values())


def test_unknown_document_is_rejected():
    index, _ = build_index()
    scorer = BM25Scorer(index)

    with pytest.raises(KeyError):
        scorer.score(
            "python",
            "https://unknown.com/",
        )


def test_invalid_k1_is_rejected():
    index = InvertedIndex()

    with pytest.raises(ValueError):
        BM25Scorer(index, k1=0)


def test_invalid_b_is_rejected():
    index = InvertedIndex()

    with pytest.raises(ValueError):
        BM25Scorer(index, b=1.5)


def test_invalid_field_weights_are_rejected():
    index = InvertedIndex()

    with pytest.raises(ValueError):
        BM25Scorer(
            index,
            field_weights={"title": 1.0},
        )


def test_zero_field_weight_is_allowed():
    index, pages = build_index()

    weights = {
        "title": 0.0,
        "description": 0.0,
        "headings": 0.0,
        "content": 1.0,
    }

    scorer = BM25Scorer(
        index,
        field_weights=weights,
    )

    score = scorer.score(
        "python",
        pages[0].normalized_url,
    )

    assert score > 0
