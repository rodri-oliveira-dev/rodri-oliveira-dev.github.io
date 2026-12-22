#!/usr/bin/env python3
"""Cross-check published Markdown against HTML, sitemap, RSS and llms.txt."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from datetime import date, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from editorial_content import ROOT, ROUTES, homepage_highlights, load_articles, matches_legacy_article_html, topic_label
from rss_feed import ATOM, CHANNEL_IMAGE, DC, FEED_TYPE, MEDIA, ORIGIN, copyright_notice, image_dimensions

HREFLANG = {"pt-BR": "pt-BR", "en": "en", "es-419": "es"}
SM = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML = "http://www.w3.org/1999/xhtml"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


class Page(HTMLParser):
    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.language = ""
        self.title = ""
        self.meta: dict[str, list[str]] = {}
        self.canonical: list[str] = []
        self.alternates: dict[str, str] = {}
        self.feeds: list[tuple[str, str | None]] = []
        self.jsonld: list[dict] = []
        self.links: list[str] = []
        self.ids: set[str] = set()
        self._capture = ""
        self._buffer = ""
        self.feed(source)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "html":
            self.language = values.get("lang") or ""
        if tag == "title":
            self._capture, self._buffer = "title", ""
        if tag == "script" and values.get("type") == "application/ld+json":
            self._capture, self._buffer = "jsonld", ""
        if tag == "meta":
            key = values.get("name") or values.get("property")
            if key:
                self.meta.setdefault(key, []).append(values.get("content") or "")
        if tag == "link":
            if values.get("rel") == "canonical":
                self.canonical.append(values.get("href") or "")
            elif values.get("rel") == "alternate" and values.get("type") == FEED_TYPE:
                self.feeds.append((values.get("href") or "", values.get("hreflang")))
            elif values.get("rel") == "alternate" and values.get("hreflang"):
                language = values["hreflang"]
                require(language not in self.alternates, f"Duplicate hreflang: {language}")
                self.alternates[language] = values.get("href") or ""
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._buffer += data

    def handle_endtag(self, tag: str) -> None:
        if (tag == "title" and self._capture == "title") or (tag == "script" and self._capture == "jsonld"):
            if self._capture == "title":
                self.title = self._buffer.strip()
            else:
                self.jsonld.append(json.loads(self._buffer))
            self._capture = self._buffer = ""

    def one(self, key: str) -> str:
        values = self.meta.get(key, [])
        require(len(values) == 1 and bool(values[0]), f"Missing or duplicated metadata: {key}")
        return values[0]


def local_file(root: Path, path: str) -> Path:
    relative = unquote(path).lstrip("/")
    target = root / relative / "index.html" if path.endswith("/") or not relative else root / relative
    require(target.resolve().is_relative_to(root.resolve()), f"Unsafe local URL: {path}")
    return target


def validate_links(root: Path, page_url: str, page: Page) -> None:
    generated_resumes = {
        "/curriculo/rodrigo-de-oliveira.pdf",
        "/en/resume/rodrigo-de-oliveira.pdf",
        "/es/curriculo/rodrigo-de-oliveira.pdf",
    }
    for href in page.links:
        absolute = urljoin(page_url, href)
        parsed = urlsplit(absolute)
        if parsed.scheme != "https" or parsed.netloc != urlsplit(ORIGIN).netloc:
            require(parsed.scheme == "https" and bool(parsed.netloc), f"Unsafe link: {href}")
            continue
        target = local_file(root, parsed.path)
        if parsed.path in generated_resumes and not parsed.fragment and not target.exists():
            continue  # The existing Pages assembly generates these PDFs from the resume HTML.
        require(target.is_file(), f"Broken internal link: {href} in {page_url}")
        if parsed.fragment:
            ids = page.ids if absolute.split("#", 1)[0] == page_url else Page(target.read_text(encoding="utf-8")).ids
            require(unquote(parsed.fragment) in ids, f"Broken fragment: {href} in {page_url}")


def expected_alternates(group: dict[str, dict]) -> dict[str, str]:
    result = {HREFLANG[code]: ORIGIN + article["url"] for code, article in group.items()}
    if "pt-BR" in group:
        result["x-default"] = ORIGIN + group["pt-BR"]["url"]
    return result


def validate_page(root: Path, path: str, language: str, title: str, description: str,
                  alternates: dict[str, str], published: bool, article: dict | None = None) -> None:
    file = local_file(root, path)
    require(file.is_file(), f"Missing generated HTML: {path}")
    source = file.read_text(encoding="utf-8")
    page = Page(source)
    canonical = ORIGIN + path
    require(page.language == language, f"Wrong document language: {path}")
    require(page.canonical == [canonical], f"Wrong canonical: {path}")
    require(page.alternates == alternates, f"Wrong or nonreciprocal hreflang: {path}")
    seo_title = article.get("seo_title") if article else None
    require(page.title == (seo_title or f"{title} | Rodrigo de Oliveira"), f"Wrong title: {path}")
    require(page.one("description") == description, f"Wrong description: {path}")
    require(page.one("robots") == ("index,follow,max-image-preview:large" if published else "noindex,follow"),
            f"Wrong indexing state: {path}")
    feed_url = ORIGIN + ROUTES[language] + "feed.xml"
    legacy = article and matches_legacy_article_html(article["id"], source)
    feeds = [(feed_url, None)] if legacy else [(feed_url, language), (ORIGIN + "/newsletter/feed.xml", "pt-BR")]
    require(page.feeds == feeds, f"Missing RSS discovery: {path}")
    for key, expected in (("og:title", page.title), ("og:description", description), ("og:url", canonical),
                          ("og:type", "article" if article else "website"), ("twitter:title", page.title),
                          ("twitter:description", description), ("twitter:card", "summary_large_image")):
        require(page.one(key) == expected, f"Wrong {key}: {path}")
    image = ORIGIN + (article["cover_image"] if article and article.get("cover_image") else
                      "/assets/social/" + {"pt-BR": "rodrigo-de-oliveira-og-pt-br.png",
                                           "en": "rodrigo-de-oliveira-og-en.png",
                                           "es-419": "rodrigo-de-oliveira-og.png"}[language])
    require(page.one("og:image") == image and page.one("twitter:image") == image,
            f"Wrong social image: {path}")
    require(local_file(root, urlsplit(image).path).is_file(), f"Missing social image: {path}")
    breadcrumb = [item for item in page.jsonld if item.get("@type") == "BreadcrumbList"]
    require(len(breadcrumb) == 1 and breadcrumb[0].get("@id") == canonical + "#breadcrumb",
            f"Missing BreadcrumbList: {path}")
    crumbs = breadcrumb[0].get("itemListElement", [])
    require([item.get("position") for item in crumbs] == list(range(1, 4 if article else 3)) and
            crumbs[-1].get("item") == canonical, f"Invalid breadcrumbs: {path}")
    kind = "BlogPosting" if article else "CollectionPage"
    structured = [item for item in page.jsonld if item.get("@type") == kind]
    require(len(structured) == 1 and structured[0].get("url") == canonical and
            structured[0].get("inLanguage") == language, f"Invalid {kind} JSON-LD: {path}")
    if article:
        data = structured[0]
        require(page.one("author") == article["author"] and
                page.one("article:published_time") == article["published_at"] and
                (page.meta.get("article:modified_time") == [article["modified_at"]] if article.get("modified_at")
                 else "article:modified_time" not in page.meta), f"Wrong author or date metadata: {path}")
        require(data.get("headline") == article["title"] and data.get("description") == description and
                data.get("datePublished") == article["published_at"] and
                data.get("dateModified") == article.get("modified_at") and data.get("image") == image and
                data.get("author", {}).get("@id") == ORIGIN + "/#person" and
                data.get("author", {}).get("name") == article["author"] and
                data.get("mainEntityOfPage", {}).get("@id") == canonical,
                f"Invalid BlogPosting entity: {path}")
    validate_links(root, canonical, page)


def validate_rss(root: Path, articles: list[dict]) -> None:
    for language, route in ROUTES.items():
        file = root / route.lstrip("/") / "feed.xml"
        require(file.is_file(), f"Missing RSS: {file}")
        raw = file.read_text(encoding="utf-8")
        rss = ET.fromstring(raw)
        require(raw.startswith('<?xml version="1.0" encoding="utf-8"?>') and
                rss.tag == "rss" and rss.attrib == {"version": "2.0"} and
                len(rss.findall("channel")) == 1, f"Invalid RSS 2.0 document: {language}")
        channel = rss.find("channel")
        require(channel is not None and channel.findtext("language") == language and
                channel.findtext("link") == ORIGIN + route and
                channel.findtext("title") and channel.findtext("description") and
                channel.findtext("copyright") == copyright_notice(language), f"Invalid RSS channel: {language}")
        atoms = channel.findall(f"{{{ATOM}}}link")
        require(len(atoms) == 1 and atoms[0].attrib == {"href": ORIGIN + route + "feed.xml",
                                                       "rel": "self", "type": FEED_TYPE},
                f"Invalid RSS self link: {language}")
        width, height = image_dimensions(root, CHANNEL_IMAGE)
        image = {element.tag: element.text for element in channel.findall("image/*")}
        require(image == {"url": ORIGIN + CHANNEL_IMAGE, "title": channel.findtext("title"),
                          "link": ORIGIN + route, "width": str(width), "height": str(height)},
                f"Invalid RSS channel image: {language}")
        selected = sorted((item for item in articles if item["language"] == language),
                          key=lambda item: (item["published_at"], item["url"]), reverse=True)
        items = channel.findall("item")
        require(len(items) == len(selected) == len({item.findtext("guid") for item in items}),
                f"Wrong RSS item count or duplicate GUID: {language}")
        for item, article in zip(items, selected):
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            require(item.findtext("title") == article["title"] and
                    item.findtext("description") == article["description"] and
                    item.findtext("link") == ORIGIN + article["url"] and
                    item.findtext("guid") == "urn:rodrioliveira:article:" + article["id"] and
                    item.find("guid").get("isPermaLink") == "false" and
                    item.findtext(f"{{{DC}}}creator") == article["author"] and
                    published.tzinfo is not None and published.astimezone(timezone.utc).date() ==
                    date.fromisoformat(article["published_at"]), f"Invalid RSS item: {article['id']}")
            categories = list(dict.fromkeys(topic_label(tag, language) for tag in article["tags"]))
            require([category.text for category in item.findall("category")] == categories,
                    f"Invalid RSS categories: {article['id']}")
            thumbnails = [element.attrib for element in item.findall(f"{{{MEDIA}}}thumbnail")]
            expected_thumbnails = []
            if cover := article.get("cover_image"):
                width, height = image_dimensions(root, cover)
                expected_thumbnails.append({"url": ORIGIN + cover, "width": str(width), "height": str(height)})
            require(thumbnails == expected_thumbnails, f"Invalid RSS thumbnail: {article['id']}")


def validate_homepage(root: Path, route: str, language: str, articles: list[dict]) -> None:
    path = local_file(root, route)
    if not path.is_file():
        return
    homepage = Page(path.read_text(encoding="utf-8"))
    feed = ORIGIN + ROUTES[language] + "feed.xml"
    require(homepage.feeds == [(feed, language), (ORIGIN + "/newsletter/feed.xml", "pt-BR")],
            f"Authorial homepage RSS drift: {route}")
    selected = homepage_highlights(articles, language)
    urls = [ORIGIN + item["url"] for item in selected]
    graph = [node for payload in homepage.jsonld for node in payload.get("@graph", [])]
    nodes = [node for node in graph if node.get("@type") == "Article"]
    profiles = [node for node in graph if node.get("@type") == "ProfilePage"]
    require(len(profiles) == 1, f"Missing or duplicate authorial homepage profile: {route}")
    require(profiles[0].get("hasPart", []) == [{"@id": url + "#article"} for url in urls],
            f"Authorial homepage article references drift: {route}")
    require(
        [(node.get("url"), node.get("headline"), node.get("description"), node.get("datePublished"), node.get("inLanguage"))
         for node in nodes]
        == [(url, item["title"], item["description"], item["published_at"], language) for url, item in zip(urls, selected)],
        f"Authorial homepage JSON-LD drift: {route}",
    )


def validate(root: Path) -> None:
    records = load_articles(root, published_only=False)
    articles = [item for item in records if item["status"] == "published"]
    validate_homepage(root, "/en/", "en", articles)
    validate_homepage(root, "/es/", "es-419", articles)
    groups: dict[str, dict[str, dict]] = {}
    for article in articles:
        groups.setdefault(article["translation_id"], {})[article["language"]] = article
    active = {item["language"] for item in articles}
    index_urls = {language: ORIGIN + route for language, route in ROUTES.items() if language in active}
    for language, route in ROUTES.items():
        alternates = {HREFLANG[code]: url for code, url in index_urls.items()} if language in active else {}
        if language in active and "pt-BR" in active:
            alternates["x-default"] = index_urls["pt-BR"]
        title, description = {
            "pt-BR": ("Artigos", "Artigos autorais sobre arquitetura de software e engenharia."),
            "en": ("Articles", "Original articles about software architecture and engineering."),
            "es-419": ("Artículos", "Artículos propios sobre arquitectura de software e ingeniería."),
        }[language]
        validate_page(root, route, language, title, description, alternates, language in active)
    for article in articles:
        validate_page(root, article["url"], article["language"], article["title"], article["description"],
                      expected_alternates(groups[article["translation_id"]]), True, article)
    for draft in (item for item in records if item["status"] == "draft"):
        require(not local_file(root, draft["url"]).exists(), f"Draft HTML leaked: {draft['id']}")
    validate_rss(root, articles)
    sitemap = ET.parse(root / "sitemap.xml").getroot()
    authorial = {}
    for entry in sitemap.findall(f"{{{SM}}}url"):
        url = entry.findtext(f"{{{SM}}}loc") or ""
        if not any(url.startswith(ORIGIN + route) for route in ROUTES.values()):
            continue
        require(url not in authorial, f"Duplicate sitemap URL: {url}")
        authorial[url] = entry
    expected_urls = set(index_urls.values()) | {ORIGIN + item["url"] for item in articles}
    require(set(authorial) == expected_urls, "Sitemap disagrees with published authorial pages")
    for url, entry in authorial.items():
        path = url.removeprefix(ORIGIN)
        article = next((item for item in articles if item["url"] == path), None)
        expected = (expected_alternates(groups[article["translation_id"]]) if article else
                    {HREFLANG[code]: href for code, href in index_urls.items()})
        if article is None and "pt-BR" in index_urls:
            expected["x-default"] = index_urls["pt-BR"]
        actual = {link.get("hreflang"): link.get("href") for link in entry.findall(f"{{{XHTML}}}link")}
        require(actual == expected, f"Sitemap hreflang mismatch: {url}")
        lastmod = entry.findtext(f"{{{SM}}}lastmod") or ""
        require(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod)), f"Invalid sitemap lastmod: {url}")
        require(date.fromisoformat(lastmod) >= date.fromisoformat(article.get("modified_at") or article["published_at"])
                if article else True, f"Sitemap lastmod predates article: {url}")
    llms = (root / "llms.txt").read_text(encoding="utf-8")
    linked = set(re.findall(re.escape(ORIGIN) + r"/(?:artigos|en/articles|es/articulos)/[a-z0-9-]+/", llms))
    require(linked == {ORIGIN + item["url"] for item in articles}, "llms.txt disagrees with published articles")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    validate(args.root.resolve())
    print("Authorial HTML, sitemap, RSS and llms.txt agree with published Markdown.")


if __name__ == "__main__":
    main()
