import ipaddress
from urllib.parse import urlparse


def is_private_ai_endpoint(value: str) -> bool:
    parsed = urlparse(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        return False

    hostname = parsed.hostname.rstrip(".").casefold()
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return (
            hostname in {"localhost", "host.docker.internal"}
            or hostname.endswith((".localhost", ".local", ".internal"))
            or "." not in hostname
        )
    return address.is_private or address.is_loopback
