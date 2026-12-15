
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine


class BenchmarkCandidateGenerator:
    """Generate reviewable document candidates for benchmark queries."""

    def __init__(
        self,
        engine: TamoSearchEngine,
        top_k: int = 10,
        preview_length: int = 500,
    ) -> None:
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        if preview_length <= 0:
            raise ValueError("preview_length must be greater than zero.")

        self.engine = engine
        self.top_k = top_k
        self.preview_length = preview_length

    def generate(
        self,
        benchmark_queries: dict[str, list[str]],
    ) -> dict[str, Any]:
        """Search every query and collect ranked document candidates."""

        if not isinstance(benchmark_queries, dict):
            raise TypeError("benchmark_queries must be a dictionary.")

        categories = []
        total_queries = 0
        total_candidates = 0

        for category, queries in benchmark_queries.items():
            if not isinstance(queries, list):
                raise TypeError(
                    f"Queries for category '{category}' must be a list."
                )

            category_data = {
                "category": category,
                "queries": [],
            }

            for query in queries:
                if not isinstance(query, str) or not query.strip():
                    raise ValueError(
                        f"Invalid query in category '{category}'."
                    )

                response = self.engine.search(
                    query.strip(),
                    top_k=self.top_k,
                )

                candidates = []

                for result in response.results:
                    page = result.page

                    content = " ".join(
                        (getattr(page, "content", "") or "").split()
                    )

                    candidate = {
                        "rank": result.rank,
                        "title": getattr(page, "title", None),
                        "url": page.normalized_url,
                        "description": getattr(
                            page,
                            "description",
                            None,
                        ),
                        "preview": content[:self.preview_length],
                        "scores": {
                            "hybrid": result.score,
                            "bm25": result.bm25_score,
                            "quality": result.quality_score,
                            "coverage": result.coverage_score,
                            "proximity": result.proximity_score,
                        },
                        "relevance_grade": None,
                    }

                    candidates.append(candidate)

                category_data["queries"].append(
                    {
                        "query": query,
                        "candidate_count": len(candidates),
                        "candidates": candidates,
                    }
                )

                total_queries += 1
                total_candidates += len(candidates)

            categories.append(category_data)

        return {
            "metadata": {
                "generated_at": datetime.now(
                    UTC
                ).isoformat(),
                "top_k": self.top_k,
                "category_count": len(categories),
                "query_count": total_queries,
                "candidate_count": total_candidates,
                "relevance_grades_assigned": False,
            },
            "categories": categories,
        }

    @staticmethod
    def export(
        report: dict[str, Any],
        output_path: str | Path,
    ) -> Path:
        """Export generated candidates as formatted JSON."""

        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(
                report,
                file,
                indent=4,
                ensure_ascii=False,
            )

        return path
