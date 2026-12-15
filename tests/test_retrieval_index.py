
from datetime import UTC, datetime

import pytest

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


def test_add_document_and_count():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        title="Python Search Engine",
    )

    index.add_document(page)

    assert index.document_count() == 1
    assert index.contains(page.normalized_url)


def test_index_creates_field_specific_postings():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        title="Python",
        content="Python search engine",
    )

    index.add_document(page)

    assert index.get_postings("python", "title") == {
        page.normalized_url: 1
    }

    assert index.get_postings("python", "content") == {
        page.normalized_url: 1
    }


def test_term_frequency_is_recorded():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        content="python python search",
    )

    index.add_document(page)

    assert index.get_postings("python", "content") == {
        page.normalized_url: 2
    }


def test_stop_words_are_not_indexed():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        content="the python is powerful",
    )

    index.add_document(page)

    assert index.get_postings("the", "content") == {}
    assert index.get_postings("python", "content") == {
        page.normalized_url: 1
    }


def test_average_field_length():
    index = InvertedIndex()

    index.add_document(
        make_page(
            "https://example.com/one",
            content="python search",
        )
    )

    index.add_document(
        make_page(
            "https://example.com/two",
            content="python search engine",
        )
    )

    assert index.average_field_length("content") == 2.5


def test_replace_existing_document():
    index = InvertedIndex()

    first = make_page(
        "https://example.com",
        content="python",
    )

    second = make_page(
        "https://example.com",
        content="java",
    )

    index.add_document(first)
    index.add_document(second)

    assert index.document_count() == 1
    assert index.get_postings("python", "content") == {}
    assert index.get_postings("java", "content") == {
        first.normalized_url: 1
    }


def test_remove_document():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        content="python search",
    )

    index.add_document(page)

    assert index.remove_document(page.normalized_url)
    assert index.document_count() == 0
    assert not index.contains(page.normalized_url)


def test_remove_missing_document():
    index = InvertedIndex()

    assert not index.remove_document(
        "https://example.com"
    )


def test_invalid_page_is_rejected():
    index = InvertedIndex()

    with pytest.raises(TypeError):
        index.add_document("not a page")


def test_invalid_field_is_rejected():
    index = InvertedIndex()

    with pytest.raises(ValueError):
        index.get_postings("python", "unknown")


def test_invalid_document_id_is_rejected():
    index = InvertedIndex()

    with pytest.raises(ValueError):
        index.remove_document("")


def test_empty_index_has_zero_average_length():
    index = InvertedIndex()

    assert index.average_field_length("content") == 0.0


def test_get_document_returns_original_page():
    index = InvertedIndex()

    page = make_page(
        "https://example.com",
        title="Python",
    )

    index.add_document(page)

    assert index.get_document(page.normalized_url) is page
