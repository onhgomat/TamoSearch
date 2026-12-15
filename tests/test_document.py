
from datetime import datetime

import pytest

from crawler.hatc.storage.document import CrawledPage


def test_page_initialization():
    page = CrawledPage(
        url="https://example.com/article",
        title="Example Article",
        content="Example content",
    )

    assert page.title == "Example Article"
    assert page.content == "Example content"
    assert page.status_code == 200
    assert page.is_indexed is False


def test_domain_extraction():
    page = CrawledPage(url="https://www.example.com/article")

    assert page.domain == "www.example.com"


def test_normalized_url():
    page = CrawledPage(
        url="HTTPS://EXAMPLE.COM/Article#section"
    )

    assert page.normalized_url == "https://example.com/Article"


def test_content_hash():
    page = CrawledPage(
        url="https://example.com",
        content="Hello world",
    )

    assert len(page.content_hash) == 64


def test_same_content_produces_same_hash():
    first = CrawledPage(
        url="https://example.com/one",
        content="Same content",
    )

    second = CrawledPage(
        url="https://example.com/two",
        content="Same content",
    )

    assert first.content_hash == second.content_hash


def test_to_document():
    page = CrawledPage(
        url="https://example.com",
        title="Example",
        headings=["Introduction", "Conclusion"],
    )

    document = page.to_document()

    assert document["url"] == page.url
    assert document["title"] == "Example"
    assert document["headings"] == [
        "Introduction",
        "Conclusion",
    ]
    assert document["domain"] == "example.com"


def test_from_document():
    original = CrawledPage(
        url="https://example.com/article",
        title="Example",
        content="Article content",
        headings=["Heading"],
    )

    restored = CrawledPage.from_document(
        original.to_document()
    )

    assert restored.url == original.url
    assert restored.title == original.title
    assert restored.content == original.content
    assert restored.headings == original.headings


def test_page_timestamps_are_timezone_aware():
    page = CrawledPage(url="https://example.com")

    assert page.crawled_at.tzinfo is not None
    assert page.updated_at.tzinfo is not None


def test_page_rejects_empty_url():
    with pytest.raises(ValueError):
        CrawledPage(url="")


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "javascript:alert(1)",
        "not-a-url",
        "https://",
    ],
)
def test_page_rejects_invalid_url(url):
    with pytest.raises(ValueError):
        CrawledPage(url=url)


@pytest.mark.parametrize(
    "status_code",
    [0, 600, -1, True, 200.5],
)
def test_page_rejects_invalid_status_code(status_code):
    with pytest.raises(ValueError):
        CrawledPage(
            url="https://example.com",
            status_code=status_code,
        )


@pytest.mark.parametrize(
    "depth",
    [-1, True, 1.5],
)
def test_page_rejects_invalid_depth(depth):
    with pytest.raises(ValueError):
        CrawledPage(
            url="https://example.com",
            depth=depth,
        )


def test_page_rejects_naive_datetime():
    with pytest.raises(ValueError):
        CrawledPage(
            url="https://example.com",
            crawled_at=datetime.now(),
        )


def test_page_rejects_invalid_headings():
    with pytest.raises(ValueError):
        CrawledPage(
            url="https://example.com",
            headings=["Valid", 123],
        )


def test_page_rejects_invalid_indexed_flag():
    with pytest.raises(ValueError):
        CrawledPage(
            url="https://example.com",
            is_indexed=1,
        )
