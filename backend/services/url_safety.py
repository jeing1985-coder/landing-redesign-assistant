"""Проверка публичных URL и защита от SSRF."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from services.errors import InvalidURLError, UnsafeURLError

ALLOWED_SCHEMES = frozenset({"http", "https"})
BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
    }
)
BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".lan",
    ".home",
    ".corp",
)


def _normalize_hostname(hostname: str) -> str:
    return hostname.strip().rstrip(".").lower()


def parse_public_url(url: str) -> tuple[str, str, int | None]:
    """Разобрать URL и убедиться, что схема и хост допустимы."""
    if not isinstance(url, str) or not url.strip():
        raise InvalidURLError()

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise InvalidURLError(
            "Разрешены только адреса со схемой HTTP или HTTPS."
        )
    if parsed.username or parsed.password:
        raise UnsafeURLError("Адреса с логином и паролем запрещены.")
    if not parsed.hostname:
        raise InvalidURLError()

    hostname = _normalize_hostname(parsed.hostname)
    if hostname in BLOCKED_HOSTNAMES:
        raise UnsafeURLError()
    if any(hostname.endswith(suffix) for suffix in BLOCKED_HOST_SUFFIXES):
        raise UnsafeURLError()

    return parsed.geturl(), hostname, parsed.port


def is_public_ip(value: str) -> bool:
    """Проверить, что IP-адрес публичный и не служебный."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False

    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped

    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
        or address.is_multicast
    )


def resolve_host_ips(hostname: str) -> list[str]:
    """Разрешить имя хоста во все доступные IP-адреса."""
    try:
        parsed_ip = ipaddress.ip_address(hostname)
    except ValueError:
        parsed_ip = None

    if parsed_ip is not None:
        return [str(parsed_ip)]

    try:
        results = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise InvalidURLError("Не удалось определить адрес сайта.") from exc

    ips: list[str] = []
    for result in results:
        ip_value = str(result[4][0])
        if ip_value not in ips:
            ips.append(ip_value)
    if not ips:
        raise InvalidURLError("Не удалось определить адрес сайта.")
    return ips


def ensure_public_hostname(hostname: str) -> list[str]:
    """Проверить, что хост указывает только на публичные адреса."""
    ips = resolve_host_ips(hostname)
    if any(not is_public_ip(ip) for ip in ips):
        raise UnsafeURLError()
    return ips


def ensure_public_peer_ip(peer_ip: str | None) -> str:
    """Проверить фактический IP-адрес установленного соединения."""
    if not peer_ip:
        raise UnsafeURLError(
            "Не удалось проверить фактический адрес соединения."
        )
    cleaned = peer_ip.split("%", maxsplit=1)[0]
    if not is_public_ip(cleaned):
        raise UnsafeURLError()
    return cleaned


def validate_public_url(url: str) -> str:
    """Проверить URL и DNS-адреса до выполнения HTTP-запроса."""
    normalized, hostname, _port = parse_public_url(url)
    ensure_public_hostname(hostname)
    return normalized
