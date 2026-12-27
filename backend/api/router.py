"""Корневой роутер API и точка подключения будущих маршрутов."""

from __future__ import annotations

from fastapi import APIRouter

from api.analyze import router as analyze_router
from api.health import router as health_router
from core.config import API_PREFIX

api_router = APIRouter(prefix=API_PREFIX)
api_router.include_router(health_router)
api_router.include_router(analyze_router)
