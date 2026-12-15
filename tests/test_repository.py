
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.repository import PageRepository


class FakeCursor:
    """Lightweight MongoDB cursor replacement for tests."""

    def __init__(self, documents):
        self.documents = list(documents)
        self.closed = False
        self.batch_size_value = None

    def sort(self, field, direction):
        self.documents.sort(
            key=lambda document: document.get(field),
            reverse=direction == DESCENDING,
        )
        return self

    def skip(self, amount):
        self.documents = self.documents[amount:]
        return self

    def limit(self, amount):
        self.documents = self.documents[:amount]
        return self

    def batch_size(self, amount):
        self.batch_size_value = amount
        return self

    def close(self):
        self.closed = True

    def __iter__(self):
        return iter(self.documents)


class FakeCollection:
    """Lightweight MongoDB collection replacement for tests."""

    def __init__(self):
        self.documents = []
        self.indexes = []

    def create_index(self, keys, **kwargs):
        self.indexes.append((keys, kwargs))
        return kwargs.get("name", "index")

    def insert_one(self, document):
        if any(
            item.get("normalized_url") == document.get("normalized_url")
            for item in self.documents
        ):
            raise DuplicateKeyError("Duplicate normalized URL")

        stored = document.copy()
        stored["_id"] = f"fake-id-{len(self.documents) + 1}"
        self.documents.append(stored)

        return SimpleNamespace(inserted_id=stored["_id"])

    def find_one(self, query):
        return next(
            (
                document.copy()
                for document in self.documents
                if all(
                    document.get(key) == value
                    for key, value in query.items()
                )
            ),
            None,
        )

    def update_one(self, query, update, upsert=False):
        for document in self.documents:
            if all(
                document.get(key) == value
                for key, value in query.items()
            ):
                changes = update["$set"]
                modified = any(
                    document.get(key) != value
                    for key, value in changes.items()
                )
                document.update(changes)

                return SimpleNamespace(
                    matched_count=1,
                    modified_count=int(modified),
                    upserted_id=None,
                )

        if upsert:
            document = update["$set"].copy()
            document["_id"] = f"fake-id-{len(self.documents) + 1}"
            self.documents.append(document)

            return SimpleNamespace(
                matched_count=0,
                modified_count=0,
                upserted_id=document["_id"],
            )

        return SimpleNamespace(
            matched_count=0,
            modified_count=0,
            upserted_id=None,
        )

    def delete_one(self, query):
        for index, document in enumerate(self.documents):
            if all(
                document.get(key) == value
                for key, value in query.items()
            ):
                self.documents.pop(index)
                return SimpleNamespace(deleted_count=1)

        return SimpleNamespace(deleted_count=0)

    def count_documents(self, query):
        return len(self.documents)

    def find(self, query):
        return FakeCursor(self.documents)


@pytest.fixture
def collection():
    return FakeCollection()


@pytest.fixture
def repository(collection):
    return PageRepository(collection)


def make_page(url="https://example.com"):
    return CrawledPage(
        url=url,
        title="Example Page",
        description="A test page",
        content="This is test content.",
        headings=["Introduction", "Content"],
        language="en",
        status_code=200,
        content_type="text/html",
        depth=0,
        crawled_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def test_repository_rejects_none_collection():
    with pytest.raises(ValueError):
        PageRepository(None)


def test_insert_page(repository, collection):
    page = make_page()

    inserted_id = repository.insert(page)

    assert inserted_id == "fake-id-1"
    assert len(collection.documents) == 1
    assert collection.documents[0]["url"] == page.url
    assert collection.documents[0]["normalized_url"] == page.normalized_url
    assert collection.documents[0]["domain"] == page.domain


def test_insert_rejects_invalid_page(repository):
    with pytest.raises(TypeError):
        repository.insert("not a page")


def test_insert_rejects_duplicate_url(repository):
    page = make_page()

    repository.insert(page)

    with pytest.raises(ValueError, match="already exists"):
        repository.insert(page)


def test_get_by_url(repository):
    page = make_page()

    repository.insert(page)

    result = repository.get_by_url(page.url)

    assert result is not None
    assert result["url"] == page.url


def test_get_by_url_returns_none_for_missing_page(repository):
    assert repository.get_by_url("https://missing.example") is None


def test_update_existing_page(repository):
    original = make_page()
    repository.insert(original)

    updated = make_page()
    updated.title = "Updated Title"

    assert repository.update(updated) is True

    result = repository.get_by_url(original.url)
    assert result["title"] == "Updated Title"


def test_update_returns_false_for_missing_page(repository):
    assert repository.update(make_page()) is False


def test_update_rejects_invalid_page(repository):
    with pytest.raises(TypeError):
        repository.update("invalid")


def test_delete_existing_page(repository):
    page = make_page()
    repository.insert(page)

    assert repository.delete(page.url) is True
    assert repository.count() == 0


def test_delete_returns_false_for_missing_page(repository):
    assert repository.delete("https://missing.example") is False


def test_count_returns_number_of_pages(repository):
    repository.insert(make_page("https://one.example"))
    repository.insert(make_page("https://two.example"))

    assert repository.count() == 2


def test_create_indexes(repository, collection):
    repository.create_indexes()

    assert len(collection.indexes) == 3

    assert collection.indexes[0][0] == [
        ("normalized_url", ASCENDING)
    ]
    assert collection.indexes[0][1]["unique"] is True

    assert collection.indexes[1][0] == [("domain", ASCENDING)]
    assert collection.indexes[2][0] == [("updated_at", DESCENDING)]


def test_list_pages_returns_all_pages(repository):
    for index in range(5):
        repository.insert(make_page(f"https://page{index}.example"))

    result = repository.list_pages()

    assert len(result) == 5


def test_list_pages_applies_pagination(repository):
    for index in range(5):
        repository.insert(make_page(f"https://page{index}.example"))

    result = repository.list_pages(page=2, page_size=2)

    assert len(result) == 2


@pytest.mark.parametrize("page", [0, -1, 1.5, True, "1"])
def test_list_pages_rejects_invalid_page(repository, page):
    with pytest.raises(ValueError):
        repository.list_pages(page=page)


@pytest.mark.parametrize("page_size", [0, -1, 101, 1.5, True, "10"])
def test_list_pages_rejects_invalid_page_size(repository, page_size):
    with pytest.raises(ValueError):
        repository.list_pages(page_size=page_size)


def test_update_returns_true_when_document_is_unchanged(repository):
    page = make_page()
    repository.insert(page)

    assert repository.update(page) is True


def test_upsert_inserts_new_page(repository):
    page = make_page()

    result = repository.upsert(page)

    assert result is True
    assert repository.count() == 1

    stored = repository.get_by_url(page.url)
    assert stored is not None
    assert stored["title"] == page.title


def test_upsert_updates_existing_page(repository):
    page = make_page()
    repository.upsert(page)

    updated_page = make_page()
    updated_page.title = "Updated Through Upsert"

    result = repository.upsert(updated_page)

    assert result is True
    assert repository.count() == 1

    stored = repository.get_by_url(page.url)
    assert stored["title"] == "Updated Through Upsert"


def test_upsert_rejects_invalid_page(repository):
    with pytest.raises(TypeError):
        repository.upsert("invalid")


@pytest.mark.parametrize("url", ["", "   ", None, 123])
def test_get_by_url_rejects_invalid_input(repository, url):
    with pytest.raises(ValueError):
        repository.get_by_url(url)


@pytest.mark.parametrize("url", ["", "   ", None, 123])
def test_delete_rejects_invalid_input(repository, url):
    with pytest.raises(ValueError):
        repository.delete(url)


# ---------------------------------------------------------
# Streaming iteration tests
# ---------------------------------------------------------


def test_iter_pages_returns_all_documents(repository):
    repository.insert(make_page("https://one.example"))
    repository.insert(make_page("https://two.example"))
    repository.insert(make_page("https://three.example"))

    result = list(repository.iter_pages())

    assert len(result) == 3
    assert {
        document["url"] for document in result
    } == {
        "https://one.example",
        "https://two.example",
        "https://three.example",
    }


def test_iter_pages_uses_configured_batch_size(
    repository,
    collection,
):
    repository.insert(make_page())

    cursor = FakeCursor(collection.documents)
    collection.find = lambda query: cursor

    result = list(repository.iter_pages(batch_size=50))

    assert len(result) == 1
    assert cursor.batch_size_value == 50
    assert cursor.closed is True


@pytest.mark.parametrize(
    "batch_size",
    [0, -1, 1001, 1.5, True, "100"],
)
def test_iter_pages_rejects_invalid_batch_size(
    repository,
    batch_size,
):
    with pytest.raises(ValueError, match="batch_size"):
        list(repository.iter_pages(batch_size=batch_size))


def test_iter_pages_closes_cursor_after_iteration(
    repository,
    collection,
):
    repository.insert(make_page())

    cursor = FakeCursor(collection.documents)
    collection.find = lambda query: cursor

    list(repository.iter_pages())

    assert cursor.closed is True
