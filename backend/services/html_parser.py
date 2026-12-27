"""Извлечение полезного содержания лендинга из HTML."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup

TECHNICAL_TAGS = (
    "script",
    "style",
    "noscript",
    "svg",
    "iframe",
    "template",
    "canvas",
    "link",
    "meta",
)
CTA_PATTERN = re.compile(
    r"(купить|заказать|записаться|оставить заявку|связаться|"
    r"попробовать|скачать|подписаться|начать|получить|"
    r"buy|order|sign up|subscribe|get started|contact|download)",
    re.IGNORECASE,
)
WHITESPACE_PATTERN = re.compile(r"\s+")
MAX_LINKS = 40
MAX_CTAS = 20
MAX_HEADINGS = 30


@dataclass
class PageContent:
    """Структурированное содержание страницы для анализа."""

    url: str
    title: str = ""
    meta_description: str = ""
    headings: dict[str, list[str]] = field(
        default_factory=lambda: {"h1": [], "h2": [], "h3": []}
    )
    text: str = ""
    links: list[dict[str, str]] = field(default_factory=list)
    ctas: list[str] = field(default_factory=list)

    def has_useful_content(self) -> bool:
        """Проверить, что со страницы удалось извлечь смысл."""
        heading_count = sum(len(items) for items in self.headings.values())
        return bool(
            self.title
            or self.meta_description
            or heading_count
            or self.text
            or self.ctas
        )

    def to_prompt_block(self, max_chars: int) -> str:
        """Собрать текстовый блок для передачи модели."""
        lines = [
            f"URL: {self.url}",
            f"Заголовок страницы: {self.title or 'не указан'}",
            f"Метаописание: {self.meta_description or 'не указано'}",
            "H1: " + ("; ".join(self.headings["h1"]) or "нет"),
            "H2: " + ("; ".join(self.headings["h2"]) or "нет"),
            "H3: " + ("; ".join(self.headings["h3"]) or "нет"),
            "Призывы к действию: " + ("; ".join(self.ctas) or "не найдены"),
            "Ссылки:",
        ]
        if self.links:
            for link in self.links:
                lines.append(f"- {link['text']} -> {link['href']}")
        else:
            lines.append("- нет")
        lines.append("Текст страницы:")
        lines.append(self.text or "нет")
        block = "\n".join(lines)
        if len(block) > max_chars:
            return block[:max_chars].rstrip() + "\n[текст обрезан]"
        return block


def _clean_text(value: str) -> str:
    return WHITESPACE_PATTERN.sub(" ", value).strip()


def parse_html(html: str, base_url: str) -> PageContent:
    """Удалить технический мусор и извлечь содержание страницы."""
    soup = BeautifulSoup(html, "html.parser")

    title = (
        _clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""
    )
    meta_description = ""
    description_tag = soup.find(
        "meta",
        attrs={"name": re.compile("^description$", re.I)},
    )
    if description_tag and description_tag.get("content"):
        meta_description = _clean_text(str(description_tag["content"]))

    for tag_name in TECHNICAL_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    headings: dict[str, list[str]] = {"h1": [], "h2": [], "h3": []}
    for level in headings:
        for tag in soup.find_all(level):
            text = _clean_text(tag.get_text(" ", strip=True))
            if text and text not in headings[level]:
                headings[level].append(text)
            if len(headings[level]) >= MAX_HEADINGS:
                break

    links: list[dict[str, str]] = []
    ctas: list[str] = []
    for tag in soup.find_all(["a", "button"]):
        text = _clean_text(tag.get_text(" ", strip=True))
        href = ""
        if tag.name == "a" and tag.get("href"):
            href = urljoin(base_url, str(tag["href"]))
        if tag.name == "a" and (text or href) and len(links) < MAX_LINKS:
            links.append({"text": text or href, "href": href})
        looks_like_cta = bool(text and CTA_PATTERN.search(text))
        class_value: str | list[str] = tag.get("class") or []
        if isinstance(class_value, str):
            class_names = class_value
        else:
            class_names = " ".join(str(item) for item in class_value)
        is_button = tag.name == "button" or (
            tag.name == "a" and "button" in class_names.lower()
        )
        if text and (looks_like_cta or is_button) and text not in ctas:
            if len(ctas) < MAX_CTAS:
                ctas.append(text)

    for tag in soup.find_all("input"):
        input_type = str(tag.get("type", "")).lower()
        value = _clean_text(str(tag.get("value", "")))
        if input_type in {"submit", "button"} and value and value not in ctas:
            if len(ctas) < MAX_CTAS:
                ctas.append(value)

    body = soup.body or soup
    text = _clean_text(body.get_text(" ", strip=True))
    return PageContent(
        url=base_url,
        title=title,
        meta_description=meta_description,
        headings=headings,
        text=text,
        links=links,
        ctas=ctas,
    )
