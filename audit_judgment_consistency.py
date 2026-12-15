
import json
import re
from pathlib import Path

INPUT_PATH = Path(
    "benchmark/reports/missed_candidate_judgments.json"
)
OUTPUT_PATH = Path(
    "benchmark/reports/judgment_consistency_audit.json"
)

STOP_WORDS = {
    "the", "and", "for", "with", "from", "that",
    "this", "are", "was", "were", "using", "into",
    "about", "between", "through", "their", "what",
}


def tokenize(text):
    return {
        word
        for word in re.findall(r"\w+", text.casefold())
        if len(word) > 2 and word not in STOP_WORDS
    }


def main():
    with INPUT_PATH.open("r", encoding="utf-8") as file:
        judgments = json.load(file)

    if not isinstance(judgments, dict):
        raise ValueError("Unexpected judgment file structure.")

    flagged = []
    consistent = []

    for candidate in judgments.values():
        grade = candidate.get("relevance_grade")

        if grade is None:
            continue

        query_terms = tokenize(candidate.get("query", ""))
        document_text = " ".join(
            str(candidate.get(field, ""))
            for field in ("title", "description", "preview")
        )
        matched_terms = sorted(
            query_terms & tokenize(document_text)
        )

        item = {
            "category": candidate.get("category"),
            "query": candidate.get("query"),
            "title": candidate.get("title"),
            "url": candidate.get("url"),
            "human_relevance_grade": grade,
            "matched_query_terms": matched_terms,
        }

        if grade > 0 and not matched_terms:
            item["audit_status"] = "needs_confirmation"
            item["reason"] = (
                "Positive human grade but no lexical overlap. "
                "Semantic relevance may still exist."
            )
            flagged.append(item)
        else:
            item["audit_status"] = "no_lexical_warning"
            consistent.append(item)

    output = {
        "metadata": {
            "human_judgments_checked": len(flagged) + len(consistent),
            "needs_confirmation": len(flagged),
            "no_lexical_warning": len(consistent),
            "source": str(INPUT_PATH),
            "human_judgments_modified": False,
        },
        "needs_confirmation": flagged,
        "no_lexical_warning": consistent,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4, ensure_ascii=False)

    print("\nHUMAN JUDGMENT CONSISTENCY AUDIT")
    print("=" * 55)
    print(f"Judgments checked: {len(flagged) + len(consistent)}")
    print(f"Needs confirmation: {len(flagged)}")
    print(f"No lexical warning: {len(consistent)}")
    print(f"Output: {OUTPUT_PATH}")
    print("Source: Original human judgment file")
    print("Human judgments modified: No")
    print("=" * 55)

    for item in flagged:
        print(
            f"\nQuery: {item['query']}"
            f"\nTitle: {item['title']}"
            f"\nGrade: {item['human_relevance_grade']}"
        )


if __name__ == "__main__":
    main()
