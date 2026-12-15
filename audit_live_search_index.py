
from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository


def main() -> None:
    database = Database.from_env()

    try:
        database.connect()

        collection = database.get_collection("crawled_pages")

        repository = PageRepository(collection)
        storage = PageStorage(repository)
        indexer = PageStorageIndexer(storage, page_size=100)

        engine = TamoSearchEngine(indexer)

        stored_count = collection.count_documents({})
        marked_indexed = collection.count_documents(
            {"is_indexed": True}
        )
        marked_not_indexed = collection.count_documents(
            {"is_indexed": False}
        )
        missing_index_flag = collection.count_documents(
            {"is_indexed": {"$exists": False}}
        )

        indexed_count = engine.refresh()

        print("\n" + "=" * 55)
        print("TAMOSEARCH LIVE INDEX AUDIT")
        print("=" * 55)
        print(f"Documents stored in MongoDB : {stored_count}")
        print(f"Documents marked indexed    : {marked_indexed}")
        print(f"Documents marked not indexed: {marked_not_indexed}")
        print(f"Documents missing index flag: {missing_index_flag}")
        print("-" * 55)
        print(f"Documents loaded into index : {indexed_count}")
        print(f"Engine ready                : {engine.is_ready}")
        print(f"Unindexed storage documents : {stored_count - indexed_count}")
        print("=" * 55)

        if stored_count == indexed_count:
            print("RESULT: All stored documents are loaded into the index.")
        else:
            print("RESULT: Storage and index counts differ.")
            print("Further investigation is required.")

    finally:
        database.close()


if __name__ == "__main__":
    main()
