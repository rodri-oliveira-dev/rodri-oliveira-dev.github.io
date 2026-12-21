#!/usr/bin/env python3
"""Generate one deterministic RSS 2.0 feed per authorial language."""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

from editorial_content import ROOT, ROUTES, load_articles, topic_label
from rss_feed import DC, MEDIA, ORIGIN, create_feed, image_dimensions, rss_date, serialize_feed, synchronize_feed

COPY = {
    "pt-BR": ("Artigos — Rodrigo de Oliveira", "Artigos autorais sobre arquitetura de software e engenharia."),
    "en": ("Articles — Rodrigo de Oliveira", "Original articles about software architecture and engineering."),
    "es-419": ("Artículos — Rodrigo de Oliveira", "Artículos propios sobre arquitectura de software e ingeniería."),
}


def feed_path(root: Path, language: str) -> Path:
    return root / ROUTES[language].lstrip("/") / "feed.xml"


def build_feed(root: Path, language: str, articles: list[dict]) -> bytes:
    route = ROUTES[language]
    title, description = COPY[language]
    rss, channel = create_feed(root, title=title, description=description, language=language,
                               link=ORIGIN + route, feed_url=ORIGIN + route + "feed.xml")
    selected = sorted((item for item in articles if item["language"] == language),
                      key=lambda item: (item["published_at"], item["url"]), reverse=True)
    for article in selected:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = article["title"]
        ET.SubElement(item, "link").text = ORIGIN + article["url"]
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = "urn:rodrioliveira:article:" + article["id"]
        ET.SubElement(item, "description").text = article["description"]
        ET.SubElement(item, "pubDate").text = rss_date(article["published_at"])
        ET.SubElement(item, f"{{{DC}}}creator").text = article["author"]
        categories = dict.fromkeys(topic_label(tag, language) for tag in article["tags"])
        for category in categories:
            ET.SubElement(item, "category").text = category
        if cover := article.get("cover_image"):
            width, height = image_dimensions(root, cover)
            ET.SubElement(item, f"{{{MEDIA}}}thumbnail", {
                "url": ORIGIN + cover, "width": str(width), "height": str(height),
            })
    return serialize_feed(rss)


def generate(root: Path, check: bool = False) -> None:
    articles = load_articles(root)
    for language in ROUTES:
        synchronize_feed(feed_path(root, language), build_feed(root, language, articles), check)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate(args.root.resolve(), args.check)
    print("Authorial RSS feeds match source." if args.check else "Authorial RSS feeds synchronized.")


if __name__ == "__main__":
    main()
