
"""Read-only audit of the TamoSearch MongoDB corpus."""

from collections import Counter

from pymongo.errors import PyMongoError

from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository

PAGE_SIZE = 100


def audit_database(storage: PageStorage) -> None:
    """Inspect stored webpages without modifying the database."""

    domain_counts = Counter()
    language_counts = Counter()
    status_counts = Counter()

    seen_urls = set()
    duplicate_urls = set()

    total_documents = 0
    total_words = 0
    empty_content = 0
    missing_titles = 0
    missing_descriptions = 0
    missing_domains = 0

    page_number = 1

    print("\nReading stored webpages...")

    while True:
        pages = storage.list_pages(
            page=page_number,
            page_size=PAGE_SIZE,
        )

        if not pages:
            break

        for page in pages:
            total_documents += 1

            normalized_url = page.normalized_url

            if normalized_url in seen_urls:
                duplicate_urls.add(normalized_url)
            else:
                seen_urls.add(normalized_url)

            if page.domain:
                domain_counts[page.domain] += 1
            else:
                missing_domains += 1

            language_counts[page.language or "Unknown"] += 1
            status_counts[str(page.status_code)] += 1

            content = page.content or ""
            total_words += len(content.split())

            if not content.strip():
                empty_content += 1

            if not (page.title or "").strip():
                missing_titles += 1

            if not (page.description or "").strip():
                missing_descriptions += 1

        if len(pages) < PAGE_SIZE:
            break

        page_number += 1

    print("\n" + "=" * 75)
    print("TAMOSEARCH DATABASE AUDIT")
    print("=" * 75)

    print(f"\nTotal documents: {total_documents}")
    print(f"Unique normalized URLs: {len(seen_urls)}")
    print(f"Duplicate normalized URLs: {len(duplicate_urls)}")
    print(f"Unique domains: {len(domain_counts)}")
    print(f"Total indexed text words: {total_words:,}")

    print("\n" + "-" * 75)
    print("CONTENT QUALITY")
    print("-" * 75)

    print(f"Documents with empty content: {empty_content}")
    print(f"Documents missing titles: {missing_titles}")
    print(f"Documents missing descriptions: {missing_descriptions}")
    print(f"Documents missing domains: {missing_domains}")

    print("\n" + "-" * 75)
    print("DOMAIN DISTRIBUTION")
    print("-" * 75)

    if domain_counts:
        for domain, count in domain_counts.most_common():
            percentage = count / total_documents * 100
            print(f"{domain:<45} {count:>5} ({percentage:>5.1f}%)")
    else:
        print("No domains found.")

    print("\n" + "-" * 75)
    print("LANGUAGE DISTRIBUTION")
    print("-" * 75)

    for language, count in language_counts.most_common():
        print(f"{language:<30} {count:>5}")

    print("\n" + "-" * 75)
    print("HTTP STATUS DISTRIBUTION")
    print("-" * 75)

    for status, count in status_counts.most_common():
        print(f"{status:<30} {count:>5}")

    print("\n" + "-" * 75)
    print("DUPLICATE URLS")
    print("-" * 75)

    if duplicate_urls:
        for url in sorted(duplicate_urls):
            print(url)
    else:
        print("No duplicate normalized URLs detected.")

    print("\n" + "=" * 75)
    print("DATABASE AUDIT COMPLETED")
    print("=" * 75)


def main() -> None:
    database = None

    try:
        print("Connecting to MongoDB...")

        database = Database.from_env()

        with database:
            collection = database.get_collection("crawled_pages")

            repository = PageRepository(collection)
            storage = PageStorage(repository)

            print(f"Stored document count: {storage.count()}")

            audit_database(storage)

    except PyMongoError:
        print(
            "\nMongoDB operation failed. "
            "Check your database connection and configuration."
        )

    except (ValueError, TypeError) as exc:
        print(f"\nAudit configuration error: {exc}")

    except KeyboardInterrupt:
        print("\nAudit interrupted.")

    finally:
        if database is not None:
            database.close()


if __name__ == "__main__":
    main()
