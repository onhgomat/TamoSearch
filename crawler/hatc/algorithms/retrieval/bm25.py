
import math

from crawler.hatc.algorithms.retrieval.index import InvertedIndex
from crawler.hatc.processing.stop_words import StopWordFilter
from crawler.hatc.processing.tokenizer import Tokenizer


class BM25Scorer:
    """
    Field-aware BM25 relevance scorer.

    Each document field receives an independent BM25 score.
    Field scores are combined using configurable weights.
    """

    DEFAULT_FIELD_WEIGHTS = {
        "title": 3.0,
        "description": 2.0,
        "headings": 2.0,
        "content": 1.0,
    }

    def __init__(
        self,
        index: InvertedIndex,
        k1: float = 1.5,
        b: float = 0.75,
        field_weights: dict[str, float] | None = None,
        tokenizer: Tokenizer | None = None,
        stop_word_filter: StopWordFilter | None = None,
    ) -> None:
        if not isinstance(index, InvertedIndex):
            raise TypeError("index must be an InvertedIndex")

        if isinstance(k1, bool) or not isinstance(k1, (int, float)):
            raise TypeError("k1 must be a number")

        if not math.isfinite(k1) or k1 <= 0:
            raise ValueError("k1 must be finite and positive")

        if isinstance(b, bool) or not isinstance(b, (int, float)):
            raise TypeError("b must be a number")

        if not math.isfinite(b) or not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1")

        self.index = index
        self.k1 = float(k1)
        self.b = float(b)

        self.tokenizer = tokenizer or index.tokenizer
        self.stop_word_filter = (
            stop_word_filter or index.stop_word_filter
        )

        weights = (
            self.DEFAULT_FIELD_WEIGHTS
            if field_weights is None
            else field_weights
        )

        if not isinstance(weights, dict):
            raise TypeError("field_weights must be a dictionary")

        if set(weights) != set(index.FIELDS):
            raise ValueError(
                "field_weights must define every supported index field"
            )

        validated_weights = {}

        for field, weight in weights.items():
            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
            ):
                raise TypeError("field weights must be numeric")

            if not math.isfinite(weight) or weight < 0:
                raise ValueError(
                    "field weights must be finite and non-negative"
                )

            validated_weights[field] = float(weight)

        self.field_weights = validated_weights

    def _query_terms(self, query: str) -> list[str]:
        if not isinstance(query, str):
            raise TypeError("query must be a string")

        tokens = self.tokenizer.tokenize(query)
        filtered = self.stop_word_filter.filter_tokens(tokens)

        return list(dict.fromkeys(filtered))

    def _score_term(
        self,
        term: str,
        document_id: str,
        field: str,
    ) -> float:
        document_count = self.index.document_count()

        if document_count == 0:
            return 0.0

        postings = self.index.get_postings(term, field)
        term_frequency = postings.get(document_id, 0)

        if term_frequency == 0:
            return 0.0

        document_frequency = len(postings)

        # BM25 inverse document frequency.
        idf = math.log(
            1.0
            + (
                document_count - document_frequency + 0.5
            )
            / (document_frequency + 0.5)
        )

        document_length = self.index.document_field_length(
            document_id,
            field,
        )

        average_length = self.index.average_field_length(field)

        if average_length == 0:
            return 0.0

        length_normalization = (
            1.0 - self.b
            + self.b * document_length / average_length
        )

        denominator = (
            term_frequency
            + self.k1 * length_normalization
        )

        return (
            idf
            * (
                term_frequency * (self.k1 + 1.0)
                / denominator
            )
        )

    def score(self, query: str, document_id: str) -> float:
        """Calculate the combined BM25 score for one document."""

        if not isinstance(document_id, str) or not document_id:
            raise ValueError("document_id must be a non-empty string")

        if not self.index.contains(document_id):
            raise KeyError(f"Document not indexed: {document_id}")

        terms = self._query_terms(query)

        if not terms:
            return 0.0

        total_score = 0.0

        for field, weight in self.field_weights.items():
            if weight == 0:
                continue

            field_score = sum(
                self._score_term(term, document_id, field)
                for term in terms
            )

            total_score += weight * field_score

        return total_score

    def score_all(self, query: str) -> dict[str, float]:
        """Score every indexed document for a query."""

        if not isinstance(query, str):
            raise TypeError("query must be a string")

        terms = self._query_terms(query)

        if not terms:
            return {
                document_id: 0.0
                for document_id in self.index._documents
            }

        scores = {}

        for document_id in self.index._documents:
            scores[document_id] = self.score(
                query,
                document_id,
            )

        return scores
