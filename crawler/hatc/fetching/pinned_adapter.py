
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import NewConnectionError
from urllib3.util.connection import create_connection


class PinnedHTTPConnection(HTTPConnection):
    """HTTP connection that connects to a prevalidated IP."""

    def __init__(self, *args, pinned_ip: str, **kwargs):
        self.pinned_ip = pinned_ip
        super().__init__(*args, **kwargs)

    def _new_conn(self):
        try:
            return create_connection(
                (self.pinned_ip, self.port),
                self.timeout,
                source_address=self.source_address,
                socket_options=self.socket_options,
            )
        except OSError as exc:
            raise NewConnectionError(
                self,
                f"Connection to pinned IP {self.pinned_ip} failed: {exc}",
            ) from exc


class PinnedHTTPSConnection(HTTPSConnection):
    """HTTPS connection pinned to an IP, retaining hostname TLS checks."""

    def __init__(self, *args, pinned_ip: str, **kwargs):
        self.pinned_ip = pinned_ip
        super().__init__(*args, **kwargs)

    def _new_conn(self):
        try:
            return create_connection(
                (self.pinned_ip, self.port),
                self.timeout,
                source_address=self.source_address,
                socket_options=self.socket_options,
            )
        except OSError as exc:
            raise NewConnectionError(
                self,
                f"Connection to pinned IP {self.pinned_ip} failed: {exc}",
            ) from exc


class PinnedHTTPConnectionPool(HTTPConnectionPool):
    ConnectionCls = PinnedHTTPConnection


class PinnedHTTPSConnectionPool(HTTPSConnectionPool):
    ConnectionCls = PinnedHTTPSConnection


class PinnedIPAdapter(HTTPAdapter):
    """
    Requests adapter that connects to one already-validated IP.

    The pool's hostname remains the original URL hostname, preserving
    Host-header behavior and HTTPS SNI/certificate hostname checks.
    """

    def __init__(self, pinned_ip: str, **kwargs):
        self.pinned_ip = pinned_ip
        self._pools = []
        super().__init__(**kwargs)

    def get_connection_with_tls_context(
        self,
        request,
        verify,
        proxies=None,
        cert=None,
    ):
        if proxies:
            raise requests.exceptions.InvalidURL(
                "Proxies are disabled for pinned connections"
            )

        parsed = urlsplit(request.url)
        scheme = parsed.scheme.lower()

        if scheme not in {"http", "https"} or not parsed.hostname:
            raise requests.exceptions.InvalidURL(
                "Unsupported URL for pinned connection"
            )

        pool_class = (
            PinnedHTTPSConnectionPool
            if scheme == "https"
            else PinnedHTTPConnectionPool
        )

        pool = pool_class(
            host=parsed.hostname,
            port=parsed.port or (443 if scheme == "https" else 80),
            pinned_ip=self.pinned_ip,
            maxsize=1,
            block=True,
        )

        self._pools.append(pool)
        return pool

    def get_connection(self, url, proxies=None):
        """Compatibility method for older Requests call paths."""

        request = requests.Request("GET", url).prepare()

        return self.get_connection_with_tls_context(
            request,
            verify=True,
            proxies=proxies,
        )

    def close(self):
        for pool in self._pools:
            pool.close()

        self._pools.clear()
        super().close()
