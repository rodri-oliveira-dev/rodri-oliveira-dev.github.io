#!/usr/bin/env python3
"""Synchronize structured data, RSS discovery, and sitemap metadata."""

from __future__ import annotations

import json
import re
from html import unescape
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from editorial_catalog import article_language
from editorial_content import ROUTES as AUTHORIAL_ROUTES, homepage_highlights, load_articles as load_authorial_articles
from site_domain import load_domain_config
from webmcp_origin_trial import meta_line, synchronize_meta

ROOT = Path(__file__).resolve().parents[2]


def write_utf8_lf_if_changed(path: Path, content: str) -> None:
    """Keep generated files stable across platforms and unchanged runs."""
    data = content.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    if not path.is_file() or path.read_bytes() != data:
        path.write_bytes(data)


DATA_PATH = ROOT / "assets/data/newsletter-articles.json"
PT_INDEX = ROOT / "index.html"
EN_INDEX = ROOT / "en/index.html"
ES_INDEX = ROOT / "es/index.html"
SITEMAP_PATH = ROOT / "sitemap.xml"
AUTHORIAL_INDEX_PAGES = {
    language: ROOT / route.lstrip("/") / "index.html"
    for language, route in AUTHORIAL_ROUTES.items()
}
PRIVACY_PAGE = ROOT / "privacidade-web-push/index.html"
NOTIFICATIONS_PAGE = ROOT / "notificacoes/index.html"
RESUME_PAGES = {
    "pt-BR": ROOT / "curriculo/index.html",
    "en": ROOT / "en/resume/index.html",
    "es-419": ROOT / "es/curriculo/index.html",
}
SERVICE_PAGES = {
    "pt-BR": ROOT / "servicos/index.html",
    "en": ROOT / "en/services/index.html",
    "es-419": ROOT / "es/servicios/index.html",
}
SITE_URL = load_domain_config()["canonicalOrigin"] + "/"
SERVICE_URLS = {
    "pt-BR": f"{SITE_URL}servicos/",
    "en": f"{SITE_URL}en/services/",
    "es-419": f"{SITE_URL}es/servicios/",
}
RESUME_URLS = {
    "pt-BR": f"{SITE_URL}curriculo/",
    "en": f"{SITE_URL}en/resume/",
    "es-419": f"{SITE_URL}es/curriculo/",
}
RESUME_URL = RESUME_URLS["pt-BR"]
EN_URL = f"{SITE_URL}en/"
ES_URL = f"{SITE_URL}es/"
PT_FEED_URL = f"{SITE_URL}newsletter/feed.xml"
PERSON_PROFILES = [
    "https://github.com/rodri-oliveira-dev",
    "https://www.linkedin.com/in/rodri-oliveira-dev",
    "https://dev.to/rodri-oliveira-dev",
    "https://medium.com/@rodrigodotnet",
    "https://www.nuget.org/profiles/rodri-oliveira-dev",
    "https://hashnode.com/@rodri-oliveira-dev",
    "https://linktr.ee/rodri.oliveira.dev",
    "https://threads.net/@rodri.oliveira.dev",
    "https://x.com/rodrioliveirait",
    "https://www.reddit.com/user/RodriOliveira/",
    "https://www.youtube.com/@rodrigodotnet",
    "https://hub.docker.com/u/rodrigodotnet",
]
# Only public handles and personal profiles established by the owner's public links.
# Organizations, projects, newsletters and package pages are separate entities.
# The additional crops are discovery assets, not replacements for the displayed portrait.
PERSON_IMAGE_FILES = [
    "rodrigo-about.webp",
    "rodrigo-about-1x1.webp",
    "rodrigo-about-4x3.webp",
    "rodrigo-about-16x9.webp",
]
# Explicit roles only for repositories supported by published project evidence.
PROJECT_ROLES = {
    "https://github.com/rodri-oliveira-dev/adr-guard": ("creator", "maintainer"),
    "https://github.com/rodri-oliveira-dev/Dapper-FluentMap": ("maintainer",),
    "https://github.com/rodri-oliveira-dev/ReliableWebhooks": ("maintainer",),
    "https://github.com/rodri-oliveira-dev/engenharia-dotnet": ("creator", "maintainer"),
    "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io": ("creator", "maintainer"),
    "https://github.com/rodri-oliveira-dev/dotnet-observability-lab": ("maintainer",),
    "https://github.com/rodri-oliveira-dev/repo-status-dashboard": ("maintainer",),
}
# These two case studies have topical about lists; preserve the topics and
# introduce a source entity as a separate mention, not as a replacement.
TOPICAL_CASE_PROJECTS = {
    "dotnet-observability-lab": ("DotNet Observability Lab", "dotnet-observability-lab"),
    "repo-control-center": ("Repo Control Center", "repo-status-dashboard"),
}
BOOK_REPOSITORY = "https://github.com/rodri-oliveira-dev/engenharia-dotnet"

PERSON_ALTERNATE_NAMES = ["rodri-oliveira-dev", "rodri.oliveira.dev", "rodrigodotnet", "rodrioliveirait", "RodriOliveira"]
NEWSLETTER_URL = (
    "https://www.linkedin.com/newsletters/"
    "caf%C3%A9-com-c%C3%B3digo-6880618748047314945/"
)
PERSON_ID = f"{SITE_URL}#person"
WEBSITE_ID = f"{SITE_URL}#website"
PT_PROFILE_ID = f"{SITE_URL}#profile"
EN_PROFILE_ID = f"{EN_URL}#profile"
ES_PROFILE_ID = f"{ES_URL}#profile"

LANGUAGE_VARIANTS = {
    "pt-BR": {
        "html": "pt-BR",
        "hreflang": "pt-BR",
        "index": PT_INDEX,
        "url": SITE_URL,
        "case_root": ROOT / "case-studies",
        "case_url": f"{SITE_URL}case-studies/",
        "profile_id": PT_PROFILE_ID,
    },
    "en": {
        "html": "en",
        "hreflang": "en",
        "index": EN_INDEX,
        "url": EN_URL,
        "case_root": ROOT / "en/case-studies",
        "case_url": f"{EN_URL}case-studies/",
        "profile_id": EN_PROFILE_ID,
    },
    "es-419": {
        "html": "es-419",
        "hreflang": "es",
        "index": ES_INDEX,
        "url": ES_URL,
        "case_root": ROOT / "es/case-studies",
        "case_url": f"{ES_URL}case-studies/",
        "profile_id": ES_PROFILE_ID,
    },
}

SEO_START = "  <!-- SEO_STRUCTURED_DATA:START -->"
SEO_END = "  <!-- SEO_STRUCTURED_DATA:END -->"
RSS_DISCOVERY_PATTERN = re.compile(
    r'^[ \t]*<link rel="alternate" type="application/rss\+xml"[^>]*>[ \t]*\n',
    re.MULTILINE,
)
HREFLANG_BLOCK_PATTERN = re.compile(
    r'(?:^[ \t]*<link rel="alternate" hreflang="[^"]+" href="[^"]+">[ \t]*$\n?)+',
    re.MULTILINE,
)
JSON_LD_PATTERN = re.compile(
    r'(?P<open><script type="application/ld\+json">)\s*(?P<payload>\{.*?\})\s*(?P<close></script>)',
    re.DOTALL,
)


def rss_discovery(language: str) -> str:
    newsletter = ('  <link rel="alternate" type="application/rss+xml" hreflang="pt-BR" '
                  f'title="Café com código — RSS" href="{PT_FEED_URL}">')
    title = {"pt-BR": "Artigos RSS", "en": "Articles RSS", "es-419": "Artículos RSS"}[language]
    url = SITE_URL.rstrip("/") + AUTHORIAL_ROUTES[language] + "feed.xml"
    return (f'  <link rel="alternate" type="application/rss+xml" hreflang="{language}" '
            f'title="{title}" href="{url}">\n{newsletter}')


def existing_home_variants() -> dict[str, dict]:
    """Return configured home variants that exist on disk."""
    return {
        language: variant
        for language, variant in LANGUAGE_VARIANTS.items()
        if variant["index"].is_file()
    }


def article_url(article: dict) -> str:
    return (article.get("finalUrl") or article.get("url") or "").strip()


def load_articles() -> list[dict]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("newsletter-articles.json deve conter uma lista.")

    valid: list[dict] = []
    for article in raw:
        if not isinstance(article, dict):
            continue
        title = str(article.get("title") or "").strip()
        published_at = str(article.get("publishedAt") or "").strip()
        url = article_url(article)
        if not title or not published_at or not url or article_language(article.get("language")) != "pt-BR":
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
    return valid


def article_nodes(articles: list[dict]) -> tuple[list[dict], list[dict]]:
    nodes: list[dict] = []
    refs: list[dict] = []

    for article in articles[:4]:
        url = article_url(article)
        node_id = f"{url}#article"
        node: dict = {
            "@type": "Article",
            "@id": node_id,
            "url": url,
            "headline": str(article["title"]).strip(),
            "datePublished": str(article["publishedAt"]).strip(),
            "inLanguage": "pt-BR",
            "author": {"@id": PERSON_ID},
            "isPartOf": {
                "@type": "Periodical",
                "name": "Café com código",
                "url": NEWSLETTER_URL,
            },
        }
        description = str(article.get("description") or "").strip()
        if description:
            node["description"] = description
        nodes.append(node)
        refs.append({"@id": node_id})

    return nodes, refs


def authorial_article_nodes(articles: list[dict], language: str) -> tuple[list[dict], list[dict]]:
    nodes = []
    refs = []
    for article in homepage_highlights(articles, language):
        url = SITE_URL.rstrip("/") + article["url"]
        node_id = f"{url}#article"
        nodes.append({
            "@type": "Article",
            "@id": node_id,
            "url": url,
            "headline": article["title"],
            "description": article["description"],
            "datePublished": article["published_at"],
            "inLanguage": language,
            "author": {"@id": PERSON_ID},
            "isPartOf": {"@id": WEBSITE_ID},
        })
        refs.append({"@id": node_id})
    return nodes, refs


def person_identity() -> dict:
    """Return the shared, evidence-backed identity for every full Person node."""
    return {
        "@id": PERSON_ID,
        "name": "Rodrigo de Oliveira",
        "url": SITE_URL,
        "alternateName": PERSON_ALTERNATE_NAMES,
        "sameAs": PERSON_PROFILES,
        "image": [f"{SITE_URL}assets/profile/{filename}" for filename in PERSON_IMAGE_FILES],
        # Current employer and education appear in all three public resumes.
        "worksFor": {"@type": "Organization", "name": "CI&T"},
        "hasOccupation": {"@type": "Occupation", "name": "Software Architect"},
        "alumniOf": [
            {"@type": "CollegeOrUniversity", "name": "UNIP"},
            {"@type": "CollegeOrUniversity", "name": "UNINTER"},
        ],
    }


def person_node(language: str) -> dict:
    is_pt = language == "pt-BR"
    is_es = language == "es-419"

    return {
        "@type": "Person",
        **person_identity(),
        # Keep the official current role unchanged across localized profiles.
        "jobTitle": "Senior Software Architect",
        "email": "mailto:rodrigodotnet@outlook.com",
        "description": (
            "Arquiteto de Software Sênior com mais de 20 anos de experiência em "
            "modernização, .NET, sistemas distribuídos, integrações e cloud."
            if is_pt
            else (
                "Arquitecto de Software Senior con más de 20 años de experiencia en "
                "modernización, .NET, sistemas distribuidos, integraciones y plataformas en la nube."
                if is_es
                else "Senior Software Architect with more than 20 years of experience in "
                "modernization, .NET, distributed systems, integrations, and cloud."
            )
        ),
        "knowsAbout": (
            [
                "Arquitetura de Software",
                ".NET",
                "C#",
                "Sistemas Distribuídos",
                "Integração de Sistemas e APIs",
                "Modernização de Sistemas Legados",
                "Domain-Driven Design",
                "Cloud Computing",
                "GCP",
                "AWS",
                "Arquitetura Orientada a Eventos",
                "APIs",
                "Observabilidade",
                "Segurança de Software",
                "Manutenibilidade",
                "Reliability Engineering",
                "Qualidade de Software",
                "Engenharia de Software Assistida por IA",
                "Agentic Engineering",
                "Governança Arquitetural",
                "Infraestrutura como Código",
                "Terraform",
            ]
            if is_pt
            else ([
                "Arquitectura de Software",
                ".NET",
                "C#",
                "Sistemas Distribuidos",
                "Integración de Sistemas y APIs",
                "Modernización de Sistemas Legados",
                "Domain-Driven Design",
                "Cloud Computing",
                "GCP",
                "AWS",
                "Arquitectura Orientada a Eventos",
                "Diseño de APIs",
                "Observabilidad",
                "Seguridad de Software",
                "Mantenibilidad",
                "Ingeniería de Confiabilidad",
                "Calidad de Software",
                "Ingeniería de Software Asistida por IA",
                "Agentic Engineering",
                "Gobernanza Arquitectónica",
                "Infraestructura como Código",
                "Terraform",
            ] if is_es else [
                "Software Architecture",
                ".NET",
                "C#",
                "Distributed Systems",
                "Systems Integration and APIs",
                "Legacy System Modernization",
                "Domain-Driven Design",
                "Cloud Computing",
                "GCP",
                "AWS",
                "Event-Driven Architecture",
                "API Design",
                "Observability",
                "Software Security",
                "Maintainability",
                "Reliability Engineering",
                "Software Quality",
                "AI-Assisted Software Engineering",
                "Agentic Engineering",
                "Architecture Governance",
                "Infrastructure as Code",
                "Terraform",
            ])
        ),
    }


def structured_data(
    language: str,
    articles: list[dict],
    available_languages: tuple[str, ...] | None = None,
) -> dict:
    is_pt = language == "pt-BR"
    is_es = language == "es-419"
    variant = LANGUAGE_VARIANTS[language]
    page_url = variant["url"]
    profile_id = variant["profile_id"]
    if is_pt:
        article_graph, article_refs = article_nodes(articles)
    else:
        article_graph, article_refs = authorial_article_nodes(articles, language)
    available_languages = available_languages or tuple(existing_home_variants())

    website = {
        "@type": "WebSite",
        "@id": WEBSITE_ID,
        "url": SITE_URL,
        "name": "Rodrigo de Oliveira",
        "alternateName": "Rodrigo de Oliveira — Senior Software Architect",
        "inLanguage": list(available_languages),
        "publisher": {"@id": PERSON_ID},
    }

    profile: dict = {
        "@type": "ProfilePage",
        "@id": profile_id,
        "url": page_url,
        "name": (
            "Rodrigo de Oliveira — Arquiteto de Software Sênior"
            if is_pt
            else (
                "Rodrigo de Oliveira — Arquitecto de Software Senior"
                if is_es
                else "Rodrigo de Oliveira — Senior Software Architect"
            )
        ),
        "inLanguage": language,
        "isPartOf": {"@id": WEBSITE_ID},
        "mainEntity": {"@id": PERSON_ID},
    }
    if article_refs:
        profile["hasPart"] = article_refs

    return {
        "@context": "https://schema.org",
        "@graph": [
            website,
            profile,
            person_node(language),
            *article_graph,
        ],
    }


def structured_block(
    language: str,
    articles: list[dict],
    available_languages: tuple[str, ...] | None = None,
) -> str:
    payload = json.dumps(
        structured_data(
            language,
            articles,
            available_languages,
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    indented = "\n".join(f"  {line}" for line in payload.splitlines())
    return (
        f"{SEO_START}\n"
        '  <script type="application/ld+json">\n'
        f"{indented}\n"
        "  </script>\n"
        f"{SEO_END}"
    )


def replace_structured_data(
    html: str,
    language: str,
    articles: list[dict],
    available_languages: tuple[str, ...] | None = None,
) -> str:
    block = structured_block(
        language,
        articles,
        available_languages,
    )

    if SEO_START in html and SEO_END in html:
        before, remainder = html.split(SEO_START, 1)
        _, after = remainder.split(SEO_END, 1)
        return f"{before}{block}{after}"

    pattern = re.compile(
        r'  <script type="application/ld\+json">\s*\{.*?\}\s*</script>',
        re.DOTALL,
    )
    updated, count = pattern.subn(block, html, count=1)
    if count != 1:
        raise SystemExit(f"JSON-LD principal não encontrado para {language}.")
    return updated


def ensure_rss_discovery(html: str, language: str) -> str:
    expected = rss_discovery(language)
    anchor = f'  <link rel="alternate" hreflang="x-default" href="{SITE_URL}">'
    if anchor not in html:
        raise SystemExit("Link hreflang x-default não encontrado para inserir RSS discovery.")
    without_feeds = RSS_DISCOVERY_PATTERN.sub("", html)
    return without_feeds.replace(anchor, f"{anchor}\n{expected}", 1)


def synchronize_hreflang(html: str, variants: dict[str, str]) -> str:
    """Replace hreflang links using only page variants known to exist."""
    links = [
        f'  <link rel="alternate" hreflang="{LANGUAGE_VARIANTS[language]["hreflang"]}" href="{url}">'
        for language, url in variants.items()
    ]
    links.append(
        f'  <link rel="alternate" hreflang="x-default" href="{variants["pt-BR"]}">'
    )
    block = "\n".join(links) + "\n"
    updated, count = HREFLANG_BLOCK_PATTERN.subn(block, html, count=1)
    if count != 1:
        raise SystemExit("Bloco hreflang não encontrado para sincronização.")
    return updated


def synchronize_html(
    path: Path,
    language: str,
    articles: list[dict],
    available_languages: tuple[str, ...],
) -> None:
    html = path.read_text(encoding="utf-8")
    html = ensure_rss_discovery(html, language)
    if "es-419" in available_languages:
        html = synchronize_hreflang(
            html,
            {
                code: LANGUAGE_VARIANTS[code]["url"]
                for code in available_languages
            },
        )
    html = replace_structured_data(
        html,
        language,
        articles,
        available_languages,
    )
    write_utf8_lf_if_changed(path, html)




def existing_service_variants() -> dict[str, Path]:
    """Return complete service translations, or fail on partial coverage."""
    existing = {language: path for language, path in SERVICE_PAGES.items() if path.is_file()}
    if existing and len(existing) != len(SERVICE_PAGES):
        missing = sorted(set(SERVICE_PAGES) - set(existing))
        raise SystemExit(f"Service-page translations are incomplete: {missing}.")
    return existing


def existing_resume_variants() -> dict[str, Path]:
    """Return all localized resumes, or fail when publication is incomplete."""
    existing = {language: path for language, path in RESUME_PAGES.items() if path.is_file()}
    if existing and len(existing) != len(RESUME_PAGES):
        missing = sorted(set(RESUME_PAGES) - set(existing))
        raise SystemExit(f"Resume translations are incomplete: {missing}.")
    return existing


def synchronize_resume_identity(path: Path) -> None:
    """Use the same identity as the homepages while preserving the resume graph."""
    html = path.read_text(encoding="utf-8")
    match = JSON_LD_PATTERN.search(html)
    if not match:
        raise SystemExit(f"Missing resume JSON-LD: {path}")
    graph = json.loads(match.group("payload"))
    person, = (node for node in graph["@graph"] if node.get("@type") == "Person")
    person.update(person_identity())
    profile, = (node for node in graph["@graph"] if node.get("@type") == "ProfilePage")
    profile["isPartOf"] = {"@id": WEBSITE_ID}
    payload = json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    start, end = match.span("payload")
    write_utf8_lf_if_changed(path, html[:start] + payload + html[end:])


def service_structured_data(language: str, html: str) -> dict:
    """Describe the actual published professional page, without fabricated offers."""
    title = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
    description = re.search(r'<meta name="description" content="([^"]+)">', html)
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.DOTALL)
    services = re.findall(
        r'<article class="services-card">.*?<h3>(.*?)</h3>',
        html, re.DOTALL,
    )
    if not all((title, description, heading)) or len(services) != 4:
        raise SystemExit(f"Invalid service-page SEO source content: {language}.")

    def plain(value: str) -> str:
        """Remove inline HTML and decode entities from public headings."""
        return unescape(re.sub(r"<[^>]+>", "", value)).strip()

    url = SERVICE_URLS[language]
    page_id = f"{url}#webpage"
    service_id = f"{url}#service"
    breadcrumb_id = f"{url}#breadcrumb"
    page_title = plain(title.group(1))
    page_description = unescape(description.group(1)).strip()
    service_name = plain(heading.group(1))
    labels = {
        "pt-BR": ("Início", "Serviços"),
        "en": ("Home", "Services"),
        "es-419": ("Inicio", "Servicios"),
    }
    home_label, service_label = labels[language]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": page_id,
                "url": url,
                "name": page_title,
                "description": page_description,
                "inLanguage": language,
                "isPartOf": {"@id": WEBSITE_ID},
                "mainEntity": {"@id": service_id},
                "breadcrumb": {"@id": breadcrumb_id},
            },
            {
                "@type": "Service",
                "@id": service_id,
                "name": service_name,
                "description": page_description,
                "serviceType": [plain(item) for item in services],
                "provider": {"@id": PERSON_ID},
                "mainEntityOfPage": {"@id": page_id},
            },
            {
                "@type": "BreadcrumbList",
                "@id": breadcrumb_id,
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": home_label,
                        "item": LANGUAGE_VARIANTS[language]["url"],
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": service_label,
                        "item": url,
                    },
                ],
            },
        ],
    }


def synchronize_service_page(language: str, path: Path) -> None:
    """Synchronize localized service hreflang and content-backed JSON-LD."""
    html = path.read_text(encoding="utf-8")
    urls = {code: SERVICE_URLS[code] for code in SERVICE_PAGES}

    if HREFLANG_BLOCK_PATTERN.search(html):
        html = synchronize_hreflang(html, urls)
    else:
        canonical = f'  <link rel="canonical" href="{SERVICE_URLS[language]}">'
        if html.count(canonical) != 1:
            raise SystemExit(f"Service canonical missing or duplicated: {language}.")
        alternates = "\n".join(
            f'  <link rel="alternate" hreflang="{LANGUAGE_VARIANTS[code]["hreflang"]}" href="{url}">'
            for code, url in urls.items()
        )
        alternates += (
            f'\n  <link rel="alternate" hreflang="x-default" '
            f'href="{SERVICE_URLS["pt-BR"]}">'
        )
        html = html.replace(canonical, canonical + "\n" + alternates, 1)

    payload = service_structured_data(language, html)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    indented = "\n".join("  " + line for line in rendered.splitlines())
    start = "  <!-- SEO_SERVICES_STRUCTURED_DATA:START -->"
    end = "  <!-- SEO_SERVICES_STRUCTURED_DATA:END -->"
    block = (
        f'{start}\n  <script type="application/ld+json">\n'
        f'{indented}\n  </script>\n{end}'
    )
    if start in html and end in html:
        before, remainder = html.split(start, 1)
        _, after = remainder.split(end, 1)
        html = before + block + after
    else:
        html = html.replace("</head>", block + "\n</head>", 1)
    write_utf8_lf_if_changed(path, html)


def service_sitemap_blocks(
    paths: dict[str, Path],
    today: str,
    existing_lastmods: dict[str, str],
) -> str:
    """Build reciprocal service entries with lastmod from Git and existing sitemap."""
    if not paths:
        return ""
    alternate_links = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[code]["hreflang"]}" href="{escape(SERVICE_URLS[code])}"/>'
        for code in paths
    )
    alternate_links += (
        f'\n    <xhtml:link rel="alternate" hreflang="x-default" '
        f'href="{escape(SERVICE_URLS["pt-BR"])}"/>'
    )
    return "\n".join(
        f'''  <url>
    <loc>{escape(SERVICE_URLS[code])}</loc>
{alternate_links}
    <lastmod>{max_date(page_lastmod(SERVICE_URLS[code], path, today, existing_lastmods), git_last_modified(path))}</lastmod>
  </url>'''
        for code, path in paths.items()
    )


def resume_sitemap_blocks(
    paths: dict[str, Path],
    today: str,
    existing_lastmods: dict[str, str],
) -> str:
    """Build reciprocal resume entries for every published language."""
    if not paths:
        return ""
    alternate_links = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[code]["hreflang"]}" href="{escape(RESUME_URLS[code])}"/>'
        for code in paths
    )
    alternate_links += (
        f'\n    <xhtml:link rel="alternate" hreflang="x-default" '
        f'href="{escape(RESUME_URLS["pt-BR"])}"/>'
    )
    return "\n".join(
        f'''  <url>
    <loc>{escape(RESUME_URLS[code])}</loc>
{alternate_links}
    <lastmod>{max_date(page_lastmod(RESUME_URLS[code], path, today, existing_lastmods), git_last_modified(path))}</lastmod>
  </url>'''
        for code, path in paths.items()
    )
def git_last_modified(path: Path) -> str:
    relative = path.relative_to(ROOT).as_posix()
    try:
        output = subprocess.check_output(
            ["git", "log", "-1", "--format=%cs", "--", relative],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if output:
            date.fromisoformat(output)
            return output
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        pass
    return datetime.now(timezone.utc).date().isoformat()


def file_was_dirty(path: Path) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", relative],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if tracked.returncode != 0:
            return path.exists()
        result = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", relative],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return result.returncode != 0
    except FileNotFoundError:
        return False


def max_date(*values: str) -> str:
    parsed = [date.fromisoformat(value) for value in values if value]
    return max(parsed).isoformat()


def load_sitemap_lastmods() -> dict[str, str]:
    """Read committed lastmod values before regenerating the sitemap."""
    if not SITEMAP_PATH.exists():
        return {}

    try:
        root = ET.parse(SITEMAP_PATH).getroot()
    except ET.ParseError as error:
        raise SystemExit(f"Invalid sitemap XML: {error}") from error

    lastmods: dict[str, str] = {}
    for entry in root.findall("{*}url"):
        url = (entry.findtext("{*}loc") or "").strip()
        lastmod = (entry.findtext("{*}lastmod") or "").strip()
        if not url or not lastmod:
            continue
        try:
            date.fromisoformat(lastmod)
        except ValueError as error:
            raise SystemExit(f"Invalid sitemap lastmod for {url}: {lastmod}") from error
        lastmods[url] = lastmod
    return lastmods


def page_lastmod(
    url: str,
    path: Path,
    today: str,
    existing_lastmods: dict[str, str],
) -> str:
    """Resolve lastmod without changing clean pages when the calendar advances."""
    if file_was_dirty(path):
        return today
    existing_lastmod = existing_lastmods.get(url)
    return existing_lastmod if existing_lastmod else git_last_modified(path)


def authorial_sitemap_blocks(today: str, existing_lastmods: dict[str, str], root: Path = ROOT) -> str:
    """Index only generated pages whose Markdown source is published."""
    articles = load_authorial_articles(root)
    groups: dict[str, dict[str, dict]] = {}
    for article in articles:
        groups.setdefault(article["translation_id"], {})[article["language"]] = article
    active_languages = {article["language"] for article in articles}
    index_urls = {language: SITE_URL.rstrip("/") + route for language, route in AUTHORIAL_ROUTES.items()
                  if language in active_languages}
    blocks = []
    for language, route in AUTHORIAL_ROUTES.items():
        path = root / route.lstrip("/") / "index.html"
        if not path.is_file():
            raise SystemExit(f"Missing authorial index: {path}")
        if language not in active_languages:
            continue
        url = index_urls[language]
        alternates = "\n".join(
            f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[code]["hreflang"]}" href="{escape(index_urls[code])}"/>'
            for code in AUTHORIAL_ROUTES if code in active_languages
        )
        if "pt-BR" in active_languages:
            alternates += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{escape(index_urls["pt-BR"])}"/>'
        blocks.append(f'''  <url>
    <loc>{escape(url)}</loc>
{alternates}
    <lastmod>{page_lastmod(url, path, today, existing_lastmods)}</lastmod>
  </url>''')
    for article in articles:
        variants = groups[article["translation_id"]]
        path = root / article["url"].lstrip("/") / "index.html"
        if not path.is_file():
            raise SystemExit(f"Missing published authorial page: {path}")
        url = SITE_URL.rstrip("/") + article["url"]
        alternates = "\n".join(
            f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[code]["hreflang"]}" href="{escape(SITE_URL.rstrip("/") + variants[code]["url"])}"/>'
            for code in AUTHORIAL_ROUTES if code in variants
        )
        if "pt-BR" in variants:
            alternates += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{escape(SITE_URL.rstrip("/") + variants["pt-BR"]["url"])}"/>'
        lastmod = article.get("modified_at") or article["published_at"]
        if url in existing_lastmods:
            lastmod = max_date(lastmod, existing_lastmods[url], page_lastmod(url, path, today, existing_lastmods))
        blocks.append(f'''  <url>
    <loc>{escape(url)}</loc>
{alternates}
    <lastmod>{lastmod}</lastmod>
  </url>''')
    return "\n".join(blocks)


def discover_case_studies(
    require_complete_spanish: bool = True,
) -> list[tuple[str, dict[str, Path]]]:
    """Return matching translations, requiring complete Spanish coverage by default."""
    pages = {
        language: {
            path.parent.name: path
            for path in variant["case_root"].glob("*/index.html")
        }
        for language, variant in LANGUAGE_VARIANTS.items()
    }
    pt_pages = pages["pt-BR"]
    en_pages = pages["en"]
    es_pages = pages["es-419"]

    missing_en = sorted(set(pt_pages) - set(en_pages))
    missing_pt = sorted(set(en_pages) - set(pt_pages))
    if missing_en or missing_pt:
        raise SystemExit(
            "Case studies must be bilingual pairs. "
            f"Missing EN: {missing_en}; missing PT-BR: {missing_pt}."
        )

    orphan_es = sorted(set(es_pages) - set(pt_pages))
    if orphan_es:
        raise SystemExit(f"Spanish case studies without PT-BR/EN source: {orphan_es}.")
    if require_complete_spanish and (
        not ES_INDEX.is_file() or set(es_pages) != set(pt_pages)
    ):
        missing_es = sorted(set(pt_pages) - set(es_pages))
        raise SystemExit(
            "Spanish coverage is incomplete. "
            f"Homepage exists: {ES_INDEX.is_file()}; missing case studies: {missing_es}."
        )

    discovered = []
    for slug in sorted(pt_pages):
        variants = {"pt-BR": pt_pages[slug], "en": en_pages[slug]}
        if slug in es_pages:
            variants["es-419"] = es_pages[slug]
        discovered.append((slug, variants))
    return discovered


def case_study_sitemap_block(
    slug: str,
    paths: dict[str, Path],
    today: str,
    existing_lastmods: dict[str, str],
) -> str:
    urls = {
        language: f'{LANGUAGE_VARIANTS[language]["case_url"]}{slug}/'
        for language in paths
    }
    alternates = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[language]["hreflang"]}" href="{escape(url)}"/>'
        for language, url in urls.items()
    )
    alternates = (
        f'{alternates}\n    <xhtml:link rel="alternate" hreflang="x-default" '
        f'href="{escape(urls["pt-BR"])}"/>'
    )
    blocks = []
    for language, path in paths.items():
        url = urls[language]
        lastmod = page_lastmod(url, path, today, existing_lastmods)
        blocks.append(
            f'''  <url>
    <loc>{escape(url)}</loc>
{alternates}
    <lastmod>{lastmod}</lastmod>
  </url>'''
        )
    return "\n".join(blocks)


def synchronize_case_study_hreflang(
    slug: str,
    paths: dict[str, Path],
) -> None:
    """Add reciprocal alternates once a Spanish translation exists."""
    if "es-419" not in paths:
        return
    urls = {
        language: f'{LANGUAGE_VARIANTS[language]["case_url"]}{slug}/'
        for language in paths
    }
    for path in paths.values():
        html = path.read_text(encoding="utf-8")
        write_utf8_lf_if_changed(path, synchronize_hreflang(html, urls))


def normalize_case_study_structured_data(payload: dict) -> dict:
    """Connect a case study to the site's canonical author and website entities."""
    page_url = str(payload.get("url") or "").strip()
    if not page_url.startswith(SITE_URL):
        raise SystemExit(f"Case-study JSON-LD has an invalid URL: {page_url!r}.")

    payload["@id"] = f"{page_url}#article"
    payload["author"] = {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": "Rodrigo de Oliveira",
        "url": SITE_URL,
    }
    payload["isPartOf"] = {
        "@type": "WebSite",
        "@id": WEBSITE_ID,
        "url": SITE_URL,
        "name": "Rodrigo de Oliveira",
    }
    payload["mainEntityOfPage"] = {
        "@type": "WebPage",
        "@id": page_url,
    }

    about = payload.get("about")
    if isinstance(about, dict) and about.get("@type") == "SoftwareSourceCode":
        repository = str(about.get("codeRepository") or "").strip().rstrip("/")
        if repository:
            about["@id"] = f"{repository}#software-source-code"
            for role in PROJECT_ROLES.get(repository, ()):
                about[role] = {"@id": PERSON_ID}
            if repository == BOOK_REPOSITORY:
                # A single Portuguese edition is described by all translations.
                # Preserve the existing Article and SoftwareSourceCode entities.
                book_url = f"{SITE_URL}case-studies/engenharia-dotnet/"
                payload["mentions"] = {
                    "@type": "Book",
                    "@id": f"{book_url}#book",
                    "name": "Engenharia .NET: Da linguagem à arquitetura de software",
                    "url": book_url,
                    "author": {"@id": PERSON_ID},
                    "inLanguage": "pt-BR",
                    "bookFormat": "https://schema.org/EBook",
                    "license": "https://creativecommons.org/licenses/by-nc/4.0/deed.pt",
                    "isAccessibleForFree": True,
                }
    elif isinstance(about, list):
        slug = page_url.rstrip("/").rsplit("/", 1)[-1]
        if slug in TOPICAL_CASE_PROJECTS:
            name, repository_name = TOPICAL_CASE_PROJECTS[slug]
            repository = f"https://github.com/rodri-oliveira-dev/{repository_name}"
            payload["mentions"] = {
                "@type": "SoftwareSourceCode",
                "@id": f"{repository}#software-source-code",
                "name": name,
                "codeRepository": repository,
                "maintainer": {"@id": PERSON_ID},
            }

    return payload


def synchronize_case_study_structured_data(path: Path) -> None:
    html = path.read_text(encoding="utf-8")
    match = JSON_LD_PATTERN.search(html)
    if not match:
        raise SystemExit(f"Case-study JSON-LD not found in {path.relative_to(ROOT)}.")

    payload = normalize_case_study_structured_data(json.loads(match.group("payload")))
    json_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    replacement = f'{match.group("open")}{json_text}{match.group("close")}'
    write_utf8_lf_if_changed(
        path, f"{html[:match.start()]}{replacement}{html[match.end():]}"
    )


def book_sitemap_blocks(today: str, existing_lastmods: dict[str, str]) -> str:
    from book_catalog import HREFLANG, ROUTES

    pages = {language: ROOT / route.strip("/") / "index.html" for language, route in ROUTES.items()}
    if not any(path.is_file() for path in pages.values()):
        return ""
    if not all(path.is_file() for path in pages.values()):
        raise SystemExit("The book requires all three localized pages")
    urls = {language: SITE_URL.rstrip("/") + route for language, route in ROUTES.items()}
    links = {HREFLANG[language]: url for language, url in urls.items()}
    links["x-default"] = urls["pt-BR"]
    alternates = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{language}" href="{escape(url)}"/>'
        for language, url in links.items()
    )
    return "".join(f'''\n  <url>
    <loc>{escape(url)}</loc>
{alternates}
    <lastmod>{page_lastmod(url, pages[language], today, existing_lastmods)}</lastmod>
  </url>''' for language, url in urls.items())


def write_sitemap(
    articles: list[dict],
    pt_dirty: bool,
    en_dirty: bool,
    case_studies: list[tuple[str, dict[str, Path]]],
    home_variants: dict[str, dict],
) -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    existing_lastmods = load_sitemap_lastmods()
    latest_article = (
        str(articles[0]["publishedAt"]).strip() if articles else git_last_modified(PT_INDEX)
    )
    pt_page_lastmod = today if pt_dirty else existing_lastmods.get(SITE_URL)
    if not pt_page_lastmod:
        pt_page_lastmod = git_last_modified(PT_INDEX)
    en_lastmod = today if en_dirty else existing_lastmods.get(EN_URL)
    if not en_lastmod:
        en_lastmod = git_last_modified(EN_INDEX)
    pt_lastmod = max_date(latest_article, pt_page_lastmod)
    case_blocks = "\n".join(
        case_study_sitemap_block(
            slug,
            paths,
            today,
            existing_lastmods,
        )
        for slug, paths in case_studies
    )

    home_urls = {language: variant["url"] for language, variant in home_variants.items()}
    home_lastmods = {"pt-BR": pt_lastmod, "en": en_lastmod}
    if "es-419" in home_variants:
        home_lastmods["es-419"] = page_lastmod(
            ES_URL,
            ES_INDEX,
            today,
            existing_lastmods,
        )
    home_alternates = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{LANGUAGE_VARIANTS[language]["hreflang"]}" href="{escape(url)}"/>'
        for language, url in home_urls.items()
    )
    home_alternates = (
        f'{home_alternates}\n    <xhtml:link rel="alternate" hreflang="x-default" '
        f'href="{escape(SITE_URL)}"/>'
    )
    home_blocks = "\n".join(
        f'''  <url>
    <loc>{escape(url)}</loc>
{home_alternates}
    <lastmod>{home_lastmods[language]}</lastmod>
  </url>'''
        for language, url in home_urls.items()
    )

    services_block = service_sitemap_blocks(
        existing_service_variants(), today, existing_lastmods
    )


    resume_block = resume_sitemap_blocks(
        existing_resume_variants(), today, existing_lastmods
    )
    authorial_block = authorial_sitemap_blocks(today, existing_lastmods)
    if authorial_block:
        authorial_block += "\n"

    privacy_block = ""
    if PRIVACY_PAGE.is_file():
        privacy_url = f"{SITE_URL}privacidade-web-push/"
        privacy_lastmod = page_lastmod(privacy_url, PRIVACY_PAGE, today, existing_lastmods)
        privacy_block = f"""
  <url>
    <loc>{privacy_url}</loc>
    <lastmod>{privacy_lastmod}</lastmod>
  </url>"""

    notifications_block = ""
    if NOTIFICATIONS_PAGE.is_file():
        notifications_url = f"{SITE_URL}notificacoes/"
        notifications_lastmod = page_lastmod(
            notifications_url, NOTIFICATIONS_PAGE, today, existing_lastmods
        )
        notifications_block = f"""
  <url>
    <loc>{notifications_url}</loc>
    <lastmod>{notifications_lastmod}</lastmod>
  </url>"""

    sitemap = f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
{home_blocks}
{resume_block}
{authorial_block}{services_block}
{case_blocks}{book_sitemap_blocks(today, existing_lastmods)}{notifications_block}{privacy_block}
</urlset>
'''
    write_utf8_lf_if_changed(SITEMAP_PATH, sitemap)


def validate_json_ld(path: Path) -> None:
    html = path.read_text(encoding="utf-8")
    match = JSON_LD_PATTERN.search(html)
    if not match:
        raise SystemExit(f"Bloco SEO JSON-LD não encontrado em {path.relative_to(ROOT)}.")
    json.loads(match.group("payload"))


def main() -> None:
    articles = load_articles()
    authorial_articles = load_authorial_articles()
    home_variants = existing_home_variants()
    available_languages = tuple(home_variants)
    case_studies = discover_case_studies()
    services = existing_service_variants()
    resumes = existing_resume_variants()

    for language, variant in home_variants.items():
        synchronize_html(
            variant["index"],
            language,
            articles if language == "pt-BR" else authorial_articles,
            available_languages,
        )
    for language, path in services.items():
        synchronize_service_page(language, path)
    for path in resumes.values():
        synchronize_resume_identity(path)
    for slug, paths in case_studies:
        synchronize_case_study_hreflang(slug, paths)
        for path in paths.values():
            synchronize_case_study_structured_data(path)

    # The authorial renderer emits its own pages using the same token source.
    meta = meta_line()
    for path in (
        *(variant["index"] for variant in home_variants.values()), *services.values(), *resumes.values(),
        *(path for _, paths in case_studies for path in paths.values()),
    ):
        write_utf8_lf_if_changed(path, synchronize_meta(path.read_text(encoding="utf-8"), meta))

    write_sitemap(
        articles,
        file_was_dirty(PT_INDEX),
        file_was_dirty(EN_INDEX),
        case_studies,
        home_variants,
    )

    for variant in home_variants.values():
        validate_json_ld(variant["index"])
    for _, paths in case_studies:
        for path in paths.values():
            validate_json_ld(path)
    for path in services.values():
        validate_json_ld(path)
    for path in resumes.values():
        validate_json_ld(path)

    print("SEO artifacts synchronized:")
    print("- index.html: WebSite/ProfilePage/Person + latest Article entities + PT-BR RSS discovery")
    print("- en/index.html and es/index.html: authorial highlights in JSON-LD and local RSS discovery")
    print("- case studies: canonical Article/Person/WebSite/SoftwareSourceCode entity relationships")
    print("- service pages: reciprocal hreflang + WebPage/Service/BreadcrumbList")
    print("- resume pages: reciprocal hreflang + localized ProfilePage/Person/BreadcrumbList")
    print("- sitemap.xml: homepage, services, articles, case studies, resumes + reliable lastmod")


if __name__ == "__main__":
    main()
