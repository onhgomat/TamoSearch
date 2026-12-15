
import codecs
import re
from dataclasses import dataclass
from email.message import Message
from urllib.parse import urljoin, urlsplit

import requests

from crawler.hatc.fetching.pinned_adapter import PinnedIPAdapter
from crawler.hatc.fetching.retry_manager import RetryManager
from crawler.hatc.fetching.url_safety import URLSafetyValidator

REDIRECT_STATUSES = {301, 302, 303, 307, 308}

HTML_CHARSET_PATTERN = re.compile(
    rb"<meta\b[^>]*\bcharset\s*=\s*[\"']?\s*([a-zA-Z0-9._:-]+)",
    re.IGNORECASE,
)

HTML_CONTENT_CHARSET_PATTERN = re.compile(
    rb"<meta\b[^>]*\bcontent\s*=\s*[\"'][^\"']*"
    rb"charset\s*=\s*([a-zA-Z0-9._:-]+)",
    re.IGNORECASE,
)

BYTE_ORDER_MARKS = (
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_BE, "utf-16"),
    (codecs.BOM_UTF16_LE, "utf-16"),
)


@dataclass(frozen=True, slots=True)
class FetchResult:
    """Stores the result of an HTTP fetch operation."""

    url: str
    status_code: int
    content: bytes
    content_type: str
    content_length: int
    elapsed_seconds: float
    encoding: str | None = None

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300

    @property
    def is_html(self) -> bool:
        return "text/html" in self.content_type.lower()

    def _declared_charset(self) -> str | None:
        """Extract a charset explicitly declared in Content-Type."""

        message = Message()
        message["content-type"] = self.content_type

        return message.get_content_charset()

    def _html_meta_charset(self) -> str | None:
        """Find a charset declaration near the start of an HTML document."""

        header = self.content[:4096]

        match = HTML_CHARSET_PATTERN.search(header)

        if match is None:
            match = HTML_CONTENT_CHARSET_PATTERN.search(header)

        if match is None:
            return None

        return match.group(1).decode("ascii", errors="ignore")

    def _detect_encoding(self) -> str:
        """Choose a safe encoding without trusting Requests' guessed default."""

        for bom, encoding in BYTE_ORDER_MARKS:
            if self.content.startswith(bom):
                return encoding

        candidates = (
            self.encoding,
            self._declared_charset(),
            self._html_meta_charset(),
            "utf-8",
        )

        for encoding in candidates:
            if not encoding:
                continue

            try:
                codecs.lookup(encoding)
            except LookupError:
                continue

            try:
                self.content.decode(encoding, errors="strict")
                return encoding
            except UnicodeDecodeError:
                continue

        return "utf-8"

    def text(self) -> str:
        """Decode response bytes using detected or declared character encoding."""

        encoding = self._detect_encoding()

        return self.content.decode(
            encoding,
            errors="replace",
        )


class HTTPFetcher:
    """
    HTTP fetcher with DNS pinning, redirect validation,
    response-size protection, and automatic retries.
    """

    def __init__(
        self,
        timeout: tuple[float, float] = (5.0, 15.0),
        max_response_size: int = 5 * 1024 * 1024,
        max_redirects: int = 5,
        user_agent: str = (
            "TamoSearchBot/0.1 (educational web crawler)"
        ),
        safety_validator: URLSafetyValidator | None = None,
        retry_manager: RetryManager | None = None,
    ):
        if (
            not isinstance(timeout, tuple)
            or len(timeout) != 2
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value <= 0
                for value in timeout
            )
        ):
            raise ValueError("Timeout values must be positive")

        if (
            isinstance(max_response_size, bool)
            or not isinstance(max_response_size, int)
            or max_response_size <= 0
        ):
            raise ValueError(
                "Maximum response size must be a positive integer"
            )

        if (
            isinstance(max_redirects, bool)
            or not isinstance(max_redirects, int)
            or max_redirects < 0
        ):
            raise ValueError(
                "Maximum redirects must be a non-negative integer"
            )

        self.timeout = timeout
        self.max_response_size = max_response_size
        self.max_redirects = max_redirects
        self.user_agent = user_agent

        self.safety_validator = (
            safety_validator or URLSafetyValidator()
        )

        self.retry_manager = (
            retry_manager or RetryManager()
        )

        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml",
        })

    def _download_response(self, response) -> bytes:
        """Read response content without exceeding the size limit."""

        content_length = response.headers.get("Content-Length")

        if content_length:
            try:
                declared_size = int(content_length)
            except (ValueError, TypeError):
                declared_size = None

            if (
                declared_size is not None
                and declared_size > self.max_response_size
            ):
                raise ValueError(
                    "Response exceeds maximum allowed size"
                )

        chunks = []
        total_size = 0

        for chunk in response.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue

            total_size += len(chunk)

            if total_size > self.max_response_size:
                raise ValueError(
                    "Response exceeds maximum allowed size"
                )

            chunks.append(chunk)

        return b"".join(chunks)

    def _fetch_single_attempt(self, url: str) -> FetchResult | str:
        """
        Execute one validated HTTP request attempt.

        Returns a FetchResult for normal responses or a redirect
        destination URL for redirect responses.
        """

        hostname, addresses = self.safety_validator.resolve(url)

        if not addresses:
            raise requests.ConnectionError(
                "DNS validation returned no IP addresses"
            )

        parsed = urlsplit(url)
        parsed_scheme = parsed.scheme.lower()

        if parsed_scheme not in {"http", "https"}:
            raise requests.exceptions.InvalidURL(
                "Only HTTP and HTTPS are supported"
            )

        pinned_ip = addresses[0]
        adapter = PinnedIPAdapter(pinned_ip)

        scheme_prefix = f"{parsed_scheme}://"
        self.session.mount(scheme_prefix, adapter)

        try:
            response = self.session.get(
                url,
                timeout=self.timeout,
                stream=True,
                allow_redirects=False,
            )

            try:
                if response.status_code in REDIRECT_STATUSES:
                    location = response.headers.get("Location")

                    if not location:
                        raise requests.RequestException(
                            "Redirect response has no Location header"
                        )

                    return urljoin(url, location)

                response.raise_for_status()

                content = self._download_response(response)

                return FetchResult(
                    url=response.url,
                    status_code=response.status_code,
                    content=content,
                    content_type=response.headers.get(
                        "Content-Type", ""
                    ),
                    content_length=len(content),
                    elapsed_seconds=(
                        response.elapsed.total_seconds()
                    ),
                )

            finally:
                response.close()

        finally:
            adapter.close()

    def _fetch_with_retries(self, url: str) -> FetchResult | str:
        """Retry a single URL request when the failure is temporary."""

        max_attempts = self.retry_manager.max_attempts

        for attempt in range(1, max_attempts + 1):
            try:
                result = self._fetch_single_attempt(url)

                if attempt > 1:
                    self.retry_manager.record_success()

                return result

            except requests.RequestException as error:
                if self.retry_manager.should_retry(error, attempt):
                    self.retry_manager.record_retry()
                    self.retry_manager.wait(attempt)
                    continue

                if (
                    attempt == max_attempts
                    and max_attempts > 1
                    and self.retry_manager.should_retry(
                        error,
                        attempt - 1,
                    )
                ):
                    self.retry_manager.record_exhausted()

                raise

        raise requests.RequestException(
            "Request failed after exhausting retry attempts"
        )

    def fetch(self, url: str) -> FetchResult:
        """Fetch a URL with validated redirects and automatic retries."""

        current_url = url
        redirects_followed = 0

        while True:
            result = self._fetch_with_retries(current_url)

            if isinstance(result, FetchResult):
                return result

            if redirects_followed >= self.max_redirects:
                raise requests.TooManyRedirects(
                    "Maximum redirect count exceeded"
                )

            current_url = result
            redirects_followed += 1

    def close(self) -> None:
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
