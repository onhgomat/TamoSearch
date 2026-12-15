
from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.storage.document import CrawledPage
from crawler.hatc.storage.page_storage import PageStorage


class PageStorageIndexer:
    """Build an in-memory inverted index from persisted webpages."""

    def __init__(
        self,
        storage: PageStorage,
        page_size: int = 100,
    ) -> None:
        if not isinstance(storage, PageStorage):
            raise TypeError("storage must be a PageStorage instance")

        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or not 1 <= page_size <= 100
        ):
            raise ValueError("page_size must be an integer between 1 and 100")

        self.storage = storage
        self.page_size = page_size

    def build_index(
        self,
        max_pages: int | None = None,
    ) -> InvertedIndex:
        """
        Load stored webpages into a new inverted index.

        Args:
            max_pages: Optional maximum number of webpages to index.

        Returns:
            A newly constructed InvertedIndex.
        """

        if max_pages is not None and (
            isinstance(max_pages, bool)
            or not isinstance(max_pages, int)
            or max_pages < 1
        ):
            raise ValueError("max_pages must be a positive integer or None")

        index = InvertedIndex()

        current_page = 1
        indexed_count = 0

        while True:
            pages = self.storage.list_pages(
                page=current_page,
                page_size=self.page_size,
            )

            if not pages:
                break

            if not isinstance(pages, list):
                raise TypeError("storage.list_pages() must return a list")

            remaining = (
                None
                if max_pages is None
                else max_pages - indexed_count
            )

            selected_pages = (
                pages if remaining is None else pages[:remaining]
            )

            if not all(
                isinstance(page, CrawledPage)
                for page in selected_pages
            ):
                raise TypeError(
                    "storage.list_pages() must contain CrawledPage objects"
                )

            index.add_documents(selected_pages)
            indexed_count += len(selected_pages)

            if max_pages is not None and indexed_count >= max_pages:
                break

            if len(pages) < self.page_size:
                break

            current_page += 1

        return index
