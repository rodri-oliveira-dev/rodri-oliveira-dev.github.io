"""Static article generation, translation and XSS boundaries with isolated fixtures."""

import importlib.util
import hashlib
import html
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from editorial_content import ContentError

spec = importlib.util.spec_from_file_location("authorial_renderer", Path(__file__).with_name("render-authorial-articles.py"))
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def source(identity, language, slug, translation, status="published", published="2026-12-01", body="Texto de teste.", extra=""):
    return f'''---
id: {identity}
translation_id: {translation}
title: "Título {identity}"
description: "Descrição {identity}"
language: {language}
slug: {slug}
author: "Rodrigo de Oliveira"
tags:
  - arquitetura
published_at: {published}
status: {status}
{extra}---

{body}
'''


class AuthorialRendererTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, identity, language, slug, translation, **kwargs):
        path = self.root / "content/articles" / language / (identity + ".md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source(identity, language, slug, translation, **kwargs), encoding="utf-8")
        return path

    def test_empty_indices_are_localized_and_stable(self):
        renderer.render(self.root)
        renderer.render(self.root, check=True)
        self.assertEqual(json.loads((self.root / "assets/data/authorial-articles.json").read_text()), [])
        for language, route in renderer.ROUTES.items():
            page = renderer.output_path(self.root, route).read_text(encoding="utf-8")
            self.assertIn(f'<html lang="{language}" class="authorial-page">', page)
            self.assertIn(renderer.COPY[language]["empty"], page)
            self.assertIn('<meta name="robots" content="noindex,follow">', page)
            self.assertIn(f'{renderer.ORIGIN}{route}feed.xml', page)
            self.assertNotIn('class="authorial-card"', page)

    def test_exact_published_html_stays_stable_until_the_edition_changes(self):
        self.write("first-en", "en", "first", "first")
        renderer.render(self.root)
        path = renderer.output_path(self.root, "/en/articles/first/")
        legacy = path.read_text(encoding="utf-8").replace(
            renderer.rss_discovery("en"), renderer.rss_discovery("en", legacy=True)).replace(
                '<p class="authorial-back">',
                '<p class="authorial-notifications">Get notified when I publish new articles in Brazilian Portuguese. '
                '<a class="text-link" href="/notificacoes/" hreflang="pt-BR" data-notification-invitation>'
                'Manage notifications (in Portuguese)</a></p><p class="authorial-back">')
        digest = hashlib.sha256(legacy.encode("utf-8")).hexdigest()
        manifest = self.root / "assets/data/authorial-articles.json"
        with patch.dict(renderer.LEGACY_ARTICLE_HTML_DIGESTS, {"first-en": digest}):
            renderer.render(self.root)
            self.assertEqual(path.read_bytes(), legacy.encode("utf-8"))
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))[0]["sha256"], digest)
            renderer.render(self.root, check=True)

            self.write("first-en", "en", "first", "first", body="New editorial content.")
            renderer.render(self.root)
            updated = path.read_text(encoding="utf-8")
            self.assertIn("/newsletter/feed.xml", updated)
            self.assertNotIn("data-notification-invitation", updated)
            self.assertNotEqual(json.loads(manifest.read_text(encoding="utf-8"))[0]["sha256"], digest)

    def test_homepage_highlights_follow_published_markdown_and_keep_portuguese_bytes(self):
        template = "<main><!-- AUTHORIAL_HIGHLIGHTS:START -->old<!-- AUTHORIAL_HIGHLIGHTS:END --></main>"
        for folder in ("en", "es"):
            page = self.root / folder / "index.html"
            page.parent.mkdir()
            page.write_text(template, encoding="utf-8")
        portuguese = self.root / "index.html"
        original = b"Newsletter\r\n"
        portuguese.write_bytes(original)

        for day in (1, 5, 3, 2, 4):
            slug = f"english-{day}"
            self.write(slug, "en", slug, slug, published=f"2026-12-0{day}")
        self.write("spanish", "es-419", "espanol", "spanish", published="2026-12-06")
        self.write("portuguese", "pt-BR", "portugues", "portuguese", published="2026-12-08")
        self.write("draft-en", "en", "draft-en", "draft-en", status="draft", published="2026-12-09")
        draft = self.write("draft-es", "es-419", "borrador", "draft-es", status="draft", published="2026-12-09")

        renderer.render(self.root)
        english = self.root / "en/index.html"
        spanish = self.root / "es/index.html"
        self.assertEqual(re.findall(r'href="([^"]+)"', english.read_text(encoding="utf-8")),
                         [f"/en/articles/english-{day}/" for day in (5, 4, 3, 2)])
        self.assertEqual(re.findall(r'href="([^"]+)"', spanish.read_text(encoding="utf-8")), ["/es/articulos/espanol/"])
        self.assertNotIn("target=", english.read_text(encoding="utf-8"))
        self.assertEqual(portuguese.read_bytes(), original)
        renderer.render(self.root, check=True)

        draft.write_text(draft.read_text(encoding="utf-8").replace("status: draft", "status: published"), encoding="utf-8")
        renderer.render(self.root)
        self.assertEqual(re.findall(r'href="([^"]+)"', spanish.read_text(encoding="utf-8")),
                         ["/es/articulos/borrador/", "/es/articulos/espanol/"])
        self.assertEqual(portuguese.read_bytes(), original)
        renderer.render(self.root, check=True)

    def test_same_topic_label_and_destination_on_index_and_reading(self):
        for language, label in (("pt-BR", "Eventos de domínio"), ("en", "Domain events"),
                                ("es-419", "Eventos de dominio")):
            route = renderer.ROUTES[language]
            article = self.write(f"sample-{language.lower()}", language, "sample", "sample")
            article.write_text(article.read_text(encoding="utf-8").replace("  - arquitetura", "  - domain-events"),
                               encoding="utf-8")
            renderer.render(self.root)
            index = renderer.output_path(self.root, route).read_text(encoding="utf-8")
            reading = renderer.output_path(self.root, route + "sample/").read_text(encoding="utf-8")
            link = f'href="{route}?tag=domain-events" data-topic="domain-events">{label}</a>'
            self.assertIn(link, index)
            self.assertIn(link, reading)
            self.assertIn(f'<option value="domain-events">{label}</option>', index)
            self.assertIn(f'<link rel="canonical" href="{renderer.ORIGIN}{route}">', index)
        special = renderer.topic_links(['c++ & "tipo"'], "es-419")
        self.assertIn('/es/articulos/?tag=c%2B%2B+%26+%22tipo%22', special)
        self.assertIn('>c++ &amp; &quot;tipo&quot;</a>', special)

    def test_empty_homepage_has_localized_state_without_external_fallback(self):
        for language in ("en", "es-419"):
            template = "<main><!-- AUTHORIAL_HIGHLIGHTS:START --><!-- AUTHORIAL_HIGHLIGHTS:END --></main>"
            page = renderer.render_homepage(template, language, [])
            self.assertIn(renderer.COPY[language]["empty"], page)
            self.assertNotIn("<article", page)
            self.assertNotIn("href=", page)

    def test_asset_change_revises_offline_catalog_without_changing_article_html(self):
        image = self.root / "assets/images/diagram.webp"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"first image")
        self.write("image-pt", "pt-BR", "image", "image", body="![Diagram](/assets/images/diagram.webp)")
        renderer.render(self.root)
        catalog_path = self.root / "assets/data/authorial-articles.json"
        before = json.loads(catalog_path.read_text(encoding="utf-8"))[0]
        image.write_bytes(b"updated image")
        with self.assertRaisesRegex(ContentError, "out of sync"):
            renderer.render(self.root, check=True)
        renderer.render(self.root)
        after = json.loads(catalog_path.read_text(encoding="utf-8"))[0]
        self.assertEqual(before["sha256"], after["sha256"])
        self.assertNotEqual(before["revision"], after["revision"])
        self.assertNotEqual(before["assets"], after["assets"])

    def test_public_catalog_is_deterministic_and_excludes_drafts_in_three_languages(self):
        for language, slug in (("pt-BR", "texto"), ("en", "text"), ("es-419", "texto")):
            self.write("article-" + language.lower(), language, slug, "shared")
        self.write("draft-pt", "pt-BR", "secret", "other", status="draft")
        renderer.render(self.root)
        catalog = json.loads((self.root / "assets/data/authorial-articles.json").read_text(encoding="utf-8"))
        self.assertEqual(len(catalog), 3)
        self.assertEqual({item["language"] for item in catalog}, {"pt-BR", "en", "es-419"})
        self.assertTrue(all(item["status"] == "published" for item in catalog))
        for item in catalog:
            page = self.root / item["url"].lstrip("/") / "index.html"
            self.assertEqual(item["sha256"], hashlib.sha256(page.read_bytes()).hexdigest())
            self.assertFalse("secret" in item["url"])
        self.assertIn('export const ARTICLES = Object.freeze(',
                      (self.root / "assets/js/webmcp-articles-data.mjs").read_text(encoding="utf-8"))
        renderer.render(self.root, check=True)

    def test_search_corpus_contains_only_published_sanitized_local_editions(self):
        routes = renderer.ROUTES
        for language, word in (("pt-BR", "açúcar"), ("en", "granular"), ("es-419", "mañana")):
            self.write("local-" + language.lower(), language, "example", "shared",
                       body=f"## Seção {{#section-stable}}\n\n{word}\n\n"
                            "\x60\x60\x60csharp\nC# .NET UniqueApi.Call();\n\x60\x60\x60\n\n"
                            "<script>UnpublishedPayload</script>\n\n\x60</script>\x60")
        self.write("draft", "pt-BR", "draft", "unused", status="draft", body="SecretDraftQuery")
        renderer.render(self.root)
        for language, asset in renderer.SEARCH_ASSETS.items():
            module = (self.root / f"assets/js/authorial-search-{asset}.mjs").read_text(encoding="utf-8")
            records = json.loads(module.split("export const records = ", 1)[1].removesuffix(";\n"))
            self.assertEqual(list(records), [routes[language] + "example/"])
            _, passages = records[routes[language] + "example/"]
            self.assertEqual(passages[0][0], "section-stable")
            self.assertIn("C# .NET UniqueApi.Call();", passages[0][2])
            self.assertNotIn("UnpublishedPayload", module)
            self.assertNotIn("SecretDraftQuery", module)
            self.assertNotIn("</script>", module)
        renderer.render(self.root, check=True)

    def test_search_budget_falls_back_to_metadata(self):
        revision, module = renderer.search_module("en", [{"url": "/en/articles/example/"}],
                                                  {"/en/articles/example/": {"revision": "x"}},
                                                  {"/en/articles/example/": [["", "", "x" * renderer.MAX_SEARCH_BYTES]]})
        self.assertEqual(revision, "")
        self.assertIn("records = null", module)

    def test_published_articles_are_sorted_and_drafts_never_render(self):
        self.write("older-pt", "pt-BR", "antigo", "older", published="2026-11-01")
        self.write("newer-pt", "pt-BR", "novo", "newer", published="2026-12-01")
        self.write("draft-pt", "pt-BR", "oculto", "draft", status="draft", published="2026-12-03")
        self.write("newer-en", "en", "new-article", "newer")
        renderer.render(self.root)
        renderer.render(self.root, check=True)
        index = renderer.output_path(self.root, "/artigos/").read_text(encoding="utf-8")
        self.assertLess(index.index('/artigos/novo/'), index.index('/artigos/antigo/'))
        self.assertNotIn("draft-pt", index)
        self.assertNotIn("newer-en", index)
        self.assertFalse(renderer.output_path(self.root, "/artigos/oculto/").exists())
        article = renderer.output_path(self.root, "/artigos/novo/").read_text(encoding="utf-8")
        self.assertIn('src="/assets/js/offline-reading.js"', article)
        self.assertIn('type="module" src="/assets/js/webmcp.js"', article)
        self.assertIn("trusted-types pwa-worker portfolio-analytics;", article)
        self.assertIn('href="https://rodrioliveira.com/en/articles/new-article/"', article)
        self.assertIn('href="/en/articles/new-article/" lang="en"', article)
        self.assertIn('href="/es/articulos/" lang="es-419"', article)
        self.assertNotIn('hreflang="es"', article)
        self.assertNotIn('href="/publicacoes/"', index)
        self.assertIn('href="/artigos/rss/"', index)
        self.assertIn('href="/artigos/antigo/"', article)

    def test_related_articles_and_reading_metadata_stay_in_the_current_language(self):
        self.write("first-pt", "pt-BR", "primeiro", "first", body="## Primeiro\n\nTexto.")
        self.write("second-pt", "pt-BR", "segundo", "second", body="## Segundo\n\nTexto.")
        self.write("first-en", "en", "first", "first", body="## First\n\nText.")
        renderer.render(self.root)
        page = renderer.output_path(self.root, "/artigos/primeiro/").read_text(encoding="utf-8")
        self.assertIn('class="authorial-related"', page)
        self.assertIn('href="/artigos/segundo/"', page)
        self.assertNotIn('href="/en/articles/first/"', page.split('class="authorial-related"', 1)[1])
        self.assertIn("min de leitura", page)
        self.assertIn("Rodrigo de Oliveira", page)
        self.assertIn('aria-label="Caminho de navegação"', page)

    def test_continuity_metadata_and_recommendations_follow_published_content(self):
        body = "Texto inicial.\n\n## Uma seção {#section-stable}\n\nTexto final."
        original = self.write("first-pt", "pt-BR", "primeiro", "first", body=body)
        self.write("later-pt", "pt-BR", "later", "later", published="2026-12-02")
        self.write("tie-a-pt", "pt-BR", "tie-a", "tie-a")
        self.write("tie-b-pt", "pt-BR", "tie-b", "tie-b")
        self.write("draft-pt", "pt-BR", "draft", "draft", status="draft", published="2026-12-03")
        self.write("first-en", "en", "first", "first")
        library = renderer.output_path(self.root, "/biblioteca-offline/")
        library.parent.mkdir()
        library.write_text('<ul data-pwa-saved></ul>'
                           '<!-- AUTHORIAL_PERSONAL:START --><!-- AUTHORIAL_PERSONAL:END -->'
                           '<!-- PERSISTENCE:START --><!-- PERSISTENCE:END -->', encoding="utf-8")
        renderer.render(self.root)
        renderer.render(self.root, check=True)
        article = renderer.output_path(self.root, "/artigos/primeiro/")
        page = article.read_text(encoding="utf-8")
        links = re.findall(r'href="([^"]+)" data-authorial-next', page)
        self.assertEqual(links, ["/artigos/later/", "/artigos/tie-b/", "/artigos/tie-a/"])
        self.assertIn("Descrição later-pt", page)
        self.assertEqual(page.count('<p class="authorial-back">'), 1)
        self.assertNotIn("data-authorial-back", page.split("<footer", 1)[1])
        self.assertLess(page.index("authorial-actions-end"), page.index("authorial-related"))
        self.assertLess(page.index("authorial-related"), page.index('class="authorial-back"'))
        self.assertNotIn('data-notification-invitation', page)
        english = renderer.output_path(self.root, "/en/articles/first/").read_text(encoding="utf-8")
        self.assertNotIn("authorial-related", english)
        index = renderer.output_path(self.root, "/artigos/").read_text(encoding="utf-8")
        revision = re.search(r'data-reading-revision="([a-f0-9]{64})"', page)[1]
        self.assertIn(f'data-reading-revision="{revision}" data-reading-sections="1"', index)
        copies = json.loads(html.unescape(re.search(r'data-authorial-copies="([^"]+)"', library.read_text(encoding="utf-8"))[1]))
        entries = {item["url"]: item for item in copies.values()}
        self.assertEqual(entries[renderer.ORIGIN + "/artigos/primeiro/"]["revision"], revision)
        self.assertEqual(entries[renderer.ORIGIN + "/artigos/primeiro/"]["sections"], 1)
        self.assertNotIn(renderer.ORIGIN + "/artigos/draft/", entries)
        self.assertNotIn(renderer.ORIGIN + "/en/articles/first/", entries)
        original.write_text(original.read_text(encoding="utf-8").replace("Texto final.", "Texto revisado."), encoding="utf-8")
        renderer.render(self.root)
        self.assertNotIn(revision, article.read_text(encoding="utf-8"))
        self.assertNotIn(revision, library.read_text(encoding="utf-8"))

    def test_markdown_features_are_in_initial_html_and_sanitized(self):
        image = self.root / "assets/images/diagram.webp"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"fixture")
        body = '''## Decisões

Texto com [link](https://example.org) e [perigo](javascript:alert%281%29).

<script>alert(1)</script>
<a href="https://example.org" onclick="alert(2)">seguro</a>

> Citação

- Um
- Dois

| Coluna | Valor |
| --- | --- |
| A | B |

```python
print("ok")
```

![Diagrama de teste](/assets/images/diagram.webp)
'''
        self.write("article-pt", "pt-BR", "artigo", "article", body=body,
                   extra="modified_at: 2026-12-02\n")
        renderer.render(self.root)
        page = renderer.output_path(self.root, "/artigos/artigo/").read_text(encoding="utf-8")
        for fragment in ('<h2 id="section-decisoes" tabindex="-1">Decisões</h2>', '<blockquote>', '<ul>',
                         '<table tabindex="0"', '<pre tabindex="0" role="group"', 'dateModified', 'data-copy',
                         '<input type="url" data-share-url', '<figure class="authorial-figure">',
                         'href="/assets/images/diagram.webp" data-authorial-figure',
                         'src="/assets/images/diagram.webp"', 'alt="Diagrama de teste"'):
            self.assertIn(fragment, page)
        self.assertIn('aria-label="Tabela com rolagem horizontal"', page)
        self.assertIn('aria-label="Bloco de código com rolagem horizontal"', page)
        for unsafe in ("<script>alert", "onclick", "javascript:"):
            self.assertNotIn(unsafe, page)
        self.assertIn('rel="noopener noreferrer"', page)

    def test_section_ids_distinguish_duplicates_and_preserve_renamed_headings(self):
        body = ('## Ação com `C#`!\n\n## Acao com C#\n\n'
                '<h2 id="main">Outra &amp; última</h2>\n\n'
                '## Título revisado {#section-acao-com-c}\n\n### Subtítulo')
        self.write("article-pt", "pt-BR", "artigo", "article", body=body)
        self.write("article-en", "en", "article", "article", body="## An action\n\nText.")
        self.write("article-es", "es-419", "articulo", "article", body="Sin secciones ni portada.")
        renderer.render(self.root)
        page = renderer.output_path(self.root, "/artigos/artigo/").read_text(encoding="utf-8")
        ids = ["section-acao-com-c-2", "section-acao-com-c-3", "section-outra-ultima", "section-acao-com-c"]
        self.assertEqual(re.findall(r'<h2 id="([^"]+)"', page), ids)
        for fragment in ids:
            self.assertEqual(page.count(f'href="#{fragment}"'), 1)
        self.assertIn("Ação com C#!</a>", page)
        self.assertIn("Outra &amp; última</a>", page)
        self.assertEqual(page.count('id="main"'), 1)
        self.assertNotIn("{#section-", page)
        self.assertNotIn("section-subtitulo", page)
        english = renderer.output_path(self.root, "/en/articles/article/").read_text(encoding="utf-8")
        self.assertIn('id="section-an-action"', english)
        spanish = renderer.output_path(self.root, "/es/articulos/articulo/").read_text(encoding="utf-8")
        self.assertNotIn("data-authorial-toc", spanish)
        self.assertNotIn('class="authorial-cover"', spanish)
        self.assertNotIn("authorial-figure-dialog", spanish)
        self.write("article-pt", "pt-BR", "artigo", "article",
                   body="## Um {#section-repetido}\n\n## Dois {#section-repetido}")
        with self.assertRaisesRegex(ContentError, "section IDs must be unique"):
            renderer.render(self.root)

    def test_heading_levels_check_rendered_markdown_without_rejecting_code(self):
        self.write("article-pt", "pt-BR", "artigo", "article",
                   body="## Seção\n\n```markdown\n# Heading in code\n```\n\nTexto.")
        renderer.render(self.root)
        page = renderer.output_path(self.root, "/artigos/artigo/").read_text(encoding="utf-8")
        self.assertIn("# Heading in code", page)
        for body in ("# Primeiro nível", "Primeiro nível\n==============", "##### Quinto nível"):
            with self.subTest(body=body):
                self.write("article-pt", "pt-BR", "artigo", "article", body=body)
                with self.assertRaisesRegex(ContentError, "headings must use levels 2 through 4"):
                    renderer.render(self.root)

    def test_highlight_uses_static_classes_for_each_reviewed_language(self):
        samples = {
            "c#": ("C#", "public class Example {}"),
            "js": ("JavaScript", "const text = 'sample';"),
            "ts": ("TypeScript", "const count: number = 2;"),
            "html": ("HTML", '<article lang="en">Example</article>'),
            "css": ("CSS", ".example { color: navy; }"),
            "sql": ("SQL", "SELECT 'sample' FROM examples;"),
            "json": ("JSON", '{"count": 2}'),
            "yaml": ("YAML", "sample: true"),
            "xml": ("XML", '<example id="1"/>'),
            "bash": ("Bash", 'printf "%s\\n" "sample"'),
            "powershell": ("PowerShell", 'Write-Output "sample"'),
            "hcl": ("Terraform / HCL", 'variable "sample" { default = true }'),
            "dockerfile": ("Dockerfile", "FROM scratch"),
            "python": ("Python", "def example():\n    return 2"),
            "markdown": ("Markdown", "# Example\n\n`code`"),
        }
        for alias, (label, source_code) in samples.items():
            with self.subTest(alias=alias):
                body = renderer.render_markdown(f"```{alias}\n{source_code}\n```", self.root, "en")
                self.assertIn(f"<span>{label}</span>", body)
                self.assertRegex(body, r'<span class="syntax-[a-z]+">')
                self.assertNotIn("style=", body)
                self.assertNotIn("<script", body)
                code = re.search(r"<code[^>]*>(.*?)</code>", body, re.S)[1]
                self.assertEqual(html.unescape(re.sub(r"</?span[^>]*>", "", code)), source_code + "\n")

    def test_code_text_keeps_tabs_entities_and_blank_lines_with_plain_text_fallback(self):
        code = '\n\tvalue = "<mark> &amp;"  \n  \n\n'
        for alias, label in (("python", "Python"), ("unknown-lang", "unknown-lang"), ("", "Código")):
            with self.subTest(alias=alias):
                body = renderer.render_markdown(f"~~~{alias}\n{code}~~~", self.root, "pt-BR")
                self.assertIn(f"<span>{label}</span>", body)
                if alias != "python":
                    self.assertNotIn('class="syntax-', body)
                self.assertNotIn("<mark>", body)
                content = re.search(r"<code[^>]*>(.*?)</code>", body, re.S)[1]
                self.assertEqual(html.unescape(re.sub(r"</?span[^>]*>", "", content)), code)

    def test_markdown_controls_are_removed_before_preserving_fenced_whitespace(self):
        body = "Before\x02 after.\n\n```\n\tsection\x03  \n\n```"
        output = renderer.render_markdown(body, self.root, "en")
        self.assertIn("<p>Before after.</p>", output)
        self.assertIn("<code>\tsection  \n\n</code>", output)

    def test_missing_or_unsafe_images_fail(self):
        for body in ('![Alt](/assets/images/missing.webp)', '![](/assets/images/missing.webp)',
                     '![Alt](https://example.org/image.png)', '<img src="x" onerror="alert(2)">'):
            with self.subTest(body=body):
                self.write("article-pt", "pt-BR", "artigo", "article", body=body)
                with self.assertRaises(ContentError):
                    renderer.render(self.root)

    def test_stale_page_removed_when_article_becomes_draft(self):
        path = self.write("article-pt", "pt-BR", "artigo", "article")
        renderer.render(self.root)
        path.write_text(source("article-pt", "pt-BR", "artigo", "article", status="draft"), encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Stale authorial page"):
            renderer.render(self.root, check=True)
        renderer.render(self.root)
        self.assertFalse(renderer.output_path(self.root, "/artigos/artigo/").exists())

    def test_draft_media_cannot_leak_from_public_assets(self):
        media = self.root / "assets/images/draft.webp"
        media.parent.mkdir(parents=True)
        media.write_bytes(b"draft-only fixture")
        for body, extra in (
            ("![Rascunho](/assets/images/draft.webp)", ""),
            ("Texto de rascunho.", 'cover_image: "/assets/images/draft.webp"\ncover_alt: "Rascunho"\n'),
        ):
            with self.subTest(body=body):
                self.write("draft-pt", "pt-BR", "rascunho", "draft", status="draft", body=body, extra=extra)
                with self.assertRaisesRegex(ContentError, "Draft asset must remain outside public"):
                    renderer.render(self.root)

    def test_withdrawal_keeps_shared_media_and_requires_exclusive_media_to_leave_assets(self):
        shared = self.root / "assets/images/shared.webp"
        exclusive = self.root / "assets/images/exclusive.webp"
        shared.parent.mkdir(parents=True)
        shared.write_bytes(b"shared")
        exclusive.write_bytes(b"exclusive")
        original = self.write("original-pt", "pt-BR", "original", "original",
                              body="![Shared](/assets/images/shared.webp)\n\n![Exclusive](/assets/images/exclusive.webp)")
        self.write("other-pt", "pt-BR", "other", "other",
                   body="![Shared](/assets/images/shared.webp)")
        renderer.render(self.root)
        original.write_text(source("original-pt", "pt-BR", "original", "original", status="draft",
                                   body="![Shared](/assets/images/shared.webp)\n\n![Exclusive](/assets/images/exclusive.webp)"), encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Draft asset must remain outside public"):
            renderer.render(self.root)
        exclusive.unlink()
        renderer.render(self.root)
        self.assertFalse(renderer.output_path(self.root, "/artigos/original/").exists())
        self.assertTrue(shared.exists())
        self.assertIn("/artigos/other/", renderer.output_path(self.root, "/artigos/").read_text(encoding="utf-8"))

    def test_withdrawal_of_article_with_exclusive_cover(self):
        cover = self.root / "assets/images/cover.webp"
        cover.parent.mkdir(parents=True)
        cover.write_bytes(b"cover fixture")
        extra = 'cover_image: "/assets/images/cover.webp"\ncover_alt: "Capa"\n'
        article = self.write("covered-pt", "pt-BR", "covered", "covered", extra=extra)
        renderer.render(self.root)
        article.write_text(source("covered-pt", "pt-BR", "covered", "covered", status="draft", extra=extra), encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Draft asset must remain outside public"):
            renderer.render(self.root)
        private_cover = self.root / "content/articles/pt-BR/cover.webp"
        cover.rename(private_cover)
        article.write_text(source("covered-pt", "pt-BR", "covered", "covered", status="draft"), encoding="utf-8")
        renderer.render(self.root)
        self.assertTrue(private_cover.exists())
        self.assertFalse(renderer.output_path(self.root, "/artigos/covered/").exists())

    def test_removed_html_image_does_not_make_draft_media_shared(self):
        hidden = self.root / "assets/images/hidden.webp"
        hidden.parent.mkdir(parents=True)
        hidden.write_bytes(b"hidden")
        for tag in ("script", "template"):
            with self.subTest(tag=tag):
                self.write("published-pt", "pt-BR", "published", "published",
                           body=f'<{tag}><img src="/assets/images/hidden.webp"></{tag}>\n\n## Visível')
                self.write("draft-pt", "pt-BR", "draft", "draft", status="draft",
                           body="![Rascunho](/assets/images/hidden.webp)")
                with self.assertRaisesRegex(ContentError, "Draft asset must remain outside public"):
                    renderer.render(self.root)

    def test_unmanaged_public_file_is_rejected(self):
        renderer.render(self.root)
        file = self.root / "artigos/private.md"
        file.write_text("not generated", encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Unmanaged public article file"):
            renderer.render(self.root, check=True)

    def test_unmanaged_file_at_expected_article_path_is_not_overwritten(self):
        self.write("article-pt", "pt-BR", "artigo", "article")
        renderer.render(self.root)
        page = renderer.output_path(self.root, "/artigos/artigo/")
        page.write_text("Unmanaged article", encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Unmanaged public article file"):
            renderer.render(self.root)
        self.assertEqual(page.read_text(encoding="utf-8"), "Unmanaged article")


if __name__ == "__main__":
    unittest.main()
