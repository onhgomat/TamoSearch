import os
from pathlib import Path

from pymongo.errors import PyMongoError

from benchmark.independent_candidate_generator import (
    IndependentCandidateGenerator,
)
from benchmark_queries import BENCHMARK_QUERIES
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

TOP_K = 10
PAGE_SIZE = 100

OUTPUT_PATH = Path(
    "benchmark/reports/independent_candidates.json"
)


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
                print("No stored documents available.")
                return

            print("\nGenerating independent lexical candidates...")

            generator = IndependentCandidateGenerator(
                storage=storage,
                top_k=TOP_K,
                preview_length=500,
                batch_size=PAGE_SIZE,
            )

            report = generator.generate(BENCHMARK_QUERIES)
            output_file = generator.export(report, OUTPUT_PATH)

            metadata = report["metadata"]

            print("\n" + "=" * 60)
            print("INDEPENDENT BENCHMARK GENERATION")
            print("=" * 60)
            print(f"Stored documents: {stored_count}")
            print(f"Categories: {metadata['category_count']}")
            print(f"Queries: {metadata['query_count']}")
            print(f"Candidates: {metadata['candidate_count']}")
            print(f"Output: {output_file}")
            print("Human relevance grades assigned: No")
            print("=" * 60)

    except PyMongoError:
        print(
            "\nMongoDB operation failed. "
            "Check your connection and database configuration."
        )

    except (ValueError, TypeError) as exc:
        print(f"\nInvalid benchmark configuration: {exc}")

    except KeyboardInterrupt:
        print("\nGeneration interrupted.")

    finally:
        if database is not None:
            database.close()

        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()