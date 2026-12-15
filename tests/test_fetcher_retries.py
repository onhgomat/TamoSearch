
from unittest.mock import Mock, call, patch

import pytest
import requests

from crawler.hatc.fetching.fetcher import (
    FetchResult,
    HTTPFetcher,
)
from crawler.hatc.fetching.retry_manager import RetryManager


@pytest.fixture
def safety_validator():
    validator = Mock()
    validator.resolve.return_value = (
        "example.com",
        ("93.184.216.34",),
    )
    return validator


@pytest.fixture
def retry_manager():
    return RetryManager(
        max_attempts=3,
        base_delay=1,
        max_delay=5,
        jitter=0,
        sleeper=lambda _: None,
    )


@pytest.fixture
def fetcher(safety_validator, retry_manager):
    instance = HTTPFetcher(
        safety_validator=safety_validator,
        retry_manager=retry_manager,
    )

    yield instance

    instance.close()


def make_response(
    status_code=200,
    content=b"Hello TamoSearch",
    url="https://example.com",
):
    response = Mock()

    response.status_code = status_code
    response.url = url
    response.headers = {
        "Content-Type": "text/html",
    }
    response.elapsed.total_seconds.return_value = 0.1
    response.encoding = "utf-8"

    response.iter_content.return_value = [
        content,
    ]

    response.raise_for_status.side_effect = (
        requests.HTTPError(
            f"HTTP {status_code}",
            response=Mock(status_code=status_code),
        )
        if status_code >= 400
        else None
    )

    return response


def make_timeout():
    return requests.Timeout("Temporary timeout")


# --------------------------------------------------
# Successful requests
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_successful_request_does_not_retry(
    adapter_class,
    fetcher,
):
    response = make_response()

    with patch.object(
        fetcher.session,
        "get",
        return_value=response,
    ) as mock_get:
        result = fetcher.fetch("https://example.com")

    assert isinstance(result, FetchResult)
    assert result.content == b"Hello TamoSearch"
    assert mock_get.call_count == 1


# --------------------------------------------------
# Temporary network failures
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_timeout_triggers_retry(
    adapter_class,
    fetcher,
):
    response = make_response()

    with patch.object(
        fetcher.session,
        "get",
        side_effect=[
            make_timeout(),
            response,
        ],
    ) as mock_get:
        result = fetcher.fetch("https://example.com")

    assert result.is_success
    assert mock_get.call_count == 2

    assert (
        fetcher.retry_manager.get_statistics()[
            "total_retries"
        ]
        == 1
    )

    assert (
        fetcher.retry_manager.get_statistics()[
            "successful_retries"
        ]
        == 1
    )


@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_connection_error_triggers_retry(
    adapter_class,
    fetcher,
):
    response = make_response()

    with patch.object(
        fetcher.session,
        "get",
        side_effect=[
            requests.ConnectionError("Connection reset"),
            response,
        ],
    ) as mock_get:
        result = fetcher.fetch("https://example.com")

    assert result.is_success
    assert mock_get.call_count == 2


# --------------------------------------------------
# HTTP status retries
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_http_503_triggers_retry(
    adapter_class,
    fetcher,
):
    response = make_response()

    with patch.object(
        fetcher.session,
        "get",
        side_effect=[
            make_response(status_code=503),
            response,
        ],
    ) as mock_get:
        result = fetcher.fetch("https://example.com")

    assert result.is_success
    assert mock_get.call_count == 2


@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_http_404_does_not_retry(
    adapter_class,
    fetcher,
):
    with patch.object(
        fetcher.session,
        "get",
        return_value=make_response(status_code=404),
    ) as mock_get:
        with pytest.raises(requests.HTTPError):
            fetcher.fetch("https://example.com")

    assert mock_get.call_count == 1


# --------------------------------------------------
# Retry exhaustion
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_retries_stop_after_max_attempts(
    adapter_class,
    fetcher,
):
    with patch.object(
        fetcher.session,
        "get",
        side_effect=make_timeout(),
    ) as mock_get:
        with pytest.raises(requests.Timeout):
            fetcher.fetch("https://example.com")

    assert mock_get.call_count == 3

    statistics = fetcher.retry_manager.get_statistics()

    assert statistics["total_retries"] == 2
    assert statistics["exhausted_retries"] == 1


# --------------------------------------------------
# Retry configuration
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_single_attempt_configuration(
    adapter_class,
    safety_validator,
):
    manager = RetryManager(
        max_attempts=1,
        sleeper=lambda _: None,
    )

    instance = HTTPFetcher(
        safety_validator=safety_validator,
        retry_manager=manager,
    )

    try:
        with patch.object(
            instance.session,
            "get",
            side_effect=make_timeout(),
        ) as mock_get:
            with pytest.raises(requests.Timeout):
                instance.fetch("https://example.com")

        assert mock_get.call_count == 1

    finally:
        instance.close()


# --------------------------------------------------
# Redirects
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_redirect_destination_is_fetched(
    adapter_class,
    fetcher,
    safety_validator,
):
    redirect = make_response(
        status_code=302,
    )
    redirect.headers["Location"] = "/next-page"

    destination = make_response(
        url="https://example.com/next-page",
    )

    with patch.object(
        fetcher.session,
        "get",
        side_effect=[
            redirect,
            destination,
        ],
    ) as mock_get:
        result = fetcher.fetch("https://example.com/start")

    assert result.is_success
    assert mock_get.call_count == 2

    assert safety_validator.resolve.call_args_list == [
        call("https://example.com/start"),
        call("https://example.com/next-page"),
    ]


@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_redirect_destination_failure_is_retried(
    adapter_class,
    fetcher,
):
    redirect = make_response(status_code=302)
    redirect.headers["Location"] = "/next-page"

    destination = make_response(
        url="https://example.com/next-page",
    )

    with patch.object(
        fetcher.session,
        "get",
        side_effect=[
            redirect,
            make_timeout(),
            destination,
        ],
    ) as mock_get:
        result = fetcher.fetch("https://example.com/start")

    assert result.is_success
    assert mock_get.call_count == 3


# --------------------------------------------------
# Security validation
# --------------------------------------------------

@patch("crawler.hatc.fetching.fetcher.PinnedIPAdapter")
def test_security_validation_failure_is_not_retried(
    adapter_class,
    fetcher,
    safety_validator,
):
    safety_validator.resolve.side_effect = ValueError(
        "Private IP address blocked"
    )

    with patch.object(
        fetcher.session,
        "get",
    ) as mock_get:
        with pytest.raises(ValueError):
            fetcher.fetch("http://localhost")

    mock_get.assert_not_called()
    adapter_class.assert_not_called()
