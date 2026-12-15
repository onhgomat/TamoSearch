
from unittest.mock import Mock

import pytest

from crawler.hatc.processing.html_parser import ParsedPage
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository


@pytest.fixture
def repository():
    return Mock(spec=PageRepository)


@pytest.fixture
def storage(repository):
    return PageStorage(repository)


def test_storage_rejects_invalid_repository():
    with pytest.raises(TypeError, match="repository must be a PageRepository"):
        PageStorage(None)


def test_save_rejects_invalid_page(storage):
    with pytest.raises(TypeError, match="page must be a CrawledPage"):
        storage.save("invalid")


def test_save_calls_repository_upsert(storage, repository):
    page = CrawledPage(url="https://example.com")

    repository.upsert.return_value = True

    result = storage.save(page)

    assert result is True
    repository.upsert.assert_called_once_with(page)


def test_save_parsed_page_creates_crawled_page(storage, repository):
    parsed_page = ParsedPage(
        canonical_url="https://example.com",
        title="Example",
        description="Example description",
        text="Example content",
        headings=["Heading 1"],
        language="en",
        links=[],
    )

    repository.upsert.return_value = True

    result = storage.save_parsed_page(
        url="https://example.com",
        parsed_page=parsed_page,
    )

    assert result is True

    saved_page = repository.upsert.call_args[0][0]

    assert isinstance(saved_page, CrawledPage)
    assert saved_page.url == "https://example.com"
    assert saved_page.title == "Example"
    assert saved_page.description == "Example description"
    assert saved_page.content == "Example content"
    assert saved_page.headings == ["Heading 1"]
    assert saved_page.language == "en"


def test_save_parsed_page_rejects_invalid_parsed_page(storage):
    with pytest.raises(
        TypeError,
        match="parsed_page must be a ParsedPage",
    ):
        storage.save_parsed_page(
            url="https://example.com",
            parsed_page="invalid",
        )



def test_save_parsed_page_rejects_invalid_url(storage, repository):
    parsed_page = ParsedPage(
        canonical_url="https://example.com",
        title="Example",
        description="",
        text="Content",
        headings=[],
        language="en",
        links=[],
    )

    with pytest.raises(
        ValueError,
        match="URL must be a valid HTTP or HTTPS URL",
    ):
        storage.save_parsed_page(
            url="invalid",
            parsed_page=parsed_page,
        )

    repository.upsert.assert_not_called()


def test_get_by_url_returns_crawled_page(storage, repository):
    page = CrawledPage(
        url="https://example.com",
        title="Example",
    )

    repository.get_by_url.return_value = page.to_document()

    result = storage.get_by_url("https://example.com")

    assert isinstance(result, CrawledPage)
    assert result.url == page.url
    assert result.title == page.title

    repository.get_by_url.assert_called_once_with(
        "https://example.com"
    )


def test_get_by_url_returns_none_for_missing_page(storage, repository):
    repository.get_by_url.return_value = None

    result = storage.get_by_url("https://missing.example")

    assert result is None


def test_delete_calls_repository(storage, repository):
    repository.delete.return_value = True

    result = storage.delete("https://example.com")

    assert result is True

    repository.delete.assert_called_once_with(
        "https://example.com"
    )


def test_count_returns_repository_count(storage, repository):
    repository.count.return_value = 10

    assert storage.count() == 10


def test_list_pages_converts_documents(storage, repository):
    pages = [
        CrawledPage(
            url="https://example.com/1",
            title="Page One",
        ),
        CrawledPage(
            url="https://example.com/2",
            title="Page Two",
        ),
    ]

    repository.list_pages.return_value = [
        page.to_document() for page in pages
    ]

    result = storage.list_pages(page=1, page_size=20)

    assert len(result) == 2
    assert all(isinstance(page, CrawledPage) for page in result)
    assert result[0].title == "Page One"
    assert result[1].title == "Page Two"

    repository.list_pages.assert_called_once_with(
        page=1,
        page_size=20,
    )


def test_list_pages_returns_empty_list(storage, repository):
    repository.list_pages.return_value = []

    assert storage.list_pages() == []


def test_list_pages_propagates_invalid_pagination(storage, repository):
    repository.list_pages.side_effect = ValueError(
        "Invalid pagination"
    )

    with pytest.raises(ValueError, match="Invalid pagination"):
        storage.list_pages(page=0)


def test_iter_pages_converts_documents(storage, repository):
    pages = [
        CrawledPage(
            url="https://example.com/1",
            title="Page One",
        ),
        CrawledPage(
            url="https://example.com/2",
            title="Page Two",
        ),
    ]

    repository.iter_pages.return_value = iter(
        page.to_document() for page in pages
    )

    result = list(storage.iter_pages(batch_size=50))

    assert len(result) == 2
    assert all(isinstance(item, CrawledPage) for item in result)
    assert result[0].title == "Page One"
    assert result[1].title == "Page Two"

    repository.iter_pages.assert_called_once_with(batch_size=50)


def test_iter_pages_returns_empty_iterator(storage, repository):
    repository.iter_pages.return_value = iter([])

    assert list(storage.iter_pages()) == []

    repository.iter_pages.assert_called_once_with(batch_size=100)


def test_iter_pages_propagates_repository_errors(storage, repository):
    repository.iter_pages.side_effect = ValueError(
        "Invalid batch size"
    )

    with pytest.raises(ValueError, match="Invalid batch size"):
        list(storage.iter_pages(batch_size=0))
