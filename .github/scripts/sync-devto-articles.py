#!/usr/bin/env python3
"""Refresh the cumulative DEV Community publication catalog."""

from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from editorial_catalog import article_language, merge_articles, without_repeated_title
from site_domain import load_domain_config

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "assets/data/devto-articles.json"
SITE_ORIGIN = load_domain_config()["canonicalOrigin"]
SITE_HOST = urlsplit(SITE_ORIGIN).hostname

FEED_URL = "https://dev.to/feed/rodri-oliveira-dev"
API_URL = "https://dev.to/api/articles"
API_PAGE_SIZE = 100  # Request size, not a retention limit.
API_FETCH_DEADLINE_SECONDS = 300  # Operational bound; never truncate the stored catalog.
ALLOWED_HOST = "dev.to"
ALLOWED_PATH_PREFIX = "/rodri-oliveira-dev/"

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
                raise SystemExit(f"DEV Community RSS returned HTTP {status}.")
            payload = response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SystemExit(f"Could not download DEV Community RSS: {exc}") from exc

    if not payload.strip():
        raise SystemExit("DEV Community RSS returned an empty response.")
    return payload


def normalize_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""

    parts = urlsplit(raw)
    if parts.scheme != "https" or parts.hostname != ALLOWED_HOST:
        return ""
    if not parts.path.startswith(ALLOWED_PATH_PREFIX):
        return ""

    return urlunsplit(("https", ALLOWED_HOST, parts.path.rstrip("/"), "", ""))


def clean_description(value: str, limit: int = 320) -> str:
    text = html.unescape(TAG_PATTERN.sub(" ", value or ""))
    text = SPACE_PATTERN.sub(" ", text).strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rsplit(' ', 1)[0].rstrip()}…"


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
        title = (item.findtext("title") or "").strip()
        link = normalize_url(item.findtext("link") or "")
        pub_date = (item.findtext("pubDate") or "").strip()
        description = item.findtext("description") or ""
        tags = [
            (category.text or "").strip()
            for category in item.findall("category")
            if (category.text or "").strip()
        ]

        if not title or not link or not pub_date:
            continue

        try:
            published_at = parse_rss_date(pub_date)
        except (TypeError, ValueError, OverflowError):
            continue

        articles.append(
            {
                "url": link,
                "title": title,
                "description": without_repeated_title(clean_description(description), title),
                "publishedAt": iso_utc(published_at),
                "tags": tags,
            }
        )
    return articles


def parse_atom(root: ET.Element) -> list[dict]:
    namespace = "{http://www.w3.org/2005/Atom}"
    articles: list[dict] = []

    for entry in root.findall(f"{namespace}entry"):
        title = (entry.findtext(f"{namespace}title") or "").strip()
        published = (
            entry.findtext(f"{namespace}published")
            or entry.findtext(f"{namespace}updated")
            or ""
        ).strip()
        summary = (
            entry.findtext(f"{namespace}summary")
            or entry.findtext(f"{namespace}content")
            or ""
        )

        link = ""
        for candidate in entry.findall(f"{namespace}link"):
            rel = (candidate.attrib.get("rel") or "alternate").strip()
            href = candidate.attrib.get("href") or ""
            if rel == "alternate":
                link = normalize_url(href)
                if link:
                    break

        if not title or not link or not published:
            continue

        try:
            published_at = parse_atom_date(published)
        except ValueError:
            continue

        tags = [
            category.attrib.get("term", "").strip()
            for category in entry.findall(f"{namespace}category")
            if category.attrib.get("term", "").strip()
        ]
        articles.append(
            {
                "url": link,
                "title": title,
                "description": without_repeated_title(clean_description(summary), title),
                "publishedAt": iso_utc(published_at),
                "tags": tags,
            }
        )
    return articles


def parse_feed(payload: bytes) -> list[dict]:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise SystemExit(f"DEV Community RSS is not valid XML: {exc}") from exc

    if root.tag == "rss":
        articles = parse_rss(root)
    elif root.tag == "{http://www.w3.org/2005/Atom}feed":
        articles = parse_atom(root)
    else:
        raise SystemExit(f"Unsupported DEV Community feed root element: {root.tag}")

    deduplicated: dict[str, dict] = {}
    for article in articles:
        deduplicated[article["url"]] = article

    normalized = list(deduplicated.values())
    normalized.sort(
        key=lambda article: (article["publishedAt"], article["url"]),
        reverse=True,
    )

    if not normalized:
        raise SystemExit("No valid DEV Community articles were found in the feed.")

    return normalized


def parse_api_page(payload: bytes) -> list[dict]:
    try:
        rows = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit("DEV Community API returned invalid JSON.") from exc
    if not isinstance(rows, list):
        raise SystemExit("DEV Community API returned an invalid article page.")
    articles = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = normalize_url(str(row.get("url") or ""))
        title = str(row.get("title") or "").strip()
        published = str(row.get("published_at") or row.get("published_timestamp") or "").strip()
        if not url or not title or not published:
            continue
        try:
            instant = parse_atom_date(published)
        except ValueError:
            continue
        articles.append({
            "url": url, "title": title,
            "description": without_repeated_title(clean_description(str(row.get("description") or "")), title),
            "publishedAt": iso_utc(instant),
            "tags": row.get("tag_list") if isinstance(row.get("tag_list"), list) else [],
            "language": article_language(row.get("language")),
        })
    return articles


def fetch_api() -> list[dict]:
    articles: list[dict] = []
    seen_pages: set[tuple[str, ...]] = set()
    page = 1
    deadline = time.monotonic() + API_FETCH_DEADLINE_SECONDS
    while True:
        if time.monotonic() >= deadline:
            raise SystemExit("DEV Community API pagination exceeded its time budget; existing catalog preserved.")
        url = f"{API_URL}?username=rodri-oliveira-dev&page={page}&per_page={API_PAGE_SIZE}"
        request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": f"{SITE_HOST}/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if getattr(response, "status", 200) != 200:
                    raise SystemExit(f"DEV Community API page {page} returned an unexpected status.")
                payload = response.read(5_000_000)
        except (urllib.error.URLError, TimeoutError) as exc:
            raise SystemExit(f"Could not download DEV Community API page {page}: {exc}") from exc
        try:
            raw = json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SystemExit("DEV Community API returned invalid JSON.") from exc
        if not isinstance(raw, list):
            raise SystemExit("DEV Community API returned an invalid article page.")
        if not raw:
            break
        parsed = parse_api_page(payload)
        signature = tuple(article["url"] for article in parsed)
        if not signature or signature in seen_pages:
            raise SystemExit("DEV Community API pagination did not advance; existing catalog preserved.")
        seen_pages.add(signature)
        articles.extend(parsed)
        if len(raw) < API_PAGE_SIZE:
            break
        page += 1
    if not articles:
        raise SystemExit("DEV Community API returned no valid published articles; existing catalog preserved.")
    return articles


def write_catalog(articles: list[dict]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(articles, ensure_ascii=False, indent=2) + "\n"
    DATA_PATH.write_text(payload, encoding="utf-8")


def main() -> None:
    fetched = fetch_api()
    existing = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else []
    if not isinstance(existing, list):
        raise SystemExit("DEV Community catalog must contain a list.")
    articles = merge_articles(existing, fetched, lambda item: normalize_url(str(item.get("url") or "")))
    write_catalog(articles)
    print(f"Synchronized {len(articles)} DEV Community article(s).")



if __name__ == "__main__":
    main()
