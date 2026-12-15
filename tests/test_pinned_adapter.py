
from unittest.mock import Mock, patch

import pytest

from crawler.hatc.fetching.pinned_adapter import (
    PinnedHTTPConnection,
    PinnedHTTPConnectionPool,
    PinnedHTTPSConnection,
    PinnedHTTPSConnectionPool,
    PinnedIPAdapter,
)


@pytest.mark.parametrize(
    "connection_class,port",
    [
        (PinnedHTTPConnection, 80),
        (PinnedHTTPSConnection, 443),
    ],
)
def test_connection_uses_pinned_ip(connection_class, port):
    pinned_ip = "93.184.216.34"

    connection = connection_class(
        host="example.com",
        port=port,
        pinned_ip=pinned_ip,
        timeout=5,
    )

    fake_socket = Mock()

    with patch(
        "crawler.hatc.fetching.pinned_adapter.create_connection",
        return_value=fake_socket,
    ) as mock_connect:
        result = connection._new_conn()

    assert result is fake_socket

    args, kwargs = mock_connect.call_args

    # The socket connection must target the pinned IP,
    # not the original hostname.
    assert args[0] == (pinned_ip, port)

    mock_connect.assert_called_once()


@pytest.mark.parametrize(
    "scheme,pool_class,expected_port",
    [
        ("http", PinnedHTTPConnectionPool, 80),
        ("https", PinnedHTTPSConnectionPool, 443),
    ],
)
def test_adapter_preserves_hostname_and_pinned_ip(
    scheme,
    pool_class,
    expected_port,
):
    adapter = PinnedIPAdapter("93.184.216.34")

    request = Mock()
    request.url = f"{scheme}://example.com/"

    pool = adapter.get_connection_with_tls_context(
        request,
        verify=True,
        proxies=None,
        cert=None,
    )

    assert isinstance(pool, pool_class)
    assert pool.host == "example.com"
    assert pool.port == expected_port
    assert pool.conn_kw["pinned_ip"] == "93.184.216.34"

    adapter.close()


def test_adapter_rejects_proxies():
    adapter = PinnedIPAdapter("93.184.216.34")

    request = Mock()
    request.url = "http://example.com/"

    with pytest.raises(Exception, match="Proxies are disabled"):
        adapter.get_connection_with_tls_context(
            request,
            verify=True,
            proxies={"http": "http://proxy.example.com"},
            cert=None,
        )

    adapter.close()
