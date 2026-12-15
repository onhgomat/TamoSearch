
import json
from pathlib import Path

SOURCE = Path(
    "benchmark/reports/enriched_missed_candidates.json"
)
JUDGMENTS = Path(
    "benchmark/reports/missed_candidate_judgments.json"
)
OUTPUT = Path(
    "benchmark/reports/representative_review_queue.json"
)

MAX_PER_CATEGORY = 1


def main():
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    judgments = json.loads(JUDGMENTS.read_text(encoding="utf-8"))

    judged = {
        (item.get("query"), item.get("url"))
        for item in judgments.values()
    }

    selected = []
    categories = set()
    seen = set()

    for query_group in source.get("queries", []):
        category = query_group.get("category", "uncategorized")
        query = query_group.get("query", "")

        if category in categories:
            continue

        for candidate in query_group.get("candidates", []):
            url = candidate.get("url", "")
            identity = (query, url)

            if not url or identity in seen:
                continue

            seen.add(identity)

            if identity in judged:
                continue

            selected.append({
                "category": category,
                "query": query,
                "title": candidate.get("title", ""),
                "url": url,
                "description": candidate.get("description", ""),
                "preview": candidate.get("preview", ""),
                "relevance_grade": None,
            })

            categories.add(category)
            break

    result = {
        "metadata": {
            "selected_candidates": len(selected),
            "categories_covered": len(categories),
            "selection": "One unjudged candidate per category",
            "human_judgments_modified": False,
            "production_retrieval_modified": False,
        },
        "candidates": selected,
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(result, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nREPRESENTATIVE HUMAN REVIEW QUEUE")
    print("=" * 55)
    print(f"Candidates selected: {len(selected)}")
    print(f"Categories covered: {len(categories)}")
    print(f"Existing judgments preserved: {len(judged)}")

    for item in selected:
        print(
            f"\n[{item['category']}] {item['query']}"
            f"\nTitle: {item['title']}"
            f"\nURL: {item['url']}"
        )

    print(f"\nOutput: {OUTPUT}")
    print("Existing judgments modified: No")
    print("Production retrieval modified: No")


if __name__ == "__main__":
    main()
