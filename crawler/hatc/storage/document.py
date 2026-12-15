
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from urllib.parse import urlsplit


@dataclass(slots=True)
class CrawledPage:
    """Represents a crawled webpage stored by TamoSearch."""

    url: str
    title: str = ""
    description: str = ""
    content: str = ""
    headings: list[str] = field(default_factory=list)
    language: str | None = None
    status_code: int = 200
    content_type: str = "text/html"
    depth: int = 0
    parent_url: str | None = None

    crawled_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )

    updated_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )

    is_indexed: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.url, str) or not self.url.strip():
            raise ValueError("URL cannot be empty.")

        self.url = self.url.strip()

        parsed = urlsplit(self.url)

        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("URL must be a valid HTTP or HTTPS URL.")

        if (
            isinstance(self.status_code, bool)
            or not isinstance(self.status_code, int)
            or not 100 <= self.status_code <= 599
        ):
            raise ValueError("status_code must be between 100 and 599.")

        if (
            isinstance(self.depth, bool)
            or not isinstance(self.depth, int)
            or self.depth < 0
        ):
            raise ValueError("depth must be a non-negative integer.")

        if not isinstance(self.is_indexed, bool):
            raise ValueError("is_indexed must be a boolean.")

        for name in (
            "title",
            "description",
            "content",
            "content_type",
        ):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string.")

        if not isinstance(self.headings, list) or not all(
            isinstance(item, str) for item in self.headings
        ):
            raise ValueError("headings must be a list of strings.")

        if self.language is not None and not isinstance(self.language, str):
            raise ValueError("language must be a string or None.")

        if self.parent_url is not None:
            if not isinstance(self.parent_url, str):
                raise ValueError("parent_url must be a string or None.")

        for name in ("crawled_at", "updated_at"):
            value = getattr(self, name)

            if not isinstance(value, datetime):
                raise ValueError(f"{name} must be a datetime.")

            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{name} must be timezone-aware.")

        self.headings = list(self.headings)

    @staticmethod
    def _to_utc(value: datetime, field_name: str) -> datetime:
        """
        Convert a datetime to timezone-aware UTC.

        PyMongo returns naive UTC datetimes by default.
        Treat those values as UTC when reconstructing MongoDB documents.
        """

        if not isinstance(value, datetime):
            raise ValueError(
                f"{field_name} must be a datetime."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=UTC)

        return value.astimezone(UTC)

    @property
    def domain(self) -> str:
        return urlsplit(self.url).hostname.lower()

    @property
    def normalized_url(self) -> str:
        parsed = urlsplit(self.url)

        path = parsed.path or "/"

        return parsed._replace(
            scheme=parsed.scheme.lower(),
            netloc=parsed.netloc.lower(),
            path=path,
            fragment="",
        ).geturl()

    @property
    def content_hash(self) -> str:
        return sha256(
            self.content.encode("utf-8")
        ).hexdigest()

    def to_document(self) -> dict[str, Any]:
        """Convert the page into a MongoDB-compatible document."""

        return {
            "url": self.url,
            "normalized_url": self.normalized_url,
            "domain": self.domain,
            "title": self.title,
            "description": self.description,
            "content": self.content,
            "headings": list(self.headings),
            "language": self.language,
            "status_code": self.status_code,
            "content_type": self.content_type,
            "depth": self.depth,
            "parent_url": self.parent_url,
            "crawled_at": self.crawled_at,
            "updated_at": self.updated_at,
            "content_hash": self.content_hash,
            "is_indexed": self.is_indexed,
        }

    @classmethod
    def from_document(
        cls,
        document: dict[str, Any],
    ) -> "CrawledPage":
        """Reconstruct a page from a MongoDB document."""

        if not isinstance(document, dict):
            raise TypeError("document must be a dictionary.")

        return cls(
            url=document["url"],
            title=document.get("title", ""),
            description=document.get("description", ""),
            content=document.get("content", ""),
            headings=document.get("headings", []),
            language=document.get("language"),
            status_code=document.get("status_code", 200),
            content_type=document.get("content_type", "text/html"),
            depth=document.get("depth", 0),
            parent_url=document.get("parent_url"),
            crawled_at=cls._to_utc(
                document["crawled_at"],
                "crawled_at",
            ),
            updated_at=cls._to_utc(
                document["updated_at"],
                "updated_at",
            ),
            is_indexed=document.get("is_indexed", False),
        )
