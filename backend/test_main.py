"""Тесты FastAPI backend без обращения к платной нейросети."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from core.config import APP_NAME, APP_VERSION
from main import app


class BackendApiTests(unittest.TestCase):
    """Проверки health-эндпоинта, документации и обработки ошибок."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_returns_app_info_without_llm(self) -> None:
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "ok",
                "name": APP_NAME,
                "version": APP_VERSION,
            },
        )

    def test_docs_are_available(self) -> None:
        response = self.client.get("/docs")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Swagger UI", response.text)
        self.assertIn(APP_NAME, response.text)

    def test_openapi_contains_health_endpoint(self) -> None:
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["info"]["title"], APP_NAME)
        self.assertEqual(payload["info"]["version"], APP_VERSION)
        self.assertIn("/api/health", payload["paths"])

    def test_unknown_route_returns_safe_error(self) -> None:
        response = self.client.get("/api/unknown")

        self.assertEqual(response.status_code, 404)
        payload = response.json()
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["code"], 404)
        self.assertNotIn("API_KEY", response.text)
        self.assertNotIn("sk-", response.text)

    def test_no_public_llm_proxy_endpoints(self) -> None:
        openapi = self.client.get("/openapi.json").json()
        paths = set(openapi["paths"])

        self.assertEqual(paths, {"/api/health", "/api/analyze-site"})
        self.assertNotIn("/api/chat", paths)
        self.assertNotIn("/api/completions", paths)

    def test_analyze_site_rejects_localhost_without_llm(self) -> None:
        response = self.client.post(
            "/api/analyze-site",
            json={"url": "http://127.0.0.1/admin"},
        )

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["status"], "error")
        self.assertNotIn("API_KEY", response.text)
        self.assertNotIn("sk-", response.text)


if __name__ == "__main__":
    unittest.main()
