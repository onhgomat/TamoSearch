
from collections import Counter, defaultdict
from dataclasses import dataclass

from crawler.hatc.processing.stop_words import StopWordFilter
from crawler.hatc.processing.tokenizer import Tokenizer
from crawler.hatc.storage.document import CrawledPage


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    """Stores searchable term frequencies for one webpage."""

    document_id: str
    field_frequencies: dict[str, dict[str, int]]
    field_lengths: dict[str, int]


class InvertedIndex:
    """
    Field-aware inverted index for crawled webpages.

    Each field maintains independent term postings, allowing
    the retrieval engine to apply different BM25 weights.
    """

    FIELDS = (
        "title",
        "description",
        "headings",
        "content",
    )

    def __init__(
        self,
        tokenizer: Tokenizer | None = None,
        stop_word_filter: StopWordFilter | None = None,
    ) -> None:
        self.tokenizer = tokenizer or Tokenizer()
        self.stop_word_filter = (
            stop_word_filter or StopWordFilter()
        )

        self._documents: dict[str, CrawledPage] = {}

        self._postings: dict[
            str,
            defaultdict[str, dict[str, int]],
        ] = {
            field: defaultdict(dict)
            for field in self.FIELDS
        }

        self._document_data: dict[str, IndexedDocument] = {}

        self._total_field_lengths: Counter[str] = Counter()

    @staticmethod
    def _document_id(page: CrawledPage) -> str:
        return page.normalized_url

    def _token_frequencies(self, text: str) -> Counter[str]:
        tokens = self.tokenizer.tokenize(text)
        filtered = self.stop_word_filter.filter_tokens(tokens)

        return Counter(filtered)

    def _build_indexed_document(
        self,
        page: CrawledPage,
    ) -> IndexedDocument:
        field_text = {
            "title": page.title,
            "description": page.description,
            "headings": " ".join(page.headings),
            "content": page.content,
        }

        frequencies = {
            field: dict(self._token_frequencies(text))
            for field, text in field_text.items()
        }

        lengths = {
            field: sum(term_counts.values())
            for field, term_counts in frequencies.items()
        }

        return IndexedDocument(
            document_id=self._document_id(page),
            field_frequencies=frequencies,
            field_lengths=lengths,
        )

    def _remove_document(self, document_id: str) -> bool:
        indexed = self._document_data.pop(document_id, None)

        if indexed is None:
            return False

        for field in self.FIELDS:
            frequencies = indexed.field_frequencies[field]

            for term in frequencies:
                self._postings[field][term].pop(
                    document_id,
                    None,
                )

                if not self._postings[field][term]:
                    del self._postings[field][term]

            self._total_field_lengths[field] -= (
                indexed.field_lengths[field]
            )

        self._documents.pop(document_id, None)

        return True

    def add_document(self, page: CrawledPage) -> str:
        """Add a page or replace its existing indexed version."""

        if not isinstance(page, CrawledPage):
            raise TypeError("page must be a CrawledPage instance")

        document_id = self._document_id(page)

        self._remove_document(document_id)

        indexed = self._build_indexed_document(page)

        self._documents[document_id] = page
        self._document_data[document_id] = indexed

        for field in self.FIELDS:
            frequencies = indexed.field_frequencies[field]

            for term, frequency in frequencies.items():
                self._postings[field][term][document_id] = frequency

            self._total_field_lengths[field] += (
                indexed.field_lengths[field]
            )

        return document_id

    def add_documents(
        self,
        pages: list[CrawledPage],
    ) -> int:
        """Add multiple pages and return the number indexed."""

        if isinstance(pages, (str, bytes)) or not isinstance(
            pages, list
        ):
            raise TypeError("pages must be a list of CrawledPage objects")

        for page in pages:
            self.add_document(page)

        return len(pages)

    def remove_document(self, document_id: str) -> bool:
        """Remove a document using its normalized URL."""

        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")

        return self._remove_document(document_id)

    def get_document(self, document_id: str) -> CrawledPage | None:
        """Retrieve an indexed webpage."""

        return self._documents.get(document_id)

    def get_postings(
        self,
        term: str,
        field: str,
    ) -> dict[str, int]:
        """Return document frequencies for a term in one field."""

        if field not in self.FIELDS:
            raise ValueError(f"Unsupported field: {field}")

        if not isinstance(term, str) or not term:
            raise ValueError("term must be a non-empty string")

        return dict(self._postings[field].get(term, {}))

    def document_frequency(self, term: str, field: str) -> int:
        """Return the number of documents containing a term."""

        return len(self.get_postings(term, field))

    def document_count(self) -> int:
        """Return the total number of indexed documents."""

        return len(self._documents)

    def document_ids(self) -> tuple[str, ...]:
        """Return the IDs of all indexed documents."""

        return tuple(self._documents)

    def average_field_length(self, field: str) -> float:
        """Calculate average indexed token count for a field."""

        if field not in self.FIELDS:
            raise ValueError(f"Unsupported field: {field}")

        count = self.document_count()

        if count == 0:
            return 0.0

        return self._total_field_lengths[field] / count

    def document_field_length(
        self,
        document_id: str,
        field: str,
    ) -> int:
        """Return a document's token count for a field."""

        if field not in self.FIELDS:
            raise ValueError(f"Unsupported field: {field}")

        indexed = self._document_data.get(document_id)

        if indexed is None:
            raise KeyError(f"Document not indexed: {document_id}")

        return indexed.field_lengths[field]

    def contains(self, document_id: str) -> bool:
        """Check whether a document is indexed."""

        return document_id in self._documents

    def clear(self) -> None:
        """Remove all indexed documents and postings."""

        self._documents.clear()
        self._document_data.clear()
        self._total_field_lengths.clear()

        for field in self.FIELDS:
            self._postings[field].clear()
