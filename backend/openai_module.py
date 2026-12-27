"""Клиент языковой модели через ProxyAPI (OpenAI-совместимый API)."""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TIMEOUT_SECONDS = 60.0
RETRYABLE_STATUS_CODES = frozenset({408, 409, 429, 500, 502, 503, 504})

logger = logging.getLogger(__name__)


class LLMConfigError(ValueError):
    """Ошибка настроек подключения к модели."""


class LLMResponseError(ValueError):
    """Ошибка разбора или содержимого ответа модели."""


def _load_settings() -> tuple[str, str, str]:
    """Загрузить API_KEY, BASE_URL и MODEL из окружения и .env."""
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(Path(__file__).resolve().parent / ".env")

    api_key = os.getenv("API_KEY", "").strip()
    base_url = os.getenv("BASE_URL", "").strip()
    model = os.getenv("MODEL", "").strip()

    missing = [
        name
        for name, value in (
            ("API_KEY", api_key),
            ("BASE_URL", base_url),
            ("MODEL", model),
        )
        if not value
    ]
    if missing:
        raise LLMConfigError(
            "Не заданы переменные окружения: " + ", ".join(missing)
        )

    return api_key, base_url, model


def _mask_secret(value: str) -> str:
    """Вернуть безопасное представление секрета для логов."""
    if not value:
        return "<empty>"
    if len(value) <= 8:
        return "***"
    return f"{value[:3]}...{value[-2:]}"


def _is_retryable_error(exc: BaseException) -> bool:
    """Определить временную сетевую или серверную ошибку."""
    if isinstance(exc, (APIConnectionError, APITimeoutError, RateLimitError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code in RETRYABLE_STATUS_CODES
    return False


def _model_basename(model: str) -> str:
    """Вернуть имя модели без префикса вендора."""
    return model.split("/")[-1].strip().lower()


def _is_gpt5_family(model: str) -> bool:
    """Проверить, что модель относится к линейке GPT-5."""
    return _model_basename(model).startswith("gpt-5")


def _extract_text(response: Any) -> str:
    """Достать текст ответа из объекта Chat Completions."""
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise LLMResponseError("Модель вернула ответ без текста.") from exc

    if content is None or not str(content).strip():
        raise LLMResponseError("Модель вернула пустой ответ.")
    return str(content).strip()


class LLMClient:
    """Клиент для текстовых и JSON-запросов к языковой модели."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        client: OpenAI | None = None,
    ) -> None:
        env_key, env_url, env_model = (None, None, None)
        if api_key is None or base_url is None or model is None:
            env_key, env_url, env_model = _load_settings()

        self.api_key = (api_key or env_key or "").strip()
        self.base_url = (base_url or env_url or "").strip()
        self.model = (model or env_model or "").strip()
        self.timeout = timeout

        if not self.api_key or not self.base_url or not self.model:
            raise LLMConfigError(
                "Для LLMClient нужны API_KEY, BASE_URL и MODEL."
            )

        self._client = client or OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout,
        )
        logger.info(
            "LLMClient готов: base_url=%s model=%s api_key=%s",
            self.base_url,
            self.model,
            _mask_secret(self.api_key),
        )

    def chat(
        self,
        prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
    ) -> str:
        """Отправить обычный текстовый запрос и вернуть ответ модели."""
        messages = [{"role": "user", "content": prompt}]
        return self._complete(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
        )

    def chat_with_system(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
    ) -> str:
        """Отправить запрос с системным промптом и вернуть текст ответа."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return self._complete(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
        )

    def chat_json(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
    ) -> dict[str, Any]:
        """Получить структурированный JSON-ответ и разобрать его в словарь."""
        messages: list[dict[str, str]] = []
        json_instruction = (
            "Ответь строго валидным JSON-объектом без пояснений и markdown."
        )
        if system_prompt:
            messages.append(
                {
                    "role": "system",
                    "content": f"{system_prompt}\n{json_instruction}",
                }
            )
        else:
            messages.append({"role": "system", "content": json_instruction})
        messages.append({"role": "user", "content": prompt})

        raw_text = self._complete(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            response_format={"type": "json_object"},
        )
        return self._parse_json(raw_text)

    def _complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None,
        max_tokens: int | None,
        max_completion_tokens: int | None = None,
        response_format: dict[str, str] | None = None,
    ) -> str:
        """Выполнить запрос Chat Completions и вернуть текст ответа."""
        logger.info(
            "Запрос к модели %s: сообщений=%s json=%s",
            self.model,
            len(messages),
            response_format is not None,
        )
        response = self._create_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            response_format=response_format,
        )
        text = _extract_text(response)
        logger.info("Ответ модели получен: символов=%s", len(text))
        return text

    @retry(
        retry=retry_if_exception(_is_retryable_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _create_completion(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float | None,
        max_tokens: int | None,
        max_completion_tokens: int | None,
        response_format: dict[str, str] | None,
    ) -> Any:
        """Вызвать API с повторными попытками при временных ошибках."""
        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        token_limit = max_completion_tokens
        if token_limit is None:
            token_limit = max_tokens

        if _is_gpt5_family(self.model):
            if token_limit is not None:
                request_kwargs["max_completion_tokens"] = token_limit
        else:
            if temperature is not None:
                request_kwargs["temperature"] = temperature
            if token_limit is not None:
                request_kwargs["max_tokens"] = token_limit

        if response_format is not None:
            request_kwargs["response_format"] = response_format

        try:
            return self._client.chat.completions.create(**request_kwargs)
        except Exception as exc:
            if _is_retryable_error(exc):
                logger.warning(
                    "Временная ошибка запроса к модели: %s",
                    type(exc).__name__,
                )
            else:
                logger.error(
                    "Ошибка запроса к модели: %s",
                    type(exc).__name__,
                )
            raise

    @staticmethod
    def _parse_json(raw_text: str) -> dict[str, Any]:
        """Разобрать JSON-объект из текста ответа модели."""
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = [
                line
                for line in cleaned.splitlines()
                if not line.strip().startswith("```")
            ]
            cleaned = "\n".join(lines).strip()

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMResponseError(
                "Модель вернула ответ, который не является JSON."
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMResponseError("Ожидался JSON-объект в ответе модели.")
        return parsed


def _configure_logging() -> None:
    """Включить безопасное логирование для тестового запуска."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def run_self_check() -> int:
    """Проверить настройки модуля без обращения к платному API."""
    _configure_logging()
    print("Проверка модуля openai_module.py")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Корень проекта: {PROJECT_ROOT}")

    env_path = PROJECT_ROOT / ".env"
    print(f"Файл .env: {'найден' if env_path.exists() else 'не найден'}")

    try:
        api_key, base_url, model = _load_settings()
    except LLMConfigError as exc:
        print(f"Настройки: {exc}")
        print(
            "Скопируйте .env.example в .env и укажите ключ ProxyAPI. "
            "Платный запрос не выполнялся."
        )
        return 0

    print(f"BASE_URL: {base_url}")
    print(f"MODEL: {model}")
    print(f"API_KEY: {_mask_secret(api_key)}")
    print("Клиент можно создать. Реальный запрос к API не выполнялся.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_self_check())
