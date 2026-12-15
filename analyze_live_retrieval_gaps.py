
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

REPORT_DIR = Path("benchmark/reports")
INDEPENDENT_FILE = REPORT_DIR / "independent_candidates.json"
OUTPUT_FILE = REPORT_DIR / "live_retrieval_gap_analysis.json"
TOP_K = 10


def normalize_url(url: str) -> str:
    """Normalize URLs for reliable comparison."""
    parts = urlsplit(url.strip())

    path = parts.path.rstrip("/") or "/"

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        path,
        parts.query,
        "",
    ))


def extract_live_result(result) -> dict:
    """Extract comparable fields from a live search result."""
    page = result.page

    return {
        "title": getattr(page, "title", ""),
        "url": (
            getattr(page, "url", None)
            or getattr(page, "normalized_url", "")
        ),
        "score": getattr(result, "score", None),
        "rank": getattr(result, "rank", None),
    }


def load_independent_candidates() -> dict:
    data = json.loads(
        INDEPENDENT_FILE.read_text(encoding="utf-8")
    )

    queries = {}

    for category in data["categories"]:
        category_name = category["category"]

        for query_record in category["queries"]:
            query = query_record["query"]

            queries[query] = {
                "category": category_name,
                "candidates": query_record["candidates"],
            }

    return queries


def main() -> None:
    if not INDEPENDENT_FILE.exists():
        raise FileNotFoundError(INDEPENDENT_FILE)

    independent_queries = load_independent_candidates()

    database = Database.from_env()
    query_reports = []

    try:
        database.connect()

        repository = PageRepository(
            database.get_collection("crawled_pages")
        )
        storage = PageStorage(repository)
        indexer = PageStorageIndexer(storage, page_size=100)

        engine = TamoSearchEngine(indexer)

        indexed_count = engine.refresh()

        print(f"Live index loaded: {indexed_count} documents")
        print(f"Benchmark queries: {len(independent_queries)}")
        print("Running live comparisons...\n")

        for number, (query, reference) in enumerate(
            independent_queries.items(), start=1
        ):
            category = reference["category"]
            independent = reference["candidates"]

            try:
                response = engine.search(query, top_k=TOP_K)

                live_results = [
                    extract_live_result(result)
                    for result in response.results
                ]

                live_urls = {
                    normalize_url(item["url"])
                    for item in live_results
                    if item["url"]
                }

                independent_urls = {
                    normalize_url(item["url"])
                    for item in independent
                    if item.get("url")
                }

                independent_only = [
                    item for item in independent
                    if item.get("url")
                    and normalize_url(item["url"]) not in live_urls
                ]

                live_only = [
                    item for item in live_results
                    if item["url"]
                    and normalize_url(item["url"])
                    not in independent_urls
                ]

                shared = live_urls & independent_urls

                query_reports.append({
                    "query": query,
                    "category": category,
                    "status": "success",
                    "independent_count": len(independent_urls),
                    "live_count": len(live_urls),
                    "shared_count": len(shared),
                    "independent_only_count": len(independent_only),
                    "live_only_count": len(live_only),
                    "independent_only": independent_only,
                    "live_only": live_only,
                    "live_results": live_results,
                })

                print(
                    f"[{number:02}/{len(independent_queries)}] "
                    f"{query}: "
                    f"shared={len(shared)}, "
                    f"independent-only={len(independent_only)}, "
                    f"live-only={len(live_only)}"
                )

            except Exception as error:
                query_reports.append({
                    "query": query,
                    "category": category,
                    "status": "error",
                    "error": str(error),
                })

                print(f"[{number:02}] ERROR: {query}: {error}")

        successful = [
            item for item in query_reports
            if item["status"] == "success"
        ]

        totals = {
            "queries_attempted": len(query_reports),
            "queries_successful": len(successful),
            "queries_failed": len(query_reports) - len(successful),
            "independent_candidates": sum(
                item["independent_count"] for item in successful
            ),
            "live_results": sum(
                item["live_count"] for item in successful
            ),
            "shared_results": sum(
                item["shared_count"] for item in successful
            ),
            "independent_only": sum(
                item["independent_only_count"] for item in successful
            ),
            "live_only": sum(
                item["live_only_count"] for item in successful
            ),
        }

        report = {
            "metadata": {
                "generated_at": datetime.now(
                    UTC
                ).isoformat(),
                "method": "live_engine_vs_independent_candidates",
                "top_k": TOP_K,
                "indexed_documents": indexed_count,
                "human_judgments_modified": False,
                "production_retrieval_modified": False,
            },
            "totals": totals,
            "queries": query_reports,
        }

        OUTPUT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        OUTPUT_FILE.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print("\n" + "=" * 55)
        print("LIVE RETRIEVAL GAP ANALYSIS")
        print("=" * 55)

        for key, value in totals.items():
            print(f"{key.replace('_', ' ').title():30}: {value}")

        print("=" * 55)
        print(f"Saved: {OUTPUT_FILE}")
        print("Production retrieval modified: No")
        print("Human judgments modified: No")

    finally:
        database.close()


if __name__ == "__main__":
    main()
