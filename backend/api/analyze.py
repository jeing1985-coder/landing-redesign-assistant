"""Эндпоинт анализа лендинга."""

from __future__ import annotations

from fastapi import APIRouter

from api.schemas import AnalyzeSiteRequest, AnalyzeSiteResponse
from services.site_analysis import SiteAnalysisService

router = APIRouter(tags=["analysis"])


@router.post("/analyze-site", response_model=AnalyzeSiteResponse)
def analyze_site(payload: AnalyzeSiteRequest) -> AnalyzeSiteResponse:
    """Принять URL страницы и вернуть пять рекомендаций по улучшению."""
    result = SiteAnalysisService().analyze(payload.url)
    return AnalyzeSiteResponse.model_validate(result)
