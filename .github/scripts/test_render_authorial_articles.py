"""Static article generation, translation and XSS boundaries with isolated fixtures."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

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
        for language, route in renderer.ROUTES.items():
            page = renderer.output_path(self.root, route).read_text(encoding="utf-8")
            self.assertIn(f'<html lang="{language}">', page)
            self.assertIn(renderer.COPY[language]["empty"], page)
            self.assertIn('<meta name="robots" content="noindex,follow">', page)
            self.assertIn(f'{renderer.ORIGIN}{route}feed.xml', page)
            self.assertNotIn('class="authorial-card"', page)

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
        self.assertIn('href="https://rodrioliveira.com/en/articles/new-article/"', article)
        self.assertIn('href="/en/articles/new-article/" lang="en"', article)
        self.assertIn('href="/es/articulos/" lang="es-419"', article)
        self.assertNotIn('hreflang="es"', article)
        self.assertIn('href="/publicacoes/"', index)
        self.assertIn('href="/artigos/antigo/"', article)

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
        for fragment in ('<h2>Decisões</h2>', '<blockquote>', '<ul>', '<table>', '<pre><code',
                         'src="/assets/images/diagram.webp"', 'dateModified', 'data-copy'):
            self.assertIn(fragment, page)
        for unsafe in ("<script>alert", "onclick", "javascript:"):
            self.assertNotIn(unsafe, page)
        self.assertIn('rel="noopener noreferrer"', page)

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

    def test_unmanaged_public_file_is_rejected(self):
        renderer.render(self.root)
        file = self.root / "artigos/private.md"
        file.write_text("not generated", encoding="utf-8")
        with self.assertRaisesRegex(ContentError, "Unmanaged public article file"):
            renderer.render(self.root, check=True)


if __name__ == "__main__":
    unittest.main()
