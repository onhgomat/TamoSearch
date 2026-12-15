
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    """Raised when a URL targets a restricted network address."""


class URLSafetyValidator:
    """
    Validates URL destinations and resolves their IP addresses.

    DNS results are returned so the HTTP transport can connect
    to a previously validated address instead of resolving again.
    """

    def __init__(self, allow_private_networks: bool = False):
        self.allow_private_networks = allow_private_networks

    @staticmethod
    def _is_public_ip(address: str) -> bool:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise UnsafeURLError("Invalid IP address") from exc

        return ip.is_global

    def resolve(self, url: str) -> tuple[str, tuple[str, ...]]:
        """
        Validate a URL and return its hostname and validated IPs.

        The returned IPs must be used by the HTTP transport directly.
        Do not perform a second DNS lookup when connecting.
        """

        if not isinstance(url, str) or not url.strip():
            raise UnsafeURLError("URL cannot be empty")

        try:
            parsed = urlsplit(url)

            scheme = parsed.scheme.lower()

            if scheme not in {"http", "https"}:
                raise UnsafeURLError("Only HTTP and HTTPS are allowed")

            if not parsed.hostname:
                raise UnsafeURLError("URL must contain a hostname")

            if parsed.username is not None or parsed.password is not None:
                raise UnsafeURLError("URL credentials are not allowed")

            hostname = (
                parsed.hostname.encode("idna").decode("ascii").lower()
            )

            if hostname == "localhost" or hostname.endswith(".localhost"):
                raise UnsafeURLError("Localhost is not allowed")

            port = parsed.port or (443 if scheme == "https" else 80)

            try:
                literal_ip = ipaddress.ip_address(hostname)
                addresses = [str(literal_ip)]
            except ValueError:
                try:
                    results = socket.getaddrinfo(
                        hostname,
                        port,
                        type=socket.SOCK_STREAM,
                    )
                except socket.gaierror as exc:
                    raise UnsafeURLError(
                        "Hostname could not be resolved"
                    ) from exc

                addresses = list({
                    result[4][0].split("%")[0]
                    for result in results
                })

            if not addresses:
                raise UnsafeURLError(
                    "Hostname has no resolved addresses"
                )

            # Reject the entire hostname if ANY returned address is
            # restricted. This prevents choosing a public result while
            # ignoring a private result from the same DNS response.
            if not self.allow_private_networks:
                for address in addresses:
                    if not self._is_public_ip(address):
                        raise UnsafeURLError(
                            "Hostname resolves to a restricted IP address"
                        )

            return hostname, tuple(addresses)

        except UnsafeURLError:
            raise
        except (ValueError, UnicodeError) as exc:
            raise UnsafeURLError("Invalid or unsafe URL") from exc

    def validate(self, url: str) -> str:
        """Backward-compatible hostname validation method."""

        hostname, _ = self.resolve(url)
        return hostname
