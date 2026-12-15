
from collections.abc import Iterator

from crawler.hatc.processing.html_parser import ParsedPage
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.repository import PageRepository


class PageStorage:
    """
    Service layer connecting parsed webpages with persistent storage.

    Responsibilities:
    - Convert ParsedPage objects into CrawledPage documents.
    - Save or update crawled pages.
    - Retrieve stored pages.
    - Delete stored pages and expose storage statistics.
    """

    def __init__(self, repository: PageRepository):
        if not isinstance(repository, PageRepository):
            raise TypeError("repository must be a PageRepository instance")

        self.repository = repository

    def save(self, page: CrawledPage) -> bool:
        """Insert or update a crawled page."""
        if not isinstance(page, CrawledPage):
            raise TypeError("page must be a CrawledPage instance")

        return self.repository.upsert(page)

    def save_parsed_page(
        self,
        url: str,
        parsed_page: ParsedPage,
        depth: int = 0,
        parent_url: str | None = None,
        status_code: int = 200,
        content_type: str = "text/html",
    ) -> bool:
        """Convert parsed HTML into a CrawledPage and persist it."""
        if not isinstance(parsed_page, ParsedPage):
            raise TypeError("parsed_page must be a ParsedPage instance")

        page = CrawledPage(
            url=url,
            title=parsed_page.title,
            description=parsed_page.description,
            content=parsed_page.text,
            headings=list(parsed_page.headings),
            language=parsed_page.language,
            status_code=status_code,
            content_type=content_type,
            depth=depth,
            parent_url=parent_url,
        )

        return self.save(page)

    def get_by_url(self, url: str) -> CrawledPage | None:
        """Retrieve a stored page by URL."""
        document = self.repository.get_by_url(url)

        if document is None:
            return None

        return CrawledPage.from_document(document)

    def delete(self, url: str) -> bool:
        """Delete a stored page by URL."""
        return self.repository.delete(url)

    def count(self) -> int:
        """Return the total number of stored pages."""
        return self.repository.count()

    def list_pages(
        self,
        page: int = 1,
        page_size: int = 20,
    ) -> list[CrawledPage]:
        """Retrieve stored pages with pagination."""
        documents = self.repository.list_pages(
            page=page,
            page_size=page_size,
        )

        return [
            CrawledPage.from_document(document)
            for document in documents
        ]

    def iter_pages(
        self,
        batch_size: int = 100,
    ) -> Iterator[CrawledPage]:
        """Stream stored pages without loading the entire corpus."""
        for document in self.repository.iter_pages(
            batch_size=batch_size
        ):
            yield CrawledPage.from_document(document)
