
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

COMPARISON_PATH = Path(
    "benchmark/reports/candidate_comparison.json"
)

INDEPENDENT_PATH = Path(
    "benchmark/reports/independent_candidates.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/enriched_missed_candidates.json"
)


def load_json(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def normalize_url(url: str) -> str:
    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        parsed = urlsplit(url.strip())
        scheme = parsed.scheme.casefold()
        hostname = (parsed.hostname or "").casefold()

        if not hostname:
            return url.strip().casefold().rstrip("/")

        port = parsed.port

        if port and not (
            (scheme == "http" and port == 80)
            or (scheme == "https" and port == 443)
        ):
            hostname = f"{hostname}:{port}"

        return urlunsplit((
            scheme,
            hostname,
            parsed.path.rstrip("/"),
            parsed.query,
            "",
        )).casefold()

    except (ValueError, TypeError):
        return url.strip().casefold().rstrip("/")


def build_candidate_lookup(report: dict) -> dict:
    lookup = {}

    for category_data in report.get("categories", []):
        category = category_data.get("category", "")

        for query_data in category_data.get("queries", []):
            query = query_data.get("query", "")

            key = (
                str(category).casefold(),
                " ".join(str(query).casefold().split()),
            )

            for candidate in query_data.get("candidates", []):
                if not isinstance(candidate, dict):
                    continue

                url = normalize_url(candidate.get("url", ""))

                if url:
                    lookup[(key, url)] = candidate

    return lookup


def enrich_candidates(
    comparison: dict,
    independent_report: dict,
) -> dict:
    lookup = build_candidate_lookup(independent_report)

    enriched_queries = []
    total_enriched = 0
    total_missing_details = 0

    for query_data in comparison.get("queries", []):
        category = query_data.get("category", "")
        query = query_data.get("query", "")

        key = (
            str(category).casefold(),
            " ".join(str(query).casefold().split()),
        )

        enriched = []

        for url in query_data.get("independent_only_urls", []):
            normalized = normalize_url(url)
            candidate = lookup.get((key, normalized))

            if candidate is None:
                total_missing_details += 1
                candidate = {}

            else:
                total_enriched += 1

            enriched.append({
                "title": candidate.get("title"),
                "url": candidate.get("url", url),
                "description": candidate.get("description"),
                "preview": candidate.get("preview"),
                "scores": candidate.get("scores"),
                "rank": candidate.get("rank"),
                "source": "independent",
                "relevance_grade": None,
                "details_found": bool(candidate),
            })

        if enriched:
            enriched_queries.append({
                "category": category,
                "query": query,
                "tamosearch_count": query_data.get(
                    "tamosearch_count", 0
                ),
                "independent_count": query_data.get(
                    "independent_count", 0
                ),
                "missed_candidate_count": len(enriched),
                "candidates": enriched,
            })

    enriched_queries.sort(
        key=lambda item: item["missed_candidate_count"],
        reverse=True,
    )

    return {
        "metadata": {
            "analysis": "enriched_independent_only_candidates",
            "queries_with_missed_candidates": len(enriched_queries),
            "total_missed_candidates": (
                total_enriched + total_missing_details
            ),
            "candidate_details_found": total_enriched,
            "candidate_details_missing": total_missing_details,
            "human_judgments_modified": False,
            "production_search_modified": False,
        },
        "queries": enriched_queries,
    }


def main() -> None:
    print("\nLoading reports...")

    comparison = load_json(COMPARISON_PATH)
    independent = load_json(INDEPENDENT_PATH)

    print("Matching candidate details...")

    report = enrich_candidates(comparison, independent)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    metadata = report["metadata"]

    print("\n" + "=" * 60)
    print("ENRICHED MISSED CANDIDATE ANALYSIS")
    print("=" * 60)
    print(
        f"Queries: "
        f"{metadata['queries_with_missed_candidates']}"
    )
    print(
        f"Total missed candidates: "
        f"{metadata['total_missed_candidates']}"
    )
    print(
        f"Candidate details found: "
        f"{metadata['candidate_details_found']}"
    )
    print(
        f"Candidate details missing: "
        f"{metadata['candidate_details_missing']}"
    )
    print(f"Output: {OUTPUT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
