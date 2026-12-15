
import threading
import time
from urllib.parse import urlsplit


class RateLimiter:
    """
    Thread-safe per-origin request rate limiter.

    Requests to the same origin are spaced according to the
    configured delay. Different origins are scheduled separately.
    """

    def __init__(
        self,
        default_delay: float = 1.0,
        clock=None,
        sleeper=None,
    ):
        if default_delay < 0:
            raise ValueError("Default delay cannot be negative")

        self.default_delay = float(default_delay)
        self._clock = clock or time.monotonic
        self._sleep = sleeper or time.sleep

        self._next_allowed: dict[str, float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _get_origin(url: str) -> str:
        """Extract a normalized origin from a URL."""

        if not isinstance(url, str) or not url.strip():
            raise ValueError("URL cannot be empty")

        try:
            parsed = urlsplit(url)
            scheme = parsed.scheme.lower()

            if scheme not in {"http", "https"}:
                raise ValueError("Only HTTP and HTTPS are supported")

            if not parsed.hostname:
                raise ValueError("URL must contain a hostname")

            if parsed.username is not None or parsed.password is not None:
                raise ValueError("URL credentials are not allowed")

            port = parsed.port
            hostname = parsed.hostname.encode("idna").decode("ascii").lower()

            if ":" in hostname:
                hostname = f"[{hostname}]"

            if port is None or (
                scheme == "http" and port == 80
            ) or (
                scheme == "https" and port == 443
            ):
                authority = hostname
            else:
                authority = f"{hostname}:{port}"

            return f"{scheme}://{authority}"

        except (ValueError, UnicodeError) as exc:
            raise ValueError("Invalid URL") from exc

    def wait(
        self,
        url: str,
        delay: float | None = None,
    ) -> float:
        """
        Wait until this origin's next request slot.

        Returns the number of seconds actually scheduled for waiting.
        A supplied delay overrides the configured default.
        """

        origin = self._get_origin(url)

        effective_delay = (
            self.default_delay if delay is None else delay
        )

        if (
            not isinstance(effective_delay, (int, float))
            or effective_delay < 0
        ):
            raise ValueError("Delay must be a non-negative number")

        with self._lock:
            now = self._clock()

            scheduled_time = max(
                now,
                self._next_allowed.get(origin, now),
            )

            self._next_allowed[origin] = (
                scheduled_time + effective_delay
            )

            wait_seconds = max(0.0, scheduled_time - now)

        if wait_seconds > 0:
            self._sleep(wait_seconds)

        return wait_seconds

    def reset(self, url: str | None = None) -> None:
        """Reset one origin or clear all scheduling state."""

        with self._lock:
            if url is None:
                self._next_allowed.clear()
            else:
                origin = self._get_origin(url)
                self._next_allowed.pop(origin, None)
