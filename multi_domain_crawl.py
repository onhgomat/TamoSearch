
"""Multi-domain corpus expansion runner for TamoSearch."""

import os
import time
from collections import defaultdict
from urllib.parse import urlsplit

from pymongo.errors import PyMongoError

from crawler.hatc.algorithms.adaptive_scheduler import AdaptiveScheduler
from crawler.hatc.core.discovery import URLDiscovery
from crawler.hatc.core.engine import CrawlEngine
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.graph import WebGraph
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

MAX_PAGES = 300
MAX_DEPTH = 3
MAX_PENDING = 5000
MAX_LINKS_PER_PAGE = 100

DEFAULT_COLLECTION = "crawled_pages"

SEED_URLS = [
    "https://docs.python.org/3/",
    "https://dev.java/learn/",
    "https://en.cppreference.com/w/",
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
    "https://pytorch.org/tutorials/",
    "https://scikit-learn.org/stable/user_guide.html",
    "https://pandas.pydata.org/docs/",
    "https://www.mongodb.com/docs/",
    "https://www.postgresql.org/docs/",
    "https://docs.kernel.org/",
    "https://www.cloudflare.com/learning/",
    "https://openstax.org/subjects/math",
]


def display_progress(number, result, elapsed, results):
    """Display the outcome of one crawl operation immediately."""

    results.append(result)

    completed = sum(
        item.status in {"completed", "completed_non_html"}
        for item in results
    )

    failed = sum(
        item.status in {"failed", "storage_failed"}
        for item in results
    )

    blocked = sum(
        item.status == "blocked_by_robots"
        for item in results
    )

    print(f"\n[{number}/{MAX_PAGES}] FINISHED")
    print(f"URL: {result.url}")
    print(f"Status: {result.status}")
    print(f"Time taken: {elapsed:.2f} seconds")

    if result.title:
        print(f"Title: {result.title}")

    print(f"Links discovered: {result.links_discovered}")

    if result.error:
        print(f"Error: {result.error}")

    print(
        f"Running totals: "
        f"Completed={completed}, "
        f"Failed={failed}, "
        f"Robots blocked={blocked}"
    )

    print("-" * 85, flush=True)


def display_domain_statistics(results):
    """Display processed-page statistics grouped by hostname."""

    domain_stats = defaultdict(
        lambda: {
            "processed": 0,
            "completed": 0,
            "failed": 0,
            "blocked": 0,
        }
    )

    for result in results:
        hostname = urlsplit(result.url).hostname or "unknown"
        stats = domain_stats[hostname]

        stats["processed"] += 1

        if result.status in {"completed", "completed_non_html"}:
            stats["completed"] += 1
        elif result.status in {"failed", "storage_failed"}:
            stats["failed"] += 1
        elif result.status == "blocked_by_robots":
            stats["blocked"] += 1

    print("\n" + "=" * 85)
    print("DOMAIN STATISTICS")
    print("=" * 85)

    print(
        f"{'Domain':<35}"
        f"{'Processed':>12}"
        f"{'Completed':>12}"
        f"{'Failed':>10}"
        f"{'Blocked':>10}"
    )

    print("-" * 85)

    for hostname, stats in sorted(domain_stats.items()):
        print(
            f"{hostname:<35}"
            f"{stats['processed']:>12}"
            f"{stats['completed']:>12}"
            f"{stats['failed']:>10}"
            f"{stats['blocked']:>10}"
        )

    print("-" * 85)
    print(f"Unique processed domains: {len(domain_stats)}")


def display_final_summary(
    results,
    initial_count,
    final_count,
    stats,
    total_elapsed,
    interrupted,
):
    """Display final crawl statistics."""

    completed = sum(
        result.status in {"completed", "completed_non_html"}
        for result in results
    )

    failed = sum(
        result.status in {"failed", "storage_failed"}
        for result in results
    )

    blocked = sum(
        result.status == "blocked_by_robots"
        for result in results
    )

    print("\n" + "=" * 85)
    print("FINAL CRAWL SUMMARY")
    print("=" * 85)

    print(f"Processed URLs: {len(results)}")
    print(f"Successfully completed: {completed}")
    print(f"Failed: {failed}")
    print(f"Blocked by robots.txt: {blocked}")

    print(f"\nInitial stored pages: {initial_count}")
    print(f"Final stored pages: {final_count}")
    print(f"Net corpus growth: {final_count - initial_count}")

    print(f"\nTotal elapsed time: {total_elapsed:.2f} seconds")

    print(f"\nFrontier statistics: {stats.get('frontier', {})}")
    print(f"Web graph statistics: {stats.get('graph', {})}")
    print(f"Scheduler statistics: {stats.get('scheduler', {})}")

    if interrupted:
        print("\nCrawl stopped by user.")
    else:
        print("\nMulti-domain crawl finished.")


def main():
    """Run the multi-domain crawler."""

    database = Database.from_env()

    results = []
    stats = {}
    initial_count = 0
    final_count = 0
    interrupted = False
    crawl_start = time.perf_counter()

    try:
        with database:
            collection_name = os.getenv(
                "MONGODB_COLLECTION",
                DEFAULT_COLLECTION,
            )

            collection = database.get_collection(collection_name)

            repository = PageRepository(collection)
            repository.create_indexes()

            storage = PageStorage(repository)

            initial_count = storage.count()
            final_count = initial_count

            print("=" * 85)
            print("TAMOSEARCH MULTI-DOMAIN CORPUS EXPANSION")
            print("=" * 85)

            print(f"MongoDB collection: {collection_name}")
            print(f"Existing stored pages: {initial_count}")
            print(f"Maximum processed pages: {MAX_PAGES}")
            print(f"Maximum crawl depth: {MAX_DEPTH}")
            print(f"Maximum pending URLs: {MAX_PENDING}")
            print(f"Starting domains: {len(SEED_URLS)}")

            print("\nLoading existing URLs from MongoDB...")

            existing_urls = {
                document["normalized_url"]
                for document in repository.iter_pages()
                if document.get("normalized_url")
            }

            print(f"Existing URLs loaded: {len(existing_urls)}")

            frontier = URLFrontier(max_pending=MAX_PENDING)
            graph = WebGraph()

            discovery = URLDiscovery(
                frontier=frontier,
                graph=graph,
                max_depth=MAX_DEPTH,
                max_links_per_page=MAX_LINKS_PER_PAGE,
                existing_urls=existing_urls,
            )

            registered_seeds = []

            for seed_url in SEED_URLS:
                if discovery.register_seed(seed_url):
                    registered_seeds.append(seed_url)
                    print(f"[REGISTERED] {seed_url}")
                else:
                    print(f"[REJECTED] {seed_url}")

            if not registered_seeds:
                print("\nNo seed URLs could be registered.")
                return

            print(
                f"\nSuccessfully registered "
                f"{len(registered_seeds)} seed URLs."
            )

            scheduler = AdaptiveScheduler()

            print("\nStarting multi-domain crawl...")
            print("Traversal: Adaptive scheduler")
            print("Domain restriction: None")
            print("Existing stored URLs: Excluded from discovered frontier")
            print("Seed URLs: Allowed for link rediscovery")
            print("Robots and existing crawler safety controls: Enabled")
            print(f"Page limit: {MAX_PAGES}")
            print("\nLive crawl progress:")
            print("-" * 85)

            with CrawlEngine(
                discovery=discovery,
                scheduler=scheduler,
                page_storage=storage,
            ) as crawler:

                try:
                    for number in range(1, MAX_PAGES + 1):
                        print(
                            f"\n[{number}/{MAX_PAGES}] "
                            "PROCESSING next scheduled URL...",
                            flush=True,
                        )

                        operation_start = time.perf_counter()

                        result = crawler.crawl_one()

                        elapsed = (
                            time.perf_counter() - operation_start
                        )

                        if result is None:
                            print(
                                "\nFrontier is empty. "
                                "No more URLs to process."
                            )
                            break

                        display_progress(
                            number,
                            result,
                            elapsed,
                            results,
                        )

                except KeyboardInterrupt:
                    interrupted = True
                    print(
                        "\n\nCrawl interrupted by user. "
                        "Collecting available statistics..."
                    )

                finally:
                    stats = crawler.get_stats()

            final_count = storage.count()

            display_domain_statistics(results)

            total_elapsed = time.perf_counter() - crawl_start

            display_final_summary(
                results=results,
                initial_count=initial_count,
                final_count=final_count,
                stats=stats,
                total_elapsed=total_elapsed,
                interrupted=interrupted,
            )

    except PyMongoError as exc:
        print(f"\nMongoDB error: {exc}")

    except KeyboardInterrupt:
        print("\nCrawl interrupted during setup or shutdown.")

    finally:
        database.close()
        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()
