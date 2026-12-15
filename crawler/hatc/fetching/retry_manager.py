
import math
import random
import threading
import time

import requests


class RetryManager:
    """
    Manages retry decisions and exponential backoff for crawler operations.

    Features:
    - Configurable maximum attempts.
    - Exponential backoff.
    - Random jitter to avoid synchronized retries.
    - Retryable HTTP status classification.
    - Thread-safe retry statistics.
    """

    DEFAULT_RETRYABLE_STATUS_CODES = {
        408,  # Request Timeout
        429,  # Too Many Requests
        500,  # Internal Server Error
        502,  # Bad Gateway
        503,  # Service Unavailable
        504,  # Gateway Timeout
    }

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        jitter: float = 0.2,
        retryable_status_codes: set[int] | None = None,
        random_source=None,
        sleeper=None,
    ):
        if (
            isinstance(max_attempts, bool)
            or not isinstance(max_attempts, int)
            or max_attempts < 1
        ):
            raise ValueError("max_attempts must be a positive integer")

        self._validate_number(base_delay, "base_delay")
        self._validate_number(max_delay, "max_delay")
        self._validate_number(jitter, "jitter")

        if base_delay < 0:
            raise ValueError("base_delay cannot be negative")

        if max_delay < 0:
            raise ValueError("max_delay cannot be negative")

        if max_delay < base_delay:
            raise ValueError("max_delay cannot be smaller than base_delay")

        if not 0 <= jitter <= 1:
            raise ValueError("jitter must be between 0 and 1")

        self.max_attempts = max_attempts
        self.base_delay = float(base_delay)
        self.max_delay = float(max_delay)
        self.jitter = float(jitter)

        self.retryable_status_codes = (
            set(retryable_status_codes)
            if retryable_status_codes is not None
            else self.DEFAULT_RETRYABLE_STATUS_CODES.copy()
        )

        if any(
            isinstance(code, bool)
            or not isinstance(code, int)
            or not 100 <= code <= 599
            for code in self.retryable_status_codes
        ):
            raise ValueError("Invalid HTTP status code in retry configuration")

        self._random = random_source or random.uniform
        self._sleep = sleeper or time.sleep

        self._lock = threading.Lock()

        self._statistics = {
            "total_retries": 0,
            "successful_retries": 0,
            "exhausted_retries": 0,
        }

    @staticmethod
    def _validate_number(value, name: str) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{name} must be a finite number")

    def should_retry(
        self,
        error: Exception,
        attempt: int,
    ) -> bool:
        """
        Determine whether an operation should be retried.

        attempt represents the current failed attempt.
        max_attempts represents the total allowed attempts.
        """

        if (
            isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
        ):
            raise ValueError("attempt must be a positive integer")

        if attempt >= self.max_attempts:
            return False

        if isinstance(
            error,
            (requests.Timeout, requests.ConnectionError),
        ):
            return True

        if isinstance(error, requests.HTTPError):
            response = error.response

            if response is None:
                return False

            return (
                response.status_code in self.retryable_status_codes
            )

        return False

    def get_delay(self, attempt: int) -> float:
        """
        Calculate exponential backoff with random jitter.

        First retry: base_delay
        Second retry: base_delay * 2
        Third retry: base_delay * 4

        The result never exceeds max_delay.
        """

        if (
            isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
        ):
            raise ValueError("attempt must be a positive integer")

        exponential_delay = self.base_delay * (2 ** (attempt - 1))

        capped_delay = min(
            exponential_delay,
            self.max_delay,
        )

        if capped_delay == 0 or self.jitter == 0:
            return capped_delay

        jitter_factor = self._random(
            1 - self.jitter,
            1 + self.jitter,
        )

        if (
            not isinstance(jitter_factor, (int, float))
            or isinstance(jitter_factor, bool)
            or not math.isfinite(jitter_factor)
            or not 1 - self.jitter <= jitter_factor <= 1 + self.jitter
        ):
            raise ValueError("Random source returned an invalid jitter factor")

        return min(
            capped_delay * jitter_factor,
            self.max_delay,
        )

    def wait(self, attempt: int) -> float:
        """Sleep for the calculated retry delay and return that delay."""

        delay = self.get_delay(attempt)

        if delay > 0:
            self._sleep(delay)

        return delay

    def record_retry(self) -> None:
        """Record that another retry attempt is being scheduled."""

        with self._lock:
            self._statistics["total_retries"] += 1

    def record_success(self) -> None:
        """Record an operation that succeeded after retrying."""

        with self._lock:
            self._statistics["successful_retries"] += 1

    def record_exhausted(self) -> None:
        """Record an operation that exhausted its retry attempts."""

        with self._lock:
            self._statistics["exhausted_retries"] += 1

    def get_statistics(self) -> dict[str, int]:
        """Return a thread-safe snapshot of retry statistics."""

        with self._lock:
            return self._statistics.copy()

    def reset_statistics(self) -> None:
        """Reset all retry statistics."""

        with self._lock:
            for key in self._statistics:
                self._statistics[key] = 0
