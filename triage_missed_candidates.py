
import json
import re
from pathlib import Path

INPUT_PATH = Path(
    "benchmark/reports/enriched_missed_candidates.json"
)

JUDGMENTS_PATH = Path(
    "benchmark/reports/missed_candidate_judgments.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/missed_candidate_triage.json"
)

# General linguistic stop words, not topic-specific terms.
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been",
    "by", "for", "from", "has", "have", "in", "into",
    "is", "it", "its", "of", "on", "or", "that", "the",
    "their", "this", "to", "was", "were", "with", "using",
    "use", "what", "which", "how", "why", "when", "where",
    "about", "between", "through", "over", "under",
}


def load_json(path: Path, default):
    if not path.exists():
        return default

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"\b[a-z0-9]+\b", text.casefold()))


def meaningful_terms(query: str) -> set[str]:
    return {
        term
        for term in tokenize(query)
        if term not in STOP_WORDS and len(term) > 2
    }


def candidate_key(candidate: dict) -> str:
    return "|".join([
        str(candidate.get("category", "")),
        str(candidate.get("query", "")),
        str(candidate.get("url", "")),
    ])


def collect_candidates(report: dict) -> list[dict]:
    results = []

    for query_data in report.get("queries", []):
        for candidate in query_data.get("candidates", []):
            results.append({
                "category": query_data.get("category"),
                "query": query_data.get("query"),
                "title": candidate.get("title"),
                "url": candidate.get("url"),
                "description": candidate.get("description"),
                "preview": candidate.get("preview"),
                "scores": candidate.get("scores"),
                "rank": candidate.get("rank"),
            })

    return results


def classify_candidate(candidate: dict) -> dict:
    query = str(candidate.get("query") or "")
    query_terms = meaningful_terms(query)

    document_text = " ".join([
        str(candidate.get("title") or ""),
        str(candidate.get("description") or ""),
        str(candidate.get("preview") or ""),
    ])

    document_terms = tokenize(document_text)

    matched_terms = sorted(query_terms & document_terms)
    unmatched_terms = sorted(query_terms - document_terms)

    coverage = (
        len(matched_terms) / len(query_terms)
        if query_terms
        else 0.0
    )

    if not query_terms:
        status = "needs_review"
        reason = "No meaningful query terms available."

    elif not matched_terms:
        status = "likely_irrelevant"
        reason = "No meaningful query terms found in document text."

    else:
        status = "needs_review"
        reason = "Some query terms match; semantic relevance is unverified."

    return {
        **candidate,
        "triage_status": status,
        "matched_query_terms": matched_terms,
        "unmatched_query_terms": unmatched_terms,
        "term_coverage": round(coverage, 4),
        "triage_reason": reason,
    }


def main() -> None:
    print("\nLoading candidate report...")

    report = load_json(INPUT_PATH, None)

    if report is None:
        raise FileNotFoundError(INPUT_PATH)

    candidates = collect_candidates(report)
    human_judgments = load_json(JUDGMENTS_PATH, {})

    if not isinstance(human_judgments, dict):
        raise ValueError("Human judgment file must contain a JSON object.")

    results = []

    for candidate in candidates:
        key = candidate_key(candidate)
        result = classify_candidate(candidate)

        if key in human_judgments:
            result["human_relevance_grade"] = (
                human_judgments[key].get("relevance_grade")
            )
            result["triage_status"] = "human_reviewed"
            result["triage_reason"] = (
                "Existing human judgment preserved."
            )
        else:
            result["human_relevance_grade"] = None

        results.append(result)

    likely_irrelevant = sum(
        item["triage_status"] == "likely_irrelevant"
        for item in results
    )

    needs_review = sum(
        item["triage_status"] == "needs_review"
        for item in results
    )

    human_reviewed = sum(
        item["triage_status"] == "human_reviewed"
        for item in results
    )

    output = {
        "metadata": {
            "total_candidates": len(results),
            "likely_irrelevant": likely_irrelevant,
            "needs_review": needs_review,
            "human_reviewed": human_reviewed,
            "human_judgments_modified": False,
            "production_search_modified": False,
            "method": "topic-independent lexical triage",
            "warning": (
                "Machine triage is not a human relevance judgment. "
                "Likely irrelevant candidates are preliminary flags."
            ),
        },
        "candidates": results,
    }

    save_json(OUTPUT_PATH, output)

    print("\n" + "=" * 60)
    print("MISSED CANDIDATE AUTOMATED TRIAGE")
    print("=" * 60)
    print(f"Total candidates: {len(results)}")
    print(f"Likely irrelevant: {likely_irrelevant}")
    print(f"Needs review: {needs_review}")
    print(f"Already human-reviewed: {human_reviewed}")
    print(f"Output: {OUTPUT_PATH}")
    print("Human judgments modified: No")
    print("Production retrieval modified: No")
    print("=" * 60)


if __name__ == "__main__":
    main()
