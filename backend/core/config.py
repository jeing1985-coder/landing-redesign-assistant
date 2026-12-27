"""Настройки FastAPI-приложения."""

from __future__ import annotations

APP_NAME = "ИИ-аудитор сайтов — Алхимия Кода"
APP_VERSION = "0.1.0"
API_PREFIX = "/api"

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8010
FRONTEND_HOST = "127.0.0.1"
FRONTEND_PORT = 3010

BACKEND_URL = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
FRONTEND_URL = f"http://{FRONTEND_HOST}:{FRONTEND_PORT}"
HEALTH_URL = f"{BACKEND_URL}/api/health"
DOCS_URL = f"{BACKEND_URL}/docs"
