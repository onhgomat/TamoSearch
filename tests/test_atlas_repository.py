
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from crawler.hatc.storage.database import Database
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.repository import PageRepository

pytestmark = pytest.mark.skipif(
    os.getenv("TAMOSEARCH_ATLAS_TEST") != "1",
    reason="Atlas integration tests are disabled",
)


def test_atlas_repository_crud_and_indexes():
    database = Database.from_env()
    collection_name = f"atlas_test_{uuid4().hex}"
    collection = None

    try:
        database.connect()

        collection = database.get_collection(collection_name)
        repository = PageRepository(collection)

        repository.create_indexes()

        token = uuid4().hex
        page = CrawledPage(
            url=f"https://{token}.example.com/",
            title="Atlas Integration Test",
            description="Temporary test document",
            content="Testing MongoDB Atlas repository operations.",
            headings=["Integration Test"],
            language="en",
            status_code=200,
            content_type="text/html",
            depth=0,
            crawled_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

        # Insert
        inserted_id = repository.insert(page)
        assert inserted_id

        # Retrieve
        stored = repository.get_by_url(page.url)
        assert stored is not None
        assert stored["title"] == page.title

        # Update
        updated_page = CrawledPage(
            url=page.url,
            title="Updated Atlas Test",
            description=page.description,
            content=page.content,
            headings=page.headings,
            language=page.language,
            status_code=page.status_code,
            content_type=page.content_type,
            depth=page.depth,
            crawled_at=page.crawled_at,
            updated_at=datetime.now(UTC),
        )

        assert repository.update(updated_page) is True
        assert repository.get_by_url(page.url)["title"] == "Updated Atlas Test"

        # Upsert existing document
        assert repository.upsert(updated_page) is True
        assert repository.count() == 1

        # Upsert a new document
        second_page = CrawledPage(
            url=f"https://second-{token}.example.com/",
            title="Second Atlas Test",
            description="Second temporary document",
            content="Testing upsert insertion.",
            headings=["Second Test"],
            language="en",
            status_code=200,
            content_type="text/html",
            depth=1,
            crawled_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

        assert repository.upsert(second_page) is True
        assert repository.count() == 2

        # Pagination
        assert len(repository.list_pages(page=1, page_size=1)) == 1

        # Delete
        assert repository.delete(page.url) is True
        assert repository.delete(second_page.url) is True
        assert repository.count() == 0

    finally:
        if collection is not None:
            collection.drop()

        database.close()
