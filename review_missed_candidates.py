
import json
from pathlib import Path
from typing import Any

INPUT_PATH = Path(
    "benchmark/reports/enriched_missed_candidates.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/missed_candidate_judgments.json"
)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
        )


def collect_candidates(report: dict) -> list[dict]:
    candidates = []

    for query_data in report.get("queries", []):
        for candidate in query_data.get("candidates", []):
            candidates.append({
                "category": query_data.get("category"),
                "query": query_data.get("query"),
                "title": candidate.get("title"),
                "url": candidate.get("url"),
                "description": candidate.get("description"),
                "preview": candidate.get("preview"),
                "scores": candidate.get("scores"),
                "rank": candidate.get("rank"),
            })

    return candidates


def candidate_key(candidate: dict) -> str:
    return "|".join([
        str(candidate.get("category", "")),
        str(candidate.get("query", "")),
        str(candidate.get("url", "")),
    ])


def review_candidates(
    candidates: list[dict],
    judgments: dict,
) -> None:
    for index, candidate in enumerate(candidates, start=1):
        key = candidate_key(candidate)

        if key in judgments:
            continue

        print("\n" + "=" * 75)
        print(f"CANDIDATE {index}/{len(candidates)}")
        print("=" * 75)

        print(f"Category: {candidate['category']}")
        print(f"Query: {candidate['query']}")
        print(f"Title: {candidate['title']}")
        print(f"URL: {candidate['url']}")

        print("\nDescription:")
        print(candidate["description"] or "Not available")

        print("\nContent preview:")
        print(candidate["preview"] or "Not available")

        print("\nIndependent scores:")
        print(
            json.dumps(
                candidate["scores"],
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nRelevance grading:")
        print("0 = Not relevant")
        print("1 = Slightly relevant")
        print("2 = Relevant")
        print("3 = Highly relevant")
        print("s = Skip")
        print("q = Save and quit")

        while True:
            choice = input("\nRelevance grade [0-3, s, q]: ")
            choice = choice.strip().lower()

            if choice == "q":
                print("\nReview saved. Exiting.")
                return

            if choice == "s":
                break

            if choice in {"0", "1", "2", "3"}:
                judgments[key] = {
                    **candidate,
                    "relevance_grade": int(choice),
                }

                save_json(OUTPUT_PATH, judgments)

                print(f"Saved relevance grade {choice}.")
                break

            print("Invalid input. Enter 0, 1, 2, 3, s, or q.")

    print("\nAll candidates have been reviewed or skipped.")


def main() -> None:
    print("\nLoading missed candidates...")

    report = load_json(INPUT_PATH, None)

    if report is None:
        raise FileNotFoundError(
            f"Candidate report not found: {INPUT_PATH}"
        )

    candidates = collect_candidates(report)

    judgments = load_json(OUTPUT_PATH, {})

    if not isinstance(judgments, dict):
        raise ValueError("Existing judgment file is invalid.")

    reviewed = len(judgments)

    print(f"Total candidates: {len(candidates)}")
    print(f"Previously judged: {reviewed}")
    print(f"Remaining: {len(candidates) - reviewed}")

    if not candidates:
        print("No candidates available for review.")
        return

    review_candidates(candidates, judgments)

    print("\n" + "=" * 60)
    print("MISSED CANDIDATE REVIEW SUMMARY")
    print("=" * 60)
    print(f"Total candidates: {len(candidates)}")
    print(f"Judgments saved: {len(judgments)}")
    print(f"Remaining: {len(candidates) - len(judgments)}")
    print(f"Judgment file: {OUTPUT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
