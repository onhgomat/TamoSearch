
from unittest.mock import Mock

import pytest

from crawler.hatc.algorithms.retrieval.page_indexer import (
    PageStorageIndexer,
)
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.page_storage import PageStorage


@pytest.fixture
def pages():
    return [
        CrawledPage(
            url=f"https://example.com/page-{number}",
            title=f"Python tutorial {number}",
            content=f"Learn Python programming topic {number}.",
        )
        for number in range(1, 4)
    ]


@pytest.fixture
def storage(pages):
    result = Mock(spec=PageStorage)
    result.list_pages.return_value = pages
    return result


def test_build_index_loads_stored_pages(storage):
    index = PageStorageIndexer(storage).build_index()

    assert index.document_count() == 3


def test_build_index_contains_stored_documents(storage, pages):
    index = PageStorageIndexer(storage).build_index()

    for page in pages:
        assert index.get_document(page.normalized_url) == page


def test_build_index_uses_pagination(storage):
    storage.list_pages.side_effect = [
        [CrawledPage(url="https://example.com/1")],
        [CrawledPage(url="https://example.com/2")],
        [],
    ]

    index = PageStorageIndexer(
        storage,
        page_size=1,
    ).build_index()

    assert index.document_count() == 2
    assert storage.list_pages.call_count == 3


def test_build_index_respects_max_pages(storage):
    index = PageStorageIndexer(storage).build_index(max_pages=2)

    assert index.document_count() == 2


def test_build_index_returns_empty_index_for_empty_storage(storage):
    storage.list_pages.return_value = []

    index = PageStorageIndexer(storage).build_index()

    assert index.document_count() == 0


def test_build_index_rejects_invalid_storage():
    with pytest.raises(TypeError):
        PageStorageIndexer("invalid")


@pytest.mark.parametrize(
    "page_size",
    [0, -1, 101, True, 1.5, "10"],
)
def test_constructor_rejects_invalid_page_size(storage, page_size):
    with pytest.raises(ValueError):
        PageStorageIndexer(storage, page_size=page_size)


@pytest.mark.parametrize(
    "max_pages",
    [0, -1, True, 1.5, "10"],
)
def test_build_index_rejects_invalid_max_pages(storage, max_pages):
    indexer = PageStorageIndexer(storage)

    with pytest.raises(ValueError):
        indexer.build_index(max_pages=max_pages)


def test_build_index_rejects_invalid_page_objects(storage):
    storage.list_pages.return_value = ["not a CrawledPage"]

    with pytest.raises(TypeError):
        PageStorageIndexer(storage).build_index()
