"""Понятные ошибки анализа сайта без раскрытия внутренних деталей."""

from __future__ import annotations


class SiteAnalysisError(Exception):
    """Базовая ошибка анализа страницы."""

    status_code = 400
    public_message = "Не удалось выполнить анализ сайта."

    def __init__(self, message: str | None = None) -> None:
        self.public_message = message or self.public_message
        super().__init__(self.public_message)


class InvalidURLError(SiteAnalysisError):
    """URL имеет неверный формат."""

    status_code = 400
    public_message = "Укажите корректный публичный HTTP или HTTPS адрес."


class UnsafeURLError(SiteAnalysisError):
    """URL ведёт на закрытый или служебный адрес."""

    status_code = 400
    public_message = (
        "Разрешены только публичные HTTP/HTTPS-адреса. "
        "Локальные, частные и служебные адреса запрещены."
    )


class PageTimeoutError(SiteAnalysisError):
    """Сайт не ответил за отведённое время."""

    status_code = 504
    public_message = "Сайт не ответил вовремя. Попробуйте другой адрес."


class PageUnavailableError(SiteAnalysisError):
    """Страницу не удалось загрузить."""

    status_code = 502
    public_message = "Не удалось загрузить страницу по указанному адресу."


class EmptyContentError(SiteAnalysisError):
    """На странице нет полезного содержания."""

    status_code = 422
    public_message = "На странице не найдено полезное содержание для анализа."


class ModelAPIError(SiteAnalysisError):
    """Ошибка обращения к модели."""

    status_code = 502
    public_message = (
        "Не удалось получить рекомендации модели. Попробуйте позже."
    )


class ModelFormatError(SiteAnalysisError):
    """Модель вернула ответ в неверном формате."""

    status_code = 502
    public_message = (
        "Модель вернула ответ в неверном формате. "
        "Ожидался список ровно из пяти рекомендаций."
    )
