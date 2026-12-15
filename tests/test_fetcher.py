
from unittest.mock import Mock, patch

import pytest

from crawler.hatc.fetching.fetcher import (
    FetchResult,
    HTTPFetcher,
)


class FakeSafetyValidator:
    """Avoids real DNS lookups during fetcher tests."""

    def __init__(self):
        self.checked_urls = []

    def resolve(self, url):
        self.checked_urls.append(url)
        return "example.com", ("93.184.216.34",)


def test_fetcher_rejects_invalid_response_size():
    with pytest.raises(ValueError):
        HTTPFetcher(max_response_size=0)


def test_fetcher_rejects_invalid_timeout():
    with pytest.raises(ValueError):
        HTTPFetcher(timeout=(0, 10))


def test_fetcher_context_manager_closes_session():
    fetcher = HTTPFetcher(
        safety_validator=FakeSafetyValidator()
    )

    with patch.object(fetcher.session, "close") as mock_close:
        with fetcher as active_fetcher:
            assert active_fetcher is fetcher
            assert fetcher.session is not None

        mock_close.assert_called_once()


def test_fetch_result_detects_html():
    result = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=b"<html>Hello</html>",
        content_type="text/html; charset=utf-8",
        content_length=18,
        elapsed_seconds=0.1,
    )

    assert result.is_success
    assert result.is_html
    assert "Hello" in result.text()


def test_fetch_result_decodes_utf8_without_charset():
    content = "Python’s documentation uses the ¶ symbol.".encode()

    result = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=content,
        content_type="text/html",
        content_length=len(content),
        elapsed_seconds=0.1,
    )

    assert result.text() == (
        "Python’s documentation uses the ¶ symbol."
    )


def test_fetch_result_respects_declared_charset():
    content = "Café".encode("iso-8859-1")

    result = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=content,
        content_type="text/html; charset=iso-8859-1",
        content_length=len(content),
        elapsed_seconds=0.1,
    )

    assert result.text() == "Café"


def test_fetch_result_detects_html_meta_charset():
    content = (
        b'<html><head><meta charset="iso-8859-1"></head>'
        b"<body>Caf\xe9</body></html>"
    )

    result = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=content,
        content_type="text/html",
        content_length=len(content),
        elapsed_seconds=0.1,
    )

    assert "Café" in result.text()


def test_fetch_result_detects_utf8_bom():
    content = (
        b"\xef\xbb\xbf"
        + "Python’s documentation ¶".encode()
    )

    result = FetchResult(
        url="https://example.com/",
        status_code=200,
        content=content,
        content_type="text/html",
        content_length=len(content),
        elapsed_seconds=0.1,
    )

    assert result.text() == "Python’s documentation ¶"


def test_fetcher_downloads_response():
    validator = FakeSafetyValidator()

    fetcher = HTTPFetcher(
        safety_validator=validator
    )

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.url = "https://example.com/"
    mock_response.headers = {
        "Content-Type": "text/html",
        "Content-Length": "12",
    }
    mock_response.elapsed.total_seconds.return_value = 0.1
    mock_response.encoding = "ISO-8859-1"
    mock_response.iter_content.return_value = [b"Hello World!"]
    mock_response.raise_for_status.return_value = None

    with patch.object(
        fetcher.session,
        "get",
        return_value=mock_response,
    ) as mock_get:
        result = fetcher.fetch("https://example.com/")

    assert result.status_code == 200
    assert result.content == b"Hello World!"
    assert result.is_html
    assert result.text() == "Hello World!"
    assert validator.checked_urls == [
        "https://example.com/"
    ]

    mock_get.assert_called_once()
    mock_response.close.assert_called_once()

    fetcher.close()
