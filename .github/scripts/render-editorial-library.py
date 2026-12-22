#!/usr/bin/env python3
"""Render Portuguese newsletter highlights from the validated editorial catalogs.

This presentation step does not change import identifiers or publication events.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from editorial_catalog import article_language

ROOT = Path(__file__).resolve().parents[2]
SOURCES = (
    ("linkedin", "LinkedIn", "assets/data/newsletter-articles.json"),
    ("devto", "DEV Community", "assets/data/devto-articles.json"),
    ("hashnode", "Hashnode", "assets/data/hashnode-articles.json"),
)
MONTHS = {
    "pt-BR": ("jan.", "fev.", "mar.", "abr.", "mai.", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "es-419": ("ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic."),
}
LABELS = {
    "pt-BR": ("Data não informada", "Ler artigo ↗"),
    "en": ("Date unavailable", "Read article ↗"),
    "es-419": ("Fecha no disponible", "Leer artículo ↗"),
}


def valid_url(value: object, source: str) -> str:
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return ""
    expected = {"linkedin": "www.linkedin.com", "devto": "dev.to", "hashnode": "rodri-oliveira-dev.hashnode.dev"}[source]
    if (parts.scheme != "https" or host != expected or parts.username or parts.password
            or port not in (None, 443) or not parts.path.startswith("/")):
        return ""
    if source == "linkedin" and not parts.path.startswith("/pulse/"):
        return ""
    if source == "devto" and not parts.path.startswith("/rodri-oliveira-dev/"):
        return ""
    if source == "hashnode" and parts.path in ("/", "/rss.xml"):
        return ""
    return raw


def publication_date(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None
            else parsed.astimezone(timezone.utc))


def load_publications(root: Path = ROOT) -> list[dict]:
    publications = []
    seen = set()
    for source, platform, catalog in SOURCES:
        raw = json.loads((root / catalog).read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError(f"Expected a list in {catalog}")
        for item in raw:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = valid_url(item.get("finalUrl"), source) or valid_url(item.get("url"), source)
            language = article_language(item.get("language"))
            if not title or not url or url in seen or language == "und":
                continue
            seen.add(url)  # Exact canonical destination only; cross-platform editions remain distinct.
            publications.append({"title": title, "url": url, "description": str(item.get("description") or "").strip(),
                                 "published": publication_date(item.get("publishedAt")), "platform": platform,
                                 "language": language, "source": source})
    # Unknown dates last; a URL is a stable tie-breaker. No import/update timestamp is used.
    publications.sort(key=lambda item: item["url"])
    publications.sort(key=lambda item: item["published"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return publications


def date_label(value: datetime | None, locale: str) -> str:
    if value is None:
        return LABELS[locale][0]
    return f"{value.day} {MONTHS[locale][value.month - 1]} {value.year}" if locale != "en" else f"{MONTHS[locale][value.month - 1]} {value.day}, {value.year}"


def display_summary(value: str) -> str:
    # Imported excerpts may end halfway through a word before the ellipsis.
    return re.sub(r"\s+\S+…$", "…", value)


def render_card(item: dict, locale: str, heading: str = "h2") -> str:
    title = html.escape(item["title"], quote=False)
    url = html.escape(item["url"], quote=True)
    summary = html.escape(display_summary(item["description"]), quote=False)
    date = item["published"]
    date_markup = (f'<time datetime="{date.date().isoformat()}">{date_label(date, locale)}</time>'
                   if date else f'<span>{LABELS[locale][0]}</span>')
    return (f'<article class="editorial-entry" lang="{locale}">'
            f'<p class="editorial-meta"><span>{item["platform"]}</span> · {date_markup}</p>'
            f'<{heading} lang="{item["language"]}">{title}</{heading}>'
            + (f'<p lang="{item["language"]}">{summary}</p>' if summary else "")
            + f'<a class="text-link" href="{url}" target="_blank" rel="noreferrer">{LABELS[locale][1]}'
            + f'<span class="visually-hidden" lang="{item["language"]}">: {title}</span></a></article>')


def replace_block(path: Path, marker: str, rendered: str) -> None:
    source = path.read_text(encoding="utf-8")
    start, end = f"<!-- {marker}:START -->", f"<!-- {marker}:END -->"
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError(f"Missing or duplicate {marker} markers in {path}")
    updated = re.sub(re.escape(start) + r"[\s\S]*?" + re.escape(end),
                     lambda _: f"{start}\n{rendered}\n{end}", source, count=1)
    if updated != source:
        path.write_text(updated, encoding="utf-8")


def newsletter_highlights(publications: list[dict]) -> str:
    selected = [item for item in publications if item["source"] == "linkedin" and item["language"] == "pt-BR"][:4]
    return "\n".join(render_card(item, "pt-BR", "h3") for item in selected)



def main() -> None:
    publications = load_publications()
    replace_block(ROOT / "index.html", "NEWSLETTER_ARTICLES", newsletter_highlights(publications))
    print(f"Rendered {len(publications)} distinct publication URLs for newsletter highlights.")


if __name__ == "__main__":
    main()
