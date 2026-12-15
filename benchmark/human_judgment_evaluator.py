
from dataclasses import asdict
from numbers import Real
from typing import Any

from crawler.hatc.algorithms.retrieval.metrics import (
    RetrievalEvaluator,
)


class HumanJudgmentBenchmarkEvaluator:
    """Evaluate retrieval using human-verified relevance judgments."""

    METRIC_NAMES = (
        "precision_at_k",
        "recall_at_k",
        "f1_at_k",
        "reciprocal_rank",
        "ndcg_at_k",
    )

    STATUSES = (
        "fully_reviewed",
        "partially_reviewed",
        "unreviewed",
        "no_candidates",
    )

    def __init__(
        self,
        top_k: int = 10,
        relevance_threshold: float = 1.0,
    ) -> None:
        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):
            raise ValueError("top_k must be a positive integer.")

        if (
            isinstance(relevance_threshold, bool)
            or not isinstance(relevance_threshold, Real)
            or relevance_threshold < 0
        ):
            raise ValueError(
                "relevance_threshold must be non-negative."
            )

        self.top_k = top_k
        self.evaluator = RetrievalEvaluator(
            relevance_threshold=relevance_threshold
        )

    def evaluate(
        self,
        candidates: dict[str, Any],
        judgments: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate current candidates and preserve stale judgments."""

        if not isinstance(candidates, dict):
            raise TypeError("candidates must be a dictionary.")

        if not isinstance(judgments, dict):
            raise TypeError("judgments must be a dictionary.")

        categories = candidates.get("categories", [])
        judgment_queries = judgments.get("queries", {})

        if not isinstance(categories, list):
            raise ValueError("Candidate categories must be a list.")

        if not isinstance(judgment_queries, dict):
            raise ValueError("Judgment queries must be a dictionary.")

        query_results = []
        errors = []
        warnings = []
        status_counts = {status: 0 for status in self.STATUSES}
        evaluated_metrics = []
        known_query_keys = set()
        stale_judgment_count = 0

        for category_data in categories:
            if not isinstance(category_data, dict):
                raise ValueError("Invalid candidate category.")

            category = category_data.get("category")
            queries = category_data.get("queries", [])

            if not isinstance(category, str) or not category:
                raise ValueError("Invalid candidate category name.")

            if not isinstance(queries, list):
                raise ValueError(
                    f"Queries for category '{category}' must be a list."
                )

            for query_data in queries:
                if not isinstance(query_data, dict):
                    raise ValueError("Invalid candidate query.")

                query = query_data.get("query")
                candidate_documents = query_data.get("candidates", [])

                if not isinstance(query, str) or not query.strip():
                    raise ValueError("Invalid benchmark query.")

                if not isinstance(candidate_documents, list):
                    raise ValueError(
                        f"Candidates for '{query}' must be a list."
                    )

                query_key = f"{category}::{query}"

                if query_key in known_query_keys:
                    raise ValueError(
                        f"Duplicate candidate query: {query_key}"
                    )

                known_query_keys.add(query_key)

                record = judgment_queries.get(query_key, {})

                if not isinstance(record, dict):
                    errors.append(
                        f"{query_key}: invalid judgment record."
                    )
                    record = {}

                documents = record.get("documents", {})

                if not isinstance(documents, dict):
                    errors.append(
                        f"{query_key}: documents must be a dictionary."
                    )
                    documents = {}

                candidate_urls = []

                for candidate in candidate_documents:
                    if not isinstance(candidate, dict):
                        raise ValueError(
                            f"Invalid candidate for query '{query}'."
                        )

                    url = candidate.get("url")

                    if not isinstance(url, str) or not url.strip():
                        raise ValueError(
                            f"Invalid candidate URL for '{query}'."
                        )

                    if url in candidate_urls:
                        raise ValueError(
                            f"Duplicate candidate URL for '{query}': {url}"
                        )

                    candidate_urls.append(url)

                candidate_url_set = set(candidate_urls)

                # Keep old judgments in the source file, but do not
                # include documents absent from the current ranking.
                stale_urls = set(documents) - candidate_url_set

                if stale_urls:
                    stale_judgment_count += len(stale_urls)
                    warnings.append(
                        f"{query_key}: {len(stale_urls)} stale judgment(s) "
                        "belong to an earlier candidate pool and were "
                        "excluded from current metrics."
                    )

                valid_documents = {
                    url: document
                    for url, document in documents.items()
                    if url in candidate_url_set
                }

                candidate_count = len(candidate_urls)
                judged_count = len(valid_documents)

                if candidate_count == 0:
                    status = "no_candidates"
                elif judged_count == 0:
                    status = "unreviewed"
                elif judged_count == candidate_count:
                    status = "fully_reviewed"
                else:
                    status = "partially_reviewed"

                status_counts[status] += 1

                result = {
                    "category": category,
                    "query": query,
                    "candidate_count": candidate_count,
                    "judged_count": judged_count,
                    "stale_judgment_count": len(stale_urls),
                    "status": status,
                    "metrics": None,
                }

                # Only fully judged current candidate pools are evaluated.
                if status == "fully_reviewed":
                    relevance_judgments = {}

                    for url, document in valid_documents.items():
                        if not isinstance(document, dict):
                            errors.append(
                                f"{query_key}: invalid judgment for {url}."
                            )
                            continue

                        grade = document.get("relevance_grade")

                        if (
                            isinstance(grade, bool)
                            or not isinstance(grade, int)
                            or grade not in {0, 1, 2, 3}
                        ):
                            errors.append(
                                f"{query_key}: invalid relevance grade "
                                f"for {url}: {grade!r}"
                            )
                            continue

                        relevance_judgments[url] = grade

                    if len(relevance_judgments) == candidate_count:
                        metrics = self.evaluator.evaluate(
                            ranked_document_ids=candidate_urls,
                            relevance_judgments=relevance_judgments,
                            top_k=self.top_k,
                        )

                        metric_values = asdict(metrics)
                        result["metrics"] = metric_values
                        evaluated_metrics.append(metric_values)

                query_results.append(result)

        for query_key in judgment_queries:
            if query_key not in known_query_keys:
                errors.append(
                    f"Judgment exists for unknown query: {query_key}"
                )

        evaluated_count = len(evaluated_metrics)

        averages = {
            metric: (
                sum(item[metric] for item in evaluated_metrics)
                / evaluated_count
                if evaluated_count
                else None
            )
            for metric in self.METRIC_NAMES
        }

        return {
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "metadata": {
                "top_k": self.top_k,
                "relevance_threshold": self.evaluator.relevance_threshold,
                "evaluation_scope": (
                    "Current TamoSearch-generated candidate pool only"
                ),
                "aggregation_policy": (
                    "Fully reviewed current candidate pools only"
                ),
                "stale_judgments_preserved": True,
            },
            "summary": {
                "total_queries": len(query_results),
                "evaluated_queries": evaluated_count,
                "partially_reviewed_queries": (
                    status_counts["partially_reviewed"]
                ),
                "unreviewed_queries": status_counts["unreviewed"],
                "no_candidate_queries": status_counts["no_candidates"],
                "stale_judgments_excluded": stale_judgment_count,
                "metric_averages": averages,
            },
            "status_counts": status_counts,
            "queries": query_results,
        }
