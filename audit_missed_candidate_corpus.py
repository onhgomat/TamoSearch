
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

load_dotenv()

INPUT_PATH = Path(
    "benchmark/reports/enriched_missed_candidates.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/missed_candidate_corpus_audit.json"
)


def normalize_url(url):
    return str(url or "").strip().rstrip("/").casefold()


def main():
    uri = os.getenv("MONGODB_URI")
    database_name = os.getenv("MONGODB_DATABASE")

    if not uri or not database_name:
        raise RuntimeError(
            "MONGODB_URI or MONGODB_DATABASE is missing."
        )

    with INPUT_PATH.open("r", encoding="utf-8") as file:
        report = json.load(file)

    client = MongoClient(uri, serverSelectionTimeoutMS=10000)

    try:
        collection = client[database_name]["crawled_pages"]
        client.admin.command("ping")

        stored_documents = list(
            collection.find(
                {},
                {
                    "url": 1,
                    "normalized_url": 1,
                    "title": 1,
                    "content": 1,
                    "is_indexed": 1,
                },
            )
        )

        stored_urls = {}

        for document in stored_documents:
            url = normalize_url(
                document.get("normalized_url")
                or document.get("url")
            )

            if url:
                stored_urls[url] = document

        candidates = []

        for query_data in report.get("queries", []):
            for candidate in query_data.get("candidates", []):
                url = normalize_url(candidate.get("url"))
                stored = stored_urls.get(url)

                candidates.append({
                    "category": query_data.get("category"),
                    "query": query_data.get("query"),
                    "title": candidate.get("title"),
                    "url": candidate.get("url"),
                    "present_in_corpus": stored is not None,
                    "is_indexed": (
                        stored.get("is_indexed")
                        if stored else None
                    ),
                    "stored_content_length": (
                        len(stored.get("content") or "")
                        if stored else 0
                    ),
                })

        present = sum(
            item["present_in_corpus"] for item in candidates
        )

        indexed = sum(
            item["is_indexed"] is True for item in candidates
        )

        output = {
            "metadata": {
                "missed_candidates": len(candidates),
                "present_in_corpus": present,
                "absent_from_corpus": len(candidates) - present,
                "marked_indexed": indexed,
                "stored_documents": len(stored_documents),
                "production_search_modified": False,
                "human_judgments_modified": False,
            },
            "candidates": candidates,
        }

        OUTPUT_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with OUTPUT_PATH.open("w", encoding="utf-8") as file:
            json.dump(output, file, indent=4, ensure_ascii=False)

        print("\nMISSED CANDIDATE CORPUS AUDIT")
        print("=" * 55)
        print(f"Candidates: {len(candidates)}")
        print(f"Present in corpus: {present}")
        print(f"Absent from corpus: {len(candidates) - present}")
        print(f"Marked indexed: {indexed}")
        print(f"Stored documents: {len(stored_documents)}")
        print(f"Output: {OUTPUT_PATH}")
        print("=" * 55)

    except PyMongoError as exc:
        raise RuntimeError(
            f"MongoDB audit failed: {exc}"
        ) from exc
    finally:
        client.close()


if __name__ == "__main__":
    main()
