
import threading
import time
from dataclasses import dataclass
from urllib.parse import quote, unquote, urlsplit
from urllib.robotparser import RobotFileParser

import requests

from crawler.hatc.fetching.fetcher import HTTPFetcher


@dataclass(frozen=True, slots=True)
class RobotsCacheEntry:
    """Stores parsed robots rules and their expiration time."""

    parser: RobotFileParser
    expires_at: float


class RobotsManager:
    """
    Retrieves, parses, and caches robots.txt rules.

    Failed retrievals are handled conservatively: crawling is
    temporarily disallowed until the failure cache expires.

    A 404 means no robots rules exist, so crawling is allowed.
    """

    def __init__(
        self,
        fetcher: HTTPFetcher | None = None,
        user_agent: str = "TamoSearchBot",
        cache_ttl: float = 3600,
        failure_ttl: float = 300,
    ):
        if not isinstance(user_agent, str) or not user_agent.strip():
            raise ValueError("User agent cannot be empty")

        if cache_ttl <= 0:
            raise ValueError("Cache TTL must be positive")

        if failure_ttl <= 0:
            raise ValueError("Failure TTL must be positive")

        self.fetcher = fetcher or HTTPFetcher()
        self.user_agent = user_agent.strip()
        self.cache_ttl = cache_ttl
        self.failure_ttl = failure_ttl

        self._cache: dict[str, RobotsCacheEntry] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _get_origin(url: str) -> str:
        """Extract the normalized scheme and authority from a URL."""

        if not isinstance(url, str) or not url.strip():
            raise ValueError("URL cannot be empty")

        try:
            parsed = urlsplit(url)
            scheme = parsed.scheme.lower()

            if scheme not in {"http", "https"}:
                raise ValueError("Only HTTP and HTTPS URLs are supported")

            if not parsed.hostname:
                raise ValueError("URL must contain a hostname")

            if parsed.username is not None or parsed.password is not None:
                raise ValueError("URL credentials are not allowed")

            # Accessing port validates malformed port numbers.
            port = parsed.port

            hostname = parsed.hostname.encode("idna").decode("ascii").lower()

            if ":" in hostname:
                hostname = f"[{hostname}]"

            if port is None:
                authority = hostname
            elif (scheme == "http" and port == 80) or (
                scheme == "https" and port == 443
            ):
                authority = hostname
            else:
                authority = f"{hostname}:{port}"

            return f"{scheme}://{authority}"

        except (ValueError, UnicodeError) as exc:
            raise ValueError("Invalid URL") from exc

    def _build_parser(self, lines: list[str]) -> RobotFileParser:
        """Parse robots.txt lines for the configured origin."""

        parser = RobotFileParser()
        parser.parse(lines)
        return parser

    def _blocked_parser(self) -> RobotFileParser:
        """Create rules that disallow every URL."""

        return self._build_parser([
            "User-agent: *",
            "Disallow: /",
        ])

    def _load_rules(self, origin: str) -> RobotsCacheEntry:
        """Fetch and parse robots.txt for an origin."""

        robots_url = f"{origin}/robots.txt"

        try:
            result = self.fetcher.fetch(robots_url)

            if not result.is_success:
                raise requests.RequestException(
                    "Robots file returned an unsuccessful response"
                )

            if not result.content:
                parser = self._build_parser([])
            else:
                parser = self._build_parser(
                    result.text().splitlines()
                )

            ttl = self.cache_ttl

        except requests.HTTPError as exc:
            status = (
                exc.response.status_code
                if exc.response is not None
                else None
            )

            if status == 404 or (
                status is not None
                and 400 <= status < 500
                and status not in {401, 403, 429}
            ):
                # RFC 9309 treats unavailable 4xx robots files
                # as having no applicable rules.
                parser = self._build_parser([])
                ttl = self.cache_ttl
            else:
                # Unauthorized, forbidden, rate-limited, server
                # errors, and unknown statuses block temporarily.
                parser = self._blocked_parser()
                ttl = self.failure_ttl

        except (requests.RequestException, ValueError):
            parser = self._blocked_parser()
            ttl = self.failure_ttl

        return RobotsCacheEntry(
            parser=parser,
            expires_at=time.monotonic() + ttl,
        )

    def _get_entry(self, url: str) -> RobotsCacheEntry:
        """Return cached rules or load them when missing or expired."""

        origin = self._get_origin(url)
        now = time.monotonic()

        with self._lock:
            entry = self._cache.get(origin)

            if entry is not None and entry.expires_at > now:
                return entry

            entry = self._load_rules(origin)
            self._cache[origin] = entry

            return entry

   
    
    def can_fetch(self, url: str) -> bool:
        """
        Check robots rules using the longest matching rule.

        If equally specific Allow and Disallow rules match,
        Allow takes precedence.
        """

        try:
            entry = self._get_entry(url)
            parser = entry.parser

            parsed = urlsplit(unquote(url))

            path = parsed.path or "/"

            if parsed.query:
                path += "?" + parsed.query

            target = quote(path)

            # Select the first applicable user-agent group.
            selected_entry = None

            for candidate in parser.entries:
                if candidate.applies_to(self.user_agent):
                    selected_entry = candidate
                    break

            if selected_entry is None:
                selected_entry = parser.default_entry

            # No applicable rules means crawling is allowed.
            if selected_entry is None:
                return True

            matching_rules = [
                rule
                for rule in selected_entry.rulelines
                if rule.applies_to(target)
            ]

            if not matching_rules:
                return True

            # Longest matching path takes precedence.
            longest_length = max(
                len(rule.path)
                for rule in matching_rules
            )

            most_specific_rules = [
                rule
                for rule in matching_rules
                if len(rule.path) == longest_length
            ]

            # Allow wins when equally specific rules conflict.
            return any(
                rule.allowance
                for rule in most_specific_rules
            )

        except (ValueError, requests.RequestException):
            return False


    def crawl_delay(self, url: str) -> float | None:
        """Return the applicable crawl delay, if specified."""

        try:
            entry = self._get_entry(url)

            return entry.parser.crawl_delay(self.user_agent)

        except (ValueError, requests.RequestException):
            return None

    def clear_cache(self) -> None:
        """Clear all cached robots rules."""

        with self._lock:
            self._cache.clear()

    def close(self) -> None:
        """Close the HTTP fetcher if this manager owns it."""

        self.fetcher.close()
