"""Validate local authorial Markdown without adding a build dependency."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path("content/articles")
ROUTES = {"pt-BR": "/artigos/", "en": "/en/articles/", "es-419": "/es/articulos/"}
TOPIC_LABELS = {
    "artificial-intelligence": ("Inteligência artificial", "Artificial intelligence", "Inteligencia artificial"),
    "csharp": ("C#", "C#", "C#"),
    "dev-containers": ("Dev Containers", "Dev Containers", "Dev Containers"),
    "docker-compose": ("Docker Compose", "Docker Compose", "Docker Compose"),
    "dotnet": (".NET", ".NET", ".NET"),
    "testcontainers": ("Testcontainers", "Testcontainers", "Testcontainers"),
    "ddd": ("DDD", "DDD", "DDD"),
    "ef-core": ("EF Core", "EF Core", "EF Core"),
    "domain-events": ("Eventos de domínio", "Domain events", "Eventos de dominio"),
    "complex-types": ("Tipos complexos", "Complex Types", "Tipos complejos"),
    "professional-development": ("Desenvolvimento profissional", "Professional development", "Desarrollo profesional"),
    "software-architecture": ("Arquitetura de software", "Software architecture", "Arquitectura de software"),
    "software-engineering": ("Engenharia de software", "Software engineering", "Ingeniería de software"),
    "transactional-outbox": ("Outbox transacional", "Transactional Outbox", "Outbox transaccional"),
}
# Full HTML digests from the live catalog before the shared navigation update.
# Keep that exact representation only while the edition still renders identically.
LEGACY_ARTICLE_HTML_DIGESTS = {
    "dev-containers-dotnet-en": "e1cc93b6242a0978ccd251bf9d555fbb69de94e812290b3ebc5cee734ded9c7d",
    "dev-containers-dotnet-es": "a43567330b44985c04117666db32784b491b47dc2b962d81f501530554331152",
    "dev-containers-dotnet-pt": "8d4d16ee6fefe1c46ceb978223c1f93b63108f91b737862a43a49b2681e2ec2a",
    "domain-events-en": "81a72627466a92b96cdb8b9436f1ae0c46759edf5ffb8c8e0771e3f1faf59ae1",
    "domain-events-es": "541a4adc9f3da91bdd862fc14260f49f7d704a29427000f79f78ca49a619a152",
    "domain-events-pt": "031f74ae8dde5aa95fce9c41da81001d81b5803bebf664e46e787796554287cf",
    "ef-core-11-complex-types-en": "f06365a6cf6fc15cf4c468e2df8409786db34648f2d600f128b9ca1c51f988a8",
    "ef-core-11-complex-types-es": "4768fec1deb59275893a0a5f0bdfed5b111f117d7b647e9da8bc84a5449d3429",
    "ef-core-11-complex-types-pt": "a3d793b81bc1bad169279d659e3eee92162c693acab742c5bb7d0021afbcd4e0",
    "software-developer-age-of-ai-en": "3992711ff1af56cfedc5bc88a838160abe4003007e659cbd9f3e893b63f9c3de",
    "software-developer-age-of-ai-es": "c8dad94c87b6afa9c953381e21d1b4e469a7c180c49cc3d38846219c3f114d7a",
    "software-developer-age-of-ai-pt": "6a0a285b178a403745512ecfe000d81a298106cd23cbe624795c93cce1d60d44",
}
FIELDS = {
    "id", "translation_id", "title", "seo_title", "description", "language", "slug", "author",
    "tags", "published_at", "modified_at", "status", "cover_image", "cover_alt", "original_url",
}
REQUIRED = FIELDS - {"seo_title", "modified_at", "cover_image", "cover_alt", "original_url"}
IDENTIFIER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
SLUG = IDENTIFIER
KEY = re.compile(r"([a-z_]+):(?: (.*))?\Z")


class ContentError(ValueError):
    """Invalid editorial source; safe to report with its relative path."""


def topic_label(tag: str, language: str) -> str:
    labels = TOPIC_LABELS.get(tag)
    return labels[tuple(ROUTES).index(language)] if labels else tag.replace("-", " ")


def matches_legacy_article_html(article_id: str, source: str) -> bool:
    expected = LEGACY_ARTICLE_HTML_DIGESTS.get(article_id)
    return expected is not None and hashlib.sha256(source.encode("utf-8")).hexdigest() == expected


def _scalar(value: str, field: str) -> str:
    if value.startswith('"'):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError as error:
            raise ContentError(f"{field}: invalid quoted string") from error
        if not isinstance(decoded, str):
            raise ContentError(f"{field}: expected string")
        return decoded
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ContentError(f"{field}: quote text with JSON double quotes")
    return value


def parse_markdown(source: str) -> tuple[dict, str]:
    lines = source.lstrip("\ufeff").splitlines()
    if not lines or lines[0] != "---":
        raise ContentError("missing front matter")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise ContentError("unclosed front matter") from error
    data: dict[str, str | list[str]] = {}
    current_list = None
    for line in lines[1:end]:
        if line.startswith("  - ") and current_list:
            data[current_list].append(_scalar(line[4:], current_list))
            continue
        match = KEY.fullmatch(line)
        if not match:
            raise ContentError("unsupported front matter syntax")
        key, value = match.groups()
        if key not in FIELDS or key in data:
            raise ContentError(f"unknown or duplicate field: {key}")
        if key == "tags" and value is None:
            data[key] = []
            current_list = key
        elif value is not None:
            data[key] = _scalar(value, key)
            current_list = None
        else:
            raise ContentError(f"{key}: missing value")
    body = "\n".join(lines[end + 1:]).strip()
    return data, body


def _iso_date(value: str, field: str) -> date:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ContentError(f"{field}: expected YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ContentError(f"{field}: invalid date") from error


def validate_article(path: Path, source_root: Path) -> dict:
    relative = path.relative_to(source_root)
    if len(relative.parts) != 2 or relative.suffix != ".md" or relative.parts[0] not in ROUTES:
        raise ContentError(f"invalid source path: {relative}")
    if path.is_symlink():
        raise ContentError(f"symlink source is forbidden: {relative}")
    data, body = parse_markdown(path.read_text(encoding="utf-8"))
    missing = REQUIRED - data.keys()
    if missing:
        raise ContentError(f"{relative}: missing {', '.join(sorted(missing))}")
    for field in ("id", "translation_id", "slug"):
        if not isinstance(data[field], str) or not IDENTIFIER.fullmatch(data[field]):
            raise ContentError(f"{relative}: invalid {field}")
    if relative.stem != data["id"]:
        raise ContentError(f"{relative}: filename must match id")
    if data["language"] != relative.parts[0]:
        raise ContentError(f"{relative}: language must match directory")
    if data["status"] not in {"draft", "published"}:
        raise ContentError(f"{relative}: invalid status")
    for field in ("title", "seo_title", "description", "author"):
        if field in data and (not isinstance(data[field], str) or not data[field].strip()
                              or data[field] != data[field].strip()):
            raise ContentError(f"{relative}: invalid {field}")
    if not isinstance(data["tags"], list) or not data["tags"] or any(
        not isinstance(tag, str) or not IDENTIFIER.fullmatch(tag) for tag in data["tags"]
    ) or len(set(data["tags"])) != len(data["tags"]):
        raise ContentError(f"{relative}: invalid tags")
    published = _iso_date(data["published_at"], "published_at")
    if "modified_at" in data and _iso_date(data["modified_at"], "modified_at") < published:
        raise ContentError(f"{relative}: modified_at precedes published_at")
    original = data.get("original_url")
    if original is not None and (data["language"] != "pt-BR" or not isinstance(original, str)
                                 or not re.fullmatch(r"https://www\.linkedin\.com/pulse/(?:[a-zA-Z0-9_-]|%[0-9A-Fa-f]{2})+/?", original)):
        raise ContentError(f"{relative}: original_url must identify a LinkedIn article of the Portuguese edition")
    if original is not None:
        try:
            slug = unquote(original.rstrip("/").rsplit("/", 1)[1], errors="strict")
        except UnicodeDecodeError as error:
            raise ContentError(f"{relative}: original_url contains invalid UTF-8") from error
        if not slug or any(not (char.isalnum() or char in "_-") for char in slug):
            raise ContentError(f"{relative}: original_url contains an ambiguous slug")
    cover = data.get("cover_image")
    alt = data.get("cover_alt")
    if bool(cover) != bool(alt):
        raise ContentError(f"{relative}: cover_image and cover_alt must appear together")
    if cover and (not isinstance(cover, str) or not re.fullmatch(
        r"/assets/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp)", cover
    )):
        raise ContentError(f"{relative}: invalid cover_image")
    if alt and (not isinstance(alt, str) or not alt.strip() or alt != alt.strip()):
        raise ContentError(f"{relative}: invalid cover_alt")
    if not body:
        raise ContentError(f"{relative}: empty article body")
    data["url"] = ROUTES[data["language"]] + data["slug"] + "/"
    data["body"] = body
    return data


def load_articles(root: Path = ROOT, published_only: bool = True) -> list[dict]:
    """Return validated content; public generators must use published_only=True."""
    source_root = root / SOURCE
    records = []
    ids, urls, translations = set(), set(), set()
    for path in sorted(source_root.rglob("*.md")):
        article = validate_article(path, source_root)
        identity = article["id"]
        url = article["url"]
        translation = (article["translation_id"], article["language"])
        if identity in ids or url in urls or translation in translations:
            raise ContentError(f"duplicate id, URL or translation: {path.relative_to(root)}")
        ids.add(identity)
        urls.add(url)
        translations.add(translation)
        if not published_only or article["status"] == "published":
            records.append(article)
    return records


def published_in_language(articles: list[dict], language: str) -> list[dict]:
    return sorted(
        (item for item in articles if item["language"] == language and item["status"] == "published"),
        key=lambda item: (item["published_at"], item["url"]),
        reverse=True,
    )


def homepage_highlights(articles: list[dict], language: str) -> list[dict]:
    return published_in_language(articles, language)[:4]


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate authorial Markdown content")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    articles = load_articles(args.root, published_only=False)
    print(f"Validated {len(articles)} authorial Markdown article(s).")


if __name__ == "__main__":
    main()
