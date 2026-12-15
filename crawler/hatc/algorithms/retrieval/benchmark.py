
from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Real

from crawler.hatc.algorithms.retrieval.engine import (
    TamoSearchEngine,
)
from crawler.hatc.algorithms.retrieval.metrics import (
    EvaluationMetrics,
    RetrievalEvaluator,
)


@dataclass(frozen=True, slots=True)
class QueryBenchmark:
    """Evaluation result for one benchmark query."""

    query: str
    metrics: EvaluationMetrics
    retrieved_documents: int


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Aggregated evaluation report across multiple queries."""

    query_results: tuple[QueryBenchmark, ...]
    mean_precision_at_k: float
    mean_recall_at_k: float
    mean_f1_at_k: float
    mean_reciprocal_rank: float
    mean_ndcg_at_k: float

    @property
    def query_count(self) -> int:
        return len(self.query_results)


class RetrievalBenchmark:
    """Evaluate a retrieval engine across multiple queries."""

    def __init__(
        self,
        engine: TamoSearchEngine,
        evaluator: RetrievalEvaluator | None = None,
        top_k: int = 10,
    ) -> None:
        if not isinstance(engine, TamoSearchEngine):
            raise TypeError("engine must be a TamoSearchEngine")

        if evaluator is not None and not isinstance(
            evaluator, RetrievalEvaluator
        ):
            raise TypeError(
                "evaluator must be a RetrievalEvaluator"
            )

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k < 1
        ):
            raise ValueError("top_k must be a positive integer")

        self.engine = engine
        self.evaluator = evaluator or RetrievalEvaluator()
        self.top_k = top_k

    @staticmethod
    def _validate_dataset(
        dataset: Mapping[str, Mapping[str, Real]],
    ) -> dict[str, dict[str, Real]]:
        if not isinstance(dataset, Mapping):
            raise TypeError("dataset must be a mapping")

        if not dataset:
            raise ValueError("dataset cannot be empty")

        validated = {}

        for query, judgments in dataset.items():
            if not isinstance(query, str) or not query.strip():
                raise ValueError("Queries must be non-empty strings")

            if not isinstance(judgments, Mapping):
                raise TypeError(
                    "Each query must have a relevance-judgment mapping"
                )

            validated[query] = dict(judgments)

        return validated

    def run(
        self,
        dataset: Mapping[str, Mapping[str, Real]],
    ) -> BenchmarkReport:
        """Run retrieval and calculate metrics for every query."""

        validated_dataset = self._validate_dataset(dataset)

        query_results = []

        for query, judgments in validated_dataset.items():
            search_response = self.engine.search(
                query,
                top_k=self.top_k,
            )

            ranked_ids = [
                result.page.normalized_url
                for result in search_response.results
            ]

            metrics = self.evaluator.evaluate(
                ranked_ids,
                judgments,
                self.top_k,
            )

            query_results.append(
                QueryBenchmark(
                    query=query,
                    metrics=metrics,
                    retrieved_documents=len(ranked_ids),
                )
            )

        count = len(query_results)

        return BenchmarkReport(
            query_results=tuple(query_results),
            mean_precision_at_k=sum(
                item.metrics.precision_at_k
                for item in query_results
            ) / count,
            mean_recall_at_k=sum(
                item.metrics.recall_at_k
                for item in query_results
            ) / count,
            mean_f1_at_k=sum(
                item.metrics.f1_at_k
                for item in query_results
            ) / count,
            mean_reciprocal_rank=sum(
                item.metrics.reciprocal_rank
                for item in query_results
            ) / count,
            mean_ndcg_at_k=sum(
                item.metrics.ndcg_at_k
                for item in query_results
            ) / count,
        )
