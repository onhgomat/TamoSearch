
from urllib.parse import urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    """
    Normalize an HTTP/HTTPS URL.

    Conservative normalization:
    - Lowercase scheme and hostname.
    - Remove default ports.
    - Remove fragments.
    - Add '/' for an empty path.
    - Preserve query parameters and path case.
    """

    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL must be a non-empty string")

    url = url.strip()

    if len(url) > 2048:
        raise ValueError("URL exceeds maximum allowed length")

    try:
        parsed = urlsplit(url)

        scheme = parsed.scheme.lower()

        if scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported")

        if not parsed.hostname:
            raise ValueError("URL must contain a hostname")

        if parsed.username is not None or parsed.password is not None:
            raise ValueError("URLs containing credentials are not allowed")

        hostname = parsed.hostname.encode("idna").decode("ascii").lower()

        port = parsed.port

        if ":" in hostname:
            hostname = f"[{hostname}]"

        if port is not None:
            if not 1 <= port <= 65535:
                raise ValueError("Invalid port")

            if not (
                (scheme == "http" and port == 80)
                or (scheme == "https" and port == 443)
            ):
                hostname = f"{hostname}:{port}"

        path = parsed.path or "/"

        return urlunsplit(
            (
                scheme,
                hostname,
                path,
                parsed.query,
                "",
            )
        )

    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"Invalid URL: {url}") from exc
