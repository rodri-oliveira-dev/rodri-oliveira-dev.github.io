#!/usr/bin/env python3
"""Refresh the cumulative Hashnode publication catalog."""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from editorial_catalog import merge_articles, without_repeated_title
from site_domain import load_domain_config

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "assets/data/hashnode-articles.json"
SITE_ORIGIN = load_domain_config()["canonicalOrigin"]
SITE_HOST = urlsplit(SITE_ORIGIN).hostname

FEED_URL = "https://rodri-oliveira-dev.hashnode.dev/rss.xml"
ALLOWED_HOST = "rodri-oliveira-dev.hashnode.dev"

TAG_PATTERN = re.compile(r"<[^>]+>")
SPACE_PATTERN = re.compile(r"\s+")


def fetch_feed() -> bytes:
    request = urllib.request.Request(
        FEED_URL,
        headers={
            "Accept": "application/rss+xml, application/xml;q=0.9, text/xml;q=0.8",
            "User-Agent": (
                f"{SITE_HOST}/1.0 "
                "(+https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io)"
            ),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise SystemExit(f"Hashnode RSS returned HTTP {status}.")
            payload = response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SystemExit(f"Could not download Hashnode RSS: {exc}") from exc

    if not payload.strip():
        raise SystemExit("Hashnode RSS returned an empty response.")
    return payload


def normalize_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if parts.scheme != "https" or parts.hostname != ALLOWED_HOST:
        return ""
    path = parts.path.rstrip("/")
    if not path or path in ("", "/") or path == "/rss.xml":
        return ""
    return urlunsplit(("https", ALLOWED_HOST, path, "", ""))


def clean_description(value: str, limit: int = 320) -> str:
    text = html.unescape(TAG_PATTERN.sub(" ", value or ""))
    text = SPACE_PATTERN.sub(" ", text).strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rsplit(' ', 1)[0].rstrip()}…"


def clean_title(value: str) -> str:
    return re.sub(r"^#{1,6}\s+", "", html.unescape(value).strip())


def parse_rss_date(value: str) -> datetime:
    parsed = parsedate_to_datetime(value.strip())
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_atom_date(value: str) -> datetime:
    normalized = value.strip().replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_rss(root: ET.Element) -> list[dict]:
    articles: list[dict] = []
    for item in root.findall("./channel/item"):
        title = clean_title(item.findtext("title") or "")
        link = normalize_url(item.findtext("link") or item.findtext("guid") or "")
        published = (item.findtext("pubDate") or "").strip()
        if not title or not link or not published:
            continue
        try:
            published_at = parse_rss_date(published)
        except (TypeError, ValueError, OverflowError):
            continue
        tags = [
            (category.text or "").strip()
            for category in item.findall("category")
            if (category.text or "").strip()
        ]
        articles.append({
            "url": link,
            "title": title,
            "description": without_repeated_title(clean_description(item.findtext("description") or ""), title),
            "publishedAt": iso_utc(published_at),
            "tags": tags,
        })
    return articles


def parse_atom(root: ET.Element) -> list[dict]:
    namespace = "{http://www.w3.org/2005/Atom}"
    articles: list[dict] = []
    for entry in root.findall(f"{namespace}entry"):
        title = clean_title(entry.findtext(f"{namespace}title") or "")
        published = (
            entry.findtext(f"{namespace}published")
            or entry.findtext(f"{namespace}updated")
            or ""
        ).strip()
        link = ""
        for candidate in entry.findall(f"{namespace}link"):
            if (candidate.attrib.get("rel") or "alternate") == "alternate":
                link = normalize_url(candidate.attrib.get("href") or "")
                if link:
                    break
        if not title or not link or not published:
            continue
        try:
            published_at = parse_atom_date(published)
        except ValueError:
            continue
        summary = (
            entry.findtext(f"{namespace}summary")
            or entry.findtext(f"{namespace}content")
            or ""
        )
        tags = [
            category.attrib.get("term", "").strip()
            for category in entry.findall(f"{namespace}category")
            if category.attrib.get("term", "").strip()
        ]
        articles.append({
            "url": link,
            "title": title,
            "description": without_repeated_title(clean_description(summary), title),
            "publishedAt": iso_utc(published_at),
            "tags": tags,
        })
    return articles


def parse_feed(payload: bytes) -> list[dict]:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise SystemExit(f"Hashnode RSS is not valid XML: {exc}") from exc
    if root.tag == "rss":
        articles = parse_rss(root)
    elif root.tag == "{http://www.w3.org/2005/Atom}feed":
        articles = parse_atom(root)
    else:
        raise SystemExit(f"Unsupported Hashnode feed root element: {root.tag}")

    deduplicated = {article["url"]: article for article in articles}
    normalized = list(deduplicated.values())
    normalized.sort(
        key=lambda article: (article["publishedAt"], article["url"]),
        reverse=True,
    )
    if not normalized:
        raise SystemExit("No valid Hashnode articles were found; existing data was preserved.")
    return normalized


def write_catalog(articles: list[dict]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(
        json.dumps(articles, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    fetched = parse_feed(fetch_feed())
    existing = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else []
    if not isinstance(existing, list):
        raise SystemExit("Hashnode catalog must contain a list.")
    articles = merge_articles(existing, fetched, lambda item: normalize_url(str(item.get("url") or "")))
    write_catalog(articles)
    print(f"Synchronized {len(articles)} Hashnode article(s).")



if __name__ == "__main__":
    main()
