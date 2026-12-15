
import os
from pathlib import Path

from pymongo.errors import PyMongoError

from benchmark.candidate_generator import (
    BenchmarkCandidateGenerator,
)
from benchmark.independent_candidate_generator import (
    IndependentCandidateGenerator,
)
from benchmark_queries import BENCHMARK_QUERIES
from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

TOP_K = 10
PAGE_SIZE = 100

OUTPUT_PATH = Path("benchmark/reports/candidates.json")
INDEPENDENT_OUTPUT_PATH = Path(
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

            print("\nBuilding TamoSearch retrieval index...")

            indexer = PageStorageIndexer(
                storage=storage,
                page_size=PAGE_SIZE,
            )

            engine = TamoSearchEngine(indexer)
            indexed_count = engine.refresh()

            print(f"Indexed documents: {indexed_count}")

            if indexed_count == 0:
                print("No documents were indexed.")
                return

            print("\nGenerating TamoSearch candidates...")

            generator = BenchmarkCandidateGenerator(
                engine=engine,
                top_k=TOP_K,
                preview_length=500,
            )

            report = generator.generate(BENCHMARK_QUERIES)

            output_file = generator.export(
                report,
                OUTPUT_PATH,
            )

            print(f"TamoSearch report: {output_file}")
            print(
                "TamoSearch candidates: "
                f"{report['metadata']['candidate_count']}"
            )

            print("\nGenerating independent candidates...")

            independent_generator = IndependentCandidateGenerator(
                storage=storage,
                top_k=TOP_K,
                preview_length=500,
                batch_size=PAGE_SIZE,
            )

            independent_report = independent_generator.generate(
                BENCHMARK_QUERIES
            )

            independent_output_file = (
                independent_generator.export(
                    independent_report,
                    INDEPENDENT_OUTPUT_PATH,
                )
            )

            independent_metadata = independent_report["metadata"]

            print("\n" + "=" * 65)
            print("BENCHMARK CANDIDATE GENERATION SUMMARY")
            print("=" * 65)

            print(f"Stored documents: {stored_count}")
            print(f"Indexed documents: {indexed_count}")
            print(f"Categories: {independent_metadata['category_count']}")
            print(f"Queries: {independent_metadata['query_count']}")

            print(
                "TamoSearch candidates: "
                f"{report['metadata']['candidate_count']}"
            )

            print(
                "Independent candidates: "
                f"{independent_metadata['candidate_count']}"
            )

            print(f"\nTamoSearch report: {output_file}")
            print(
                "Independent report: "
                f"{independent_output_file}"
            )

            print("\nNo relevance grades were automatically assigned.")
            print("=" * 65)

    except PyMongoError:
        print(
            "\nMongoDB operation failed. "
            "Check your connection and database configuration."
        )

    except (ValueError, TypeError) as exc:
        print(f"\nInvalid benchmark configuration: {exc}")

    except KeyboardInterrupt:
        print("\nCandidate generation interrupted.")

    finally:
        if database is not None:
            database.close()

        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()
