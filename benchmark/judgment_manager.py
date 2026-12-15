
import json
from pathlib import Path
from typing import Any


class BenchmarkJudgmentManager:
    """Collect and persist human-verified relevance judgments."""

    VALID_GRADES = {0, 1, 2, 3}

    def __init__(
        self,
        candidates_path: str | Path,
        judgments_path: str | Path,
    ) -> None:
        self.candidates_path = Path(candidates_path)
        self.judgments_path = Path(judgments_path)

        if not self.candidates_path.exists():
            raise FileNotFoundError(
                f"Candidate file not found: {self.candidates_path}"
            )

        self.candidates = json.loads(
            self.candidates_path.read_text(encoding="utf-8")
        )

        self.judgments = self._load_judgments()

    def _load_judgments(self) -> dict[str, Any]:
        if not self.judgments_path.exists():
            return {
                "metadata": {
                    "grading_scale": {
                        "0": "Not relevant",
                        "1": "Slightly relevant",
                        "2": "Relevant",
                        "3": "Highly relevant",
                    },
                    "pool_source": "TamoSearch candidate generator",
                    "human_verified": True,
                },
                "queries": {},
            }

        data = json.loads(
            self.judgments_path.read_text(encoding="utf-8")
        )

        if not isinstance(data.get("queries"), dict):
            raise ValueError("Invalid judgments file structure.")

        return data

    @staticmethod
    def _query_key(category: str, query: str) -> str:
        return f"{category}::{query}"

    def _save(self) -> None:
        self.judgments_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path = self.judgments_path.with_suffix(".tmp")

        temporary_path.write_text(
            json.dumps(
                self.judgments,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        temporary_path.replace(self.judgments_path)

    def review(self) -> None:
        """Interactively review candidates and save human grades."""

        categories = self.candidates.get("categories", [])

        if not categories:
            raise ValueError("No benchmark candidates were found.")

        print("\n" + "=" * 75)
        print("TAMOSEARCH HUMAN RELEVANCE JUDGMENT")
        print("=" * 75)
        print("0 = Not relevant")
        print("1 = Slightly relevant")
        print("2 = Relevant")
        print("3 = Highly relevant")
        print("s = Skip candidate")
        print("q = Save and quit")
        print("=" * 75)

        for category_data in categories:
            category = category_data["category"]

            print(f"\n\nCATEGORY: {category}")
            print("=" * 75)

            for query_data in category_data.get("queries", []):
                query = query_data["query"]
                query_key = self._query_key(category, query)

                query_record = self.judgments["queries"].setdefault(
                    query_key,
                    {
                        "category": category,
                        "query": query,
                        "pool_source": "TamoSearch",
                        "documents": {},
                    },
                )

                candidates = query_data.get("candidates", [])

                print(f"\nQUERY: {query}")
                print(f"Candidates: {len(candidates)}")

                if not candidates:
                    print("No candidates available for this query.")
                    continue

                for candidate in candidates:
                    url = candidate["url"]

                    if url in query_record["documents"]:
                        continue

                    self._display_candidate(candidate)

                    while True:
                        choice = input(
                            "\nRelevance grade [0-3, s, q]: "
                        ).strip().lower()

                        if choice == "q":
                            self._save()
                            print("\nProgress saved. Review paused.")
                            return

                        if choice == "s":
                            break

                        if choice not in {"0", "1", "2", "3"}:
                            print("Enter 0, 1, 2, 3, s, or q.")
                            continue

                        grade = int(choice)

                        query_record["documents"][url] = {
                            "relevance_grade": grade,
                            "candidate_rank": candidate["rank"],
                            "title": candidate.get("title"),
                        }

                        self._save()

                        print(f"Saved grade {grade}.")
                        break

        self._save()

        print("\n" + "=" * 75)
        print("RELEVANCE REVIEW FINISHED")
        print("=" * 75)
        print(f"Judgments saved to: {self.judgments_path}")

    def _display_candidate(self, candidate: dict[str, Any]) -> None:
        print("\n" + "-" * 75)
        print(f"Rank: {candidate['rank']}")
        print(f"Title: {candidate.get('title') or 'Untitled'}")
        print(f"URL: {candidate['url']}")
        print(f"Description: {candidate.get('description') or 'None'}")
        print(f"Preview: {candidate.get('preview') or 'None'}")

        scores = candidate.get("scores", {})

        print(
            "Scores: "
            f"Hybrid={scores.get('hybrid', 0):.4f}, "
            f"BM25={scores.get('bm25', 0):.4f}"
        )

    def show_summary(self) -> None:
        """Display the number of judgments saved."""

        query_records = self.judgments.get("queries", {})

        total_judgments = sum(
            len(record.get("documents", {}))
            for record in query_records.values()
        )

        print("\nJUDGMENT SUMMARY")
        print("-" * 40)
        print(f"Queries reviewed: {len(query_records)}")
        print(f"Documents judged: {total_judgments}")

        grade_counts = {grade: 0 for grade in self.VALID_GRADES}

        for record in query_records.values():
            for document in record.get("documents", {}).values():
                grade_counts[document["relevance_grade"]] += 1

        for grade, count in grade_counts.items():
            print(f"Grade {grade}: {count}")
