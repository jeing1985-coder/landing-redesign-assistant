"""Безопасное логирование backend без вывода секретов."""

from __future__ import annotations

import logging
import re

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(API_KEY\s*[=:]\s*)\S+", re.IGNORECASE),
    re.compile(r"(Bearer\s+)\S+", re.IGNORECASE),
)


class SecretFilter(logging.Filter):
    """Маскировать ключи и токены в сообщениях лога."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = message
        for pattern in SECRET_PATTERNS:
            redacted = pattern.sub(self._replace_secret, redacted)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True

    @staticmethod
    def _replace_secret(match: re.Match[str]) -> str:
        if match.lastindex:
            return f"{match.group(1)}***"
        value = match.group(0)
        if len(value) <= 8:
            return "***"
        return f"{value[:3]}...{value[-2:]}"


def configure_logging() -> None:
    """Включить единый формат логов для приложения."""
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )

    secret_filter = SecretFilter()
    for handler in root_logger.handlers:
        if not any(isinstance(item, SecretFilter) for item in handler.filters):
            handler.addFilter(secret_filter)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
