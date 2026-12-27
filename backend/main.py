"""FastAPI-приложение «ИИ-аудитор сайтов — Алхимия Кода»."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.router import api_router
from core.config import APP_NAME, APP_VERSION
from core.errors import register_exception_handlers
from core.logging import configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Подготовить приложение к работе и корректно завершить его."""
    configure_logging()
    logger.info("Запуск приложения %s версии %s", APP_NAME, APP_VERSION)
    yield
    logger.info("Остановка приложения %s", APP_NAME)


def create_app() -> FastAPI:
    """Собрать FastAPI-приложение, роутеры и обработчики ошибок."""
    configure_logging()
    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Backend учебного проекта: проверка работоспособности сервера "
            "и подготовка к анализу лендингов."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    register_exception_handlers(application)
    application.include_router(api_router)
    return application


app = create_app()
