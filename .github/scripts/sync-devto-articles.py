#!/usr/bin/env python3
"""Synchronize the English homepage with Rodrigo's DEV Community RSS feed."""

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
EN_INDEX = ROOT / "en/index.html"
DATA_PATH = ROOT / "assets/data/devto-articles.json"
SITE_ORIGIN = load_domain_config()["canonicalOrigin"]
SITE_HOST = urlsplit(SITE_ORIGIN).hostname

FEED_URL = "https://dev.to/feed/rodri-oliveira-dev"
API_URL = "https://dev.to/api/articles"
API_PAGE_SIZE = 100  # Request size, not a retention limit.
API_FETCH_DEADLINE_SECONDS = 300  # Operational bound; never truncate the stored catalog.
ALLOWED_HOST = "dev.to"
ALLOWED_PATH_PREFIX = "/rodri-oliveira-dev/"

RSS_TAG = (
    '  <link rel="alternate" type="application/rss+xml" '
    'title="Rodrigo de Oliveira on DEV Community — RSS" '
    f'href="{FEED_URL}">'
)
RSS_PATTERN = re.compile(
    r'^\s*<link rel="alternate" type="application/rss\+xml"[^>]*>\s*$',
    re.MULTILINE,
)

SECTION_PATTERN = re.compile(
    r'^    <section class="section writing-section" id="writing">.*?^    </section>',
    re.MULTILINE | re.DOTALL,
)

START = "<!-- COMMUNITY_ARTICLES:START -->"
END = "<!-- COMMUNITY_ARTICLES:END -->"

MONTHS_EN = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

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


def parse_iso_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def format_date(value: str) -> str:
    published = parse_iso_utc(value)
    return f"{MONTHS_EN[published.month - 1]} {published.day}, {published.year}"


def render_article(article: dict) -> str:
    # Article titles are inserted as element text, so quotes can remain literal.
    # Escape markup and ampersands without splitting contractions for CSpell.
    title = html.escape(str(article["title"]).strip(), quote=False)
    url = html.escape(str(article["url"]).strip(), quote=True)
    published_at = format_date(str(article["publishedAt"]).strip())

    return f"""          <article>
            <span>DEV Community · {published_at} · English</span>
            <h3>{title}</h3>
            <a class="text-link" href="{url}" target="_blank" rel="noreferrer">Read on DEV Community ↗</a>
          </article>"""


def synchronize_rss_discovery(document: str) -> str:
    updated, count = RSS_PATTERN.subn(RSS_TAG, document, count=1)
    if count == 1:
        return updated

    anchor = (
        '  <link rel="alternate" hreflang="x-default" '
        f'href="{SITE_ORIGIN}/">'
    )
    if anchor not in document:
        raise SystemExit("Could not find an anchor for the English RSS discovery tag.")
    return document.replace(anchor, f"{anchor}\n{RSS_TAG}", 1)


def synchronize_writing_section(document: str, articles: list[dict]) -> str:
    """Update only generated article markup, preserving curated homepage copy."""
    if document.count(START) != 1 or document.count(END) != 1:
        raise SystemExit("Expected exactly one pair of DEV Community article markers.")

    section = SECTION_PATTERN.search(document)
    if section is None:
        raise SystemExit("Could not locate the English writing section in en/index.html.")

    start = document.index(START)
    end = document.index(END)
    if not (section.start() <= start < end < section.end()):
        raise SystemExit("DEV Community article markers must be ordered within the writing section.")

    rendered = "\n" + "\n".join(render_article(article) for article in articles[:4]) + "\n"
    return document[:start + len(START)] + rendered + document[end:]


def synchronize_homepage(articles: list[dict]) -> None:
    document = EN_INDEX.read_text(encoding="utf-8")
    document = synchronize_rss_discovery(document)
    document = synchronize_writing_section(document, articles)
    EN_INDEX.write_text(document, encoding="utf-8")


def main() -> None:
    fetched = fetch_api()
    existing = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else []
    if not isinstance(existing, list):
        raise SystemExit("DEV Community catalog must contain a list.")
    articles = merge_articles(existing, fetched, lambda item: normalize_url(str(item.get("url") or "")))
    write_catalog(articles)
    english = [item for item in articles if item.get("language") == "en"]
    synchronize_homepage(english)

    print(f"Synchronized {len(articles)} DEV Community article(s).")
    print(f"Rendered {min(4, len(english))} article(s) into en/index.html.")
    for article in english[:4]:
        print(f"- {article['publishedAt']}: {article['title']}")


if __name__ == "__main__":
    main()
