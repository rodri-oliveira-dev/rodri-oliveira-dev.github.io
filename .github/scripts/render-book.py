"""Render the localized book pages from the same approved snapshot."""

import argparse
from datetime import date
from html import escape
import json
from urllib.parse import urlsplit

from analytics_html import meta_csp
from book_catalog import (
    COVER, EVENT_LABELS, HOMES, HREFLANG, ROADMAP_PATH, ROOT, ROUTES, RSS_ROUTE, SITE_ORIGIN, SOCIAL_IMAGE, UPSTREAM,
    asset_url, blob_url, book_entity, load_snapshot, release_url,
)
from book_downloads import load_snapshot as load_downloads
from book_release_notes import render_notes
from webmcp_origin_trial import REGISTER_SCRIPT, meta_line


COPY = {
    "pt-BR": {
        "skip": "Ir para o conteúdo", "locale": "pt_BR", "languages": "Idioma", "nav": "Nesta página", "primary": "Navegação principal",
        "description": "Baixe gratuitamente Engenharia .NET em PDF ou EPUB. Consulte o índice de capítulos sobre C#, .NET e arquitetura de software.",
        "intro": "Um livro digital gratuito de Rodrigo de Oliveira sobre C#, .NET e decisões de engenharia para sistemas em produção.",
        "language": "Português brasileiro", "cover": "Capa de Engenharia .NET",
        "download": "Baixar", "pdf": "Leitura e impressão", "epub": "Leitores digitais",
        "download_unavailable": "Os downloads da edição estão indisponíveis.",
        "downloads_total": "downloads no total, em todas as edições",
        "one_download": "download no total, em todas as edições",
        "webmcp_title": "Integração WebMCP",
        "webmcp_subtitle": "Compatibilidade experimental com agentes de IA.",
        "webmcp_docs": "Documentação técnica do WebMCP",
        "webmcp_capabilities": (
            "Consultar autoria, idioma e licenças do livro.",
            "Buscar capítulos publicados por título ou assunto.",
            "Consultar percursos de estudo e seus capítulos.",
            "Consultar a edição vigente e sua data de publicação.",
            "Consultar links de download em PDF e EPUB.",
        ),
        "edition_changes": "O que mudou nesta edição", "release_notes": "Ler as notas completas da edição",
        "notes_language": "",
        "chapters": "Capítulos e percursos de estudo",
        "catalog_intro": "Siga a ordem de cada área ou use a trilha oficial para combinar capítulos conforme seu nível e objetivo. Os capítulos têm pré-requisitos no repositório.",
        "index": "Abrir índice oficial", "roadmap": "Ver trilha de estudos", "chapter_language": "Capítulos em português brasileiro",
        "history": "Histórico editorial",
        "integrity": "Verificar autenticidade", "sums": "Somas SHA-256", "releases": "Edições no GitHub",
        "back": "Voltar ao portfólio", "projects": "Ver em Projetos",
        "license": "Licenciamento", "editorial_license": "Conteúdo editorial e livro", "code_license": "Exemplos de código",
        "recent": "Últimos capítulos publicados",
        "no_recent": "O histórico ainda não registra novas publicações de capítulos. Consulte o catálogo completo abaixo.",
        "connection": "Conecte-se à internet para baixar PDF e EPUB ou abrir os links do GitHub e do RSS.",
        "previous": "Edição anterior",
        "area_total": "{count} áreas de estudo",
        "one_area": "1 área de estudo",
        "undated_event": "Evento sem data confirmada",
        "provenance": "Autenticidade e integridade",
        "new_context": "Abre em nova aba ou janela.",
        "current": "Edição atual",
        "area_count": "{count} capítulos",
        "one_chapter": "1 capítulo",
        "rss_copy": "Copiar endereço RSS",
        "rss_address": "Endereço RSS",
        "copied": "Endereço copiado.",
        "copy_failed": "Copie o endereço selecionado.",
    },
    "en": {
        "skip": "Skip to content", "locale": "en_US", "languages": "Language", "nav": "On this page", "primary": "Main navigation",
        "description": "Download Engenharia .NET for free as a PDF or EPUB in Brazilian Portuguese, and browse the chapters on C#, .NET, and software architecture.",
        "intro": "A free digital book by Rodrigo de Oliveira on C#, .NET, and the engineering decisions behind systems in production.",
        "language": "Brazilian Portuguese", "cover": "Cover of Engenharia .NET",
        "download": "Download", "pdf": "Reading and printing", "epub": "Ebook readers",
        "download_unavailable": "The edition downloads are unavailable.",
        "downloads_total": "total downloads across all editions",
        "one_download": "total download across all editions",
        "webmcp_title": "WebMCP integration",
        "webmcp_subtitle": "Experimental compatibility with AI agents.",
        "webmcp_docs": "WebMCP technical documentation",
        "webmcp_capabilities": (
            "Look up the book's author, language, and licenses.",
            "Find published chapters by title or topic.",
            "Look up study paths and their chapters.",
            "Look up the current edition and its publication date.",
            "Find PDF and EPUB download links.",
        ),
        "edition_changes": "What changed in this edition", "release_notes": "Read the full release notes",
        "notes_language": "Notes in Brazilian Portuguese.",
        "chapters": "Chapters and study paths",
        "catalog_intro": "Follow the reading order within each area, or use the official study guide to choose chapters by level and goal. Chapter prerequisites are listed in the repository.",
        "index": "Open the official index", "roadmap": "View the study guide", "chapter_language": "Chapters in Brazilian Portuguese",
        "history": "Publication history",
        "integrity": "Verify authenticity", "sums": "SHA-256 checksums", "releases": "Editions on GitHub",
        "back": "Back to the portfolio", "projects": "View in Projects",
        "license": "Licensing", "editorial_license": "Editorial content and the book", "code_license": "Code examples",
        "recent": "Latest published chapters",
        "no_recent": "The history does not yet record any new chapter publications. Browse the full catalog below.",
        "connection": "Connect to the internet to download the PDF or EPUB, or open GitHub and RSS links.",
        "previous": "Previous edition",
        "area_total": "{count} study areas",
        "one_area": "1 study area",
        "undated_event": "Event without a confirmed date",
        "provenance": "Authenticity and integrity",
        "new_context": "Opens in a new tab or window.",
        "current": "Current edition",
        "area_count": "{count} chapters",
        "one_chapter": "1 chapter",
        "rss_copy": "Copy RSS address",
        "rss_address": "RSS address",
        "copied": "Address copied.",
        "copy_failed": "Copy the selected address.",
    },
    "es-419": {
        "skip": "Ir al contenido", "locale": "es_LA", "languages": "Idioma", "nav": "En esta página", "primary": "Navegación principal",
        "description": "Descarga gratis Engenharia .NET en PDF o EPUB en portugués de Brasil y consulta los capítulos de C#, .NET y arquitectura de software.",
        "intro": "Un libro digital gratuito de Rodrigo de Oliveira sobre C#, .NET y las decisiones de ingeniería que sostienen los sistemas en producción.",
        "language": "Portugués de Brasil", "cover": "Portada de Engenharia .NET",
        "download": "Descargar", "pdf": "Lectura e impresión", "epub": "Lectores digitales",
        "download_unavailable": "Las descargas de la edición no están disponibles.",
        "downloads_total": "descargas en total, de todas las ediciones",
        "one_download": "descarga en total, de todas las ediciones",
        "webmcp_title": "Integración con WebMCP",
        "webmcp_subtitle": "Compatibilidad experimental con agentes de IA.",
        "webmcp_docs": "Documentación técnica de WebMCP",
        "webmcp_capabilities": (
            "Consultar la autoría, el idioma y las licencias del libro.",
            "Buscar capítulos publicados por título o tema.",
            "Consultar las rutas de estudio y sus capítulos.",
            "Consultar la edición vigente y su fecha de publicación.",
            "Consultar enlaces de descarga en PDF y EPUB.",
        ),
        "edition_changes": "Qué cambió en esta edición", "release_notes": "Leer las notas completas de la edición",
        "notes_language": "Notas en portugués de Brasil.",
        "chapters": "Capítulos y rutas de estudio",
        "catalog_intro": "Sigue el orden de lectura de cada área o usa la guía oficial para elegir capítulos según tu nivel y objetivo. Los requisitos previos figuran en el repositorio.",
        "index": "Abrir el índice oficial", "roadmap": "Ver la guía de estudio", "chapter_language": "Capítulos en portugués de Brasil",
        "history": "Historial editorial",
        "integrity": "Verificar autenticidad", "sums": "Sumas SHA-256", "releases": "Ediciones en GitHub",
        "back": "Volver al portafolio", "projects": "Ver en Proyectos",
        "license": "Licencias", "editorial_license": "Contenido editorial y libro", "code_license": "Ejemplos de código",
        "recent": "Últimos capítulos publicados",
        "no_recent": "El historial aún no registra nuevas publicaciones de capítulos. Consulta el catálogo completo a continuación.",
        "connection": "Conéctate a internet para descargar el PDF o el EPUB, o abrir los enlaces a GitHub y al RSS.",
        "previous": "Edición anterior",
        "area_total": "{count} áreas de estudio",
        "one_area": "1 área de estudio",
        "undated_event": "Evento sin fecha confirmada",
        "provenance": "Autenticidad e integridad",
        "new_context": "Abre en una pestaña o ventana nueva.",
        "current": "Edición actual",
        "area_count": "{count} capítulos",
        "one_chapter": "1 capítulo",
        "rss_copy": "Copiar dirección RSS",
        "rss_address": "Dirección RSS",
        "copied": "Dirección copiada.",
        "copy_failed": "Copia la dirección seleccionada.",
    },
}

AREA_LABELS = {
    "linguagem-e-runtime": ("Language and runtime", "Lenguaje y entorno de ejecución"),
    "aplicacoes-e-dados": ("Applications and data", "Aplicaciones y datos"),
    "dominio-e-arquitetura": ("Domain and architecture", "Dominio y arquitectura"),
    "sistemas-distribuidos": ("Distributed systems", "Sistemas distribuidos"),
    "qualidade-e-seguranca": ("Quality and security", "Calidad y seguridad"),
    "operacao-entrega-e-plataforma": ("Operations, delivery, and platform", "Operación, entrega y plataforma"),
    "ia-e-pratica-profissional": ("AI and professional practice", "IA y práctica profesional"),
    "estudos-de-caso": ("Case studies", "Estudios de caso"),
}


ICONS = {
    "pdf": "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8ZM14 2v6h6M8 12h8M8 16h8",
    "epub": "M12 7v14M12 7C9 4 5 4 2 5v14c4-1 7-1 10 2 3-3 6-3 10-2V5c-3-1-7-1-10 2Z",
    "download": "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    "chapter": "M12 12h.01M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0Z",
    "agent": "M12 8V4H8M6 8h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2ZM2 14h2m16 0h2M9 13v2m6-2v2",
}


def icon(name):
    return (f'<svg class="action-icon" viewBox="0 0 24 24" width="24" height="24" '
            f'aria-hidden="true" focusable="false"><path d="{ICONS[name]}"></path></svg>')


def github_navigation(url):
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    is_asset = any(part in parsed.path.lower() for part in ("/releases/download/", "/releases/latest/download/"))
    if (host == "github.com" or host.endswith(".github.com")) and not is_asset:
        return ' target="_blank" rel="noopener noreferrer" aria-describedby="book-new-context"'
    return ""


def book_link(url, label, attributes=""):
    return f'<a href="{escape(url, quote=True)}"{github_navigation(url)}{attributes}>{label}</a>'


def calendar_label(value, language):
    day = date.fromisoformat(value[:10])
    return day.strftime("%Y-%m-%d" if language == "en" else "%d/%m/%Y")


def edition_badge(copy):
    return f'<span class="book-badge book-badge-current">{copy["current"]}</span>'


def time_markup(day, language):
    return f'<time datetime="{day}">{calendar_label(day, language)}</time>'


def download_total(downloads, copy, language):
    if downloads is None:
        return ""
    total = downloads["total"]
    number = f"{total:,}"
    if language == "pt-BR":
        number = number.replace(",", ".")
    label = copy["one_download"] if total == 1 else copy["downloads_total"]
    return (f'\n          <p class="book-download-total">{icon("download")}'
            f'<span><strong>{number}</strong> {label}</span></p>')


def edition_links(edition, copy, language, downloads=None):
    total = download_total(downloads, copy, language)
    if edition is None:
        return f'<p>{copy["download_unavailable"]}</p>{total}'
    tag = edition["tag"]
    published = edition["publishedAt"][:10]
    formats = []
    for ext, media_type in (("pdf", "application/pdf"), ("epub", "application/epub+zip")):
        asset = edition["assets"][ext]
        size = f'{asset["sizeBytes"] / 1_000_000:.1f}'
        if language != "en":
            size = size.replace(".", ",")
        url = asset_url(tag, asset["name"])
        link = book_link(url, f'{icon("download")}{copy["download"]} {ext.upper()}',
                         f' class="button primary" type="{media_type}" data-book-download')
        formats.append(
            f'<li><div class="book-format"><strong>{icon(ext)} {ext.upper()}</strong><span>{size} MB</span></div>'
            f'<p>{copy[ext]}</p>{link}</li>'
        )
    return (
        f'<p class="book-edition">{edition_badge(copy)} {time_markup(published, language)}</p>{total}\n'
        f'          <ul class="book-downloads">{"".join(formats)}</ul>'
    )


def webmcp_disclosure(copy, language):
    capabilities = "".join(f"<li>{escape(label)}</li>" for label in copy["webmcp_capabilities"])
    documentation = book_link(f"/docs/webmcp.{language}.md", escape(copy["webmcp_docs"]), ' class="text-link"')
    return f'''<details class="book-disclosure book-webmcp">
            <summary aria-labelledby="book-webmcp-title" aria-describedby="book-webmcp-subtitle">
              {icon("agent")}
              <span>
                <span id="book-webmcp-title">{escape(copy["webmcp_title"])}</span>
                <span id="book-webmcp-subtitle" class="book-webmcp-subtitle">{escape(copy["webmcp_subtitle"])}</span>
              </span>
            </summary>
            <div class="book-area-content">
              <ul>{capabilities}</ul>
              <p>{documentation}</p>
            </div>
          </details>'''


def edition_notes(edition, copy):
    markdown = edition["notesMarkdown"]
    notes = render_notes(markdown, link_attributes=github_navigation)
    # Only repair the known complete plain-text bullet, never inline Markdown.
    merged = "- Revisão das abordagens de concorrência, cancelamento e tratamento de falhas. - Aprimoramento dos exemplos de consultas com Entity Framework Core e PostgreSQL."
    corrected = "- Revisão das abordagens de concorrência, cancelamento e tratamento de falhas.\n- Aprimoramento dos exemplos de consultas com Entity Framework Core e PostgreSQL."
    candidate = "\n".join(corrected if line == merged else line for line in markdown.split("\n"))
    if candidate != markdown:
        try:
            notes = render_notes(candidate, link_attributes=github_navigation)
        except ValueError:
            # Keep the original valid rendering if the extra line exceeds a limit.
            pass
    language = f'<p>{copy["notes_language"]}</p>' if copy["notes_language"] else ""
    return f'{language}<div class="book-release-notes" lang="pt-BR">{notes}</div>'


def area_title(area, language):
    titles = AREA_LABELS.get(area["id"])
    return titles[0 if language == "en" else 1] if titles and language != "pt-BR" else area["title"]


def catalog_sections(snapshot, language):
    catalog = snapshot["catalog"]
    copy = COPY[language]
    chapters = {item["id"]: item for item in snapshot["chapters"] if item["status"] == "published"}
    sections = []
    for area in catalog["areas"]:
        titles = AREA_LABELS.get(area["id"])
        title = area_title(area, language)
        label_lang = ' lang="pt-BR"' if not titles and language != "pt-BR" else ""
        area_url = blob_url(catalog["sourceCommit"], area["path"])
        items = []
        for chapter_id in area["chapterIds"]:
            chapter = chapters[chapter_id]
            url = blob_url(catalog["sourceCommit"], chapter["path"])
            link = book_link(url, f'{chapter_id} · {escape(chapter["title"])}', ' lang="pt-BR"')
            items.append(f'<li>{link}</li>')
        count = copy["one_chapter"] if len(items) == 1 else copy["area_count"].format(count=len(items))
        area_link = book_link(area_url, copy["index"])
        sections.append(
            f'          <details class="book-area"><summary><span class="book-area-title"{label_lang}>{escape(title)}</span>'
            f'<span class="book-area-count">{count}</span></summary>'
            f'<div class="book-area-content">{area_link}<ul>{"".join(items)}</ul></div></details>'
        )
    return "\n".join(sections), len(chapters)


def chapter_event_link(item, chapter, source):
    subject = item["subjectId"]
    identifier = f'<span lang="pt-BR">{subject} · {escape(chapter["title"])}</span>' if chapter else subject
    if chapter and item["kind"] in {"chapter-published", "chapter-revised"} and chapter["status"] == "published":
        return book_link(source, identifier)
    return identifier


def recent_markup(snapshot, language, copy):
    chapters = {chapter["id"]: chapter for chapter in snapshot["chapters"] if chapter["status"] == "published"}
    published = [item for item in snapshot["events"]
                 if item["kind"] == "chapter-published" and item["subjectId"] in chapters]
    if not published:
        return f'<p>{copy["no_recent"]}</p>'
    dated = [item for item in published if item["occurredOn"]][:5]
    undated = [item for item in published if not item["occurredOn"]]
    groups = []
    source_commit = snapshot["catalog"]["sourceCommit"]
    for items in (dated, undated):
        if items:
            links = []
            for item in items:
                chapter = chapters[item["subjectId"]]
                link = chapter_event_link(item, chapter, blob_url(source_commit, chapter["path"]))
                day = item["occurredOn"]
                links.append(f'<li>{link}{time_markup(day, language) if day else ""}</li>')
            groups.append(f'<ul class="book-recent">{"".join(links)}</ul>')
    return "".join(groups)


def timeline_item(marker, anchor, content):
    identifier = f' id="{anchor}"' if anchor else ""
    return f'<li{identifier}><span class="book-marker">{icon(marker)}</span><div>{content}</div></li>'


def edition_history(edition, current, previous, language, copy):
    tag = edition["tag"]
    day = time_markup(edition["publishedAt"][:10], language)
    official = EVENT_LABELS["edition-published"][tuple(ROUTES).index(language)]
    if edition["status"] == "withdrawn":
        return f'<strong>{official}</strong>{day}'
    release = release_url(tag)
    label = copy["previous"] if previous else official
    heading = edition_badge(copy) if current else f'<strong>{book_link(release, label)}</strong>'
    notes_link = f'<p class="book-release-notes">{book_link(release, copy["release_notes"])}</p>'
    notes = notes_link if current else ""
    if edition.get("notesMarkdown"):
        anchor = ' id="edition-changes"' if current else ""
        title = ' id="edition-changes-title"' if current else ""
        notes = (f'<details class="book-disclosure"{anchor}><summary{title}>{copy["edition_changes"]}</summary>'
                 f'{edition_notes(edition, copy)}{notes_link}</details>')
    guide = blob_url(edition["sourceCommit"], "docs/livro.md#autenticidade-e-proced%C3%AAncia")
    return (f'{heading}{day}{notes}<details class="book-disclosure"><summary>{copy["provenance"]}</summary>'
            f'<ul><li>{book_link(guide, copy["integrity"])}</li>'
            f'<li>{book_link(asset_url(tag, "SHA256SUMS"), copy["sums"])}</li></ul></details>')


def history_markup(snapshot, language, copy):
    locale = tuple(ROUTES).index(language)
    chapters = {chapter["id"]: chapter for chapter in snapshot["chapters"]}
    publication_anchors = {item["subjectId"]: item["eventId"] for item in snapshot["events"]
                           if item["kind"] == "edition-published"}
    reference = next((edition for edition in snapshot["editions"] if edition["tag"] == snapshot["referenceEditionTag"]), None)
    dated = []
    undated = []
    for edition in snapshot["editions"]:
        tag = edition["tag"]
        previous = reference is not None and edition["publishedAt"] < reference["publishedAt"]
        body = edition_history(edition, edition is reference, previous, language, copy)
        dated.append((edition["publishedAt"], tag, timeline_item("epub", publication_anchors.get(tag), body)))
    for item in snapshot["events"]:
        kind = item["kind"]
        if kind == "edition-published":
            continue
        chapter = chapters.get(item["subjectId"])
        subject = chapter_event_link(item, chapter, blob_url(item["sourceCommit"], item["sourcePath"]))
        day = item["occurredOn"]
        stamp = time_markup(day, language) if day else f'<span class="visually-hidden">{copy["undated_event"]}</span>'
        body = f'<strong>{EVENT_LABELS[kind][locale]}</strong><div>{subject}</div>{stamp}'
        marker = "epub" if kind.startswith("edition-") else "chapter"
        entry = timeline_item(marker, item["eventId"], body)
        if day:
            dated.append((item["occurredAt"] or day, None, entry))
        else:
            undated.append(entry)
    dated.sort(key=lambda event: event[0], reverse=True)
    entries = [entry for _, _, entry in dated]
    # Group undated catalog activity beside the current edition as context.
    insert_at = next((index + 1 for index, (_, tag, _) in enumerate(dated)
                      if tag is not None and tag == snapshot["referenceEditionTag"]), len(entries))
    entries[insert_at:insert_at] = undated
    return f'<ul class="book-history-list">{"".join(entries)}</ul>' if entries else ""


def structured_data(language, description, edition):
    url = SITE_ORIGIN + ROUTES[language]
    book = book_entity()
    book["image"] = SITE_ORIGIN + COVER
    if edition:
        book["workExample"] = {
            "@type": "Book", "@id": f'{book["url"]}#{edition["tag"]}',
            "name": book["name"], "url": f'{UPSTREAM}/releases/tag/{edition["tag"]}',
            "bookEdition": edition["tag"], "bookFormat": book["bookFormat"],
            "inLanguage": book["inLanguage"], "datePublished": edition["publishedAt"][:10],
            "exampleOfWork": {"@id": book["@id"]},
            "encoding": [{"@type": "MediaObject", "encodingFormat": mime,
                          "contentUrl": asset_url(edition["tag"], edition["assets"][fmt]["name"])}
                         for fmt, mime in (("pdf", "application/pdf"), ("epub", "application/epub+zip"))],
        }
    page = {"@type": "WebPage", "@id": url, "url": url, "name": book["name"],
            "description": description, "inLanguage": language,
            "isPartOf": {"@id": SITE_ORIGIN + "/#website"}, "mainEntity": {"@id": book["@id"]}}
    return json.dumps({"@context": "https://schema.org", "@graph": [page, book]},
                      ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def webmcp_data(snapshot, language, edition):
    catalog = snapshot["catalog"]
    source = catalog["sourceCommit"]
    canonical_urls = {lang: SITE_ORIGIN + path for lang, path in ROUTES.items()}
    chapters = {item["id"]: item for item in snapshot["chapters"] if item["status"] == "published"}
    description = COPY[language]["description"]
    details = {"id": snapshot["bookId"], "title": snapshot["title"], "description": description,
               "author": snapshot["author"], "bookLanguage": snapshot["bookLanguage"],
               "licenses": snapshot["licenses"], "canonicalUrls": canonical_urls,
               "pageUrl": canonical_urls[language]}
    chapter_list = [
        {"id": cid, "title": chapters[cid]["title"],
         "areaTitle": area_title(area, language), "url": blob_url(source, chapters[cid]["path"])}
        for area in catalog["areas"] for cid in area["chapterIds"]
    ]
    release = None if edition is None else {
        "id": edition["tag"], "publishedAt": edition["publishedAt"], "url": release_url(edition["tag"]),
    }
    downloads = [] if edition is None else [
        {"format": fmt, "url": asset_url(edition["tag"], asset["name"]),
         "sizeBytes": asset["sizeBytes"], "sha256": asset["sha256"]}
        for fmt, asset in edition["assets"].items()
    ]
    return json.dumps({
        "book": details,
        "chapters": chapter_list,
        "studyPaths": catalog.get("studyPaths", []),
        "guideUrl": blob_url(source, ROADMAP_PATH),
        "release": release,
        "downloads": downloads,
    }, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def render(snapshot, language, downloads=None):
    copy = COPY[language]
    title = escape(snapshot["title"], quote=True)
    route = ROUTES[language]
    home = HOMES[language]
    url = SITE_ORIGIN + route
    description = escape(copy["description"], quote=True)
    source = snapshot["catalog"]["sourceCommit"]
    edition = next((edition for edition in snapshot["editions"]
                    if edition["tag"] == snapshot["referenceEditionTag"] and edition["status"] == "available"), None)
    alternates = "\n".join(
        f'  <link rel="alternate" hreflang="{HREFLANG[lang]}" href="{SITE_ORIGIN}{path}">'
        for lang, path in ROUTES.items()
    )
    language_links = []
    for lang, label in zip(ROUTES, ("PT", "EN", "ES")):
        current = ' aria-current="page"' if lang == language else ""
        css = "lang-link active" if current else "lang-link"
        language_links.append(f'<a class="{css}" href="{ROUTES[lang]}" lang="{lang}"{current}>{label}</a>')
    navigation = "".join(f'<li><a href="#{key}">{copy[key]}</a></li>' for key in ("recent", "chapters", "history", "license"))
    sections, chapter_count = catalog_sections(snapshot, language)
    area_count = len(snapshot["catalog"]["areas"])
    chapters = copy["one_chapter"] if chapter_count == 1 else copy["area_count"].format(count=chapter_count)
    areas = copy["one_area"] if area_count == 1 else copy["area_total"].format(count=area_count)
    index = book_link(blob_url(source, snapshot["catalog"]["indexPath"]), copy["index"])
    roadmap = book_link(blob_url(source, ROADMAP_PATH), copy["roadmap"])
    releases = book_link(f"{UPSTREAM}/releases", copy["releases"], ' class="button secondary"')
    code_license = book_link(snapshot["licenses"]["code"], "MIT")
    title_parts = title.split(": ", 1)
    heading = title_parts[0] + (f': <span class="book-subtitle">{title_parts[1]}</span>' if len(title_parts) == 2 else "")
    cover = f'<img class="book-cover" src="{COVER}" width="600" height="900" alt="{copy["cover"]}">'
    social_url = SITE_ORIGIN + SOCIAL_IMAGE
    other_locales = "\n".join(f'  <meta property="og:locale:alternate" content="{other["locale"]}">'
                              for code, other in COPY.items() if code != language)
    return f'''<!doctype html>
<html lang="{language}">
<head>
  <meta charset="utf-8">
{meta_line()}  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  {meta_csp()}
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>{title} | Rodrigo de Oliveira</title>
  <meta name="description" content="{description}">
  <meta name="author" content="Rodrigo de Oliveira">
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#070b14">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <link rel="canonical" href="{url}">
{alternates}
  <link rel="alternate" hreflang="x-default" href="{SITE_ORIGIN}{ROUTES['pt-BR']}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Rodrigo de Oliveira">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{social_url}">
  <meta property="og:image:alt" content="{copy['cover']}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="{copy['locale']}">
{other_locales}
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{social_url}">
  <meta name="twitter:image:alt" content="{copy['cover']}">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="manifest" href="/site.webmanifest">
  <script src="/assets/js/contrast.js"></script>
  <link rel="stylesheet" href="/assets/css/site.css">
  <link rel="stylesheet" href="/assets/css/mobile-enhancements.css">
  <link rel="stylesheet" href="/assets/css/contrast.css">
  <link rel="stylesheet" href="/assets/css/book.css">
  <link rel="alternate" type="application/rss+xml" hreflang="pt-BR" title="Café com código — RSS" href="{SITE_ORIGIN}/newsletter/feed.xml">
  <link rel="alternate" type="application/rss+xml" hreflang="pt-BR" title="Engenharia .NET — RSS" href="{SITE_ORIGIN}{RSS_ROUTE}">
  <script type="application/ld+json">{structured_data(language, copy['description'], edition)}</script>
</head>
<body>
  <a class="skip-link" href="#main">{copy['skip']}</a>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{home}"><span class="brand-symbol brand-symbol-image" aria-hidden="true"></span><span class="brand-name">Rodrigo de Oliveira</span></a>
      <nav class="nav" aria-label="{copy['primary']}"><a href="{home}">{copy['back']}</a><a href="{home}#projects">{copy['projects']}</a></nav>
      <div class="language-switcher" role="group" aria-label="{copy['languages']}">{''.join(language_links)}</div>
    </div>
  </header>
  <main id="main" class="book-page">
    <span id="book-new-context" hidden>{copy['new_context']}</span>
    <section class="section" id="downloads" data-public-anchor>
      <div class="container book-intro">
        <div>
          <h1 lang="pt-BR">{heading}</h1>
          <p>{copy['intro']}</p>
          <ul class="book-meta">
            <li class="book-badge">{chapters}</li>
            <li class="book-badge">{areas}</li>
            <li class="book-badge"><abbr title="{copy['language']}">PT-BR</abbr></li>
          </ul>
          {edition_links(edition, copy, language, downloads)}
          {webmcp_disclosure(copy, language)}
          <p class="pwa-connection book-connection" data-book-connection="{copy['connection']}" role="status" hidden></p>
          <noscript><p class="pwa-connection book-connection">{copy['connection']}</p></noscript>
        </div>
        {cover}
      </div>
    </section>
    <nav class="container book-nav" aria-label="{copy['nav']}"><ul class="book-actions">{navigation}</ul></nav>
    <section class="section" id="recent" data-public-anchor>
      <div class="container">
        <h2>{copy['recent']}</h2>
        {recent_markup(snapshot, language, copy)}
      </div>
    </section>
    <section class="section" id="chapters" data-public-anchor>
      <div class="container">
        <h2>{copy['chapters']}</h2>
        <p>{copy['catalog_intro']}</p>
        <p>{copy['chapter_language']}.</p>
        <ul class="book-actions"><li>{index}</li><li>{roadmap}</li></ul>
        <div class="book-areas">
{sections}
        </div>
      </div>
    </section>
    <section class="section" id="history" data-public-anchor>
      <div class="container">
        <h2>{copy['history']}</h2>
        {history_markup(snapshot, language, copy)}
        <div class="book-history-actions book-rss" data-rss-feed>
          <button class="button secondary" type="button" hidden>{copy['rss_copy']}</button>
          <details data-rss-fallback><summary class="button secondary">{copy['rss_address']}</summary>
            <input type="text" aria-label="{copy['rss_address']}" value="{SITE_ORIGIN}{RSS_ROUTE}" readonly>
            <a href="{RSS_ROUTE}" hreflang="pt-BR" type="application/rss+xml">{copy['rss_address']}</a>
          </details>
          {releases}
          <p role="status" data-copied="{copy['copied']}" data-copy-failed="{copy['copy_failed']}"></p>
        </div>
      </div>
    </section>
    <section class="section" id="license" aria-labelledby="book-license-title" data-public-anchor>
      <div class="container">
        <h2 id="book-license-title">{copy['license']}</h2>
        <ul><li>{copy['editorial_license']} · <a href="{escape(snapshot['licenses']['editorial'], quote=True)}">CC BY-NC 4.0</a></li>
          <li>{copy['code_license']} · {code_license}</li></ul>
      </div>
    </section>
  </main>
  <footer class="site-footer"><div class="container footer-inner"><span>Rodrigo de Oliveira</span>
    <a class="text-link" href="{home}">{copy['back']}</a><a class="text-link" href="{home}#projects">{copy['projects']}</a></div></footer>
  <script src="/assets/js/site.js" defer></script>
  <script src="/assets/js/pwa-register.js" defer></script>
  <script type="application/json" id="webmcp-book-data" data-route="{route}">{webmcp_data(snapshot, language, edition)}</script>
  {REGISTER_SCRIPT}
</body>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--root", type=type(ROOT), default=ROOT)
    args = parser.parse_args()
    snapshot = load_snapshot(args.root)
    downloads = load_downloads(args.root)
    pages = {args.root / route.strip("/") / "index.html": render(snapshot, language, downloads).encode("utf-8")
             for language, route in ROUTES.items()}
    for path, content in pages.items():
        if path.is_file() and path.read_bytes() == content:
            continue
        if args.check:
            raise SystemExit(f"Book page is out of sync: {path.relative_to(args.root)}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()
