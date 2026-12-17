#!/usr/bin/env python3
"""Generate one deterministic RSS 2.0 feed per authorial language."""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path

from editorial_content import ROOT, ROUTES, load_articles
from site_domain import load_domain_config

ORIGIN = load_domain_config()["canonicalOrigin"]
ATOM = "http://www.w3.org/2005/Atom"
DC = "http://purl.org/dc/elements/1.1/"
ET.register_namespace("atom", ATOM)
ET.register_namespace("dc", DC)
COPY = {
    "pt-BR": ("Artigos — Rodrigo de Oliveira", "Artigos autorais sobre arquitetura de software e engenharia."),
    "en": ("Articles — Rodrigo de Oliveira", "Original articles about software architecture and engineering."),
    "es-419": ("Artículos — Rodrigo de Oliveira", "Artículos propios sobre arquitectura de software e ingeniería."),
}


def rss_date(value: str) -> str:
    instant = datetime.combine(date.fromisoformat(value), time.min, tzinfo=timezone.utc)
    return format_datetime(instant, usegmt=True)


def feed_path(root: Path, language: str) -> Path:
    return root / ROUTES[language].lstrip("/") / "feed.xml"


def build_feed(language: str, articles: list[dict]) -> bytes:
    route = ROUTES[language]
    title, description = COPY[language]
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = ORIGIN + route
    ET.SubElement(channel, "description").text = description
    ET.SubElement(channel, "language").text = language
    ET.SubElement(channel, f"{{{ATOM}}}link", {"href": ORIGIN + route + "feed.xml",
                                                "rel": "self", "type": "application/rss+xml"})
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
    ET.indent(rss, space="  ")
    return b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding="utf-8") + b"\n"


def generate(root: Path, check: bool = False) -> None:
    articles = load_articles(root)
    for language in ROUTES:
        path = feed_path(root, language)
        expected = build_feed(language, articles)
        if path.is_file() and path.read_bytes() == expected:
            continue
        if check:
            raise ValueError(f"Authorial RSS is out of sync: {path.relative_to(root)}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(expected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate(args.root.resolve(), args.check)
    print("Authorial RSS feeds match source." if args.check else "Authorial RSS feeds synchronized.")


if __name__ == "__main__":
    main()
