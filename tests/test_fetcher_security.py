
from unittest.mock import Mock

import pytest
import requests

from crawler.hatc.fetching.fetcher import HTTPFetcher
from crawler.hatc.fetching.url_safety import UnsafeURLError


class FakeSafetyValidator:
    """Records validated URLs and returns pinned test IPs."""

    def __init__(self, blocked=None):
        self.checked = []
        self.blocked = blocked or set()

    def resolve(self, url):
        self.checked.append(url)

        if url in self.blocked:
            from crawler.hatc.fetching.url_safety import UnsafeURLError
            raise UnsafeURLError("Unsafe destination")

        return "example.com", ("93.184.216.34",)


def make_response(status, headers=None, content=b"Hello"):
    response = Mock()

    response.status_code = status
    response.headers = headers or {}
    response.url = "https://example.com/"
    response.encoding = "utf-8"
    response.elapsed.total_seconds.return_value = 0.1
    response.iter_content.return_value = [content]
    response.raise_for_status.return_value = None

    return response


def test_validates_initial_url():

    validator = FakeSafetyValidator()
    fetcher = HTTPFetcher(safety_validator=validator)

    response = make_response(
        200,
        {"Content-Type": "text/html"},
    )

    fetcher.session.get = Mock(return_value=response)

    fetcher.fetch("https://example.com/")

    assert validator.checked == ["https://example.com/"]

    fetcher.close()


def test_validates_redirect_destination():

    validator = FakeSafetyValidator()
    fetcher = HTTPFetcher(safety_validator=validator)

    redirect = make_response(
        302,
        {"Location": "https://example.org/page"},
    )

    final_response = make_response(
        200,
        {"Content-Type": "text/html"},
    )

    fetcher.session.get = Mock(
        side_effect=[redirect, final_response]
    )

    fetcher.fetch("https://example.com/")

    assert validator.checked == [
        "https://example.com/",
        "https://example.org/page",
    ]

    fetcher.close()


def test_blocks_unsafe_redirect():

    unsafe_url = "http://127.0.0.1/"

    validator = FakeSafetyValidator(
        blocked={unsafe_url}
    )

    fetcher = HTTPFetcher(safety_validator=validator)

    redirect = make_response(
        302,
        {"Location": unsafe_url},
    )

    fetcher.session.get = Mock(return_value=redirect)

    with pytest.raises(UnsafeURLError):
        fetcher.fetch("https://example.com/")

    # The private destination must never be requested.
    assert fetcher.session.get.call_count == 1

    fetcher.close()


def test_rejects_too_many_redirects():

    validator = FakeSafetyValidator()

    fetcher = HTTPFetcher(
        max_redirects=1,
        safety_validator=validator,
    )

    redirect = make_response(
        302,
        {"Location": "/next"},
    )

    fetcher.session.get = Mock(return_value=redirect)

    with pytest.raises(requests.TooManyRedirects):
        fetcher.fetch("https://example.com/")

    assert fetcher.session.get.call_count == 2

    fetcher.close()


def test_rejects_redirect_without_location():

    validator = FakeSafetyValidator()
    fetcher = HTTPFetcher(safety_validator=validator)

    response = make_response(302, {})

    fetcher.session.get = Mock(return_value=response)

    with pytest.raises(requests.RequestException):
        fetcher.fetch("https://example.com/")

    fetcher.close()


def test_rejects_negative_redirect_limit():

    with pytest.raises(ValueError):
        HTTPFetcher(max_redirects=-1)


def test_closes_redirect_response():

    validator = FakeSafetyValidator()
    fetcher = HTTPFetcher(safety_validator=validator)

    redirect = make_response(
        302,
        {"Location": "https://example.org/"},
    )

    final_response = make_response(
        200,
        {"Content-Type": "text/html"},
    )

    fetcher.session.get = Mock(
        side_effect=[redirect, final_response]
    )

    fetcher.fetch("https://example.com/")

    redirect.close.assert_called_once()
    final_response.close.assert_called_once()

    fetcher.close()
