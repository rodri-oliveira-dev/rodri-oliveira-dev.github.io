"""Contract and publication boundary for authorial Markdown."""

import tempfile
import unittest
from pathlib import Path

from editorial_content import ContentError, load_articles, validate_article


def article(*, identity="sample-pt", translation="sample", language="pt-BR",
            slug="texto-local", status="published", extra=""):
    return f'''---
id: {identity}
translation_id: {translation}
title: "Título de teste"
description: "Descrição de teste"
language: {language}
slug: {slug}
author: "Rodrigo Oliveira"
tags:
  - arquitetura
published_at: 2026-12-01
status: {status}
{extra}---

Corpo de teste.
'''


class EditorialContentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, content, language="pt-BR", identity="sample-pt"):
        folder = self.root / "content/articles" / language
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{identity}.md"
        path.write_text(content, encoding="utf-8")
        return path

    def test_routes_and_drafts_are_private(self):
        self.write(article())
        self.write(article(identity="sample-en", language="en", slug="local-text"), "en", "sample-en")
        self.write(article(identity="sample-es", language="es-419", slug="texto-localizado"), "es-419", "sample-es")
        self.write(article(identity="draft-pt", translation="draft", slug="rascunho", status="draft"),
                   identity="draft-pt")
        all_articles = load_articles(self.root, published_only=False)
        self.assertEqual(len(all_articles), 4)
        self.assertEqual({a["url"] for a in load_articles(self.root)}, {
            "/artigos/texto-local/", "/en/articles/local-text/", "/es/articulos/texto-localizado/"
        })

    def test_required_fields_and_formats(self):
        cases = [
            (article().replace('title: "Título de teste"\n', ''), "missing title"),
            (article(extra='seo_title: " "\n'), "invalid seo_title"),
            (article().replace("published_at: 2026-12-01", "published_at: 2026-02-30"), "invalid date"),
            (article(slug='"bad/slug"'), "invalid slug"),
            (article(status="unknown"), "invalid status"),
            (article(extra='cover_image: "/assets/images/cover.webp"\n'), "cover_image and cover_alt"),
            (article(extra="modified_at: 2026-11-30\n"), "precedes"),
            (article(extra='title: "Duplicated"\n'), "duplicate field"),
            (article().replace("  - arquitetura", "  - arquitetura\n  - arquitetura"), "invalid tags"),
            (article().replace("Corpo de teste.", ""), "empty article body"),
        ]
        for content, reason in cases:
            with self.subTest(reason=reason):
                path = self.write(content)
                with self.assertRaisesRegex(ContentError, reason):
                    validate_article(path, self.root / "content/articles")

    def test_language_identity_and_translation_collisions(self):
        self.write(article())
        self.write(article(identity="sample-en", language="en", slug="local-text"), "en", "sample-en")
        self.write(article(identity="other-pt", slug="outro"), identity="other-pt")
        with self.assertRaisesRegex(ContentError, "duplicate.*translation"):
            load_articles(self.root)
        path = self.write(article(language="en"), identity="sample-pt")
        with self.assertRaisesRegex(ContentError, "language must match"):
            validate_article(path, self.root / "content/articles")

    def test_duplicate_url_is_rejected_even_for_draft(self):
        self.write(article())
        self.write(article(identity="draft-pt", translation="other", status="draft"), identity="draft-pt")
        with self.assertRaisesRegex(ContentError, "duplicate"):
            load_articles(self.root)


if __name__ == "__main__":
    unittest.main()
