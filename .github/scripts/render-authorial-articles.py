#!/usr/bin/env python3
"""Render only published authorial Markdown into deterministic Pages HTML."""

from __future__ import annotations

import argparse
import html
import json
import hashlib
import re
import unicodedata
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import markdown
import nh3
from markdown.extensions.fenced_code import FencedBlockPreprocessor
from markdown.preprocessors import NormalizeWhitespace
from markdown.util import ETX, STX
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Generic, Keyword, Name, Number, Operator, String

from analytics_html import meta_csp
from editorial_content import (
    ContentError, LEGACY_ARTICLE_HTML_DIGESTS, ROOT, ROUTES, homepage_highlights, load_articles,
    matches_legacy_article_html, published_in_language, topic_label,
)
from webmcp_origin_trial import meta_line

ORIGIN = "https://rodrioliveira.com"
LANG_ORDER = ("pt-BR", "en", "es-419")
# These editions cover .NET. A C# tag by itself does not imply that scope.
DOTNET_ARTICLES = {"domain-events", "ef-core-11-complex-types"}
HREFLANG = {"pt-BR": "pt-BR", "en": "en", "es-419": "es"}
SOCIAL = {"pt-BR": "rodrigo-de-oliveira-og-pt-br.png", "en": "rodrigo-de-oliveira-og-en.png", "es-419": "rodrigo-de-oliveira-og.png"}
LABELS = {"pt-BR": "PT", "en": "EN", "es-419": "ES"}
HOME = {"pt-BR": "/", "en": "/en/", "es-419": "/es/"}
RESUME = {"pt-BR": "/curriculo/", "en": "/en/resume/", "es-419": "/es/curriculo/"}
RSS_ROUTES = {language: route + "rss/" for language, route in ROUTES.items()}
LEGACY_PUBLICATIONS_LINK = '<a href="/publicacoes/">Publicações externas</a>'
SERVICES = {"pt-BR": "/servicos/", "en": "/en/services/", "es-419": "/es/servicios/"}
OFFLINE_LIBRARIES = {
    "pt-BR": "/biblioteca-offline/", "en": "/en/offline-library/", "es-419": "/es/biblioteca-offline/",
}
RSS_LABEL = {
    "pt-BR": "Acompanhar artigos via RSS",
    "en": "Follow articles via RSS",
    "es-419": "Seguir los artículos por RSS",
}
CONTINUITY_COPY = {
    "pt-BR": ("Continuar de onde parei", "Limpar progresso", "Progresso limpo.", "Não foi possível limpar o progresso."),
    "en": ("Continue reading", "Clear reading progress", "Reading progress cleared.", "Could not clear reading progress."),
    "es-419": ("Continuar la lectura", "Borrar progreso de lectura", "Se borró el progreso de lectura.", "No se pudo borrar el progreso."),
}
LEGACY_INVITATION = {
    "pt-BR": ("Receba um aviso quando eu publicar novos artigos em português.", "Gerenciar notificações"),
    "en": ("Get notified when I publish new articles in Brazilian Portuguese.", "Manage notifications (in Portuguese)"),
    "es-419": ("Recibe un aviso cuando publique nuevos artículos en portugués de Brasil.", "Gestionar notificaciones (en portugués)"),
}
COPY = {
    "pt-BR": {"title": "Artigos", "description": "Artigos autorais sobre arquitetura de software e engenharia.", "lead": "Artigos sobre arquitetura de software, .NET, sistemas distribuídos e os desafios da engenharia de software na prática.", "home": "Início", "resume": "Currículo", "services": "Serviços", "search": "Buscar artigos", "tag": "Assunto", "all": "Todos os assuntos", "empty": "Ainda não há artigos publicados neste idioma.", "no_results": "Nenhum artigo corresponde à busca ou ao assunto selecionado.", "clear": "Limpar filtros", "one_result": "{count} artigo encontrado", "many_results": "{count} artigos encontrados", "read": "Ler artigo", "minute": "min de leitura", "published": "Publicado em", "updated": "Atualizado em", "related": "Artigos relacionados", "share": "Compartilhar", "copy": "Copiar URL", "copied": "URL copiada.", "copy_help": "Selecione e copie a URL exibida.", "unavailable": "Tradução indisponível; abrir índice de artigos", "skip": "Ir para o conteúdo", "back": "Voltar aos artigos", "language": "Idioma", "navigation": "Navegação principal", "breadcrumbs": "Caminho de navegação"},
    "en": {"title": "Articles", "description": "Original articles about software architecture and engineering.", "lead": "Articles on software architecture, .NET, distributed systems, and the practical challenges of software engineering.", "home": "Home", "resume": "Resume", "services": "Services", "search": "Search articles", "tag": "Topic", "all": "All topics", "empty": "No articles have been published in this language yet.", "no_results": "No articles match your search or selected topic.", "clear": "Clear filters", "one_result": "{count} article found", "many_results": "{count} articles found", "read": "Read article", "minute": "min read", "published": "Published", "updated": "Updated", "related": "Related articles", "share": "Share", "copy": "Copy URL", "copied": "URL copied.", "copy_help": "Select and copy the URL shown.", "unavailable": "Translation unavailable; open article index", "skip": "Skip to content", "back": "Back to articles", "language": "Language", "navigation": "Primary navigation", "breadcrumbs": "Breadcrumb"},
    "es-419": {"title": "Artículos", "description": "Artículos propios sobre arquitectura de software e ingeniería.", "lead": "Artículos sobre arquitectura de software, .NET, sistemas distribuidos y los desafíos de la ingeniería de software en la práctica.", "home": "Inicio", "resume": "Currículum", "services": "Servicios", "search": "Buscar artículos", "tag": "Tema", "all": "Todos los temas", "empty": "Todavía no hay artículos publicados en este idioma.", "no_results": "Ningún artículo coincide con la búsqueda o el tema seleccionado.", "clear": "Borrar filtros", "one_result": "{count} artículo encontrado", "many_results": "{count} artículos encontrados", "read": "Leer artículo", "minute": "min de lectura", "published": "Publicado el", "updated": "Actualizado el", "related": "Artículos relacionados", "share": "Compartir", "copy": "Copiar URL", "copied": "URL copiada.", "copy_help": "Selecciona y copia la URL mostrada.", "unavailable": "Traducción no disponible; abrir índice de artículos", "skip": "Ir al contenido", "back": "Volver a los artículos", "language": "Idioma", "navigation": "Navegación principal", "breadcrumbs": "Ruta de navegación"},
}
MONTHS = {"pt-BR": ("jan.", "fev.", "mar.", "abr.", "mai.", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."),
          "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
          "es-419": ("ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic.")}
TAGS = {"p", "h2", "h3", "h4", "ul", "ol", "li", "blockquote", "pre", "code", "table", "thead", "tbody", "tr", "th", "td", "a", "img", "em", "strong", "hr", "br"}
READING_COPY = {
    "pt-BR": ("Neste artigo", "Ações no início do artigo", "Ações no fim do artigo", "Link do artigo",
              "Copiar link", "Link copiado.", "Copie o link selecionado.", "Ampliar diagrama", "Diagrama ampliado", "Fechar"),
    "en": ("On this page", "Actions at the start of the article", "Actions at the end of the article", "Article link",
           "Copy link", "Link copied.", "Copy the selected link.", "Enlarge diagram", "Enlarged diagram", "Close"),
    "es-419": ("En este artículo", "Acciones al inicio del artículo", "Acciones al final del artículo", "Enlace del artículo",
               "Copiar enlace", "Enlace copiado.", "Copia el enlace seleccionado.", "Ampliar diagrama", "Diagrama ampliado", "Cerrar"),
}
SECTION_HEADING = re.compile(r"<h2>(.*?)</h2>", re.DOTALL)
SECTION_MARKER = re.compile(r"\s+\{#(section-[a-z0-9]+(?:-[a-z0-9]+)*)\}\s*$")
STANDALONE_IMAGE = re.compile(r'<p>\s*(<img\s(?:[^">]|"[^"]*")+>)\s*</p>')
SEARCH_ASSETS = {"pt-BR": "pt-br", "en": "en", "es-419": "es-419"}
MAX_SEARCH_BYTES = 512 * 1024
SEARCH_COPY = {
    "pt-BR": ("Abrir seção", "Busca por título, resumo e assuntos. O texto integral está indisponível.", "Exibindo os primeiros {count} resultados."),
    "en": ("Open section", "Searching titles, summaries, and topics. Full text is unavailable.", "Showing the first {count} results."),
    "es-419": ("Abrir sección", "Búsqueda por título, resumen y temas. El texto completo no está disponible.", "Se muestran los primeros {count} resultados."),
}
OFFLINE_COPY = {
    "pt-BR": ("Minha biblioteca", "Disponível offline", "Precisa de conexão", "Disponibilidade offline não verificada"),
    "en": ("My library", "Available offline", "Needs a connection", "Offline availability could not be verified"),
    "es-419": ("Mi biblioteca", "Disponible sin conexión", "Necesita conexión", "No se pudo verificar la disponibilidad sin conexión"),
}
PERSONAL_COPY = {
    "pt-BR": {
        "title": "Lista de leitura", "favorite": "Favorito", "favorites": "Favoritos",
        "partial": "Em leitura", "finished": "Concluídos", "downloaded": "Baixados",
        "unread": "Não iniciados", "all": "Todos os artigos", "personal": "Todos da minha lista",
        "filter": "Estado de leitura", "clear": "Limpar favoritos deste idioma",
        "empty": "Nenhum artigo nesta seleção.", "error": "Não foi possível alterar os favoritos neste navegador.",
        "cleared": "Favoritos deste idioma limpos.", "unread_label": "Leitura não iniciada",
    },
    "en": {
        "title": "Reading list", "favorite": "Favorite", "favorites": "Favorites",
        "partial": "In progress", "finished": "Finished", "downloaded": "Downloaded",
        "unread": "Unread", "all": "All articles", "personal": "Everything on my list",
        "filter": "Reading status", "clear": "Clear favorites in this language",
        "empty": "No articles in this selection.", "error": "Could not update favorites in this browser.",
        "cleared": "Favorites in this language cleared.", "unread_label": "Unread",
    },
    "es-419": {
        "title": "Lista de lectura", "favorite": "Favorito", "favorites": "Favoritos",
        "partial": "En lectura", "finished": "Terminados", "downloaded": "Descargados",
        "unread": "Sin empezar", "all": "Todos los artículos", "personal": "Todo lo de mi lista",
        "filter": "Estado de lectura", "clear": "Borrar favoritos de este idioma",
        "empty": "No hay artículos en esta selección.", "error": "No se pudieron actualizar los favoritos en este navegador.",
        "cleared": "Se borraron los favoritos de este idioma.", "unread_label": "Lectura sin empezar",
    },
}
PERSISTENCE_COPY = {
    "pt-BR": ("Proteger armazenamento offline",
              "A persistência reduz o risco de remoção automática dos dados pelo navegador. Você ainda pode limpar os dados. Mantenha um backup separado do que precisar preservar.",
              "Armazenamento persistente concedido.", "O navegador pode remover dados automaticamente.",
              "O navegador não concedeu persistência.", "Não foi possível verificar ou solicitar persistência."),
    "en": ("Protect offline storage",
           "Persistent storage reduces the risk that the browser will remove data automatically. You can still clear site data. Keep a separate backup of anything you need to retain.",
           "Persistent storage granted.", "The browser may remove data automatically.",
           "The browser did not grant persistent storage.", "Could not check or request persistent storage."),
    "es-419": ("Proteger el almacenamiento sin conexión",
               "La persistencia reduce el riesgo de que el navegador elimine datos automáticamente. Aún puedes borrar los datos del sitio. Conserva una copia de respaldo aparte de lo que necesites guardar.",
               "Almacenamiento persistente concedido.", "El navegador puede eliminar datos automáticamente.",
               "El navegador no concedió persistencia.", "No se pudo verificar ni solicitar la persistencia."),
}


def escape(value: str) -> str:
    return html.escape(value, quote=True)


def json_script(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def date_label(value: str, language: str) -> str:
    parsed = date.fromisoformat(value)
    month = MONTHS[language][parsed.month - 1]
    return f"{month} {parsed.day}, {parsed.year}" if language == "en" else f"{parsed.day} {month} {parsed.year}"


def reading_minutes(body: str) -> int:
    return max(1, (len(re.findall(r"\b\w+\b", body, re.UNICODE)) + 199) // 200)


def safe_link(value: str) -> bool:
    if any(ord(char) < 32 for char in value) or "\\" in value or value.startswith("//"):
        return False
    if value.startswith("/") or value.startswith("#"):
        return True
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    if not parts.scheme and not parts.netloc and parts.path and not parts.query:
        return True
    return parts.scheme == "https" and bool(parts.hostname) and not parts.username and not parts.password


def safe_image(value: str) -> bool:
    return bool(re.fullmatch(r"/assets/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp)", value)) and ".." not in value


def filter_attribute(tag: str, name: str, value: str) -> str | None:
    if tag == "a" and name == "href":
        return value if safe_link(value) else None
    if tag == "img" and name == "src":
        return value if safe_image(value) else None
    if tag == "code" and name == "class":
        return value if re.fullmatch(r"language-[a-zA-Z0-9_#+.\-]{1,40}", value) else None
    if tag in {"th", "td"} and name == "align":
        return value if value in {"left", "center", "right"} else None
    return value


class ImageInspector(HTMLParser):
    def __init__(self, root: Path):
        super().__init__()
        self.root = root

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "img":
            return
        image = dict(attrs)
        src, alt = image.get("src"), image.get("alt")
        if not src or not safe_image(src) or not alt or not alt.strip():
            raise ContentError("Markdown image requires a local /assets/ source and meaningful alt text")
        path = self.root / src.lstrip("/")
        if not path.is_file() or not path.resolve().is_relative_to(self.root.resolve()) or any(
            parent.is_symlink() for parent in (path, *path.parents) if parent != self.root.parent
        ):
            raise ContentError(f"Markdown image missing or symlinked: {src}")


class ImageSources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            source = dict(attrs).get("src")
            if source:
                self.sources.add(source)


class HeadingInspector(HTMLParser):
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h5", "h6"}:
            raise ContentError("Article body headings must use levels 2 through 4")


class HeadingText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, value: str) -> None:
        self.parts.append(value)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            self.parts.append(dict(attrs).get("alt") or "")
        elif tag == "br":
            self.parts.append(" ")


class SearchText(HeadingText):
    """Read editorial text and code, keeping token boundaries across blocks."""

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "li", "pre", "th", "td", "blockquote", "h2", "h3", "h4"}:
            self.parts.append(" ")


def search_sections(body: str) -> list[list[str]]:
    # The generated code header is UI. The pre/code element contains the source.
    body = re.sub(r'<div class="authorial-code-header">.*?</div>', "", body, flags=re.DOTALL)
    parts = re.split(r'<h2 id="([^"]+)" tabindex="-1">(.*?)</h2>', body, flags=re.DOTALL)
    sections = [("", "", parts[0]), *zip(parts[1::3], parts[2::3], parts[3::3])]
    passages = []
    for fragment, heading, markup in sections:
        subparts = re.split(r'<h[34]>(.*?)</h[34]>', markup, flags=re.DOTALL)
        for title, content in [(heading, subparts[0]), *zip(subparts[1::2], subparts[2::2])]:
            label, text = HeadingText(), SearchText()
            label.feed(title)
            text.feed(content)
            name = " ".join("".join(label.parts).split())
            passage = " ".join("".join(text.parts).split())
            if name or passage:
                passages.append([fragment, name, passage])
    return passages


def search_module(language: str, selected: list[dict], reading: dict, sections: dict) -> tuple[str, str]:
    records = {item["url"]: [reading[item["url"]]["revision"], sections[item["url"]]] for item in selected}
    corpus = json_script(records)
    revision = hashlib.sha256(corpus.encode("utf-8")).hexdigest()
    prefix = f'// Generated from published authorial Markdown.\nexport const version = 1;\nexport const language = "{language}";\n'
    source = prefix + f'export const revision = "{revision}";\nexport const records = {corpus};\n'
    if len(source.encode("utf-8")) > MAX_SEARCH_BYTES:
        return "", prefix + 'export const revision = "";\nexport const records = null;\n'
    return revision, source


def validate_draft_assets(root: Path) -> None:
    articles = load_articles(root, published_only=False)
    published_images = set()
    for article in articles:
        if article["status"] != "published":
            continue
        images = ImageSources()
        images.feed(render_markdown(article["body"], root, article["language"]))
        published_images.update(images.sources)
        if article.get("cover_image"):
            published_images.add(article["cover_image"])
    for article in articles:
        if article["status"] != "draft":
            continue
        images = ImageSources()
        images.feed(markdown.markdown(article["body"], extensions=["fenced_code", "tables", "sane_lists"]))
        for source in images.sources | {article.get("cover_image") or ""}:
            if source.startswith("/assets/") and source not in published_images and (root / source.lstrip("/")).exists():
                raise ContentError(f"Draft asset must remain outside public /assets/: {article['id']}: {source}")


SCROLL_LABELS = {
    "pt-BR": ("Bloco de código com rolagem horizontal", "Tabela com rolagem horizontal"),
    "en": ("Horizontally scrollable code block", "Horizontally scrollable table"),
    "es-419": ("Bloque de código con desplazamiento horizontal", "Tabla con desplazamiento horizontal"),
}
CODE_LABELS = {
    "pt-BR": ("Código", "Copiar código", "Código copiado.", "Código selecionado. Use o comando de copiar do dispositivo."),
    "en": ("Code", "Copy code", "Code copied.", "Code selected. Use your device’s copy command."),
    "es-419": ("Código", "Copiar código", "Código copiado.", "Código seleccionado. Usa el comando de copiar del dispositivo."),
}
CODE_LANGUAGES = {
    "csharp": ("C#", ("cs", "c#")), "javascript": ("JavaScript", ("js",)),
    "typescript": ("TypeScript", ("ts",)), "html": ("HTML", ()), "css": ("CSS", ()),
    "sql": ("SQL", ()), "json": ("JSON", ()), "yaml": ("YAML", ("yml",)), "xml": ("XML", ()),
    "bash": ("Bash", ("sh", "shell")), "powershell": ("PowerShell", ("ps1", "pwsh")),
    "terraform": ("Terraform / HCL", ("hcl", "tf")), "dockerfile": ("Dockerfile", ("docker",)),
    "python": ("Python", ("py",)), "markdown": ("Markdown", ("md",)),
}
CODE_LEXERS = {alias: (lexer, label) for lexer, (label, aliases) in CODE_LANGUAGES.items() for alias in (lexer, *aliases)}
TOKEN_CLASSES = (
    (Comment, "comment"), (String, "string"), (Number, "number"),
    (Keyword.Type, "type"), (Name.Class, "type"), (Name.Namespace, "type"), (Name.Builtin, "type"),
    (Name.Function, "callable"), (Name.Decorator, "callable"), (Name.Attribute, "callable"),
    (Keyword, "keyword"), (Name.Tag, "keyword"), (Generic.Heading, "keyword"), (Operator, "operator"),
)
CODE_BLOCK = re.compile(r'<pre><code(?: class="language-([a-zA-Z0-9_#+.\-]{1,40})")?>([^<]*)</code></pre>')


class PreserveFencedWhitespace(NormalizeWhitespace):
    """Keep fenced tabs and space-only lines through Markdown's whitespace pass."""

    def run(self, lines: list[str]) -> list[str]:
        # Choose placeholders against the same text that Markdown will keep.
        source = "\n".join(lines).replace(STX, "").replace(ETX, "")
        source = source.replace("\r\n", "\n").replace("\r", "\n")
        prefix = "AUTHORIAL_FENCE_"
        while prefix in source:
            prefix += "_"
        contents = []

        def protect(match: re.Match[str]) -> str:
            before = source[match.start():match.start("code")]
            after = source[match.end("code"):match.end()]
            contents.append(match["code"])
            return f"{before}{prefix}{len(contents) - 1}_\n{after}"

        protected = FencedBlockPreprocessor.FENCED_BLOCK_RE.sub(protect, source)
        normalized = "\n".join(super().run(protected.split("\n")))
        restored = re.sub(rf"{prefix}(\d+)_\n", lambda match: contents[int(match[1])], normalized)
        return restored.split("\n")


def highlight_code(code: str, lexer_name: str) -> str:
    lexer = get_lexer_by_name(lexer_name, stripnl=False, ensurenl=False)
    tokens = list(lexer.get_tokens(code))
    if "".join(value for _, value in tokens) != code:
        return escape(code)
    parts = []
    for token, value in tokens:
        css = next((name for group, name in TOKEN_CLASSES if token in group), None)
        parts.append(f'<span class="syntax-{css}">{escape(value)}</span>' if css and value else escape(value))
    return "".join(parts)


def code_block(match: re.Match[str], language: str) -> str:
    fallback, button, copied, help_text = CODE_LABELS[language]
    declared = match[1]
    code = html.unescape(match[2])
    lexer = CODE_LEXERS.get(declared.lower()) if declared else None
    label = lexer[1] if lexer else declared or fallback
    content = highlight_code(code, lexer[0]) if lexer else escape(code)
    css = f' class="language-{escape(declared)}"' if declared else ""
    return (f'<div class="authorial-code"><div class="authorial-code-header">'
            f'<span>{escape(label)}</span><button type="button" data-copy-code hidden>{escape(button)}</button></div>'
            f'<p class="authorial-code-status" role="status" data-copied="{escape(copied)}" data-copy-help="{escape(help_text)}"></p>'
            f'<pre tabindex="0" role="group" aria-label="{SCROLL_LABELS[language][0]}">'
            f'<code{css}>{content}</code></pre></div>')


def render_markdown(body: str, root: Path, language: str) -> str:
    parser = markdown.Markdown(extensions=["fenced_code", "tables", "sane_lists"], output_format="html")
    parser.preprocessors.register(PreserveFencedWhitespace(parser), "normalize_whitespace", 30)
    raw = parser.convert(body)
    HeadingInspector().feed(raw)
    clean = nh3.clean(raw, tags=TAGS, clean_content_tags={"script", "style", "iframe", "svg", "math", "object", "form", "template"},
                     attributes={"a": {"href", "title"}, "img": {"src", "alt", "title"}, "code": {"class"}, "th": {"align"}, "td": {"align"}},
                     attribute_filter=filter_attribute, url_schemes={"https"}, link_rel="noopener noreferrer")
    ImageInspector(root).feed(clean)
    code_label, table_label = SCROLL_LABELS[language]
    clean = CODE_BLOCK.sub(lambda match: code_block(match, language), clean)
    return (clean.replace("<pre>", f'<pre tabindex="0" role="group" aria-label="{code_label}">')
            .replace("<table>", f'<table tabindex="0" aria-label="{table_label}">'))


def link_sections(body: str, label: str) -> tuple[str, str]:
    headings = [(match[1], SECTION_MARKER.search(match[1])) for match in SECTION_HEADING.finditer(body)]
    reserved = [marker[1] for _, marker in headings if marker]
    if len(reserved) != len(set(reserved)):
        raise ContentError("Article section IDs must be unique")
    used = set(reserved)
    sections = []
    for markup, marker in headings:
        title = markup[:marker.start()] if marker else markup
        plain = HeadingText()
        plain.feed(title)
        name = " ".join("".join(plain.parts).split()) or label
        if marker:
            fragment = marker[1]
        else:
            ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
            slug = "section-" + (re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "heading")
            fragment, number = slug, 2
            while fragment in used:
                fragment = f"{slug}-{number}"
                number += 1
            used.add(fragment)
        sections.append((fragment, name, title))
    if not sections:
        return body, ""

    replacements = iter(sections)

    def anchor(_match: re.Match[str]) -> str:
        fragment, _, title = next(replacements)
        return f'<h2 id="{fragment}" tabindex="-1">{title}</h2>'

    links = "".join(f'<li><a href="#{fragment}">{escape(name)}</a></li>' for fragment, name, _ in sections)
    contents = (f'<details class="authorial-toc"><summary>{label}</summary>'
                f'<nav aria-label="{label}" data-authorial-toc><ol>{links}</ol></nav></details>')
    return SECTION_HEADING.sub(anchor, body), contents


def render_figures(body: str, enlarge: str, dialog_title: str, close: str) -> tuple[str, str]:
    def figure(match: re.Match[str]) -> str:
        images = ImageSources()
        images.feed(match[1])
        source = escape(next(iter(images.sources)))
        return (f'<figure class="authorial-figure"><a href="{source}" data-authorial-figure>'
                f'{match[1]}<span data-figure-label hidden>{enlarge}</span></a></figure>')

    body, count = STANDALONE_IMAGE.subn(figure, body)
    dialog = (f'<dialog class="authorial-figure-dialog" aria-label="{dialog_title}">'
              f'<button type="button" data-close-figure autofocus>{close}</button>'
              f'<figure class="authorial-figure-stage" aria-label="{dialog_title}"></figure></dialog>'
              if count else "")
    return body, dialog


def icon(drawing: str) -> str:
    return (f'<svg class="action-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
            f'<path d="{drawing}"/></svg>')


def action_button(attributes: str, label: str, drawing: str) -> str:
    return (f'<button type="button" {attributes} aria-label="{escape(label)}" title="{escape(label)}">'
            f'{icon(drawing)}<span class="action-label">{escape(label)}</span></button>')


def breadcrumbs(language: str, title: str, article: bool = False) -> str:
    c = COPY[language]
    home = icon("m3 10 9-7 9 7M5 9v11h5v-6h4v6h5V9")
    index = f'<li><a href="{ROUTES[language]}" data-authorial-back>{c["title"]}</a></li>' if article else ""
    return (f'<nav class="authorial-breadcrumbs" aria-label="{c["breadcrumbs"]}"><ol>'
            f'<li><a href="{HOME[language]}" aria-label="{c["home"]}" title="{c["home"]}">{home}</a></li>'
            f'{index}<li aria-current="page"><span>{escape(title)}</span></li></ol></nav>')


def article_actions(article: dict, placement: str, label: str) -> str:
    language = article["language"]
    _, _, _, link_label, copy, copied, copy_help, *_ = READING_COPY[language]
    url = escape(ORIGIN + article["url"])
    # Keep a single manual link in the HTML-only experience.
    field = (f'<input type="url" data-share-url aria-label="{link_label}" value="{url}" readonly'
             f'{" hidden" if placement == "start" else ""}>')
    hidden = " hidden" if placement == "start" else ""
    copy_button = action_button("data-copy hidden", copy,
                                "M10 13a4 4 0 0 0 6 .5l4-4a4 4 0 1 0-5.7-5.7l-2.3 2.3M14 11a4 4 0 0 0-6-.5l-4 4a4 4 0 1 0 5.7 5.7l2.3-2.3")
    share_button = action_button("data-share hidden", COPY[language]["share"],
                                 "M12 15V3m-4 4 4-4 4 4M7 11H5v10h14V11h-2")
    favorite = favorite_button(article, compact=True) if placement == "start" else ""
    feedback = favorite_feedback(language) if favorite else ""
    return (f'<fieldset class="authorial-share authorial-actions-{placement}"{hidden}>'
            f'<legend class="visually-hidden">{label}</legend>'
            f'<span data-offline-action></span>{copy_button}{share_button}{favorite}{field}{feedback}'
            f'<output aria-live="polite" aria-atomic="true" data-share-status data-copied="{copied}" '
            f'data-copy-help="{copy_help}"></output></fieldset>')


def favorite_button(article: dict, compact: bool = False) -> str:
    label = PERSONAL_COPY[article["language"]]["favorite"]
    attrs = (f'data-favorite="{escape(article["id"])}" aria-pressed="false" hidden')
    if compact:
        return action_button(attrs, label, "m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z")
    return (f'<button type="button" {attrs} aria-label="{escape(label + " — " + article["title"])}">'
            f'{label}</button>')


def favorite_feedback(language: str) -> str:
    c = PERSONAL_COPY[language]
    return (f'<output class="authorial-favorite-status" aria-live="polite" aria-atomic="true" '
            f'data-favorite-feedback data-error="{c["error"]}" data-cleared="{c["cleared"]}"></output>')


def reading_filter(language: str, *, library: bool = False) -> str:
    c = PERSONAL_COPY[language]
    names = ["favorites", "partial", "finished", "downloaded"]
    if not library:
        names.append("unread")
    options = "".join(f'<option value="{name}">{c[name]}</option>' for name in names)
    default = c["personal"] if library else c["all"]
    return (f'<span class="authorial-reading-filter" data-reading-filter>'
            f'<label for="reading-status">{c["filter"]}</label>'
            f'<select id="reading-status"><option value="">{default}</option>{options}</select></span>')


def personal_library(language: str) -> str:
    c = PERSONAL_COPY[language]
    _, available, needs_connection, unknown = OFFLINE_COPY[language]
    counts = "".join(f'<div><dt>{c[status]}</dt><dd data-library-count="{status}">0</dd></div>'
                     for status in ("favorites", "partial"))
    counts += f'<div><dt>{c["downloaded"]}</dt><dd data-library-count="downloaded" data-unverified>{unknown}</dd></div>'
    return (f'<section class="authorial-personal" data-personal-library aria-labelledby="personal-title" '
            f'data-empty="{c["empty"]}" data-favorite-label="{c["favorite"]}" data-unread-label="{c["unread_label"]}" '
            f'data-read-label="{COPY[language]["read"]}" '
            f'data-copy-available="{available}" data-copy-online="{needs_connection}" data-copy-unknown="{unknown}" hidden>'
            f'<h2 id="personal-title">{c["title"]}</h2><dl class="authorial-library-counts">{counts}</dl>'
            f'{reading_filter(language, library=True)}'
            f'{favorite_feedback(language)}<p data-personal-empty role="status"></p><ul data-personal-items></ul>'
            f'<button type="button" data-clear-favorites>{c["clear"]}</button></section>')


def persistent_library(language: str) -> str:
    label, note, granted, best_effort, denied, error = PERSISTENCE_COPY[language]
    return (f'<div class="authorial-personal" data-persistent-storage hidden><p id="persistence-note">{note}</p>'
            f'<p data-persistent-status role="status" data-granted="{granted}" data-default="{best_effort}" '
            f'data-denied="{denied}" data-error="{error}"></p>'
            f'<button type="button" aria-describedby="persistence-note" hidden>{label}</button></div>')


def alternate_links(variants: dict[str, dict], index: bool = False) -> str:
    urls = {lang: ROUTES[lang] if index else article["url"] for lang, article in variants.items()}
    links = [f'<link rel="alternate" hreflang="{HREFLANG[lang]}" href="{ORIGIN}{escape(urls[lang])}">' for lang in LANG_ORDER if lang in urls]
    if "pt-BR" in urls:
        links.append(f'<link rel="alternate" hreflang="x-default" href="{ORIGIN}{escape(urls["pt-BR"])}">')
    return "\n".join(links)


def switcher(language: str, variants: dict[str, dict] | None = None) -> str:
    c = COPY[language]
    parts = []
    for target in LANG_ORDER:
        published = variants is None or target in variants
        url = ROUTES[target] if variants is None or not published else variants[target]["url"]
        hint = "" if published else f' aria-label="{escape(LABELS[target] + ": " + c["unavailable"])}"'
        current = ' class="lang-link active" aria-current="page"' if target == language else ' class="lang-link"'
        parts.append(f'<a{current} href="{escape(url)}" lang="{target}"{hint}>{LABELS[target]}</a>')
    return f'<div class="language-switcher" role="group" aria-label="{c["language"]}">' + "".join(parts) + "</div>"


def rss_discovery(language: str, legacy: bool = False) -> str:
    authorial = (f'  <link rel="alternate" type="application/rss+xml" '
                 f'title="{escape(COPY[language]["title"])} RSS" href="{ORIGIN}{ROUTES[language]}feed.xml">')
    if legacy:
        return authorial
    return (authorial.replace(' title=', f' hreflang="{language}" title=', 1) + "\n"
            '  <link rel="alternate" type="application/rss+xml" hreflang="pt-BR" '
            f'title="Café com código — RSS" href="{ORIGIN}/newsletter/feed.xml">')


def published_article_html(article: dict, page: str) -> str:
    if article["id"] not in LEGACY_ARTICLE_HTML_DIGESTS:
        return page
    language = article["language"]
    invitation, action = LEGACY_INVITATION[language]
    back = '<p class="authorial-back">'
    previous = page.replace(rss_discovery(language), rss_discovery(language, legacy=True), 1).replace(
        back, f'<p class="authorial-notifications">{invitation} '
        f'<a class="text-link" href="/notificacoes/" hreflang="pt-BR" data-notification-invitation>{action}</a></p>{back}', 1)
    legacy = previous
    if language == "pt-BR":
        services = f'<a href="{SERVICES[language]}">'
        legacy = legacy.replace(services, LEGACY_PUBLICATIONS_LINK + services, 1)
    return previous if matches_legacy_article_html(article["id"], legacy) else page


def shell(language: str, title: str, description: str, path: str, body: str, variants: dict[str, dict] | None = None,
          article: dict | None = None, indexable: bool = True, feed_page: bool = False) -> str:
    c = COPY[language]
    canonical = ORIGIN + path
    social = ORIGIN + (article.get("cover_image") if article and article.get("cover_image") else
                       "/assets/social/" + SOCIAL[language])
    og_type = "article" if article else "website"
    seo_title = article.get("seo_title") if article else None
    title_text = seo_title or f"{title} | Rodrigo de Oliveira"
    structured = {"@context": "https://schema.org", "@type": "BlogPosting" if article else "CollectionPage",
                  "@id": canonical + ("#article" if article else "#collection"), "url": canonical,
                  "name": title, "description": description, "inLanguage": language,
                  "isPartOf": {"@id": ORIGIN + "/#website"}}
    if article:
        structured.update({"headline": title, "author": {"@type": "Person", "@id": ORIGIN + "/#person",
                           "name": article["author"], "url": ORIGIN + "/"},
                           "publisher": {"@id": ORIGIN + "/#person"},
                           "mainEntityOfPage": {"@id": canonical}, "image": social,
                           "datePublished": article["published_at"]})
        if article.get("modified_at"):
            structured["dateModified"] = article["modified_at"]
    crumbs = [(c["home"], HOME[language]), (c["title"], ROUTES[language])]
    if article or feed_page:
        crumbs.append((title, path))
    breadcrumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "@id": canonical + "#breadcrumb",
                  "itemListElement": [{"@type": "ListItem", "position": position, "name": label,
                                       "item": ORIGIN + url}
                                      for position, (label, url) in enumerate(crumbs, 1)]}
    article_meta = (f'<meta name="author" content="{escape(article["author"])}">\n'
                    f'  <meta property="article:author" content="{ORIGIN}/">\n'
                    f'  <meta property="article:published_time" content="{article["published_at"]}">\n'
                    + (f'  <meta property="article:modified_time" content="{article["modified_at"]}">\n'
                       if article.get("modified_at") else "")) if article else ""
    navigation_links = []
    destinations = [(HOME[language], c["home"]), (RESUME[language], c["resume"]), (ROUTES[language], c["title"])]
    destinations.append((SERVICES[language], c["services"]))
    for url, label in destinations:
        current = ""
        if url == ROUTES[language]:
            current = (' class="authorial-section-link" aria-current="location" data-authorial-back' if article
                       else f' class="authorial-section-link" aria-current="{"location" if feed_page else "page"}"')
        navigation_links.append(f'<a href="{url}"{current}>{escape(label)}</a>')
    navigation = "".join(navigation_links)
    alternate_markup = alternate_links(variants if variants is not None else
                                       {lang: {} for lang in LANG_ORDER}, index=article is None and not feed_page)
    article_scripts = "" if feed_page else ('''  <script src="/assets/js/authorial.js" defer></script>
  <script src="/assets/js/offline-reading.js" defer></script>
  <script type="module" src="/assets/js/webmcp.js"></script>
''')
    trial = "" if feed_page else meta_line()
    return f'''<!doctype html>
<html lang="{language}" class="authorial-page">
<head>
  <meta charset="utf-8">
{trial}  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  {meta_csp()}
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="robots" content="{'index,follow,max-image-preview:large' if indexable else 'noindex,follow'}">
  <meta name="color-scheme" content="dark"><meta name="theme-color" content="#070b14">
  <title>{escape(title_text)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{canonical}">
{alternate_markup}
{rss_discovery(language)}
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="manifest" href="/site.webmanifest">
  <script src="/assets/js/contrast.js"></script>
  <link rel="stylesheet" href="/assets/css/site.css">
  <link rel="stylesheet" href="/assets/css/mobile-enhancements.css">
  <link rel="stylesheet" href="/assets/css/contrast.css">
  <link rel="stylesheet" href="/assets/css/authorial.css">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="Rodrigo de Oliveira">
  <meta property="og:title" content="{escape(title_text)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{social}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title_text)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{social}">
  {article_meta}<script type="application/ld+json">{json_script(breadcrumb)}</script>
  <script type="application/ld+json">{json_script(structured)}</script>
</head>
<body>
  <a class="skip-link" href="#main">{c['skip']}</a>
  <header class="site-header"><div class="container header-inner">
    <a class="brand" href="{HOME[language]}" aria-label="Rodrigo de Oliveira"><span class="brand-symbol brand-symbol-image" aria-hidden="true"></span><span class="brand-name">Rodrigo de Oliveira</span></a>
    <nav class="nav" aria-label="{c['navigation']}">{navigation}</nav>
    {switcher(language, variants if article or feed_page else None)}
  </div></header>
  {body}
  <footer class="site-footer"><div class="container footer-inner"><span>© Rodrigo de Oliveira</span></div></footer>
  <script src="/assets/js/site.js" defer></script>
  <script src="/assets/js/pwa-register.js" defer></script>
{article_scripts}</body>
</html>
'''


def topic_links(tags: list[str], language: str) -> str:
    return " ".join(
        f'<a class="authorial-tag" href="{ROUTES[language]}?{escape(urlencode({"tag": tag}))}" '
        f'data-topic="{escape(tag)}">{escape(topic_label(tag, language))}</a>'
        for tag in tags
    )


def card(article: dict, language: str, reading: dict, copy_revision: str, *, first: bool = False) -> str:
    c = COPY[language]
    tags = topic_links(article["tags"], language)
    cover = article.get("cover_image")
    lazy = "" if first else " data-lazy"
    thumbnail = (f'<div class="authorial-thumbnail" data-cover="{escape(cover)}"{lazy} '
                 'aria-hidden="true"></div>') if cover else ""
    search_topics = [*article["tags"], *(topic_label(tag, language) for tag in article["tags"])]
    if article["translation_id"] in DOTNET_ARTICLES:
        search_topics.append("dotnet")
    search_text = " ".join((article["title"], article["description"], *search_topics))
    return (f'<article class="authorial-card" data-tags="{escape(" ".join(article["tags"]))}" '
            f'data-search="{escape(search_text)}" data-search-priority="{escape(" ".join((article["title"], *search_topics)))}" '
            f'data-copy-revision="{copy_revision}" data-reading-revision="{reading["revision"]}" '
            f'data-reading-sections="{reading["sections"]}">'
            '<div class="authorial-card-content">'
            f'<h2><a href="{article["url"]}" data-article-open="title">{escape(article["title"])}</a></h2>'
            f'<p class="authorial-meta"><time datetime="{article["published_at"]}">{date_label(article["published_at"], language)}</time> · '
            f'{reading_minutes(article["body"])} {c["minute"]}</p>'
            f'<p class="authorial-summary">{escape(article["description"])}</p><p class="authorial-tags">{tags}</p>'
            f'<p class="authorial-search-match" data-search-match hidden><span></span> '
            f'<a class="text-link" href="{article["url"]}" data-article-open="match" hidden '
            f'aria-label="{SEARCH_COPY[language][0]} — {escape(article["title"])}">{SEARCH_COPY[language][0]}</a></p>'
            f'<p class="authorial-reading-state" data-reading-state hidden></p>'
            '<p class="authorial-reading-state" data-copy-state hidden></p>'
            '<div class="authorial-card-actions">'
            f'<a class="text-link" href="{article["url"]}" data-article-open="read">{c["read"]}</a>'
            f'<a class="text-link" href="{article["url"]}#continue-reading" data-article-open="continue" '
            f'aria-label="{CONTINUITY_COPY[language][0]} — {escape(article["title"])}" hidden>'
            f'{CONTINUITY_COPY[language][0]}</a>{favorite_button(article)}</div></div>{thumbnail}</article>')


RSS_PAGE_COPY = {
    "pt-BR": ("Feeds RSS", "Acompanhe novas publicações no seu leitor de RSS favorito.",
              "Artigos do site", "Arquitetura e engenharia de software.",
              "Minha newsletter no LinkedIn · PT-BR", "Copiar endereço RSS", "Endereço copiado.",
              "Endereço RSS", "Copie o endereço selecionado.", "Voltar"),
    "en": ("RSS feeds", "Follow new posts in your favorite RSS reader.",
           "Site articles", "Software architecture and engineering.",
           "My LinkedIn newsletter · Brazilian Portuguese", "Copy RSS address", "Address copied.",
           "RSS address", "Copy the selected address.", "Back"),
    "es-419": ("Canales RSS", "Sigue las nuevas publicaciones en tu lector de RSS favorito.",
               "Artículos del sitio", "Arquitectura e ingeniería de software.",
               "Mi boletín en LinkedIn · Portugués de Brasil", "Copiar dirección RSS", "Dirección copiada.",
               "Dirección RSS", "Copia la dirección seleccionada.", "Volver"),
}


def rss_page(language: str) -> str:
    title, description, articles, article_desc, newsletter_desc, copy, copied, label, failed, back = RSS_PAGE_COPY[language]
    book = icon("M12 6c-3-2-6-2-9-1v13c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zm0 0v13")
    coffee = icon("M4 8h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zm13 1h2a2 2 0 0 1 0 4h-2M3 21h16M8 3v2m5-2v2")
    blocks = []
    for key, name, summary, drawing, path in (
        ("articles", articles, article_desc, book, ROUTES[language] + "feed.xml"),
        ("newsletter", "Café com código", newsletter_desc, coffee, "/newsletter/feed.xml"),
    ):
        blocks.append(
            f'<section id="{key}" class="rss-feed" aria-labelledby="{key}-title" data-public-anchor data-rss-feed>'
            f'{drawing}<h2 id="{key}-title">{name}</h2><p>{summary}</p>'
            f'<button type="button" class="button primary" aria-describedby="{key}-title" hidden>{copy}</button>'
            f'<details data-rss-fallback><summary>{label}</summary>'
            f'<input type="text" aria-label="{label} — {name}" value="{ORIGIN}{path}" readonly></details>'
            f'<p role="status" data-copied="{copied}" data-copy-failed="{failed}"></p></section>')
    body = (f'<main id="main" class="section rss-page"><div class="container">'
            f'{breadcrumbs(language, title, article=True)}'
            f'<p><a class="text-link" href="{ROUTES[language]}" data-site-back>{back}</a></p>'
            f'<h1>{title}</h1><p>{description}</p>{"".join(blocks)}</div></main>')
    variants = {locale: {"url": route} for locale, route in RSS_ROUTES.items()}
    return shell(language, title, description, RSS_ROUTES[language], body, variants, indexable=False, feed_page=True)


def index_page(language: str, articles: list[dict], reading: dict, revisions: dict, search_revision: str) -> str:
    c = COPY[language]
    selected = published_in_language(articles, language)
    tags = sorted({tag for article in selected for tag in article["tags"]})
    options = "".join(f'<option value="{escape(tag)}">{escape(topic_label(tag, language))}</option>' for tag in tags)
    entries = "\n".join(card(item, language, reading[item["url"]], revisions[item["url"]], first=index == 0)
                        for index, item in enumerate(selected))
    empty = f'<p class="authorial-empty">{c["empty"]}</p>' if not selected else ""
    controls = (f'<div class="authorial-filter-bar"><div class="authorial-controls" hidden><label for="article-search">{c["search"]}</label>'
                f'<input id="article-search" type="search" autocomplete="off" maxlength="160">'
                f'<label for="article-tag">{c["tag"]}</label><select id="article-tag">'
                f'<option value="">{c["all"]}</option>{options}</select>{reading_filter(language)}</div>'
                f'<div class="authorial-result-tools" hidden><p role="status" aria-atomic="true" '
                f'data-one="{c["one_result"]}" data-many="{c["many_results"]}"></p>'
                f'<p data-search-notice data-unavailable="{SEARCH_COPY[language][1]}" '
                f'data-limited="{SEARCH_COPY[language][2]}" role="status" hidden></p>'
                f'<button type="button" data-clear-filters hidden>{c["clear"]}</button></div></div>') if selected else ""
    library, available_label, needs_connection, unknown = OFFLINE_COPY[language]
    rss = icon("M4 4a16 16 0 0 1 16 16M4 11a9 9 0 0 1 9 9M5 19h.01")
    body = (f'<main id="main" class="section authorial-index" data-search-revision="{search_revision}" '
            f'data-copy-available="{available_label}" data-copy-online="{needs_connection}" '
            f'data-copy-unknown="{unknown}"><div class="container">'
            f'{breadcrumbs(language, c["title"])}'
            f'<div class="authorial-catalog-title"><h1>{c["title"]}</h1>'
            f'<div class="authorial-catalog-actions">'
            f'<a class="text-link" href="{OFFLINE_LIBRARIES[language]}">{library}</a>'
            f'<a class="text-link" href="{RSS_ROUTES[language]}">{rss}{RSS_LABEL[language]}</a></div></div>'
            f'<p class="authorial-lead">{c["lead"]}</p>{controls}'
            f'<p class="authorial-no-results" hidden>{c["no_results"]}</p>'
            f'{empty}{favorite_feedback(language)}<div class="authorial-list">{entries}</div></div></main>')
    available = {code: {} for code in LANG_ORDER if any(item["language"] == code for item in articles)}
    return shell(language, c["title"], c["description"], ROUTES[language], body,
                 variants=available if selected else {}, indexable=bool(selected))


def related(article: dict, articles: list[dict]) -> list[dict]:
    tags = set(article["tags"])
    candidates = [(len(tags.intersection(item["tags"])), item)
                  for item in published_in_language(articles, article["language"])
                  if item["translation_id"] != article["translation_id"]]
    candidates.sort(key=lambda match: (match[0], match[1]["published_at"], match[1]["url"]), reverse=True)
    return [item for shared, item in candidates if shared][:3]


def article_page(article: dict, articles: list[dict], root: Path) -> tuple[str, dict, list[list[str]]]:
    language = article["language"]
    c = COPY[language]
    resume, clear, cleared, clear_failed = CONTINUITY_COPY[language]
    compact_resume = {"pt-BR": "Continuar", "en": "Continue", "es-419": "Continuar"}[language]
    clear_button = action_button("data-clear-progress", clear,
                                 "M3 6h18M9 6V3h6v3M6 6l1 14h10l1-14M10 10v6m4-6v6")
    toc_label, start_label, end_label, _, _, _, _, enlarge, dialog_title, close = READING_COPY[language]
    variants = {item["language"]: item for item in articles if item["translation_id"] == article["translation_id"]}
    body_html = render_markdown(article["body"], root, language)
    body_html, toc = link_sections(body_html, toc_label)
    sections = len(re.findall(r'<h2 id="[^"]+" tabindex="-1">', body_html))
    revision = hashlib.sha256(body_html.encode("utf-8")).hexdigest()
    passages = search_sections(body_html)
    body_html, dialog = render_figures(body_html, enlarge, dialog_title, close)
    tags = topic_links(article["tags"], language)
    updated = (f'<span> · {c["updated"]} <time datetime="{article["modified_at"]}">{date_label(article["modified_at"], language)}</time></span>'
               if article.get("modified_at") else "")
    cover = (f'<img class="authorial-cover" src="{escape(article["cover_image"])}" alt="{escape(article["cover_alt"])}">'
             if article.get("cover_image") else "")
    if cover:
        cover_path = root / article["cover_image"].lstrip("/")
        if not cover_path.is_file() or not cover_path.resolve().is_relative_to(root.resolve()) or cover_path.is_symlink():
            raise ContentError(f"Missing or unsafe cover image for {article['id']}")
    related_articles = related(article, articles)
    related_html = (f'<section class="authorial-related" aria-labelledby="related-title">'
                    f'<h2 id="related-title">{c["related"]}</h2><ul>' +
                    "".join(f'<li><a class="text-link" href="{item["url"]}" data-authorial-next>{escape(item["title"])}</a>'
                            f'<p>{escape(item["description"])}</p>'
                            f'<p class="authorial-meta">{reading_minutes(item["body"])} {c["minute"]}</p></li>'
                            for item in related_articles) + '</ul></section>') if related_articles else ""
    body = (f'<main id="main" class="section authorial-reading">'
            '<progress class="authorial-progress" max="100" value="0" aria-hidden="true" hidden></progress>'
            '<div class="container">'
            f'{breadcrumbs(language, article["title"], article=True)}'
            f'<article><header><h1 id="continue-reading">{escape(article["title"])}</h1>'
            f'<p class="authorial-lead">{escape(article["description"])}</p>'
            f'<p class="authorial-meta">{escape(article["author"])} · {c["published"]} '
            f'<time datetime="{article["published_at"]}">{date_label(article["published_at"], language)}</time>{updated}'
            f' · {reading_minutes(article["body"])} {c["minute"]}</p><p class="authorial-tags">{tags}</p>'
            f'{article_actions(article, "start", start_label)}'
            f'<div class="authorial-share authorial-resume" data-reading-controls hidden>'
            f'<button type="button" data-resume hidden><span class="resume-label">{resume}</span>'
            f'<span class="resume-label-compact">{compact_resume}</span><span data-resume-percent></span></button>'
            f'{clear_button}</div>'
            f'<output class="authorial-progress-status" aria-live="polite" aria-atomic="true" '
            f'tabindex="-1" data-progress-status data-cleared="{cleared}" data-failed="{clear_failed}"></output>'
            f'</header>{cover}'
            f'<div class="authorial-text-layout">{toc}<div class="authorial-body" tabindex="-1" '
            f'data-reading-revision="{revision}">{body_html}</div></div>'
            f'{article_actions(article, "end", end_label)}{dialog}</article>'
            f'{related_html}<p class="authorial-back"><a class="text-link" href="{ROUTES[language]}" '
            f'data-authorial-back>{c["back"]}</a></p></div></main>')
    return (shell(language, article["title"], article["description"], article["url"], body, variants, article),
            {"revision": revision, "sections": sections}, passages)


def output_path(root: Path, route: str) -> Path:
    return root / route.lstrip("/") / "index.html"


def render_homepage(source: str, language: str, articles: list[dict]) -> str:
    start, end = "<!-- AUTHORIAL_HIGHLIGHTS:START -->", "<!-- AUTHORIAL_HIGHLIGHTS:END -->"
    if source.count(start) != 1 or source.count(end) != 1 or source.index(start) >= source.index(end):
        raise ContentError(f"Invalid authorial highlight markers: {HOME[language]}")
    copy = COPY[language]
    entries = []
    for article in homepage_highlights(articles, language):
        title = escape(article["title"])
        published = article["published_at"]
        entries.append(
            f'<article class="editorial-entry"><p class="editorial-meta">'
            f'<time datetime="{published}">{date_label(published, language)}</time></p>'
            f'<h3>{title}</h3><p>{escape(article["description"])}</p>'
            f'<a class="text-link" href="{escape(article["url"])}">{copy["read"]}'
            f'<span class="visually-hidden">: {title}</span></a></article>'
        )
    rendered = "\n".join(entries) if entries else f'<p>{copy["empty"]}</p>'
    before, tail = source.split(start, 1)
    _, after = tail.split(end, 1)
    return f"{before}{start}\n{rendered}\n{end}{after}"


def render(root: Path, check: bool = False) -> None:
    validate_draft_assets(root)
    articles = load_articles(root)
    expected = {}
    reading = {}
    sections = {}

    def generated(page: str) -> str:
        return page.replace("<!doctype html>", "<!doctype html>\n<!-- AUTHORIAL_GENERATED -->", 1)

    for article in articles:
        url = article["url"]
        page, reading[url], sections[url] = article_page(article, articles, root)
        expected[output_path(root, url)] = published_article_html(article, generated(page))
    if any(article["url"] in RSS_ROUTES.values() for article in articles):
        raise ContentError("The RSS route is reserved for the feed interface")
    records = []
    for article in articles:
        page_html = expected[output_path(root, article["url"])]
        page = page_html.encode("utf-8")
        images = ImageSources()
        images.feed(page_html)
        assets = {source: hashlib.sha256((root / source.lstrip("/")).read_bytes()).hexdigest()
                  for source in sorted(images.sources)}
        page_hash = hashlib.sha256(page).hexdigest()
        revision = hashlib.sha256((page_hash + json.dumps(assets, sort_keys=True)).encode("utf-8")).hexdigest()
        records.append({key: article[key] for key in
                        ("id", "language", "title", "description", "tags", "url", "status")}
                       | {"sha256": page_hash, "revision": revision, "assets": assets})
    records.sort(key=lambda item: (item["language"], item["url"]))
    revisions = {item["url"]: item["revision"] for item in records}
    search_revisions = {}
    for language in LANG_ORDER:
        selected = published_in_language(articles, language)
        revision, module = search_module(language, selected, reading, sections)
        search_revisions[language] = revision if selected else ""
        expected[root / f"assets/js/authorial-search-{SEARCH_ASSETS[language]}.mjs"] = module
        expected[output_path(root, ROUTES[language])] = generated(
            index_page(language, articles, reading, revisions, revision))
        expected[output_path(root, RSS_ROUTES[language])] = generated(rss_page(language))
    for language, route in OFFLINE_LIBRARIES.items():
        path = output_path(root, route)
        if not path.is_file():
            continue  # Article-only fixtures do not include the offline library.
        copies = {item["revision"]: {**reading[item["url"]], "url": ORIGIN + item["url"]}
                 | {"id": item["id"], "title": item["title"]}
                  for item in records if item["language"] == language}
        markup = f'<ul data-pwa-saved data-authorial-copies="{escape(json_script(copies))}">'
        source = path.read_text(encoding="utf-8")
        updated, count = re.subn(r'<ul data-pwa-saved(?: data-authorial-copies="[^"]*")?>', lambda _: markup, source)
        if count != 1:
            raise ContentError(f"Missing or duplicate saved reading list: {route}")
        updated, count = re.subn(r"(<!-- AUTHORIAL_PERSONAL:START -->).*?(<!-- AUTHORIAL_PERSONAL:END -->)",
                                 lambda match: match[1] + personal_library(language) + match[2], updated,
                                 flags=re.DOTALL)
        if count != 1:
            raise ContentError(f"Missing or duplicate personal reading list marker: {route}")
        updated, count = re.subn(r"(<!-- PERSISTENCE:START -->).*?(<!-- PERSISTENCE:END -->)",
                                 lambda match: match[1] + persistent_library(language) + match[2], updated,
                                 flags=re.DOTALL)
        if count != 1:
            raise ContentError(f"Missing or duplicate storage persistence marker: {route}")
        expected[path] = updated
    manifest = json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    expected[root / "assets/data/authorial-articles.json"] = manifest
    published_dates = {article["id"]: article["published_at"] for article in articles}
    public_tools = [
        record | {
            "publishedAt": published_dates[record["id"]],
            "tagLabels": [topic_label(tag, record["language"]) for tag in record["tags"]],
        }
        for record in records
    ]
    webmcp_data = json.dumps(public_tools, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    expected[root / "assets/js/webmcp-articles-data.mjs"] = (
        "// Generated from published authorial Markdown. Do not edit.\n"
        "export const ARTICLES = Object.freeze(" + webmcp_data.replace("</", "<\\/") + ");\n"
        "export const ARTICLE_SEARCH_REVISIONS = Object.freeze(" +
        json.dumps(search_revisions, separators=(",", ":")) + ");\n")
    for language in LANG_ORDER:
        base = output_path(root, ROUTES[language]).parent
        if base.exists():
            for existing in base.rglob("*"):
                if not existing.is_file() or existing == base / "feed.xml":
                    continue
                if existing.name != "index.html" or "<!-- AUTHORIAL_GENERATED -->" not in existing.read_text(encoding="utf-8"):
                    raise ContentError(f"Unmanaged public article file: {existing.relative_to(root)}")
                if existing in expected:
                    continue
                if check:
                    raise ContentError(f"Stale authorial page: {existing.relative_to(root)}")
                existing.unlink()
                if not any(existing.parent.iterdir()):
                    existing.parent.rmdir()
    for path, content in expected.items():
        data = content.encode("utf-8")
        if not path.is_file() or path.read_bytes() != data:
            if check:
                raise ContentError(f"Authorial page is out of sync: {path.relative_to(root)}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    for language in ("en", "es-419"):
        path = output_path(root, HOME[language])
        if not path.is_file():
            continue  # Article-only fixtures do not include institutional pages.
        source = path.read_text(encoding="utf-8")
        updated = render_homepage(source, language, articles)
        if updated != source:
            if check:
                raise ContentError(f"Authorial highlights are out of sync: {path.relative_to(root)}")
            path.write_bytes(updated.encode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    render(args.root.resolve(), args.check)
    print("Authorial pages are synchronized." if not args.check else "Authorial pages match source.")


if __name__ == "__main__":
    main()
