
import os

from pymongo.errors import PyMongoError

from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.algorithms.retrieval.snippet import (
    QueryAwareSnippetGenerator,
)
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository


def display_results(
    response,
    snippet_generator: QueryAwareSnippetGenerator,
) -> None:
    """Display ranked results with transparent hybrid scoring."""

    print("\n" + "=" * 85)
    print(f"Query: {response.query}")
    print(f"Indexed documents: {response.indexed_documents}")
    print(f"Results found: {response.result_count}")
    print("=" * 85)

    if not response.results:
        print("\nNo matching documents found.")
        return

    for result in response.results:
        page = result.page

        print(f"\n[{result.rank}] {page.title or 'Untitled page'}")

        print(f"Hybrid Score  : {result.score:.4f}")
        print(f"BM25 Score    : {result.bm25_score:.4f}")
        print(f"Quality Score : {result.quality_score:.4f}")
        print(f"Coverage Score: {result.coverage_score:.4f}")
        print(f"Proximity Score: {result.proximity_score:.4f}")

        print(f"URL: {page.url}")

        snippet = snippet_generator.generate(
            query=response.query,
            content=page.content,
            description=page.description,
        )

        if snippet:
            highlighted_snippet = snippet_generator.highlight(
                response.query,
                snippet,
            )
            print(f"Snippet: {highlighted_snippet}")

        print("-" * 85)


def main() -> None:
    database = Database.from_env()

    snippet_generator = QueryAwareSnippetGenerator(
        max_length=300,
        context_chars=100,
        min_match_length=2,
    )

    try:
        print("\nConnecting to MongoDB...")

        with database:
            collection_name = os.getenv(
                "MONGODB_COLLECTION",
                "crawled_pages",
            )

            collection = database.get_collection(collection_name)

            repository = PageRepository(collection)
            repository.create_indexes()

            storage = PageStorage(repository)

            print(f"Collection: {collection_name}")
            print(f"Stored pages: {storage.count()}")

            indexer = PageStorageIndexer(
                storage=storage,
                page_size=100,
            )

            engine = TamoSearchEngine(indexer)

            print("\nBuilding search index...")

            indexed_count = engine.refresh()

            print(
                f"Index built successfully: "
                f"{indexed_count} documents"
            )

            if indexed_count == 0:
                print(
                    "\nNo documents are available to search. "
                    "Crawl and store some webpages first."
                )
                return

            print("\nTamoSearch is ready!")
            print("Enter a search query, or type 'exit' to quit.")

            while True:
                query = input("\nTamoSearch> ").strip()

                if query.lower() in {"exit", "quit", "q"}:
                    print("\nClosing TamoSearch...")
                    break

                if not query:
                    print("Please enter a search query.")
                    continue

                response = engine.search(
                    query=query,
                    top_k=10,
                )

                display_results(
                    response,
                    snippet_generator,
                )

    except PyMongoError as exc:
        print(f"\nMongoDB error: {exc}")

    except KeyboardInterrupt:
        print("\nSearch interrupted.")

    finally:
        database.close()
        print("Database connection closed.")


if __name__ == "__main__":
    main()
