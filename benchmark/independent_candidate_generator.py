
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from crawler.hatc.storage.page_storage import PageStorage


class IndependentCandidateGenerator:
    """Generate benchmark candidates independently of TamoSearch ranking."""

    def __init__(
        self,
        storage: PageStorage,
        top_k: int = 10,
        preview_length: int = 500,
        batch_size: int = 100,
    ) -> None:
        if not isinstance(storage, PageStorage):
            raise TypeError("storage must be a PageStorage instance.")

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):
            raise ValueError("top_k must be a positive integer.")

        if (
            isinstance(preview_length, bool)
            or not isinstance(preview_length, int)
            or preview_length <= 0
        ):
            raise ValueError("preview_length must be a positive integer.")

        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size <= 0
        ):
            raise ValueError("batch_size must be a positive integer.")

        self.storage = storage
        self.top_k = top_k
        self.preview_length = preview_length
        self.batch_size = batch_size

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"\w+", text.casefold())

    def generate_query(self, query: str) -> list[dict[str, Any]]:
        """Retrieve candidates using independent lexical matching."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string.")

        query_terms = set(self._tokenize(query))

        if not query_terms:
            return []

        candidates = []
        seen_urls = set()

        for page in self.storage.iter_pages(
            batch_size=self.batch_size
        ):
            url = page.normalized_url

            if url in seen_urls:
                continue

            seen_urls.add(url)

            title = page.title or ""
            description = page.description or ""
            headings = " ".join(page.headings or [])
            content = page.content or ""

            document_text = " ".join(
                [title, description, headings, content]
            )

            document_terms = self._tokenize(document_text)

            if not document_terms:
                continue

            term_counts = Counter(document_terms)
            matched_terms = query_terms.intersection(term_counts)

            if not matched_terms:
                continue

            coverage = len(matched_terms) / len(query_terms)

            frequency = sum(
                term_counts[term] for term in matched_terms
            )

            normalized_frequency = (
                frequency / len(document_terms)
            )

            score = coverage + normalized_frequency

            candidates.append({
                "title": title,
                "url": url,
                "description": description,
                "preview": " ".join(content.split())[
                    :self.preview_length
                ],
                "scores": {
                    "independent": score,
                    "coverage": coverage,
                    "term_frequency": frequency,
                },
                "source": "independent",
                "relevance_grade": None,
            })

        candidates.sort(
            key=lambda item: (
                item["scores"]["independent"],
                item["scores"]["coverage"],
                item["scores"]["term_frequency"],
            ),
            reverse=True,
        )

        results = candidates[:self.top_k]

        for rank, candidate in enumerate(results, start=1):
            candidate["rank"] = rank

        return results

    def generate(
        self,
        benchmark_queries: dict[str, list[str]],
    ) -> dict[str, Any]:
        """Generate independent candidates for all benchmark queries."""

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
                candidates = self.generate_query(query)

                category_data["queries"].append({
                    "query": query,
                    "candidate_count": len(candidates),
                    "candidates": candidates,
                })

                total_queries += 1
                total_candidates += len(candidates)

            categories.append(category_data)

        return {
            "metadata": {
                "generated_at": datetime.now(UTC).isoformat(),
                "retrieval_method": "independent_lexical_matching",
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
        """Export independent candidates as formatted JSON."""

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
