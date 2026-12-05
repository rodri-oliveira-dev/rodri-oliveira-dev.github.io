#!/usr/bin/env python3
"""Add deterministic reading metadata and an in-page index to published case studies."""

from __future__ import annotations

import math
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORD = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)
GENERATED = re.compile(r"\s*<!-- (READING_TIME|CASE_TOC):START -->[\s\S]*?<!-- \1:END -->")


class MainWords(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_main = 0
        self.skip = 0
        self.count = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self.in_main += 1
        if self.in_main and tag in {"nav", "pre", "code", "script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if self.in_main and tag in {"nav", "pre", "code", "script", "style"}:
            self.skip -= 1
        if tag == "main":
            self.in_main -= 1

    def handle_data(self, data: str) -> None:
        if self.in_main and not self.skip:
            self.count += len(WORD.findall(data))


def render(source: str, locale: str) -> tuple[str, int]:
    cleaned = GENERATED.sub("", source)
    counter = MainWords()
    counter.feed(cleaned)
    minutes = max(1, math.ceil(counter.count / 200))
    label = {"pt-BR": "Leitura estimada", "en": "Estimated reading time", "es-419": "Lectura estimada"}[locale]
    unit = {"pt-BR": "min", "en": "min", "es-419": "min"}[locale]
    h1 = re.search(r"<h1>[^<]+</h1>", cleaned)
    hero = re.search(r'<section class="case-study-hero"[^>]*>[\s\S]*?</section>', cleaned)
    header_nav = re.search(r'<nav class="nav"[^>]*>([\s\S]*?)</nav>', cleaned)
    if not (h1 and hero and header_nav):
        raise ValueError("Case study must have a hero, title and anchor navigation")
    links = [(anchor, text) for anchor, text in re.findall(r'<a href="#([a-z0-9-]+)">([^<]+)</a>', header_nav.group(1))
             if re.search(r'\bid="' + re.escape(anchor) + r'"', cleaned)]
    if len(links) < 2:
        raise ValueError("Case study needs at least two existing section anchors")
    reading = f'\n        <!-- READING_TIME:START --><p class="case-study-reading-time">{label}: {minutes} {unit}</p><!-- READING_TIME:END -->'
    cleaned = cleaned[:h1.end()] + reading + cleaned[h1.end():]
    hero = re.search(r'<section class="case-study-hero"[^>]*>[\s\S]*?</section>', cleaned)
    assert hero is not None
    toc_label = {"pt-BR": "Neste estudo", "en": "In this case study", "es-419": "En este estudio"}[locale]
    links_html = "".join(f'<li><a href="#{anchor}">{text}</a></li>' for anchor, text in links)
    toc = (f'\n    <!-- CASE_TOC:START --><nav class="case-study-toc container" aria-label="{toc_label}">'
           f'<p>{toc_label}</p><ul>{links_html}</ul></nav><!-- CASE_TOC:END -->')
    cleaned = cleaned[:hero.end()] + toc + cleaned[hero.end():]
    if '/assets/css/editorial.css' not in cleaned:
        cleaned = cleaned.replace('</head>', '  <link rel="stylesheet" href="/assets/css/editorial.css">\n</head>', 1)
    return cleaned, minutes


def main() -> None:
    for prefix, locale in (("", "pt-BR"), ("en/", "en"), ("es/", "es-419")):
        for path in sorted((ROOT / prefix / "case-studies").glob("*/index.html")):
            before = path.read_text(encoding="utf-8")
            after, minutes = render(before, locale)
            if before != after:
                path.write_text(after, encoding="utf-8")
            print(f"{path.relative_to(ROOT)}: {minutes} min")


if __name__ == "__main__":
    main()
