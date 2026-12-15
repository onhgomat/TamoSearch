
import json
from pathlib import Path

INPUT = Path("benchmark/reports/missed_candidate_triage.json")
OUTPUT = Path("benchmark/reports/triage_summary.json")


def main():
    with INPUT.open("r", encoding="utf-8") as file:
        report = json.load(file)

    candidates = report.get("candidates", [])

    groups = {
        "likely_irrelevant": [],
        "needs_review": [],
        "human_reviewed": [],
    }

    for candidate in candidates:
        status = candidate.get("triage_status")

        if status in groups:
            groups[status].append({
                "category": candidate.get("category"),
                "query": candidate.get("query"),
                "title": candidate.get("title"),
                "url": candidate.get("url"),
                "matched_query_terms": candidate.get(
                    "matched_query_terms", []
                ),
                "unmatched_query_terms": candidate.get(
                    "unmatched_query_terms", []
                ),
                "term_coverage": candidate.get("term_coverage"),
                "human_relevance_grade": candidate.get(
                    "human_relevance_grade"
                ),
            })

    output = {
        "metadata": {
            "total": len(candidates),
            "likely_irrelevant": len(groups["likely_irrelevant"]),
            "needs_review": len(groups["needs_review"]),
            "human_reviewed": len(groups["human_reviewed"]),
        },
        **groups,
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4, ensure_ascii=False)

    print("\nTRIAGE SUMMARY")
    print("=" * 50)

    for name, items in groups.items():
        print(f"{name}: {len(items)}")

    print(f"\nSaved: {OUTPUT}")


if __name__ == "__main__":
    main()
