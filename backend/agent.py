"""Автономный агент анализа лендинга."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from services.errors import SiteAnalysisError
from services.site_analysis import SiteAnalysisService


def run(url: str) -> dict[str, Any]:
    """Проанализировать публичную страницу и вернуть рекомендации."""
    service = SiteAnalysisService()
    return service.analyze(url)


def main(argv: list[str] | None = None) -> int:
    """Запустить агента из командной строки."""
    parser = argparse.ArgumentParser(
        description="ИИ-аудитор сайтов: пять рекомендаций по лендингу.",
    )
    parser.add_argument("url", help="Публичный HTTP/HTTPS адрес страницы")
    args = parser.parse_args(argv)

    try:
        result = run(args.url)
    except SiteAnalysisError as exc:
        print(exc.public_message, file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
