
from datetime import UTC, datetime

from crawler.hatc.fetching.fetcher import HTTPFetcher
from crawler.hatc.processing.html_parser import HTMLParser
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

COLLECTION_NAME = "crawled_pages"

# Set a URL to refresh only that page.
# Set to None to refresh the first stored page.
TARGET_URL: str | None = (
    "https://docs.python.org/3/tutorial/"
)

PAGE_SIZE = 100


def load_existing_pages(storage: PageStorage) -> list[CrawledPage]:
    """Load a stable snapshot of stored pages."""

    total_pages = storage.count()
    pages: list[CrawledPage] = []
    current_page = 1

    while len(pages) < total_pages:
        batch = storage.list_pages(
            page=current_page,
            page_size=PAGE_SIZE,
        )

        if not batch:
            break

        pages.extend(batch)
        current_page += 1

    return pages


def refresh_page(
    page: CrawledPage,
    fetcher: HTTPFetcher,
    parser: HTMLParser,
    storage: PageStorage,
) -> bool:
    """Fetch, parse, and update an existing page."""

    print(f"\nRefreshing: {page.url}")

    try:
        result = fetcher.fetch(page.url)

        if not result.is_success:
            print(f"Failed: HTTP {result.status_code}")
            return False

        if not result.is_html:
            print(f"Skipped: Non-HTML content ({result.content_type})")
            return False

        parsed_page = parser.parse(result.text())

        refreshed_page = CrawledPage(
            url=result.url,
            title=parsed_page.title,
            description=parsed_page.description,
            content=parsed_page.text,
            headings=list(parsed_page.headings),
            language=parsed_page.language,
            status_code=result.status_code,
            content_type=result.content_type or page.content_type,
            depth=page.depth,
            parent_url=page.parent_url,
            crawled_at=page.crawled_at,
            updated_at=datetime.now(UTC),
            is_indexed=False,
        )

        if not storage.save(refreshed_page):
            print("Database update was not confirmed.")
            return False

        print("Refresh successful.")
        print(f"Title: {refreshed_page.title}")
        print(f"Content length: {len(refreshed_page.content)}")
        print(f"Content hash: {refreshed_page.content_hash}")

        return True

    except Exception as error:
        print(f"Error: {type(error).__name__}: {error}")
        return False


def main() -> None:
    print("=" * 65)
    print("TAMOSEARCH TARGETED PAGE REFRESH")
    print("=" * 65)

    database = Database.from_env()

    try:
        database.__enter__()

        collection = database.get_collection(COLLECTION_NAME)

        repository = PageRepository(collection)
        repository.create_indexes()

        storage = PageStorage(repository)

        if TARGET_URL:
            page = storage.get_by_url(TARGET_URL)

            if page is None:
                print(f"\nURL not found in database: {TARGET_URL}")
                return

            selected_pages = [page]
        else:
            pages = load_existing_pages(storage)
            selected_pages = pages[:1]

        if not selected_pages:
            print("\nNo pages available to refresh.")
            return

        successful = 0
        failed = 0

        parser = HTMLParser()

        with HTTPFetcher() as fetcher:
            for page in selected_pages:
                if refresh_page(page, fetcher, parser, storage):
                    successful += 1
                else:
                    failed += 1

        print("\n" + "=" * 65)
        print("REFRESH SUMMARY")
        print("=" * 65)
        print(f"Selected: {len(selected_pages)}")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"Database total: {storage.count()}")
        print("=" * 65)

    finally:
        database.__exit__(None, None, None)


if __name__ == "__main__":
    main()
