"""Language and cumulative catalog contracts shared by editorial importers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable


LANGUAGES = {"pt-BR", "en", "es-419"}


def article_language(value: object) -> str:
    """Normalize explicit source metadata; unknown languages stay unclassified."""
    if not isinstance(value, str):
        return "und"
    code = value.strip().lower().replace("_", "-")
    primary = code.split("-", 1)[0]
    return {"pt": "pt-BR", "en": "en", "es": "es-419"}.get(primary, "und")


def published_utc(value: object) -> datetime:
    if not isinstance(value, str) or not value.strip():
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        instant = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)
    return instant.replace(tzinfo=timezone.utc) if instant.tzinfo is None else instant.astimezone(timezone.utc)


def without_repeated_title(description: str, title: str) -> str:
    """Drop a source preview's duplicated title when it starts the summary."""
    summary = description.strip()
    heading = title.strip()
    if heading and summary[:len(heading)].casefold() == heading.casefold():
        tail = summary[len(heading):]
        if not tail or tail[0].isspace() or tail[0] in ":—–-":
            return tail.lstrip(" :—–-\t\r\n")
    return summary


def merge_articles(existing: list[dict], incoming: list[dict], identity: Callable[[dict], str]) -> list[dict]:
    """Upsert a fetched window without deleting historical entries absent from it."""
    by_id: dict[str, dict] = {}
    for article in existing:
        if not isinstance(article, dict):
            continue
        key = identity(article)
        if key:
            by_id[key] = dict(article)
    for article in incoming:
        if not isinstance(article, dict):
            continue
        key = identity(article)
        if not key:
            continue
        previous = by_id.get(key, {})
        merged = dict(previous)
        for field, value in article.items():
            if field == "language":
                normalized = article_language(value)
                if normalized != "und" or "language" not in previous:
                    merged[field] = normalized
            elif value is not None and value != "" and value != []:
                merged[field] = value
        merged["language"] = article_language(merged.get("language"))
        by_id[key] = merged
    articles = list(by_id.values())
    articles.sort(key=lambda item: identity(item))
    articles.sort(key=lambda item: published_utc(item.get("publishedAt")), reverse=True)
    return articles
