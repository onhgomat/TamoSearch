
import json
import re
from pathlib import Path

SOURCE = Path(
    "benchmark/reports/representative_review_queue.json"
)
OUTPUT = Path(
    "benchmark/reports/filtered_representative_review.json"
)

STOP_WORDS = {
    "the", "and", "for", "with", "from", "that",
    "this", "are", "was", "were", "using", "into",
    "about", "between", "what", "how",
}


def tokenize(text):
    return {
        word
        for word in re.findall(r"\w+", text.casefold())
        if len(word) > 2 and word not in STOP_WORDS
    }


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))

    review = []
    low_overlap = []

    for item in data.get("candidates", []):
        query_terms = tokenize(item.get("query", ""))
        content_terms = tokenize(
            " ".join(
                (
                    item.get("title", ""),
                    item.get("description", ""),
                    item.get("preview", ""),
                )
            )
        )

        matched = sorted(query_terms & content_terms)

        result = {
            **item,
            "matched_query_terms": matched,
            "lexical_overlap_count": len(matched),
        }

        if matched:
            review.append(result)
        else:
            low_overlap.append(result)

    output = {
        "metadata": {
            "total_candidates": len(data.get("candidates", [])),
            "needs_human_review": len(review),
            "low_lexical_overlap": len(low_overlap),
            "human_grades_assigned": False,
            "original_judgments_modified": False,
            "production_retrieval_modified": False,
        },
        "needs_human_review": review,
        "low_lexical_overlap": low_overlap,
    }

    OUTPUT.write_text(
        json.dumps(output, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nREVIEW QUEUE FILTER")
    print("=" * 50)
    print(f"Total candidates: {len(data.get('candidates', []))}")
    print(f"Needs human review: {len(review)}")
    print(f"Low lexical overlap: {len(low_overlap)}")
    print(f"Output: {OUTPUT}")
    print("No relevance grades assigned.")
    print("Original judgments unchanged.")


if __name__ == "__main__":
    main()
