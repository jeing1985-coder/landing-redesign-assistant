"""Тесты модуля подключения к модели с имитацией ответов API."""

from __future__ import annotations

import json
import logging
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from openai import APIConnectionError, APITimeoutError

from openai_module import LLMClient, LLMConfigError, LLMResponseError


def _make_response(content: str) -> SimpleNamespace:
    """Собрать упрощённый объект ответа Chat Completions."""
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


class LLMClientTests(unittest.TestCase):
    """Проверки LLMClient без реальных платных запросов."""

    def setUp(self) -> None:
        self.mock_openai = MagicMock()
        self.client = LLMClient(
            api_key="sk-test-secret-key-12345",
            base_url="https://api.proxyapi.ru/v1",
            model="openai/gpt-5.4-mini",
            client=self.mock_openai,
        )

    def test_chat_returns_text(self) -> None:
        self.mock_openai.chat.completions.create.return_value = _make_response(
            "Привет"
        )

        result = self.client.chat("Скажи привет")

        self.assertEqual(result, "Привет")
        kwargs = self.mock_openai.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "openai/gpt-5.4-mini")
        self.assertEqual(
            kwargs["messages"],
            [{"role": "user", "content": "Скажи привет"}],
        )
        self.assertNotIn("response_format", kwargs)
        self.assertNotIn("temperature", kwargs)
        self.assertNotIn("max_tokens", kwargs)

    def test_chat_maps_token_limit_for_gpt5(self) -> None:
        self.mock_openai.chat.completions.create.return_value = _make_response(
            "Привет"
        )

        self.client.chat("Скажи привет", max_tokens=120)

        kwargs = self.mock_openai.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["max_completion_tokens"], 120)
        self.assertNotIn("max_tokens", kwargs)
        self.assertNotIn("temperature", kwargs)

    def test_chat_with_system_sends_both_roles(self) -> None:
        self.mock_openai.chat.completions.create.return_value = _make_response(
            "Краткий ответ"
        )

        result = self.client.chat_with_system(
            "Отвечай коротко.",
            "Что такое лендинг?",
        )

        self.assertEqual(result, "Краткий ответ")
        messages = self.mock_openai.chat.completions.create.call_args.kwargs[
            "messages"
        ]
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")

    def test_chat_json_parses_object(self) -> None:
        payload = {"score": 8, "notes": ["ясный оффер"]}
        self.mock_openai.chat.completions.create.return_value = _make_response(
            json.dumps(payload, ensure_ascii=False)
        )

        result = self.client.chat_json("Верни JSON")

        self.assertEqual(result, payload)
        kwargs = self.mock_openai.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["response_format"], {"type": "json_object"})
        self.assertNotIn("temperature", kwargs)
        self.assertNotIn("max_tokens", kwargs)

    def test_chat_json_rejects_invalid_json(self) -> None:
        self.mock_openai.chat.completions.create.return_value = _make_response(
            "это не json"
        )

        with self.assertRaises(LLMResponseError):
            self.client.chat_json("Верни JSON")

    def test_retries_temporary_network_error(self) -> None:
        request = MagicMock()
        self.mock_openai.chat.completions.create.side_effect = [
            APIConnectionError(request=request),
            APITimeoutError(request=request),
            _make_response("Успех после повторов"),
        ]

        with patch("tenacity.nap.time.sleep", return_value=None):
            result = self.client.chat("Повтори запрос")

        self.assertEqual(result, "Успех после повторов")
        self.assertEqual(
            self.mock_openai.chat.completions.create.call_count,
            3,
        )

    def test_stops_after_three_failed_attempts(self) -> None:
        request = MagicMock()
        self.mock_openai.chat.completions.create.side_effect = (
            APIConnectionError(request=request)
        )

        with patch("tenacity.nap.time.sleep", return_value=None):
            with self.assertRaises(APIConnectionError):
                self.client.chat("Сеть недоступна")

        self.assertEqual(
            self.mock_openai.chat.completions.create.call_count,
            3,
        )

    def test_logs_do_not_contain_api_key(self) -> None:
        secret = "sk-test-secret-key-12345"
        mock_openai = MagicMock()
        mock_openai.chat.completions.create.return_value = _make_response("ok")

        with self.assertLogs("openai_module", level=logging.INFO) as captured:
            client = LLMClient(
                api_key=secret,
                base_url="https://api.proxyapi.ru/v1",
                model="openai/gpt-5.4-mini",
                client=mock_openai,
            )
            client.chat("Проверка логов")

        joined = "\n".join(captured.output)
        self.assertNotIn(secret, joined)
        self.assertIn("sk-...45", joined)

    def test_missing_settings_raise_config_error(self) -> None:
        with patch.dict(
            "os.environ",
            {"API_KEY": "", "BASE_URL": "", "MODEL": ""},
            clear=False,
        ):
            with patch("openai_module.load_dotenv"):
                with self.assertRaises(LLMConfigError):
                    LLMClient()


if __name__ == "__main__":
    unittest.main()
