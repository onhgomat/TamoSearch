
import pytest
import requests

from crawler.hatc.fetching.retry_manager import RetryManager


def create_manager(**kwargs):
    return RetryManager(
        sleeper=lambda _: None,
        random_source=lambda low, high: 1.0,
        **kwargs,
    )


# --------------------------------------------------
# Configuration validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_attempts": 0},
        {"max_attempts": -1},
        {"max_attempts": True},
        {"max_attempts": 2.5},
        {"base_delay": -1},
        {"max_delay": -1},
        {"jitter": -0.1},
        {"jitter": 1.1},
        {"base_delay": float("nan")},
        {"max_delay": float("inf")},
        {"jitter": float("nan")},
        {"max_delay": 0.5, "base_delay": 1.0},
    ],
)
def test_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        RetryManager(**kwargs)


def test_default_configuration():
    manager = create_manager()

    assert manager.max_attempts == 3
    assert manager.base_delay == 1.0
    assert manager.max_delay == 60.0
    assert manager.jitter == 0.2


# --------------------------------------------------
# Retry decisions
# --------------------------------------------------

def test_retries_timeout():
    manager = create_manager()

    assert manager.should_retry(
        requests.Timeout(),
        attempt=1,
    )


def test_retries_connection_error():
    manager = create_manager()

    assert manager.should_retry(
        requests.ConnectionError(),
        attempt=1,
    )


@pytest.mark.parametrize(
    "status_code",
    [408, 429, 500, 502, 503, 504],
)
def test_retries_temporary_http_errors(status_code):
    manager = create_manager()

    response = requests.Response()
    response.status_code = status_code

    error = requests.HTTPError(
        f"HTTP {status_code}",
        response=response,
    )

    assert manager.should_retry(error, attempt=1)


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 405],
)
def test_does_not_retry_permanent_http_errors(status_code):
    manager = create_manager()

    response = requests.Response()
    response.status_code = status_code

    error = requests.HTTPError(
        f"HTTP {status_code}",
        response=response,
    )

    assert not manager.should_retry(error, attempt=1)


def test_does_not_retry_unknown_exception():
    manager = create_manager()

    assert not manager.should_retry(
        ValueError("Invalid data"),
        attempt=1,
    )


def test_does_not_retry_http_error_without_response():
    manager = create_manager()

    assert not manager.should_retry(
        requests.HTTPError("Unknown HTTP error"),
        attempt=1,
    )


def test_does_not_retry_after_max_attempts():
    manager = create_manager(max_attempts=3)

    assert not manager.should_retry(
        requests.Timeout(),
        attempt=3,
    )


def test_invalid_attempt_number():
    manager = create_manager()

    for attempt in [0, -1, True, 1.5]:
        with pytest.raises(ValueError):
            manager.should_retry(
                requests.Timeout(),
                attempt=attempt,
            )


# --------------------------------------------------
# Exponential backoff
# --------------------------------------------------

def test_first_retry_delay():
    manager = create_manager(base_delay=1)

    assert manager.get_delay(1) == 1


def test_second_retry_delay():
    manager = create_manager(base_delay=1)

    assert manager.get_delay(2) == 2


def test_third_retry_delay():
    manager = create_manager(base_delay=1)

    assert manager.get_delay(3) == 4


def test_delay_respects_maximum():
    manager = create_manager(
        base_delay=2,
        max_delay=5,
    )

    assert manager.get_delay(5) == 5


def test_jitter_is_applied():
    manager = RetryManager(
        base_delay=10,
        max_delay=60,
        jitter=0.2,
        random_source=lambda low, high: low,
        sleeper=lambda _: None,
    )

    assert manager.get_delay(1) == pytest.approx(8)


def test_jitter_is_capped_by_max_delay():
    manager = RetryManager(
        base_delay=10,
        max_delay=10,
        jitter=0.2,
        random_source=lambda low, high: high,
        sleeper=lambda _: None,
    )

    assert manager.get_delay(1) == 10


def test_invalid_attempt_for_delay():
    manager = create_manager()

    for attempt in [0, -1, True, 2.5]:
        with pytest.raises(ValueError):
            manager.get_delay(attempt)


def test_invalid_random_source_result():
    manager = RetryManager(
        random_source=lambda low, high: float("nan"),
    )

    with pytest.raises(ValueError):
        manager.get_delay(1)


# --------------------------------------------------
# Custom retry configuration
# --------------------------------------------------

def test_custom_retryable_status_codes():
    manager = create_manager(
        retryable_status_codes={418},
    )

    response = requests.Response()
    response.status_code = 418

    error = requests.HTTPError(
        "Custom retry",
        response=response,
    )

    assert manager.should_retry(error, attempt=1)


def test_invalid_custom_status_code():
    with pytest.raises(ValueError):
        RetryManager(retryable_status_codes={99})


# --------------------------------------------------
# Wait behavior
# --------------------------------------------------

def test_wait_uses_calculated_delay():
    waited = []

    manager = RetryManager(
        base_delay=2,
        jitter=0,
        sleeper=waited.append,
    )

    result = manager.wait(2)

    assert result == 4
    assert waited == [4]


def test_wait_does_not_sleep_when_delay_is_zero():
    waited = []

    manager = RetryManager(
        base_delay=0,
        max_delay=0,
        sleeper=waited.append,
    )

    result = manager.wait(1)

    assert result == 0
    assert waited == []


# --------------------------------------------------
# Statistics
# --------------------------------------------------

def test_retry_statistics():
    manager = create_manager()

    manager.record_retry()
    manager.record_retry()
    manager.record_success()
    manager.record_exhausted()

    assert manager.get_statistics() == {
        "total_retries": 2,
        "successful_retries": 1,
        "exhausted_retries": 1,
    }


def test_statistics_returns_independent_snapshot():
    manager = create_manager()

    statistics = manager.get_statistics()
    statistics["total_retries"] = 100

    assert manager.get_statistics()["total_retries"] == 0


def test_reset_statistics():
    manager = create_manager()

    manager.record_retry()
    manager.record_success()
    manager.record_exhausted()

    manager.reset_statistics()

    assert manager.get_statistics() == {
        "total_retries": 0,
        "successful_retries": 0,
        "exhausted_retries": 0,
    }
