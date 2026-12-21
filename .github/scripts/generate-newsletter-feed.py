#!/usr/bin/env python3
"""Generate the public RSS 2.0 feed for the Café com código newsletter."""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from editorial_catalog import article_language
from rss_feed import DC, ORIGIN, create_feed, rss_date, serialize_feed, synchronize_feed

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = Path("assets/data/newsletter-articles.json")
FEED_PATH = Path("newsletter/feed.xml")

FEED_URL = ORIGIN + "/newsletter/feed.xml"
NEWSLETTER_URL = (
    "https://www.linkedin.com/newsletters/"
    "caf%C3%A9-com-c%C3%B3digo-6880618748047314945/"
)
# The LinkedIn newsletter and its imported editions are published under this byline.
AUTHOR = "Rodrigo de Oliveira"

def article_url(article: dict) -> str:
    return (article.get("finalUrl") or article.get("url") or "").strip()


def load_articles(root: Path) -> list[dict]:
    data_path = root / DATA_PATH
    if not data_path.is_file():
        raise SystemExit(f"Arquivo não encontrado: {data_path}")

    raw = json.loads(data_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("newsletter-articles.json deve conter uma lista.")

    valid: list[dict] = []
    for article in raw:
        if not isinstance(article, dict):
            continue

        title = str(article.get("title") or "").strip()
        published_at = str(article.get("publishedAt") or "").strip()
        url = article_url(article)

        if not title or not published_at or not url:
            continue
        if article_language(article.get("language")) != "pt-BR":
            continue

        try:
            date.fromisoformat(published_at)
        except ValueError:
            continue

        valid.append(article)

    valid.sort(
        key=lambda article: (
            str(article["publishedAt"]).strip(),
            article_url(article),
        ),
        reverse=True,
    )

    if not valid:
        raise SystemExit("Nenhum artigo válido encontrado para gerar o RSS.")

    return valid


def build_feed(root: Path, articles: list[dict]) -> bytes:
    rss, channel = create_feed(
        root, title=f"Café com código — {AUTHOR}", language="pt-BR", link=NEWSLETTER_URL, feed_url=FEED_URL,
        description="Artigos sobre arquitetura de software, .NET, DDD, cloud e engenharia de software.",
    )

    for article in articles:
        url = article_url(article)
        link = urlsplit(url)
        if link.scheme != "https" or not link.hostname or link.username or link.password or link.fragment:
            raise ValueError("Newsletter RSS item must have a canonical public HTTPS URL")
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = str(article["title"]).strip()
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "guid", {"isPermaLink": "true"}).text = url
        ET.SubElement(item, "pubDate").text = rss_date(
            str(article["publishedAt"]).strip()
        )

        description = str(article.get("description") or "").strip()
        if description:
            ET.SubElement(item, "description").text = description
        ET.SubElement(item, f"{{{DC}}}creator").text = AUTHOR

    return serialize_feed(rss)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    articles = load_articles(root)
    synchronize_feed(root / FEED_PATH, build_feed(root, articles), args.check)
    print(f"Newsletter RSS {'matches source' if args.check else 'synchronized'} with {len(articles)} items.")


if __name__ == "__main__":
    main()
