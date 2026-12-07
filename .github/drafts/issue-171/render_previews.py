"""Build local HTML previews with the existing case-study presentation."""

from __future__ import annotations

import html
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PAGES = {
    "pt-BR": ("arquitetura.pt-BR.md", "Prévia do estudo de caso", "Ir para o conteúdo", "Neste estudo", "Voltar ao portfólio", "/"),
    "en": ("architecture.en.md", "Case study preview", "Skip to content", "In this case study", "Back to portfolio", "/en/"),
    "es-419": ("arquitectura.es-419.md", "Vista previa del estudio de caso", "Ir al contenido", "En este estudio", "Volver al portafolio", "/es/"),
}
HEADER_NAV = {"pt-BR": "Navegação do estudo de caso", "en": "Case study navigation", "es-419": "Navegación del estudio de caso"}
LANGUAGE_LABEL = {"pt-BR": "Idioma", "en": "Language", "es-419": "Idioma"}


def inline(value: str) -> str:
    value = html.escape(value)
    value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"\[([^]]+)\]\((https://[^)]+)\)", r'<a href="\2" target="_blank" rel="noreferrer">\1</a>', value)
    return value


def paragraphs(lines: list[str], lang: str) -> str:
    output = []
    for line in lines:
        if not line.strip():
            continue
        image = re.fullmatch(r"!\[([^]]+)\]\(([A-Za-z0-9.-]+\.svg)\)", line)
        if image:
            output.append(f'<figure class="case-study-figure"><img src="{image[2]}" alt="{html.escape(image[1])}" loading="lazy"></figure>')
        elif line.startswith("### "):
            output.append(f"<h3>{inline(line[4:])}</h3>")
        else:
            output.append(f"<p>{inline(line)}</p>")
    return "\n".join(output)


def render(lang: str, source: str, labels: tuple[str, ...]) -> str:
    _, category, skip, toc_title, back, home = labels
    lines = source.splitlines()
    title = lines[0].removeprefix("# ")
    lead = lines[4]
    sections = []
    current_title = None
    current_lines: list[str] = []
    for line in lines[6:]:
        if line.startswith("## "):
            if current_title is not None:
                sections.append((current_title, current_lines))
            current_title, current_lines = line[3:], []
        else:
            current_lines.append(line)
    if current_title is not None:
        sections.append((current_title, current_lines))
    toc = "".join(f'<li><a href="#section-{i}">{html.escape(heading)}</a></li>' for i, (heading, _) in enumerate(sections, 1))
    blocks = []
    for i, (heading, content) in enumerate(sections, 1):
        if any(line.startswith("![") for line in content):
            blocks.append(
                f'<section class="section architecture-section" id="section-{i}"><div class="container">'
                f'<div class="section-heading wide-heading"><p class="eyebrow">{html.escape(category)}</p>'
                f'<h2>{html.escape(heading)}</h2></div><div class="case-study-copy">'
                f'{paragraphs(content, lang)}</div></div></section>'
            )
        else:
            blocks.append(
                f'<section class="section case-study-section" id="section-{i}"><div class="container case-study-two-column">'
                f'<div><p class="eyebrow">{html.escape(category)}</p><h2>{html.escape(heading)}</h2></div>'
                f'<div class="case-study-copy">{paragraphs(content, lang)}</div></div></section>'
            )
    body = "\n".join(blocks)
    description = html.escape(re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", lead)[:160])
    return f'''<!doctype html>
<html lang="{lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'; upgrade-insecure-requests">
<meta name="robots" content="noindex,nofollow"><meta name="description" content="{description}">
<meta name="color-scheme" content="dark"><meta name="theme-color" content="#070b14">
<title>{html.escape(title)} | Rodrigo de Oliveira</title>
<link rel="stylesheet" href="/assets/css/site.css"><link rel="stylesheet" href="/assets/css/mobile-enhancements.css"><link rel="stylesheet" href="/assets/css/editorial.css">
</head><body>
<a class="skip-link" href="#main">{html.escape(skip)}</a>
<header class="site-header"><div class="container header-inner"><a class="brand" href="{home}"><span class="brand-symbol brand-symbol-image" aria-hidden="true"></span><span class="brand-name">Rodrigo de Oliveira</span></a>
<nav class="nav" aria-label="{HEADER_NAV[lang]}"><a href="#section-1">{html.escape(sections[0][0])}</a><a href="#section-2">{html.escape(sections[1][0])}</a><a href="#section-{len(sections)}">{html.escape(sections[-1][0])}</a></nav>
<div class="language-switcher" role="group" aria-label="{LANGUAGE_LABEL[lang]}"><a class="lang-link" href="preview.pt-BR.html" lang="pt-BR"{' aria-current="page"' if lang=='pt-BR' else ''}>PT</a><a class="lang-link" href="preview.en.html" lang="en"{' aria-current="page"' if lang=='en' else ''}>EN</a><a class="lang-link" href="preview.es-419.html" lang="es-419"{' aria-current="page"' if lang=='es-419' else ''}>ES</a></div></div></header>
<main id="main"><section class="case-study-hero"><div class="container"><p class="eyebrow">{html.escape(category)}</p><h1>{html.escape(title)}</h1><p class="case-study-reading-time">{html.escape(lines[2].strip('*'))}</p><p class="case-study-lead">{inline(lead)}</p></div></section>
<nav class="case-study-toc container" aria-label="{html.escape(toc_title)}"><p>{html.escape(toc_title)}</p><ul>{toc}</ul></nav>
{body}</main>
<footer class="site-footer"><div class="container footer-inner"><span>© Rodrigo de Oliveira</span><a class="text-link" href="{home}">{html.escape(back)}</a></div></footer>
</body></html>
'''


def main() -> None:
    for lang, labels in PAGES.items():
        source = (ROOT / labels[0]).read_text(encoding="utf-8")
        (ROOT / f"preview.{lang}.html").write_text(render(lang, source, labels), encoding="utf-8")


if __name__ == "__main__":
    main()
