
from collections.abc import Iterator
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from crawler.hatc.core.url_utils import normalize_url
from crawler.hatc.storage.document import CrawledPage


class PageRepository:
    """Repository for storing and retrieving crawled pages."""

    def __init__(self, collection: Collection):
        if collection is None:
            raise ValueError("MongoDB collection cannot be None")

        self._collection = collection

    @staticmethod
    def _validate_url(url: str) -> str:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("URL must be a non-empty string")

        normalized_url = normalize_url(url)

        if not normalized_url:
            raise ValueError("Invalid URL")

        return normalized_url

    @staticmethod
    def _serialize(page: CrawledPage) -> dict[str, Any]:
        if not isinstance(page, CrawledPage):
            raise TypeError("page must be a CrawledPage instance")

        document = page.to_document()
        document["normalized_url"] = page.normalized_url
        document["domain"] = page.domain

        return document

    def create_indexes(self) -> None:
        """Create indexes required for efficient page retrieval."""
        self._collection.create_index(
            [("normalized_url", ASCENDING)],
            unique=True,
            name="unique_normalized_url",
        )

        self._collection.create_index(
            [("domain", ASCENDING)],
            name="domain_index",
        )

        self._collection.create_index(
            [("updated_at", DESCENDING)],
            name="updated_at_index",
        )

    def insert(self, page: CrawledPage) -> str:
        """Insert a new crawled page."""
        document = self._serialize(page)

        try:
            result = self._collection.insert_one(document)
        except DuplicateKeyError as exc:
            raise ValueError(
                f"Page already exists: {page.normalized_url}"
            ) from exc

        return str(result.inserted_id)

    def get_by_url(self, url: str) -> dict[str, Any] | None:
        """Retrieve a page using its normalized URL."""
        normalized_url = self._validate_url(url)

        return self._collection.find_one(
            {"normalized_url": normalized_url}
        )

    def update(self, page: CrawledPage) -> bool:
        """Update an existing page.

        Returns True if the document exists, even if unchanged.
        """
        document = self._serialize(page)

        result = self._collection.update_one(
            {"normalized_url": page.normalized_url},
            {"$set": document},
        )

        return result.matched_count > 0

    def upsert(self, page: CrawledPage) -> bool:
        """Insert a page if absent, otherwise update it atomically."""
        document = self._serialize(page)

        try:
            result = self._collection.update_one(
                {"normalized_url": page.normalized_url},
                {"$set": document},
                upsert=True,
            )
        except DuplicateKeyError:
            # Another concurrent operation may have inserted the page.
            # Retry as a normal update.
            result = self._collection.update_one(
                {"normalized_url": page.normalized_url},
                {"$set": document},
            )

        return result.upserted_id is not None or result.matched_count > 0

    def delete(self, url: str) -> bool:
        """Delete a page using its normalized URL."""
        normalized_url = self._validate_url(url)

        result = self._collection.delete_one(
            {"normalized_url": normalized_url}
        )

        return result.deleted_count > 0

    def count(self) -> int:
        """Return the total number of stored pages."""
        return self._collection.count_documents({})

    def list_pages(
        self,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict[str, Any]]:
        """Retrieve pages using pagination."""
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ValueError("page must be a positive integer")

        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or not 1 <= page_size <= 100
        ):
            raise ValueError("page_size must be between 1 and 100")

        skip = (page - 1) * page_size

        cursor = (
            self._collection.find({})
            .sort("updated_at", DESCENDING)
            .skip(skip)
            .limit(page_size)
        )

        return list(cursor)

    def iter_pages(
        self,
        batch_size: int = 100,
    ) -> Iterator[dict[str, Any]]:
        """Stream all stored pages from MongoDB in batches."""
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or not 1 <= batch_size <= 1000
        ):
            raise ValueError("batch_size must be between 1 and 1000")

        cursor = (
            self._collection.find({})
            .sort("_id", ASCENDING)
            .batch_size(batch_size)
        )

        try:
            yield from cursor
        finally:
            cursor.close()
