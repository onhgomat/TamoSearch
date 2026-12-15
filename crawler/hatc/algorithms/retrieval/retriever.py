
import hashlib
import math
import re
from dataclasses import dataclass

from crawler.hatc.algorithms.retrieval.bm25 import BM25Scorer
from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.algorithms.retrieval.quality import (
    DocumentQualityScorer,
)
from crawler.hatc.storage.document import CrawledPage


@dataclass(frozen=True, slots=True)
class SearchResult:
    """A ranked webpage returned by the retrieval engine."""

    page: CrawledPage
    score: float
    rank: int
    bm25_score: float = 0.0
    quality_score: float = 0.0
    coverage_score: float = 0.0
    proximity_score: float = 0.0


class BM25Retriever:
    """Retrieve webpages using BM25, coverage, proximity, and quality."""

    FIELD_WEIGHTS = {
        "title": 3.0,
        "description": 2.0,
        "headings": 2.0,
        "content": 1.0,
    }

    def __init__(
        self,
        index: InvertedIndex,
        scorer: BM25Scorer | None = None,
        quality_scorer: DocumentQualityScorer | None = None,
        relevance_weight: float = 0.95,
        coverage_weight: float = 0.25,
        proximity_weight: float = 0.10,
    ) -> None:
        if not isinstance(index, InvertedIndex):
            raise TypeError("index must be an InvertedIndex")

        if scorer is not None and not isinstance(scorer, BM25Scorer):
            raise TypeError("scorer must be a BM25Scorer")

        if scorer is not None and scorer.index is not index:
            raise ValueError("scorer must use the supplied index")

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

        self.index = index
        self.scorer = scorer or BM25Scorer(index)
        self.quality_scorer = (
            quality_scorer or DocumentQualityScorer()
        )

        self.relevance_weight = float(relevance_weight)
        self.coverage_weight = float(coverage_weight)
        self.proximity_weight = float(proximity_weight)

    @staticmethod
    def _validate_weight(value: float, name: str) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be numeric")

        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")

    def _get_document_fields(self, page: CrawledPage) -> list[str]:
        """Return the searchable textual fields of a page."""

        return [
            page.title,
            page.description,
            " ".join(page.headings),
            page.content,
        ]

    @staticmethod
    def _content_fingerprint(page: CrawledPage) -> str:
        """Generate a fingerprint from normalized page content."""

        normalized_content = re.sub(
            r"\s+",
            " ",
            page.content.casefold(),
        ).strip()

        return hashlib.sha256(
            normalized_content.encode("utf-8")
        ).hexdigest()

    def _remove_duplicate_results(self, ranked_results):
        """Keep the highest-ranked page for each exact content fingerprint."""

        unique_results = []
        seen_fingerprints = set()

        for result in ranked_results:
            fingerprint = self._content_fingerprint(result[1])

            if fingerprint in seen_fingerprints:
                continue

            seen_fingerprints.add(fingerprint)
            unique_results.append(result)

        return unique_results

    def _calculate_query_coverage(
        self,
        query_terms: list[str],
        document_id: str,
    ) -> float:
        """Calculate field-weighted coverage of unique query terms."""

        if not query_terms:
            return 0.0

        unique_terms = set(query_terms)
        total_weight = 0.0
        maximum_field_weight = max(self.FIELD_WEIGHTS.values())

        for term in unique_terms:
            strongest_match = 0.0

            for field in self.index.FIELDS:
                if document_id not in self.index.get_postings(term, field):
                    continue

                field_weight = self.FIELD_WEIGHTS.get(field, 1.0)
                strongest_match = max(
                    strongest_match,
                    field_weight / maximum_field_weight,
                )

            total_weight += strongest_match

        return total_weight / len(unique_terms)

    @staticmethod
    def _minimum_covering_window(
        tokens: list[str],
        query_terms: set[str],
    ) -> int | None:
        """Find the shortest token window containing every query term."""

        if not query_terms:
            return None

        required = len(query_terms)
        frequencies: dict[str, int] = {}
        matched = 0
        left = 0
        shortest_window: int | None = None

        for right, token in enumerate(tokens):
            if token in query_terms:
                frequencies[token] = frequencies.get(token, 0) + 1

                if frequencies[token] == 1:
                    matched += 1

            while matched == required:
                window_length = right - left + 1

                if (
                    shortest_window is None
                    or window_length < shortest_window
                ):
                    shortest_window = window_length

                left_token = tokens[left]

                if left_token in query_terms:
                    frequencies[left_token] -= 1

                    if frequencies[left_token] == 0:
                        matched -= 1

                left += 1

        return shortest_window

    def _calculate_proximity(
        self,
        query_terms: list[str],
        page: CrawledPage,
    ) -> float:
        """Measure how closely all unique query terms occur together."""

        if not query_terms:
            return 0.0

        unique_terms = set(query_terms)

        if len(unique_terms) == 1:
            return 1.0

        best_score = 0.0

        for field in self._get_document_fields(page):
            tokens = self.scorer.tokenizer.tokenize(field)
            tokens = self.scorer.stop_word_filter.filter_tokens(tokens)

            window_length = self._minimum_covering_window(
                tokens,
                unique_terms,
            )

            if window_length is None:
                continue

            score = len(unique_terms) / window_length
            best_score = max(best_score, score)

            if best_score == 1.0:
                break

        return best_score

    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> list[SearchResult]:
        """Return unique results ranked using hybrid relevance and quality."""

        if not isinstance(query, str):
            raise TypeError("query must be a string")

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k < 1
        ):
            raise ValueError("top_k must be a positive integer")

        query_terms = self.scorer._query_terms(query)

        if not query_terms:
            return []

        raw_scores = self.scorer.score_all(query)

        candidates = [
            (document_id, score)
            for document_id, score in raw_scores.items()
            if score > 0.0
        ]

        if not candidates:
            return []

        max_bm25_score = max(
            score for _, score in candidates
        )

        ranked_results = []

        for document_id, bm25_score in candidates:
            page = self.index.get_document(document_id)

            if page is None:
                continue

            normalized_relevance = bm25_score / max_bm25_score

            coverage_score = self._calculate_query_coverage(
                query_terms,
                document_id,
            )

            proximity_score = self._calculate_proximity(
                query_terms,
                page,
            )

            quality_score = self.quality_scorer.score(page)

            bm25_weight = (
                1.0
                - self.coverage_weight
                - self.proximity_weight
            )

            combined_relevance = (
                bm25_weight * normalized_relevance
                + self.coverage_weight * coverage_score
                + self.proximity_weight * proximity_score
            )

            final_score = (
                self.relevance_weight * combined_relevance
                + (1.0 - self.relevance_weight) * quality_score
            )

            ranked_results.append(
                (
                    document_id,
                    page,
                    final_score,
                    bm25_score,
                    quality_score,
                    coverage_score,
                    proximity_score,
                )
            )

        ranked_results.sort(
            key=lambda item: (
                -item[2],
                -item[5],
                -item[3],
                item[0],
            )
        )

        unique_results = self._remove_duplicate_results(
            ranked_results
        )

        return [
            SearchResult(
                page=page,
                score=final_score,
                rank=rank,
                bm25_score=bm25_score,
                quality_score=quality_score,
                coverage_score=coverage_score,
                proximity_score=proximity_score,
            )
            for rank, (
                _,
                page,
                final_score,
                bm25_score,
                quality_score,
                coverage_score,
                proximity_score,
            ) in enumerate(unique_results[:top_k], start=1)
        ]
