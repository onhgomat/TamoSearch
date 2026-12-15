
import json
from collections import Counter, defaultdict
from pathlib import Path

INPUT_PATH = Path(
    "benchmark/reports/triage_summary.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/retrieval_gap_analysis.json"
)


def main():
    with INPUT_PATH.open("r", encoding="utf-8") as file:
        report = json.load(file)

    candidates = report.get("likely_irrelevant", [])
    candidates += report.get("needs_review", [])

    query_groups = defaultdict(list)
    category_counts = Counter()
    domain_counts = Counter()

    for candidate in candidates:
        category = candidate.get("category", "unknown")
        query = candidate.get("query", "unknown")

        query_groups[(category, query)].append(candidate)
        category_counts[category] += 1

        url = candidate.get("url", "")
        domain = url.split("/")[2] if "://" in url else "unknown"
        domain_counts[domain] += 1

    query_analysis = []

    for (category, query), items in query_groups.items():
        query_analysis.append({
            "category": category,
            "query": query,
            "candidate_count": len(items),
            "titles": [
                item.get("title")
                for item in items
            ],
        })

    query_analysis.sort(
        key=lambda item: item["candidate_count"],
        reverse=True,
    )

    output = {
        "metadata": {
            "analyzed_candidates": len(candidates),
            "queries_with_candidates": len(query_analysis),
            "categories": len(category_counts),
            "domains": len(domain_counts),
            "source": str(INPUT_PATH),
            "production_search_modified": False,
            "human_judgments_modified": False,
        },
        "category_distribution": dict(category_counts.most_common()),
        "domain_distribution": dict(domain_counts.most_common()),
        "largest_query_groups": query_analysis,
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\nTAMOSEARCH RETRIEVAL GAP ANALYSIS")
    print("=" * 60)
    print(f"Analyzed candidates: {len(candidates)}")
    print(f"Queries with candidates: {len(query_analysis)}")
    print(f"Categories: {len(category_counts)}")
    print(f"Domains: {len(domain_counts)}")

    print("\nCATEGORY DISTRIBUTION")

    for category, count in category_counts.most_common():
        print(f"{category:25} {count}")

    print("\nTOP 10 QUERY GROUPS")

    for item in query_analysis[:10]:
        print(
            f"{item['candidate_count']:3} | "
            f"{item['category']:20} | "
            f"{item['query']}"
        )

    print(f"\nReport saved: {OUTPUT_PATH}")
    print("Production retrieval modified: No")
    print("Human judgments modified: No")
    print("=" * 60)


if __name__ == "__main__":
    main()
