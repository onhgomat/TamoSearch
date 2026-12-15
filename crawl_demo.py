
import os

from pymongo.errors import PyMongoError

from crawler.hatc.algorithms.adaptive_scheduler import AdaptiveScheduler
from crawler.hatc.core.discovery import URLDiscovery
from crawler.hatc.core.engine import CrawlEngine
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.graph import WebGraph
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

MAX_PAGES = 20
MAX_DEPTH = 3
MAX_PENDING = 1000
DEFAULT_COLLECTION = "crawled_pages"


def display_results(results) -> None:
    """Display the outcome of each crawl operation."""

    print("\n" + "=" * 75)
    print("CRAWL RESULTS")
    print("=" * 75)

    for number, result in enumerate(results, start=1):
        print(f"\n[{number}] {result.url}")
        print(f"Status: {result.status}")

        if result.title:
            print(f"Title: {result.title}")

        print(f"Links discovered: {result.links_discovered}")

        if result.error:
            print(f"Error: {result.error}")


def main() -> None:
    start_url = input(
        "Enter the starting URL (e.g. https://example.com): "
    ).strip()

    if not start_url:
        print("A starting URL is required.")
        return

    database = Database.from_env()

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

            print(f"\nMongoDB collection: {collection_name}")
            print(f"Existing stored pages: {storage.count()}")

            # Initialize the URL frontier.
            frontier = URLFrontier(
                max_pending=MAX_PENDING,
            )

            # Initialize the discovered web graph.
            graph = WebGraph()

            # Initialize URL discovery.
            discovery = URLDiscovery(
                frontier=frontier,
                graph=graph,
                max_depth=MAX_DEPTH,
                max_links_per_page=100,
            )

            # Register the starting URL.
            if not discovery.register_seed(start_url):
                print("Could not register the starting URL.")
                return

            # Use the existing adaptive scheduler.
            scheduler = AdaptiveScheduler()

            print("\nStarting crawler...")
            print(f"Maximum pages: {MAX_PAGES}")
            print(f"Maximum depth: {MAX_DEPTH}")
            print("Traversal: Adaptive scheduler")

            # Run the crawler and release its resources.
            with CrawlEngine(
                discovery=discovery,
                scheduler=scheduler,
                page_storage=storage,
            ) as crawler:
                results = crawler.run(
                    max_pages=MAX_PAGES,
                )

                stats = crawler.get_stats()

            # Display crawl results.
            display_results(results)

            # Display final statistics.
            print("\n" + "=" * 75)
            print("CRAWLER STATISTICS")
            print("=" * 75)

            print(f"Processed URLs: {len(results)}")

            completed = sum(
                result.status == "completed"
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

            print(f"Successfully completed: {completed}")
            print(f"Failed: {failed}")
            print(f"Blocked by robots.txt: {blocked}")

            print(f"\nFrontier statistics: {stats['frontier']}")
            print(f"Web graph statistics: {stats['graph']}")

            print(
                f"\nTotal pages stored in MongoDB: "
                f"{storage.count()}"
            )

            print("\nCrawl finished successfully.")

    except PyMongoError as exc:
        print(f"\nMongoDB error: {exc}")

    except KeyboardInterrupt:
        print("\nCrawl interrupted by user.")

    finally:
        database.close()
        print("Database connection closed.")


if __name__ == "__main__":
    main()
