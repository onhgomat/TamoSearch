
import json
from pathlib import Path

INPUT_PATH = Path(
    "benchmark/reports/candidate_comparison.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/missed_candidates.json"
)


def load_report(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Report not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def analyze_missed_candidates(report: dict) -> dict:
    results = []
    total_missed = 0

    for query_data in report.get("queries", []):
        missed_urls = set(
            query_data.get("independent_only_urls", [])
        )

        if not missed_urls:
            continue

        candidates = []

        for url in sorted(missed_urls):
            candidates.append({
                "url": url,
                "title": None,
                "description": None,
                "preview": None,
                "independent_score": None,
            })

        total_missed += len(candidates)

        results.append({
            "category": query_data.get("category"),
            "query": query_data.get("query"),
            "tamosearch_count": query_data.get(
                "tamosearch_count", 0
            ),
            "independent_count": query_data.get(
                "independent_count", 0
            ),
            "missed_candidate_count": len(candidates),
            "candidates": candidates,
        })

    results.sort(
        key=lambda item: item["missed_candidate_count"],
        reverse=True,
    )

    return {
        "metadata": {
            "analysis": "independent_only_candidate_analysis",
            "queries_with_missed_candidates": len(results),
            "total_missed_candidates": total_missed,
            "candidate_details_available": False,
            "production_search_modified": False,
        },
        "queries": results,
    }


def main() -> None:
    print("\nLoading candidate comparison...")

    report = load_report(INPUT_PATH)
    analysis = analyze_missed_candidates(report)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            analysis,
            file,
            indent=4,
            ensure_ascii=False,
        )

    metadata = analysis["metadata"]

    print("\n" + "=" * 60)
    print("MISSED CANDIDATE ANALYSIS")
    print("=" * 60)
    print(
        "Queries with missed candidates: "
        f"{metadata['queries_with_missed_candidates']}"
    )
    print(
        "Independent-only candidates: "
        f"{metadata['total_missed_candidates']}"
    )

    print("\nTOP QUERIES")
    print("-" * 60)

    for item in analysis["queries"][:10]:
        print(
            f"{item['missed_candidate_count']:>3} | "
            f"{item['category']} | {item['query']}"
        )

    print(f"\nReport saved: {OUTPUT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
