"""Эндпоинт проверки работоспособности сервера."""

from __future__ import annotations

from fastapi import APIRouter

from core.config import APP_NAME, APP_VERSION

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Вернуть статус сервера без обращения к нейросети."""
    return {
        "status": "ok",
        "name": APP_NAME,
        "version": APP_VERSION,
    }
