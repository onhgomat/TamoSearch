
import os

from pymongo.errors import PyMongoError

from crawler.hatc.algorithms.retrieval.benchmark import (
    RetrievalBenchmark,
)
from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

TOP_K = 10
PAGE_SIZE = 100
CONTENT_PREVIEW_LENGTH = 500

DATASET = {
    "python tutorial": {
        "https://docs.python.org/3/tutorial/": 3,
        "https://docs.python.org/3/tutorial/appetite.html": 3,
        "https://docs.python.org/3/index.html": 1,
        "https://docs.python.org/3/reference/index.html": 1,
        "https://docs.python.org/3/library/index.html": 1,
    },

    "python c api monitoring": {
        "https://docs.python.org/3/c-api/monitoring.html": 3,
        "https://docs.python.org/3/c-api/index.html": 3,
        "https://docs.python.org/3/extending/index.html": 2,
        "https://docs.python.org/3/reference/index.html": 1,
    },

    "python built in types time complexity": {
        "https://docs.python.org/3/builtins/time-complexity.html": 3,
        "https://docs.python.org/3/builtins/index.html": 3,
        "https://docs.python.org/3/library/index.html": 1,
        "https://docs.python.org/3/tutorial/": 1,
    },

    "pytorch": {
        "https://pytorch.org/": 3,
    },
}


def display_document_catalogue(storage: PageStorage) -> None:
    """Display stored documents and their normalized URLs."""

    print("\n" + "=" * 90)
    print("STORED DOCUMENT CATALOGUE")
    print("=" * 90)

    page_number = 1
    document_number = 0

    while True:
        pages = storage.list_pages(
            page=page_number,
            page_size=PAGE_SIZE,
        )

        if not pages:
            break

        for page in pages:
            document_number += 1

            print(f"\n[{document_number}] {page.title or 'Untitled page'}")
            print(f"URL: {page.normalized_url}")

        if len(pages) < PAGE_SIZE:
            break

        page_number += 1

    print("\n" + "=" * 90)
    print(f"Total documents displayed: {document_number}")
    print("=" * 90)


def display_report(report) -> None:
    """Display per-query metrics and macro averages."""

    print("\n" + "=" * 90)
    print("TAMOSEARCH RETRIEVAL BENCHMARK")
    print("=" * 90)

    print(f"Queries evaluated: {report.query_count}")
    print(f"Top K: {TOP_K}")

    for item in report.query_results:
        metrics = item.metrics

        print("\n" + "-" * 90)
        print(f"Query: {item.query}")
        print(f"Retrieved documents: {item.retrieved_documents}")
        print(f"Precision@{TOP_K}: {metrics.precision_at_k:.4f}")
        print(f"Recall@{TOP_K}:    {metrics.recall_at_k:.4f}")
        print(f"F1@{TOP_K}:        {metrics.f1_at_k:.4f}")
        print(f"MRR:               {metrics.reciprocal_rank:.4f}")
        print(f"NDCG@{TOP_K}:      {metrics.ndcg_at_k:.4f}")

    print("\n" + "=" * 90)
    print("MACRO-AVERAGE RESULTS")
    print("=" * 90)

    print(f"Mean Precision@{TOP_K}: {report.mean_precision_at_k:.4f}")
    print(f"Mean Recall@{TOP_K}:    {report.mean_recall_at_k:.4f}")
    print(f"Mean F1@{TOP_K}:        {report.mean_f1_at_k:.4f}")
    print(f"Mean MRR:               {report.mean_reciprocal_rank:.4f}")
    print(f"Mean NDCG@{TOP_K}:      {report.mean_ndcg_at_k:.4f}")

    print("=" * 90)


def display_ranked_diagnostics(
    engine: TamoSearchEngine,
    dataset: dict,
) -> None:
    """Display ranked documents, scores and content previews."""

    print("\n" + "=" * 90)
    print("RANKED RESULT DIAGNOSTICS")
    print("=" * 90)

    for query, judgments in dataset.items():
        response = engine.search(
            query,
            top_k=TOP_K,
        )

        print(f"\nQuery: {query}")
        print("-" * 90)

        if not response.results:
            print("No results found.")
            continue

        for result in response.results:
            page = result.page
            url = page.normalized_url
            grade = judgments.get(url)

            relevance = (
                "UNJUDGED"
                if grade is None
                else f"GRADE {grade}"
            )

            content_preview = " ".join(
                page.content.split()
            )[:CONTENT_PREVIEW_LENGTH]

            print(f"\nRank: {result.rank}")
            print(f"Title: {page.title or 'Untitled'}")
            print(f"Relevance: {relevance}")
            print(f"Hybrid Score: {result.score:.4f}")
            print(f"BM25 Score: {result.bm25_score:.4f}")
            print(f"Quality Score: {result.quality_score:.4f}")
            print(f"Coverage Score: {result.coverage_score:.4f}")
            print(f"Proximity Score: {result.proximity_score:.4f}")
            print(f"URL: {url}")

            print("\nContent Preview:")
            print(content_preview or "[No content available]")

    print("\n" + "=" * 90)


def main() -> None:
    database = None

    try:
        print("\nConnecting to MongoDB...")

        database = Database.from_env()

        with database:
            collection_name = os.getenv(
                "MONGODB_COLLECTION",
                "crawled_pages",
            )

            collection = database.get_collection(collection_name)

            repository = PageRepository(collection)
            repository.create_indexes()

            storage = PageStorage(repository)

            stored_count = storage.count()

            print(f"Collection: {collection_name}")
            print(f"Stored documents: {stored_count}")

            if stored_count == 0:
                print(
                    "\nNo stored webpages found. "
                    "Crawl and store webpages before benchmarking."
                )
                return

            # Build the search index.
            indexer = PageStorageIndexer(
                storage=storage,
                page_size=PAGE_SIZE,
            )

            engine = TamoSearchEngine(indexer)

            print("\nBuilding retrieval index...")

            indexed_count = engine.refresh()

            print(f"Successfully indexed: {indexed_count} documents")

            if indexed_count == 0:
                print("\nNo documents were indexed.")
                return

            # Display stored documents.
            display_document_catalogue(storage)

            if not DATASET:
                print(
                    "\nBenchmark dataset is currently empty."
                    "\nPopulate DATASET using actual normalized URLs."
                )
                return

            # Execute benchmark.
            benchmark = RetrievalBenchmark(
                engine=engine,
                top_k=TOP_K,
            )

            print("\nRunning benchmark...")

            report = benchmark.run(DATASET)

            # Display evaluation metrics.
            display_report(report)

            # Display individual ranked documents and content.
            display_ranked_diagnostics(
                engine,
                DATASET,
            )

    except PyMongoError:
        print(
            "\nMongoDB operation failed. "
            "Check your connection and database configuration."
        )

    except (ValueError, TypeError) as exc:
        print(f"\nInvalid benchmark configuration: {exc}")

    except KeyboardInterrupt:
        print("\nBenchmark interrupted.")

    finally:
        if database is not None:
            database.close()

        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()
