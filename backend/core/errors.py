"""Централизованная обработка ошибок FastAPI."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from openai_module import LLMConfigError, LLMResponseError
from services.errors import SiteAnalysisError

logger = logging.getLogger(__name__)


def _error_payload(
    *,
    status_code: int,
    message: str,
    details: Any | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": "error",
        "code": status_code,
        "message": message,
    }
    if details is not None:
        payload["details"] = details
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Подключить единые обработчики ошибок приложения."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        logger.warning(
            "HTTP-ошибка %s для %s %s",
            exc.status_code,
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                status_code=exc.status_code,
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        logger.warning(
            "Ошибка валидации для %s %s",
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                status_code=422,
                message="Некорректные данные запроса.",
                details=exc.errors(),
            ),
        )

    @app.exception_handler(LLMConfigError)
    async def llm_config_exception_handler(
        request: Request,
        exc: LLMConfigError,
    ) -> JSONResponse:
        logger.error("Ошибка настроек модели: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                status_code=500,
                message="Сервис модели настроен неполностью.",
            ),
        )

    @app.exception_handler(SiteAnalysisError)
    async def site_analysis_exception_handler(
        request: Request,
        exc: SiteAnalysisError,
    ) -> JSONResponse:
        logger.warning(
            "Ошибка анализа сайта для %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                status_code=exc.status_code,
                message=exc.public_message,
            ),
        )

    @app.exception_handler(LLMResponseError)
    async def llm_response_exception_handler(
        request: Request,
        exc: LLMResponseError,
    ) -> JSONResponse:
        logger.error("Ошибка ответа модели: %s", type(exc).__name__)
        return JSONResponse(
            status_code=502,
            content=_error_payload(
                status_code=502,
                message="Модель вернула некорректный ответ.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception(
            "Необработанная ошибка для %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                status_code=500,
                message="Внутренняя ошибка сервера.",
            ),
        )
