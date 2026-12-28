"""Render the localized book pages from the same approved snapshot."""

import argparse
from datetime import date
from html import escape
import json

from analytics_html import meta_csp
from book_catalog import (
    COVER, EVENT_LABELS, HOMES, HREFLANG, ROOT, ROUTES, RSS_ROUTE, SITE_ORIGIN, SOCIAL_IMAGE, UPSTREAM,
    asset_url, blob_url, book_entity, load_snapshot, release_url,
)
from book_release_notes import render_notes


COPY = {
    "pt-BR": {
        "skip": "Ir para o conteúdo", "locale": "pt_BR", "languages": "Idioma", "nav": "Nesta página", "primary": "Navegação principal",
        "description": "Baixe gratuitamente Engenharia .NET em PDF ou EPUB. Consulte o índice de capítulos sobre C#, .NET e arquitetura de software.",
        "intro": "Um livro digital gratuito de Rodrigo de Oliveira sobre C#, .NET e as decisões de engenharia que sustentam sistemas em produção.",
        "language": "Livro em português brasileiro.", "cover": "Capa representativa de Engenharia .NET",
        "download": "Baixar", "pdf": "Paginação fixa para leitura e impressão.", "epub": "Texto adaptável para leitores digitais.",
        "edition": "Edição oficial", "download_unavailable": "Os downloads da edição estão indisponíveis.",
        "edition_changes": "O que mudou nesta edição", "release_notes": "Ler as notas completas da edição",
        "notes_language": "",
        "chapters": "Capítulos e percursos de estudo", "chapter_count": "{chapters} capítulos em {areas} áreas",
        "catalog_intro": "Siga a ordem de cada área ou use a trilha oficial para combinar capítulos conforme seu nível e objetivo. Os capítulos têm pré-requisitos no repositório.",
        "index": "Abrir índice oficial", "roadmap": "Ver trilha de estudos", "chapter_language": "Capítulos em português brasileiro",
        "history": "Histórico editorial", "history_intro": "O índice acompanha os capítulos do repositório. Cada edição em PDF e EPUB consolida o conteúdo de uma revisão específica.",
        "integrity": "Verificar autenticidade", "sums": "Somas SHA-256", "releases": "Consultar edições no GitHub",
        "author": "Sobre o autor", "author_text": "Rodrigo de Oliveira é arquiteto de software com mais de 20 anos de experiência, com atuação em .NET, modernização de sistemas e arquitetura de soluções.",
        "profile": "Conhecer o autor", "case_study": "Ler o estudo de caso do livro", "back": "Voltar ao portfólio", "projects": "Ver em Projetos",
        "license": "Licenciamento", "editorial_license": "Conteúdo editorial e livro", "code_license": "Exemplos de código",
        "cover_credit": "Capa adaptada de uma edição oficial.",
        "recent": "Últimos capítulos publicados", "undated": "Capítulos sem data de publicação confirmada",
        "no_recent": "O histórico ainda não registra novas publicações de capítulos. Consulte o catálogo completo abaixo.",
        "connection": "Os links para o GitHub, o feed e os downloads exigem conexão.", "rss": "Acompanhar novidades por RSS", "withdrawn": "Retirada",
    },
    "en": {
        "skip": "Skip to content", "locale": "en_US", "languages": "Language", "nav": "On this page", "primary": "Main navigation",
        "description": "Download Engenharia .NET for free as a PDF or EPUB in Brazilian Portuguese, and browse the chapters on C#, .NET, and software architecture.",
        "intro": "A free digital book by Rodrigo de Oliveira on C#, .NET, and the engineering decisions behind systems in production.",
        "language": "The book and downloads are in Brazilian Portuguese.", "cover": "Representative cover of Engenharia .NET",
        "download": "Download", "pdf": "Fixed layout for reading and printing.", "epub": "Adjustable text for ebook readers.",
        "edition": "Official edition", "download_unavailable": "The edition downloads are unavailable.",
        "edition_changes": "What changed in this edition", "release_notes": "Read the full release notes",
        "notes_language": "Notes in Brazilian Portuguese.",
        "chapters": "Chapters and study paths", "chapter_count": "{chapters} chapters across {areas} areas",
        "catalog_intro": "Follow the reading order within each area, or use the official study guide to choose chapters by level and goal. Chapter prerequisites are listed in the repository.",
        "index": "Open the official index", "roadmap": "View the study guide", "chapter_language": "Chapters in Brazilian Portuguese",
        "history": "Publication history", "history_intro": "The index follows the chapters in the repository. Each PDF and EPUB edition brings together content from a specific revision.",
        "integrity": "Verify authenticity", "sums": "SHA-256 checksums", "releases": "Browse editions on GitHub",
        "author": "About the author", "author_text": "Rodrigo de Oliveira is a software architect with over 20 years of experience whose work includes .NET, systems modernization, and solution architecture.",
        "profile": "Meet the author", "case_study": "Read the book case study", "back": "Back to the portfolio", "projects": "View in Projects",
        "license": "Licensing", "editorial_license": "Editorial content and the book", "code_license": "Code examples",
        "cover_credit": "Cover adapted from an official edition.",
        "recent": "Latest published chapters", "undated": "Chapters without a confirmed publication date",
        "no_recent": "The history does not yet record any new chapter publications. Browse the full catalog below.",
        "connection": "GitHub links, the feed, and downloads require an internet connection.", "rss": "Follow updates via RSS (Brazilian Portuguese)", "withdrawn": "Withdrawn",
    },
    "es-419": {
        "skip": "Ir al contenido", "locale": "es_LA", "languages": "Idioma", "nav": "En esta página", "primary": "Navegación principal",
        "description": "Descarga gratis Engenharia .NET en PDF o EPUB en portugués de Brasil y consulta los capítulos de C#, .NET y arquitectura de software.",
        "intro": "Un libro digital gratuito de Rodrigo de Oliveira sobre C#, .NET y las decisiones de ingeniería que sostienen los sistemas en producción.",
        "language": "El libro y los archivos están en portugués de Brasil.", "cover": "Portada representativa de Engenharia .NET",
        "download": "Descargar", "pdf": "Paginación fija para leer e imprimir.", "epub": "Texto adaptable para lectores digitales.",
        "edition": "Edición oficial", "download_unavailable": "Las descargas de la edición no están disponibles.",
        "edition_changes": "Qué cambió en esta edición", "release_notes": "Leer las notas completas de la edición",
        "notes_language": "Notas en portugués de Brasil.",
        "chapters": "Capítulos y rutas de estudio", "chapter_count": "{chapters} capítulos en {areas} áreas",
        "catalog_intro": "Sigue el orden de lectura de cada área o usa la guía oficial para elegir capítulos según tu nivel y objetivo. Los requisitos previos figuran en el repositorio.",
        "index": "Abrir el índice oficial", "roadmap": "Ver la guía de estudio", "chapter_language": "Capítulos en portugués de Brasil",
        "history": "Historial editorial", "history_intro": "El índice refleja los capítulos del repositorio. Cada edición en PDF y EPUB reúne el contenido de una revisión específica.",
        "integrity": "Verificar autenticidad", "sums": "Sumas SHA-256", "releases": "Consultar ediciones en GitHub",
        "author": "Sobre el autor", "author_text": "Rodrigo de Oliveira es arquitecto de software con más de 20 años de experiencia y trabaja con .NET, modernización de sistemas y arquitectura de soluciones.",
        "profile": "Conocer al autor", "case_study": "Leer el estudio de caso del libro", "back": "Volver al portafolio", "projects": "Ver en Proyectos",
        "license": "Licencias", "editorial_license": "Contenido editorial y libro", "code_license": "Ejemplos de código",
        "cover_credit": "Portada adaptada de una edición oficial.",
        "recent": "Últimos capítulos publicados", "undated": "Capítulos sin fecha de publicación confirmada",
        "no_recent": "El historial aún no registra nuevas publicaciones de capítulos. Consulta el catálogo completo a continuación.",
        "connection": "Los enlaces a GitHub, el feed y las descargas requieren conexión a internet.", "rss": "Seguir las novedades por RSS (portugués de Brasil)", "withdrawn": "Retirada",
    },
}

UX_COPY = {
    "pt-BR": {"current": "Edição atual", "expand": "Ver alterações", "area_count": "{count} capítulos", "one_chapter": "1 capítulo", "rss_copy": "Copiar endereço RSS", "rss_address": "Endereço RSS", "copied": "Endereço copiado.", "copy_failed": "Copie o endereço selecionado.", "portrait": "Retrato de Rodrigo de Oliveira", "github": "Os capítulos e as trilhas de estudo abrem no GitHub."},
    "en": {"current": "Current edition", "expand": "View changes", "area_count": "{count} chapters", "one_chapter": "1 chapter", "rss_copy": "Copy RSS address", "rss_address": "RSS address", "copied": "Address copied.", "copy_failed": "Copy the selected address.", "portrait": "Portrait of Rodrigo de Oliveira", "github": "Chapters and study paths open on GitHub."},
    "es-419": {"current": "Edición actual", "expand": "Ver cambios", "area_count": "{count} capítulos", "one_chapter": "1 capítulo", "rss_copy": "Copiar dirección RSS", "rss_address": "Dirección RSS", "copied": "Dirección copiada.", "copy_failed": "Copia la dirección seleccionada.", "portrait": "Retrato de Rodrigo de Oliveira", "github": "Los capítulos y las rutas de estudio se abren en GitHub."},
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


def calendar_label(value, language):
    day = date.fromisoformat(value[:10])
    return day.strftime("%Y-%m-%d" if language == "en" else "%d/%m/%Y")


def edition_links(edition, copy, language):
    if edition is None:
        return f'<p>{copy["download_unavailable"]}</p>'
    tag = edition["tag"]
    published = edition["publishedAt"][:10]
    formats = []
    for ext, media_type in (("pdf", "application/pdf"), ("epub", "application/epub+zip")):
        asset = edition["assets"][ext]
        size = f'{asset["sizeBytes"] / 1_000_000:.1f}'
        if language != "en":
            size = size.replace(".", ",")
        url = escape(asset_url(tag, asset["name"]), quote=True)
        formats.append(
            f'<li><a class="button primary" href="{url}" type="{media_type}" data-book-download>{copy["download"]} {ext.upper()}</a>'
            f'<p>{size} MB · {copy[ext]}</p></li>'
        )
    return (
        f'<p class="book-edition">{UX_COPY[language]["current"]} · <time datetime="{published}">{calendar_label(published, language)}</time></p>\n'
        f'          <ul class="book-downloads">{"".join(formats)}</ul>'
    )


def edition_notes(edition, copy):
    markdown = edition["notesMarkdown"]
    notes = render_notes(markdown)
    # Only repair the known complete plain-text bullet, never inline Markdown.
    merged = "- Revisão das abordagens de concorrência, cancelamento e tratamento de falhas. - Aprimoramento dos exemplos de consultas com Entity Framework Core e PostgreSQL."
    corrected = "- Revisão das abordagens de concorrência, cancelamento e tratamento de falhas.\n- Aprimoramento dos exemplos de consultas com Entity Framework Core e PostgreSQL."
    candidate = "\n".join(corrected if line == merged else line for line in markdown.split("\n"))
    if candidate != markdown:
        try:
            notes = render_notes(candidate)
        except ValueError:
            # Keep the original valid rendering if the extra line exceeds a limit.
            pass
    language = f'<p>{copy["notes_language"]}</p>' if copy["notes_language"] else ""
    return f'{language}<div class="book-release-notes" lang="pt-BR">{notes}</div>'


def edition_notes_markup(edition, copy, language):
    if edition is None:
        return ""
    link = f'<p class="book-release-notes"><a href="{release_url(edition["tag"])}">{copy["release_notes"]}</a></p>'
    if not edition.get("notesMarkdown"):
        return f'<div class="container book-edition-notes">{link}</div>'
    return (f'<section class="section" id="edition-changes" aria-labelledby="edition-changes-title">'
            f'<div class="container"><h2 id="edition-changes-title">{copy["edition_changes"]}</h2>'
            f'<details class="book-disclosure"><summary>{UX_COPY[language]["expand"]}</summary>'
            f'{edition_notes(edition, copy)}{link}</details></div></section>')


def catalog_sections(snapshot, language):
    catalog = snapshot["catalog"]
    chapters = {item["id"]: item for item in snapshot["chapters"] if item["status"] == "published"}
    sections = []
    for area in catalog["areas"]:
        titles = AREA_LABELS.get(area["id"])
        title = (titles[0 if language == "en" else 1] if titles and language != "pt-BR" else area["title"])
        label_lang = ' lang="pt-BR"' if not titles and language != "pt-BR" else ""
        area_url = escape(blob_url(catalog["sourceCommit"], area["path"]), quote=True)
        items = []
        for chapter_id in area["chapterIds"]:
            chapter = chapters[chapter_id]
            url = escape(blob_url(catalog["sourceCommit"], chapter["path"]), quote=True)
            items.append(f'<li><a href="{url}" lang="pt-BR">{chapter_id} · {escape(chapter["title"])}</a></li>')
        count = UX_COPY[language]["one_chapter"] if len(items) == 1 else UX_COPY[language]["area_count"].format(count=len(items))
        sections.append(
            f'          <section><h3><a href="{area_url}"{label_lang}>{escape(title)}</a></h3>'
            f'<details open><summary>{count}</summary><ul>{"".join(items)}</ul></details></section>'
        )
    return "\n".join(sections), len(chapters)


def chapter_event_markup(item, chapter, language, source):
    subject = item["subjectId"]
    identifier = f'<span lang="pt-BR">{subject} · {escape(chapter["title"])}</span>' if chapter else subject
    if item["kind"] in {"chapter-published", "chapter-revised"} and chapter["status"] == "published":
        identifier = f'<a href="{source}">{identifier}</a>'
    day = item["occurredOn"]
    return identifier + (f' · <time datetime="{day}">{calendar_label(day, language)}</time>' if day else "")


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
    for items, heading in ((dated, ""), (undated, f'<h3>{copy["undated"]}</h3>')):
        if items:
            links = []
            for item in items:
                chapter = chapters[item["subjectId"]]
                links.append(chapter_event_markup(item, chapter, language, blob_url(source_commit, chapter["path"])))
            groups.append(heading + "<ul class=\"book-recent\">" + "".join(f"<li>{link}</li>" for link in links) + "</ul>")
    return "".join(groups)


def history_markup(snapshot, language, copy):
    display_locale = tuple(ROUTES).index(language)
    chapters = {chapter["id"]: chapter for chapter in snapshot["chapters"]}
    items = []
    for item in snapshot["events"]:
        kind = item["kind"]
        if kind == "edition-published":
            continue
        label = EVENT_LABELS[kind][display_locale]
        details = chapter_event_markup(item, chapters.get(item["subjectId"]), language,
                                       blob_url(item["sourceCommit"], item["sourcePath"]))
        items.append(f'<li id="{item["eventId"]}">{label} · {details}</li>')
    editions = []
    events = {item["subjectId"]: item["eventId"] for item in snapshot["events"] if item["kind"] == "edition-published"}
    for edition in snapshot["editions"]:
        tag = edition["tag"]
        commit = edition["sourceCommit"]
        day = edition["publishedAt"][:10]
        guide = blob_url(commit, "docs/livro.md#autenticidade-e-proced%C3%AAncia")
        anchor = f' id="{events[tag]}"' if tag in events else ""
        edition_label = UX_COPY[language]["current"] if tag == snapshot["referenceEditionTag"] and edition["status"] == "available" else copy["edition"]
        label = f'{edition_label} · <time datetime="{day}">{calendar_label(day, language)}</time>'
        if edition["status"] == "withdrawn":
            editions.append(f'<li{anchor}>{label} · {copy["withdrawn"]}</li>')
            continue
        notes = ""
        if edition.get("notesMarkdown"):
            if tag == snapshot["referenceEditionTag"]:
                notes = f'<p><a href="#edition-changes">{copy["edition_changes"]}</a></p>'
            else:
                notes = f'<details><summary>{copy["edition_changes"]}</summary>{edition_notes(edition, copy)}</details>'
        editions.append(f'''<li{anchor}><a href="{release_url(tag)}">{label}</a>
            <ul><li><a href="{guide}">{copy["integrity"]}</a></li>
            <li><a href="{asset_url(tag, "SHA256SUMS")}">{copy["sums"]}</a></li></ul>{notes}</li>''')
    return f'<ul class="book-history-list">{"".join(items + editions)}</ul>' if items or editions else ""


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


def render(snapshot, language):
    copy = COPY[language]
    ux = UX_COPY[language]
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
    navigation = "".join(f'<li><a href="#{key}">{copy[key]}</a></li>' for key in ("recent", "chapters", "history", "author"))
    sections, chapter_count = catalog_sections(snapshot, language)
    count = copy["chapter_count"].format(chapters=chapter_count, areas=len(snapshot["catalog"]["areas"]))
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
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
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
    <section class="section" id="downloads" data-public-anchor>
      <div class="container book-intro">
        <div>
          <h1 lang="pt-BR">{heading}</h1>
          <p>{copy['intro']}</p>
          <p class="book-meta">{count} · {copy['language']}</p>
          {edition_links(edition, copy, language)}
          <p>{copy['connection']}</p>
        </div>
        {cover}
      </div>
    </section>
    <nav class="container book-nav" aria-label="{copy['nav']}"><ul class="book-actions">{navigation}</ul></nav>
    {edition_notes_markup(edition, copy, language)}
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
        <p>{copy['chapter_language']}. {ux['github']}</p>
        <ul class="book-actions"><li><a href="{blob_url(source, snapshot['catalog']['indexPath'])}">{copy['index']}</a></li>
          <li><a href="{blob_url(source, 'docs/roadmap-de-estudos.md')}">{copy['roadmap']}</a></li></ul>
        <div class="book-areas">
{sections}
        </div>
      </div>
    </section>
    <section class="section" id="history" data-public-anchor>
      <div class="container">
        <h2>{copy['history']}</h2>
        <p>{copy['history_intro']}</p>
        {history_markup(snapshot, language, copy)}
        <div class="book-rss" data-rss-feed>
          <p>{copy['rss']}</p>
          <button class="button secondary" type="button" hidden>{ux['rss_copy']}</button>
          <details data-rss-fallback><summary>{ux['rss_address']}</summary><input type="text" aria-label="{ux['rss_address']}" value="{SITE_ORIGIN}{RSS_ROUTE}" readonly><a href="{RSS_ROUTE}" type="application/rss+xml">{ux['rss_address']}</a></details>
          <p role="status" data-copied="{ux['copied']}" data-copy-failed="{ux['copy_failed']}"></p>
        </div>
        <p><a href="{UPSTREAM}/releases">{copy['releases']}</a></p>
      </div>
    </section>
    <section class="section" id="author" data-public-anchor>
      <div class="container">
        <h2>{copy['author']}</h2>
        <div class="book-author">
          <img src="/assets/profile/rodrigo-about.webp" alt="{ux['portrait']}" width="320" height="428" loading="lazy" decoding="async">
          <div><p>{copy['author_text']}</p>
          <ul class="book-actions"><li><a href="{home}#about">{copy['profile']}</a></li>
            <li><a href="{home}case-studies/engenharia-dotnet/">{copy['case_study']}</a></li></ul></div>
        </div>
        <h3>{copy['license']}</h3>
        <ul><li>{copy['editorial_license']} · <a href="{escape(snapshot['licenses']['editorial'], quote=True)}">CC BY-NC 4.0</a></li>
          <li>{copy['code_license']} · <a href="{escape(snapshot['licenses']['code'], quote=True)}">MIT</a></li></ul>
        <p>{copy['cover_credit']}</p>
      </div>
    </section>
  </main>
  <footer class="site-footer"><div class="container footer-inner"><span>Rodrigo de Oliveira</span>
    <a class="text-link" href="{home}">{copy['back']}</a><a class="text-link" href="{home}#projects">{copy['projects']}</a></div></footer>
  <script src="/assets/js/site.js" defer></script>
  <script src="/assets/js/pwa-register.js" defer></script>
</body>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--root", type=type(ROOT), default=ROOT)
    args = parser.parse_args()
    snapshot = load_snapshot(args.root)
    pages = {args.root / route.strip("/") / "index.html": render(snapshot, language).encode("utf-8")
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
