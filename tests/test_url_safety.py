
from unittest.mock import patch

import pytest

from crawler.hatc.fetching.url_safety import (
    UnsafeURLError,
    URLSafetyValidator,
)


def test_rejects_localhost():
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate("http://localhost")


def test_rejects_localhost_subdomain():
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate("http://api.localhost")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1",
        "http://192.168.1.1",
        "http://10.0.0.1",
        "http://172.16.0.1",
    ],
)
def test_rejects_private_ip_addresses(url):
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate(url)


def test_rejects_non_http_protocol():
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate("ftp://example.com")


def test_rejects_credentials():
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate("http://user:password@example.com")


def test_rejects_empty_url():
    validator = URLSafetyValidator()

    with pytest.raises(UnsafeURLError):
        validator.validate("")


def test_rejects_hostname_resolving_to_private_ip():

    validator = URLSafetyValidator()

    with patch(
        "crawler.hatc.fetching.url_safety.socket.getaddrinfo"
    ) as mock_dns:

        mock_dns.return_value = [
            (2, 1, 6, "", ("192.168.1.10", 80))
        ]

        with pytest.raises(UnsafeURLError):
            validator.validate("http://example.com")


def test_accepts_public_ip():

    validator = URLSafetyValidator()

    with patch(
        "crawler.hatc.fetching.url_safety.socket.getaddrinfo"
    ) as mock_dns:

        mock_dns.return_value = [
            (2, 1, 6, "", ("93.184.216.34", 80))
        ]

        assert validator.validate("http://example.com") == "example.com"


def test_allows_private_networks_when_explicitly_enabled():

    validator = URLSafetyValidator(
        allow_private_networks=True
    )

    assert validator.validate("http://127.0.0.1") == "127.0.0.1"
