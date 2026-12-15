import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from numbers import Real


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    """Evaluation metrics for a ranked retrieval result."""

    precision_at_k: float
    recall_at_k: float
    f1_at_k: float
    reciprocal_rank: float
    ndcg_at_k: float


class RetrievalEvaluator:
    """Calculate standard information retrieval evaluation metrics."""

    def __init__(self, relevance_threshold: float = 1.0) -> None:
        if isinstance(relevance_threshold, bool) or not isinstance(
            relevance_threshold, Real
        ):
            raise TypeError("relevance_threshold must be a real number.")

        if not math.isfinite(relevance_threshold) or relevance_threshold < 0:
            raise ValueError(
                "relevance_threshold must be finite and non-negative."
            )

        self.relevance_threshold = float(relevance_threshold)

    @staticmethod
    def _validate_top_k(top_k: int) -> None:
        if isinstance(top_k, bool) or not isinstance(top_k, int):
            raise ValueError("top_k must be a positive integer.")

        if top_k <= 0:
            raise ValueError("top_k must be a positive integer.")

    @staticmethod
    def _validate_ranked_ids(
        ranked_document_ids: Sequence[str],
    ) -> list[str]:
        if isinstance(ranked_document_ids, (str, bytes)) or not isinstance(
            ranked_document_ids, Sequence
        ):
            raise TypeError("ranked_document_ids must be a sequence of strings.")

        unique_ids = []
        seen = set()

        for document_id in ranked_document_ids:
            if not isinstance(document_id, str):
                raise TypeError("Every document ID must be a string.")

            if not document_id.strip():
                raise ValueError("Document IDs cannot be empty.")

            if document_id not in seen:
                seen.add(document_id)
                unique_ids.append(document_id)

        return unique_ids

    @staticmethod
    def _validate_relevance(
        relevance_judgments: Mapping[str, Real],
    ) -> dict[str, float]:
        if not isinstance(relevance_judgments, Mapping):
            raise TypeError("relevance_judgments must be a mapping.")

        validated = {}

        for document_id, relevance in relevance_judgments.items():
            if not isinstance(document_id, str):
                raise TypeError("Judgment document IDs must be strings.")

            if not document_id.strip():
                raise ValueError("Judgment document IDs cannot be empty.")

            if isinstance(relevance, bool) or not isinstance(relevance, Real):
                raise TypeError("Relevance grades must be real numbers.")

            if not math.isfinite(relevance) or relevance < 0:
                raise ValueError(
                    "Relevance grades must be finite and non-negative."
                )

            validated[document_id] = float(relevance)

        return validated

    def _prepare(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int | None = None,
    ) -> tuple[list[str], dict[str, float]]:
        if top_k is not None:
            self._validate_top_k(top_k)

        ranked = self._validate_ranked_ids(ranked_document_ids)
        judgments = self._validate_relevance(relevance_judgments)

        return ranked, judgments

    def precision_at_k(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int,
    ) -> float:
        ranked, judgments = self._prepare(
            ranked_document_ids, relevance_judgments, top_k
        )

        relevant_count = sum(
            judgments.get(document_id, 0.0) >= self.relevance_threshold
            for document_id in ranked[:top_k]
        )

        return relevant_count / top_k

    def recall_at_k(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int,
    ) -> float:
        ranked, judgments = self._prepare(
            ranked_document_ids, relevance_judgments, top_k
        )

        total_relevant = sum(
            relevance >= self.relevance_threshold
            for relevance in judgments.values()
        )

        if total_relevant == 0:
            return 0.0

        retrieved_relevant = sum(
            judgments.get(document_id, 0.0) >= self.relevance_threshold
            for document_id in ranked[:top_k]
        )

        return retrieved_relevant / total_relevant

    def f1_at_k(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int,
    ) -> float:
        precision = self.precision_at_k(
            ranked_document_ids, relevance_judgments, top_k
        )
        recall = self.recall_at_k(
            ranked_document_ids, relevance_judgments, top_k
        )

        if precision + recall == 0:
            return 0.0

        return 2 * precision * recall / (precision + recall)

    def mean_reciprocal_rank(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
    ) -> float:
        ranked, judgments = self._prepare(
            ranked_document_ids, relevance_judgments
        )

        for rank, document_id in enumerate(ranked, start=1):
            if judgments.get(document_id, 0.0) >= self.relevance_threshold:
                return 1.0 / rank

        return 0.0

    def ndcg_at_k(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int,
    ) -> float:
        ranked, judgments = self._prepare(
            ranked_document_ids, relevance_judgments, top_k
        )

        def calculate_dcg(grades: Sequence[float]) -> float:
            return sum(
                (2**grade - 1) / math.log2(rank + 1)
                for rank, grade in enumerate(grades, start=1)
            )

        actual_grades = [
            judgments.get(document_id, 0.0)
            for document_id in ranked[:top_k]
        ]

        ideal_grades = sorted(
            judgments.values(),
            reverse=True,
        )[:top_k]

        dcg = calculate_dcg(actual_grades)
        ideal_dcg = calculate_dcg(ideal_grades)

        if ideal_dcg == 0:
            return 0.0

        return dcg / ideal_dcg

    def evaluate(
        self,
        ranked_document_ids: Sequence[str],
        relevance_judgments: Mapping[str, Real],
        top_k: int,
    ) -> EvaluationMetrics:
        return EvaluationMetrics(
            precision_at_k=self.precision_at_k(
                ranked_document_ids, relevance_judgments, top_k
            ),
            recall_at_k=self.recall_at_k(
                ranked_document_ids, relevance_judgments, top_k
            ),
            f1_at_k=self.f1_at_k(
                ranked_document_ids, relevance_judgments, top_k
            ),
            reciprocal_rank=self.mean_reciprocal_rank(
                ranked_document_ids, relevance_judgments
            ),
            ndcg_at_k=self.ndcg_at_k(
                ranked_document_ids, relevance_judgments, top_k
            ),
        )
