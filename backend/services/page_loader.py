"""Безопасная загрузка HTML публичной страницы."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urljoin

import requests
from requests import Response
from requests.exceptions import ConnectionError, Timeout

from services.errors import (
    InvalidURLError,
    PageTimeoutError,
    PageUnavailableError,
    UnsafeURLError,
)
from services.url_safety import (
    ensure_public_peer_ip,
    parse_public_url,
    validate_public_url,
)

logger = logging.getLogger(__name__)

MAX_PAGE_BYTES = 1_500_000
MAX_REDIRECTS = 5
CONNECT_TIMEOUT_SECONDS = 5
READ_TIMEOUT_SECONDS = 10
ALLOWED_CONTENT_TYPES = (
    "text/html",
    "application/xhtml+xml",
    "application/xml",
    "text/plain",
)
USER_AGENT = "AlchemyCodeSiteAuditor/0.1"


def get_peer_ip(response: Response) -> str | None:
    """Получить фактический IP-адрес соединения."""
    mocked_peer = getattr(response, "peer_ip", None)
    if isinstance(mocked_peer, str) and mocked_peer:
        return mocked_peer

    raw = getattr(response, "raw", None)
    candidates: list[Any] = [
        getattr(raw, "_connection", None),
        getattr(raw, "connection", None),
        getattr(getattr(raw, "_fp", None), "fp", None),
    ]
    for candidate in candidates:
        sock = getattr(candidate, "sock", None) or getattr(
            candidate,
            "_sock",
            None,
        )
        if sock is None:
            continue
        try:
            peer = sock.getpeername()
        except OSError:
            continue
        if peer:
            return str(peer[0])
    return None


def _read_limited_html(response: Response) -> str:
    """Прочитать тело ответа с ограничением размера."""
    content_type = response.headers.get("Content-Type", "").lower()
    if content_type and not any(
        allowed in content_type for allowed in ALLOWED_CONTENT_TYPES
    ):
        raise PageUnavailableError(
            "По адресу получен ответ, который не является HTML."
        )

    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_content(chunk_size=8192):
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_PAGE_BYTES:
            raise PageUnavailableError("Страница слишком большая для анализа.")
        chunks.append(chunk)

    raw_body = b"".join(chunks)
    if not raw_body.strip():
        raise PageUnavailableError("Сайт вернул пустой ответ.")

    encoding = response.encoding or response.apparent_encoding or "utf-8"
    return raw_body.decode(encoding, errors="replace")


def fetch_page(
    url: str,
    session: requests.Session | None = None,
) -> tuple[str, str]:
    """Загрузить HTML публичной страницы с проверкой редиректов и IP."""
    current_url = validate_public_url(url)
    owns_session = session is None
    http = session or requests.Session()
    http.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html"})

    try:
        for _ in range(MAX_REDIRECTS + 1):
            parse_public_url(current_url)
            validate_public_url(current_url)
            try:
                response = http.get(
                    current_url,
                    timeout=(CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS),
                    allow_redirects=False,
                    stream=True,
                )
            except Timeout as exc:
                raise PageTimeoutError() from exc
            except ConnectionError as exc:
                raise PageUnavailableError() from exc
            except requests.RequestException as exc:
                raise PageUnavailableError() from exc

            try:
                ensure_public_peer_ip(get_peer_ip(response))
                if response.is_redirect or response.status_code in {
                    301,
                    302,
                    303,
                    307,
                    308,
                }:
                    location = response.headers.get("Location")
                    if not location:
                        raise PageUnavailableError(
                            "Сайт вернул перенаправление без нового адреса."
                        )
                    next_url = urljoin(current_url, location)
                    try:
                        current_url = validate_public_url(next_url)
                    except (InvalidURLError, UnsafeURLError) as exc:
                        raise UnsafeURLError(
                            "Сайт перенаправил на небезопасный адрес."
                        ) from exc
                    continue

                if response.status_code >= 400:
                    raise PageUnavailableError(
                        "Сайт вернул ошибку при загрузке страницы."
                    )

                html = _read_limited_html(response)
                logger.info("Страница загружена: bytes<=%s", MAX_PAGE_BYTES)
                return current_url, html
            finally:
                response.close()

        raise PageUnavailableError("Слишком много перенаправлений.")
    finally:
        if owns_session:
            http.close()
