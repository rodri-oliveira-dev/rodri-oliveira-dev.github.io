#!/usr/bin/env python3
"""Render the static editorial library and homepage selections from existing catalogs.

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
    ("linkedin", "LinkedIn", "pt-BR", "assets/data/newsletter-articles.json", "index.html", "NEWSLETTER_ARTICLES"),
    ("devto", "DEV Community", "en", "assets/data/devto-articles.json", "en/index.html", "COMMUNITY_ARTICLES"),
    ("hashnode", "Hashnode", "es-419", "assets/data/hashnode-articles.json", "es/index.html", "HASHNODE_ARTICLES"),
)
PAGES = {"pt-BR": "publicacoes/index.html", "en": "en/publications/index.html", "es-419": "es/publicaciones/index.html"}
AUTHORIAL_INDEX = {"pt-BR": "/artigos/", "en": "/en/articles/", "es-419": "/es/articulos/"}
LANGUAGE_ORDER = json.loads((ROOT / ".github/site-language-order.json").read_text(encoding="utf-8"))
LANGUAGE_LABELS = {"pt-BR": "PT", "en": "EN", "es-419": "ES"}
SOCIAL_IMAGE = {
    "pt-BR": "rodrigo-de-oliveira-og-pt-br.png",
    "en": "rodrigo-de-oliveira-og-en.png",
    "es-419": "rodrigo-de-oliveira-og.png",
}
COPY = {
    "pt-BR": {"title": "Artigos", "description": "Meus artigos sobre arquitetura de software, .NET, sistemas distribuídos e engenharia.",
              "eyebrow": "Publicações", "lead": "Compartilho experiências, análises e reflexões sobre arquitetura de software, .NET, sistemas distribuídos e práticas de engenharia. Escrevo para explorar desafios técnicos, discutir alternativas e continuar aprendendo.",
              "search": "Buscar artigos", "empty": "Nenhum artigo corresponde à busca.",
              "home": "Início", "resume": "Currículo", "services": "Serviços", "back": "Voltar ao portfólio"},
    "en": {"title": "Articles", "description": "My articles on software architecture, .NET, distributed systems, and engineering.",
           "eyebrow": "Publications", "lead": "I share practical insights and reflections on software architecture, .NET, distributed systems, and engineering practices. I write about technical challenges, design decisions, and lessons learned along the way.",
           "search": "Search articles", "empty": "No articles match your search.",
           "home": "Home", "resume": "Resume", "services": "Services", "back": "Back to portfolio"},
    "es-419": {"title": "Artículos", "description": "Mis artículos sobre arquitectura de software, .NET, sistemas distribuidos e ingeniería.",
               "eyebrow": "Publicaciones", "lead": "Comparto experiencias, análisis y reflexiones sobre arquitectura de software, .NET, sistemas distribuidos y prácticas de ingeniería. Escribo para explorar desafíos técnicos, analizar alternativas y seguir aprendiendo.",
               "search": "Buscar artículos", "empty": "Ningún artículo coincide con la búsqueda.",
               "home": "Inicio", "resume": "Currículo", "services": "Servicios", "back": "Volver al portafolio"},
}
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
    for source, platform, _, catalog, _, _ in SOURCES:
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


def page_html(locale: str, publications: list[dict]) -> str:
    c = COPY[locale]
    publications = [item for item in publications if item["language"] == locale]
    route = "/" + PAGES[locale].removesuffix("index.html")
    canonical = "https://rodrioliveira.com" + route
    social_image = "https://rodrioliveira.com/assets/social/" + SOCIAL_IMAGE[locale]
    alternates = "\n".join(
        f'  <link rel="alternate" hreflang="{language}" href="https://rodrioliveira.com/{PAGES[code].removesuffix("index.html")}">'
        for language, code in (("pt-BR", "pt-BR"), ("en", "en"), ("es", "es-419"), ("x-default", "pt-BR"))
    )
    home = "/" if locale == "pt-BR" else "/" + locale.split("-")[0] + "/"
    resume = {"pt-BR": "/curriculo/", "en": "/en/resume/", "es-419": "/es/curriculo/"}[locale]
    services = {"pt-BR": "/servicos/", "en": "/en/services/", "es-419": "/es/servicios/"}[locale]
    languages = "".join(
        f'<a class="lang-link{" active" if code == locale else ""}" href="/{PAGES[code].removesuffix("index.html")}" lang="{code}"'
        + (' aria-current="page"' if code == locale else "") + f'>{LANGUAGE_LABELS[code]}</a>'
        for code in LANGUAGE_ORDER
    )
    cards = "\n".join(render_card(item, locale) for item in publications)
    empty_hidden = " hidden" if publications else ""
    skip = {"pt-BR": "Ir para o conteúdo", "en": "Skip to content", "es-419": "Ir al contenido"}[locale]
    language_label = {"pt-BR": "Idioma", "en": "Language", "es-419": "Idioma"}[locale]
    structured_data = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage",
                                  "@id": canonical + "#collection", "url": canonical, "name": c["title"],
                                  "description": c["description"], "inLanguage": locale,
                                  "isPartOf": {"@id": "https://rodrioliveira.com/#website"}},
                                 ensure_ascii=False, separators=(",", ":"))
    return f'''<!doctype html>
<html lang="{locale}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'; upgrade-insecure-requests">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta name="color-scheme" content="dark"><meta name="theme-color" content="#070b14">
  <title>{c['title']} | Rodrigo de Oliveira</title>
  <meta name="description" content="{c['description']}">
  <link rel="canonical" href="{canonical}">
{alternates}
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="stylesheet" href="/assets/css/site.css">
  <link rel="stylesheet" href="/assets/css/mobile-enhancements.css">
  <link rel="stylesheet" href="/assets/css/contrast.css">
  <link rel="stylesheet" href="/assets/css/editorial.css">
  <meta property="og:type" content="website"><meta property="og:site_name" content="Rodrigo de Oliveira">
  <meta property="og:title" content="{c['title']} | Rodrigo de Oliveira">
  <meta property="og:description" content="{c['description']}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{social_image}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{c['title']} | Rodrigo de Oliveira">
  <meta name="twitter:description" content="{c['description']}">
  <meta name="twitter:image" content="{social_image}">
  <script type="application/ld+json">{structured_data}</script>
  <script src="/assets/js/contrast.js" defer></script>
</head>
<body>
  <a class="skip-link" href="#main">{skip}</a>
  <header class="site-header"><div class="container header-inner">
    <a class="brand" href="{home}" aria-label="Rodrigo de Oliveira"><span class="brand-symbol brand-symbol-image" aria-hidden="true"></span><span class="brand-name">Rodrigo de Oliveira</span></a>
    <nav class="nav" aria-label="{c['title']}"><a href="{home}">{c['home']}</a><a href="{resume}">{c['resume']}</a><a href="{AUTHORIAL_INDEX[locale]}">{c['title']}</a><a href="{canonical.removeprefix('https://rodrioliveira.com')}">{c['eyebrow']}</a><a href="{services}">{c['services']}</a></nav>
    <div class="language-switcher" role="group" aria-label="{language_label}">{languages}</div>
  </div></header>
  <main id="main" class="section editorial-library"><div class="container">
    <p class="eyebrow">{c['eyebrow']}</p><h1>{c['title']}</h1>
    <p class="editorial-lead">{c['lead']}</p>
    <div class="editorial-search" hidden><label for="publication-search">{c['search']}</label><input id="publication-search" type="search" autocomplete="off"></div>
    <p class="editorial-no-results"{empty_hidden} role="status">{c['empty']}</p>
    <div class="editorial-list" id="publications">
<!-- EDITORIAL_PUBLICATIONS:START -->
{cards}
<!-- EDITORIAL_PUBLICATIONS:END -->
    </div>
  </div></main>
  <footer class="site-footer"><div class="container footer-inner"><span>© Rodrigo de Oliveira</span><a class="text-link" href="{home}">{c['back']}</a></div></footer>
  <script src="/assets/js/site.js" defer></script>
  <script src="/assets/js/pwa-register.js" defer></script>
  <script src="/assets/js/editorial-search.js" defer></script>
</body>
</html>
'''


def main() -> None:
    publications = load_publications()
    for locale, page in PAGES.items():
        path = ROOT / page
        path.parent.mkdir(parents=True, exist_ok=True)
        rendered = page_html(locale, publications)
        if not path.exists() or path.read_text(encoding="utf-8") != rendered:
            path.write_text(rendered, encoding="utf-8")
    for source, _, locale, _, home, marker in SOURCES:
        selection = [item for item in publications if item["source"] == source and item["language"] == locale][:4]
        replace_block(ROOT / home, marker, "\n".join(render_card(item, locale, "h3") for item in selection))
    print(f"Rendered {len(publications)} distinct publication URLs in three library pages and three homepage selections.")


if __name__ == "__main__":
    main()
