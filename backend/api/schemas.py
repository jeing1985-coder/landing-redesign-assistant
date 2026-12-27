"""Типизированные модели запроса и ответа анализа сайта."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AnalyzeSiteRequest(BaseModel):
    """Запрос на анализ публичной страницы."""

    url: str = Field(
        ...,
        min_length=1,
        max_length=2048,
        description="Публичный HTTP/HTTPS адрес лендинга",
        examples=["https://example.com"],
    )


class AnalyzeSiteResponse(BaseModel):
    """Успешный ответ с пятью рекомендациями."""

    status: str
    url: str
    page_title: str
    recommendations: list[str] = Field(..., min_length=5, max_length=5)
