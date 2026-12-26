"""Read-only smoke tests for the published site-only release artifact."""

from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date
from functools import partial
from html.parser import HTMLParser
from pathlib import Path

from release_http import ProbeError, probe
from site_domain import CONFIG_PATH, SCHEMA_PATH, load_domain_config


REQUEST_TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 4
MAX_BODY_BYTES = 1_048_576
MAX_PROBE_PATHS = 26
ROOT = Path(__file__).resolve().parents[2]
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
SEARCH_BOTS = {"googlebot", "bingbot"}
ROBOTS_PARAMETERS = {"max-snippet", "max-image-preview", "max-video-preview", "unavailable_after"}

HTML_CONTRACTS = {
    "/": ("pt-BR", "<title>Rodrigo de Oliveira"),
    "/en/": ("en", "<title>Rodrigo de Oliveira"),
    "/es/": ("es-419", "<title>Rodrigo de Oliveira"),
    "/curriculo/": ("pt-BR", "<h1>Rodrigo de Oliveira</h1>"),
    "/en/resume/": ("en", "<h1>Rodrigo de Oliveira</h1>"),
    "/es/curriculo/": ("es-419", "<h1>Rodrigo de Oliveira</h1>"),
    "/notificacoes/": ("pt-BR", "data-web-push"),
    "/privacidade-web-push/": ("pt-BR", "web-push-privacy-title"),
}
PDF_PATHS = (
    "/curriculo/rodrigo-de-oliveira.pdf",
    "/en/resume/rodrigo-de-oliveira.pdf",
    "/es/curriculo/rodrigo-de-oliveira.pdf",
)
JSON_CONTRACTS = {
    "/site.webmanifest": lambda data: data.get("start_url") == "/" and bool(data.get("icons")),
    "/.well-known/ard.json": lambda data: bool(data.get("entries")),
    "/.well-known/ai-catalog.json": lambda data: data.get("specVersion") == "1.0" and bool(data.get("entries")),
    "/.well-known/poppy.json": lambda data: data.get("protocol_version") == "1.0" and bool(data.get("organization")),
    "/.well-known/agent-skills/index.json": lambda data: bool(data.get("skills")),
}
TEXT_CONTRACTS = {
    "/sw.js": '"use strict"',
    "/offline.html": "<title>",
    "/robots.txt": None,
    "/llms.txt": "# Rodrigo de Oliveira",
    "/sitemap.xml": None,
    "/.well-known/agent-skills/discover-portfolio/SKILL.md": "name: discover-portfolio",
    "/.well-known/agent-skills/discover-projects/SKILL.md": "name: discover-projects",
    "/.well-known/agent-skills/discover-services/SKILL.md": "name: discover-services",
    "/.well-known/agent-skills/discover-articles/SKILL.md": "name: discover-articles",
    "/.well-known/agent-skills/discover-resume/SKILL.md": "name: discover-resume",
}


def request(base_url: str, path: str, *, check=None) -> tuple[str, bytes]:
    url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    strict = path == "/llms.txt"

    def inspect(response):
        if strict and "Content-Type" not in response.headers:
            raise RuntimeError(f"Text media type contract failed: {path} (missing Content-Type)")
        body = response.read(MAX_BODY_BYTES + 1)
        if len(body) > MAX_BODY_BYTES:
            raise RuntimeError(f"Response too large: {path}")
        media_type = response.headers.get_content_type()
        if check is not None:
            try:
                check(media_type, body, response.headers.get_all("X-Robots-Tag", []))
            except RuntimeError as error:
                # A successful HTTP response can still contain the prior release.
                raise ProbeError(str(error), transient=True) from None
            except UnicodeError:
                raise ProbeError("Invalid UTF-8 in SEO response", transient=True) from None
        return media_type, body

    try:
        return probe(url, inspect, timeout=REQUEST_TIMEOUT_SECONDS, attempts=MAX_ATTEMPTS,
                     follow_redirects=not strict)
    except ProbeError as error:
        raise RuntimeError(f"Public endpoint {path}: {error}") from None


class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.canonicals = []
        self.robots = []

    def handle_starttag(self, tag, attributes):
        attrs = {name: value or "" for name, value in attributes}
        if tag == "html":
            self.language = attrs.get("lang")
        if tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            self.canonicals.append(attrs.get("href"))
        if tag == "meta" and attrs.get("name", "").strip().lower() in SEARCH_BOTS | {"robots"}:
            self.robots.append(attrs.get("content", ""))


def disallows_indexing(values: list[str], *, scoped: bool = False) -> bool:
    for value in values:
        applies = True
        for item in value.lower().split(","):
            name, colon, directive = item.strip().partition(":")
            if colon:
                if not scoped or name.strip() in ROBOTS_PARAMETERS:
                    continue
                applies = name.strip() in SEARCH_BOTS or name.strip() == "*"
                name = directive.strip()
            if applies and name in {"noindex", "none"}:
                return True
    return False


def validate_html(path, origin, language, marker, content_type, body, headers):
    html = body.decode("utf-8", errors="strict")
    if content_type != "text/html" or marker not in html:
        raise RuntimeError(f"HTML contract failed: {path}")
    metadata = PageMetadata()
    metadata.feed(html)
    if metadata.language != language or metadata.canonicals != [origin + path]:
        raise RuntimeError(f"Canonical or language contract failed: {path}")
    if disallows_indexing(metadata.robots) or disallows_indexing(headers, scoped=True):
        raise RuntimeError(f"Indexability contract failed: {path}")


def robots_directives(text):
    directives = []
    for line in text.splitlines():
        key, _, value = line.partition("#")[0].partition(":")
        if not key.strip():
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "content-signal":
            value = ",".join(sorted(re.sub(r"\s+", "", value).lower().split(",")))
        directives.append((key, value))
    return directives


def sitemap_locations(body):
    root = ET.fromstring(body)
    if root.tag != SITEMAP_NS + "urlset":
        raise ValueError("Expected a sitemap urlset")
    locations = set()
    for entry in root:
        loc = entry.findall(SITEMAP_NS + "loc")
        lastmod = entry.findall(SITEMAP_NS + "lastmod")
        if entry.tag != SITEMAP_NS + "url" or len(loc) != 1 or len(lastmod) != 1:
            raise ValueError("Invalid sitemap entry")
        url = (loc[0].text or "").strip()
        stamp = (lastmod[0].text or "").strip()
        if not url or url in locations or date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError("Invalid sitemap location or date")
        locations.add(url)
    return locations


def check_robots(content_type, body, _headers, *, expected):
    if content_type != "text/plain" or robots_directives(body.decode("utf-8-sig")) != expected:
        raise RuntimeError("Robots policy contract failed: /robots.txt")


def check_sitemap(content_type, body, _headers, *, expected):
    try:
        if content_type in {"application/xml", "text/xml"} and sitemap_locations(body) == expected:
            return
    except (ET.ParseError, ValueError):
        pass
    raise RuntimeError("Sitemap contract failed: /sitemap.xml")


def validate(base_url: str, *, reference_root: Path = ROOT) -> None:
    if sum(map(len, (HTML_CONTRACTS, PDF_PATHS, JSON_CONTRACTS, TEXT_CONTRACTS))) > MAX_PROBE_PATHS:
        raise RuntimeError("Public smoke request budget exceeded")
    config = reference_root / ".github"
    origin = load_domain_config(config / CONFIG_PATH.name, config / SCHEMA_PATH.name)["canonicalOrigin"]
    seo_checks = {
        "/robots.txt": partial(check_robots, expected=robots_directives(
            (reference_root / "robots.txt").read_text(encoding="utf-8"))),
        "/sitemap.xml": partial(check_sitemap, expected=sitemap_locations(
            (reference_root / "sitemap.xml").read_bytes())),
    }
    for path, (language, marker) in HTML_CONTRACTS.items():
        request(base_url, path, check=partial(validate_html, path, origin, language, marker))

    for path in PDF_PATHS:
        content_type, body = request(base_url, path)
        if content_type != "application/pdf" or not body.startswith(b"%PDF-"):
            raise RuntimeError(f"PDF contract failed: {path}")

    for path, contract in JSON_CONTRACTS.items():
        content_type, body = request(base_url, path)
        try:
            data = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError(f"JSON contract failed: {path}") from error
        if content_type not in {"application/json", "application/manifest+json"} or not contract(data):
            raise RuntimeError(f"JSON contract failed: {path}")

    for path, marker in TEXT_CONTRACTS.items():
        content_type, body = request(base_url, path, check=seo_checks.get(path))
        if path == "/llms.txt" and content_type not in {"text/plain", "text/markdown"}:
            raise RuntimeError(f"Text media type contract failed: {path}")
        if marker and marker not in body.decode("utf-8", errors="strict"):
            raise RuntimeError(f"Text contract failed: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    validate(args.base_url)
    print("Site-only smoke contracts passed; requests were bounded and read-only.")


if __name__ == "__main__":
    main()
