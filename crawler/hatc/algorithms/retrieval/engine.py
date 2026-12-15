
import math
from dataclasses import dataclass

from crawler.hatc.algorithms.retrieval.page_indexer import (
    PageStorageIndexer,
)
from crawler.hatc.algorithms.retrieval.quality import (
    DocumentQualityScorer,
)
from crawler.hatc.algorithms.retrieval.retriever import (
    BM25Retriever,
    SearchResult,
)


@dataclass(frozen=True, slots=True)
class SearchResponse:
    """Contains search results and basic execution metadata."""

    query: str
    results: tuple[SearchResult, ...]
    indexed_documents: int

    @property
    def result_count(self) -> int:
        return len(self.results)


class TamoSearchEngine:
    """Unified search interface with configurable hybrid retrieval."""

    def __init__(
        self,
        indexer: PageStorageIndexer,
        quality_scorer: DocumentQualityScorer | None = None,
        relevance_weight: float = 0.95,
        coverage_weight: float = 0.25,
        proximity_weight: float = 0.10,
    ) -> None:
        if not isinstance(indexer, PageStorageIndexer):
            raise TypeError(
                "indexer must be a PageStorageIndexer instance"
            )

        if quality_scorer is not None and not isinstance(
            quality_scorer,
            DocumentQualityScorer,
        ):
            raise TypeError(
                "quality_scorer must be a DocumentQualityScorer"
            )

        self._validate_weight(relevance_weight, "relevance_weight")
        self._validate_weight(coverage_weight, "coverage_weight")
        self._validate_weight(proximity_weight, "proximity_weight")

        if coverage_weight + proximity_weight > 1.0:
            raise ValueError(
                "coverage_weight + proximity_weight must not exceed 1"
            )

        self.indexer = indexer
        self.quality_scorer = quality_scorer

        self.relevance_weight = float(relevance_weight)
        self.coverage_weight = float(coverage_weight)
        self.proximity_weight = float(proximity_weight)

        self.retriever: BM25Retriever | None = None
        self._indexed_documents = 0

    @staticmethod
    def _validate_weight(value: float, name: str) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be numeric")

        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")

    @property
    def is_ready(self) -> bool:
        """Whether the search index has been built."""

        return self.retriever is not None

    @property
    def indexed_documents(self) -> int:
        """Return the number of documents in the active index."""

        return self._indexed_documents

    def refresh(
        self,
        max_pages: int | None = None,
    ) -> int:
        """
        Rebuild the search index from persistent storage.

        The previous working index remains available if rebuilding fails.
        """

        index = self.indexer.build_index(max_pages=max_pages)

        retriever = BM25Retriever(
            index=index,
            quality_scorer=self.quality_scorer,
            relevance_weight=self.relevance_weight,
            coverage_weight=self.coverage_weight,
            proximity_weight=self.proximity_weight,
        )

        self.retriever = retriever
        self._indexed_documents = index.document_count()

        return self._indexed_documents

    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> SearchResponse:
        """Search indexed webpages and return ranked results."""

        if not self.is_ready or self.retriever is None:
            raise RuntimeError(
                "Search index is not ready. Call refresh() first."
            )

        if not isinstance(query, str):
            raise TypeError("query must be a string")

        results = self.retriever.search(
            query=query,
            top_k=top_k,
        )

        return SearchResponse(
            query=query,
            results=tuple(results),
            indexed_documents=self._indexed_documents,
        )
