
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from crawler.hatc.core.url_utils import normalize_url
from crawler.hatc.processing.html_parser import ParsedLink


@dataclass(frozen=True, slots=True)
class LinkProcessingResult:
    """Result of processing links extracted from a webpage."""

    accepted: tuple[ParsedLink, ...]
    rejected: int
    duplicates: int


class LinkProcessor:
    """
    Converts extracted hyperlinks into crawlable URLs.

    Responsibilities:
    - Resolve relative URLs.
    - Normalize URLs.
    - Reject unsupported schemes.
    - Filter non-HTML resource extensions.
    - Remove duplicate URLs within a page.
    - Optionally restrict crawling to allowed domains.
    """

    DEFAULT_BLOCKED_EXTENSIONS = {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
        ".mp3", ".mp4", ".avi", ".mov",
        ".pdf", ".zip", ".rar", ".7z",
        ".css", ".js", ".ico",
        ".woff", ".woff2", ".ttf", ".eot",
    }

    def __init__(
        self,
        allowed_domains: set[str] | None = None,
        blocked_extensions: set[str] | None = None,
        max_url_length: int = 2048,
    ):
        if max_url_length <= 0:
            raise ValueError("max_url_length must be positive")

        self.allowed_domains = (
            {domain.lower().strip().rstrip(".") for domain in allowed_domains}
            if allowed_domains is not None
            else None
        )

        self.blocked_extensions = (
            {
                ext.lower() if ext.startswith(".") else f".{ext.lower()}"
                for ext in blocked_extensions
            }
            if blocked_extensions is not None
            else self.DEFAULT_BLOCKED_EXTENSIONS.copy()
        )

        self.max_url_length = max_url_length

    def _is_allowed_domain(self, hostname: str) -> bool:
        """Check whether a hostname matches the domain allowlist."""

        if self.allowed_domains is None:
            return True

        hostname = hostname.lower().rstrip(".")

        return any(
            hostname == domain or hostname.endswith("." + domain)
            for domain in self.allowed_domains
        )

    def _has_blocked_extension(self, path: str) -> bool:
        """Check whether a URL points to a blocked file type."""

        path = path.lower()

        return any(
            path.endswith(extension)
            for extension in self.blocked_extensions
        )

    def process(
        self,
        parent_url: str,
        links: tuple[ParsedLink, ...] | list[ParsedLink],
    ) -> LinkProcessingResult:
        """Process links extracted from one webpage."""

        parent = normalize_url(parent_url)

        accepted = []
        seen = set()

        rejected = 0
        duplicates = 0

        for link in links:

            if not isinstance(link, ParsedLink):
                rejected += 1
                continue

            try:
                if not link.href or len(link.href) > self.max_url_length:
                    rejected += 1
                    continue

                absolute_url = urljoin(parent, link.href)
                normalized = normalize_url(absolute_url)

                if len(normalized) > self.max_url_length:
                    rejected += 1
                    continue

                parsed = urlsplit(normalized)

                if not self._is_allowed_domain(parsed.hostname or ""):
                    rejected += 1
                    continue

                if self._has_blocked_extension(parsed.path):
                    rejected += 1
                    continue

                if normalized in seen:
                    duplicates += 1
                    continue

                seen.add(normalized)

                accepted.append(
                    ParsedLink(
                        href=normalized,
                        anchor_text=link.anchor_text,
                    )
                )

            except (ValueError, TypeError):
                rejected += 1

        return LinkProcessingResult(
            accepted=tuple(accepted),
            rejected=rejected,
            duplicates=duplicates,
        )
