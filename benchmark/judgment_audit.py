
from typing import Any


class BenchmarkJudgmentAudit:
    """Validate relevance judgments and measure review coverage."""

    VALID_GRADES = {0, 1, 2, 3}

    def __init__(
        self,
        candidates: dict[str, Any],
        judgments: dict[str, Any],
    ) -> None:
        self.candidates = candidates
        self.judgments = judgments

    def audit(self) -> dict[str, Any]:
        """Validate judgments and calculate candidate review coverage."""

        candidate_queries = self._candidate_query_map()
        judgment_queries = self.judgments.get("queries", {})

        if not isinstance(judgment_queries, dict):
            raise ValueError("Judgments queries must be a dictionary.")

        errors = []
        query_reports = []

        total_candidates = 0
        total_judged = 0
        total_relevant = 0

        fully_reviewed_queries = 0
        partially_reviewed_queries = 0
        unreviewed_queries = 0
        no_candidate_queries = 0

        for query_key, query_data in candidate_queries.items():
            category = query_data["category"]
            query = query_data["query"]
            candidates = query_data["candidates"]

            judgment_record = judgment_queries.get(
                query_key,
                {},
            )

            if not isinstance(judgment_record, dict):
                errors.append(
                    f"{query_key}: judgment record must be a dictionary."
                )
                judgment_record = {}

            documents = judgment_record.get("documents", {})

            if not isinstance(documents, dict):
                errors.append(
                    f"{query_key}: documents must be a dictionary."
                )
                documents = {}

            candidate_urls = {
                candidate["url"]
                for candidate in candidates
            }

            query_judged = 0
            query_relevant = 0

            for url, document in documents.items():
                if url not in candidate_urls:
                    errors.append(
                        f"{query_key}: unknown candidate URL: {url}"
                    )
                    continue

                if not isinstance(document, dict):
                    errors.append(
                        f"{query_key}: invalid judgment for {url}"
                    )
                    continue

                grade = document.get("relevance_grade")

                if (
                    isinstance(grade, bool)
                    or not isinstance(grade, int)
                    or grade not in self.VALID_GRADES
                ):
                    errors.append(
                        f"{query_key}: invalid relevance grade "
                        f"for {url}: {grade!r}"
                    )
                    continue

                query_judged += 1

                if grade > 0:
                    query_relevant += 1

            candidate_count = len(candidates)

            total_candidates += candidate_count
            total_judged += query_judged
            total_relevant += query_relevant

            coverage = (
                query_judged / candidate_count
                if candidate_count
                else 0.0
            )

            # Classify each query into exactly one review state.
            if candidate_count == 0:
                status = "no_candidates"
                no_candidate_queries += 1

            elif query_judged == 0:
                status = "unreviewed"
                unreviewed_queries += 1

            elif query_judged == candidate_count:
                status = "fully_reviewed"
                fully_reviewed_queries += 1

            else:
                status = "partially_reviewed"
                partially_reviewed_queries += 1

            query_reports.append(
                {
                    "category": category,
                    "query": query,
                    "candidate_count": candidate_count,
                    "judged_count": query_judged,
                    "relevant_count": query_relevant,
                    "coverage": coverage,
                    "status": status,
                }
            )

        # Detect judgment records for queries absent from candidates.
        for query_key in judgment_queries:
            if query_key not in candidate_queries:
                errors.append(
                    f"Judgment exists for unknown query: {query_key}"
                )

        overall_coverage = (
            total_judged / total_candidates
            if total_candidates
            else 0.0
        )

        return {
            "valid": not errors,
            "errors": errors,
            "summary": {
                "total_queries": len(candidate_queries),
                "total_candidates": total_candidates,
                "total_judged": total_judged,
                "total_relevant": total_relevant,
                "overall_coverage": overall_coverage,
                "fully_reviewed_queries": fully_reviewed_queries,
                "partially_reviewed_queries": (
                    partially_reviewed_queries
                ),
                "unreviewed_queries": unreviewed_queries,
                "no_candidate_queries": no_candidate_queries,
            },
            "queries": query_reports,
        }

    def _candidate_query_map(self) -> dict[str, dict[str, Any]]:
        """Build stable query keys from the candidate report."""

        categories = self.candidates.get("categories", [])

        if not isinstance(categories, list):
            raise ValueError("Candidate categories must be a list.")

        result = {}

        for category_data in categories:
            if not isinstance(category_data, dict):
                raise ValueError("Invalid candidate category data.")

            category = category_data.get("category")
            queries = category_data.get("queries", [])

            if not isinstance(category, str) or not category:
                raise ValueError("Invalid candidate category.")

            if not isinstance(queries, list):
                raise ValueError(
                    f"Queries for category '{category}' must be a list."
                )

            for query_data in queries:
                if not isinstance(query_data, dict):
                    raise ValueError("Invalid candidate query data.")

                query = query_data.get("query")
                candidates = query_data.get("candidates", [])

                if not isinstance(query, str) or not query:
                    raise ValueError("Invalid candidate query.")

                if not isinstance(candidates, list):
                    raise ValueError(
                        f"Candidates for query '{query}' must be a list."
                    )

                for candidate in candidates:
                    if (
                        not isinstance(candidate, dict)
                        or not isinstance(candidate.get("url"), str)
                        or not candidate["url"]
                    ):
                        raise ValueError(
                            f"Invalid candidate URL for query '{query}'."
                        )

                query_key = f"{category}::{query}"

                if query_key in result:
                    raise ValueError(
                        f"Duplicate candidate query: {query_key}"
                    )

                result[query_key] = {
                    "category": category,
                    "query": query,
                    "candidates": candidates,
                }

        return result
