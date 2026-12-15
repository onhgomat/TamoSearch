
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

TAMOSEARCH_PATH = Path("benchmark/reports/candidates.json")
INDEPENDENT_PATH = Path(
    "benchmark/reports/independent_candidates.json"
)
OUTPUT_PATH = Path(
    "benchmark/reports/candidate_comparison.json"
)


def normalize_url(url: str) -> str:
    """Normalize URLs for reliable candidate comparison."""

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

        path = parsed.path.rstrip("/")

        return urlunsplit((
            scheme,
            hostname,
            path,
            parsed.query,
            "",
        )).casefold()

    except (ValueError, TypeError):
        return url.strip().casefold().rstrip("/")


def normalize_query(query: str) -> str:
    """Normalize query text for matching reports."""

    return " ".join(str(query).casefold().split())


def load_report(path: Path) -> dict:
    """Load and validate a candidate report."""

    if not path.exists():
        raise FileNotFoundError(
            f"Candidate report not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if not isinstance(report, dict):
        raise ValueError(f"Invalid report structure: {path}")

    if not isinstance(report.get("categories"), list):
        raise ValueError(
            f"Missing or invalid categories in: {path}"
        )

    return report


def extract_queries(report: dict) -> dict:
    """Extract candidates using category and query as identifiers."""

    extracted = {}

    for category_data in report["categories"]:
        category = category_data.get("category", "")

        for query_data in category_data.get("queries", []):
            query = query_data.get("query", "")

            key = (
                str(category).casefold(),
                normalize_query(query),
            )

            candidates = query_data.get("candidates", [])

            if not isinstance(candidates, list):
                candidates = []

            urls = {
                normalize_url(candidate.get("url", ""))
                for candidate in candidates
                if isinstance(candidate, dict)
                and normalize_url(candidate.get("url", ""))
            }

            extracted[key] = {
                "category": category,
                "query": query,
                "urls": urls,
            }

    return extracted


def compare_reports(
    tamosearch_report: dict,
    independent_report: dict,
) -> dict:
    """Compare candidate coverage and overlap for every query."""

    tamosearch_queries = extract_queries(tamosearch_report)
    independent_queries = extract_queries(independent_report)

    all_keys = sorted(
        set(tamosearch_queries) | set(independent_queries)
    )

    comparisons = []

    total_tamosearch = 0
    total_independent = 0
    total_overlap = 0

    tamosearch_only_total = 0
    independent_only_total = 0

    tamosearch_covered = 0
    independent_covered = 0
    both_covered = 0
    neither_covered = 0

    for key in all_keys:
        tamo_data = tamosearch_queries.get(key)
        independent_data = independent_queries.get(key)

        tamo_urls = (
            tamo_data["urls"] if tamo_data else set()
        )

        independent_urls = (
            independent_data["urls"]
            if independent_data
            else set()
        )

        shared = tamo_urls & independent_urls
        tamo_only = tamo_urls - independent_urls
        independent_only = independent_urls - tamo_urls
        union = tamo_urls | independent_urls

        tamo_count = len(tamo_urls)
        independent_count = len(independent_urls)
        overlap_count = len(shared)

        jaccard = (
            overlap_count / len(union)
            if union
            else 0.0
        )

        total_tamosearch += tamo_count
        total_independent += independent_count
        total_overlap += overlap_count

        tamosearch_only_total += len(tamo_only)
        independent_only_total += len(independent_only)

        if tamo_count:
            tamosearch_covered += 1

        if independent_count:
            independent_covered += 1

        if tamo_count and independent_count:
            both_covered += 1
        elif not tamo_count and not independent_count:
            neither_covered += 1

        category = (
            tamo_data["category"]
            if tamo_data
            else independent_data["category"]
        )

        query = (
            tamo_data["query"]
            if tamo_data
            else independent_data["query"]
        )

        comparisons.append({
            "category": category,
            "query": query,
            "tamosearch_count": tamo_count,
            "independent_count": independent_count,
            "shared_count": overlap_count,
            "tamosearch_only_count": len(tamo_only),
            "independent_only_count": len(independent_only),
            "jaccard_overlap": round(jaccard, 4),
            "shared_urls": sorted(shared),
            "tamosearch_only_urls": sorted(tamo_only),
            "independent_only_urls": sorted(independent_only),
        })

    query_count = len(all_keys)

    return {
        "metadata": {
            "comparison_method": "normalized_url_set_comparison",
            "query_count": query_count,
            "tamosearch_candidate_count": total_tamosearch,
            "independent_candidate_count": total_independent,
            "shared_candidate_count": total_overlap,
            "tamosearch_only_count": tamosearch_only_total,
            "independent_only_count": independent_only_total,
            "tamosearch_query_coverage": tamosearch_covered,
            "independent_query_coverage": independent_covered,
            "both_covered_queries": both_covered,
            "neither_covered_queries": neither_covered,
            "tamosearch_coverage_rate": round(
                tamosearch_covered / query_count, 4
            ) if query_count else 0.0,
            "independent_coverage_rate": round(
                independent_covered / query_count, 4
            ) if query_count else 0.0,
            "human_judgments_modified": False,
            "production_search_modified": False,
        },
        "queries": comparisons,
    }


def main() -> None:
    print("\nLoading candidate reports...")

    tamosearch_report = load_report(TAMOSEARCH_PATH)
    independent_report = load_report(INDEPENDENT_PATH)

    print("Comparing candidate sets...")

    comparison = compare_reports(
        tamosearch_report,
        independent_report,
    )

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            comparison,
            file,
            indent=4,
            ensure_ascii=False,
        )

    metadata = comparison["metadata"]

    print("\n" + "=" * 65)
    print("TAMOSEARCH CANDIDATE COMPARISON")
    print("=" * 65)

    print(f"Queries compared: {metadata['query_count']}")
    print(
        "TamoSearch candidates: "
        f"{metadata['tamosearch_candidate_count']}"
    )
    print(
        "Independent candidates: "
        f"{metadata['independent_candidate_count']}"
    )
    print(
        "Shared candidates: "
        f"{metadata['shared_candidate_count']}"
    )
    print(
        "TamoSearch-only candidates: "
        f"{metadata['tamosearch_only_count']}"
    )
    print(
        "Independent-only candidates: "
        f"{metadata['independent_only_count']}"
    )

    print("\nQUERY COVERAGE")
    print("-" * 65)

    print(
        "TamoSearch: "
        f"{metadata['tamosearch_query_coverage']}/"
        f"{metadata['query_count']} "
        f"({metadata['tamosearch_coverage_rate']:.1%})"
    )

    print(
        "Independent: "
        f"{metadata['independent_query_coverage']}/"
        f"{metadata['query_count']} "
        f"({metadata['independent_coverage_rate']:.1%})"
    )

    print(
        "Both returned candidates: "
        f"{metadata['both_covered_queries']}"
    )

    print(
        "Neither returned candidates: "
        f"{metadata['neither_covered_queries']}"
    )

    print(f"\nReport saved: {OUTPUT_PATH}")
    print("Human judgments modified: No")
    print("Production retrieval modified: No")
    print("=" * 65)


if __name__ == "__main__":
    main()
