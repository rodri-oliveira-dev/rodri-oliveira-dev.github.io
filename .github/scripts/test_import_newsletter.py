"""Regression tests for article descriptions recovered from external metadata."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("import-newsletter.py")
SPEC = importlib.util.spec_from_file_location("import_newsletter", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
newsletter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(newsletter)


class DescriptionImportTests(unittest.TestCase):
    def test_linkedin_300_character_preview_ends_on_word_boundary(self):
        clipped = (
            "Durante minhas férias, resolvi dedicar parte do tempo a estudar melhor "
            "o Model Context Protocol, ou simplesmente MCP. Eu já vinha acompanhando "
            "o assunto e tinha algumas implementações nos meus projetos open source, "
            "mas queria entender melhor o protocolo, experimentar algumas possibilidades e, princi"
        )
        self.assertEqual(len(clipped), 300)

        value, source, automatic = newsletter.choose_description(
            [("og:description", clipped)], ""
        )

        self.assertTrue(value.endswith("protocolo, experimentar algumas possibilidades…"))
        self.assertNotIn("princi", value)
        self.assertEqual(source, "og:description (prévia normalizada)")
        self.assertTrue(automatic)

    def test_prefers_complete_alternative_to_truncated_open_graph(self):
        clipped = "Texto descritivo " + "exemplo " * 40 + "parci"
        self.assertTrue(newsletter.is_likely_truncated_description(clipped))
        self.assertEqual(
            newsletter.choose_description(
                [
                    ("og:description", clipped),
                    ("JSON-LD description", "Descrição completa do artigo."),
                ],
                "",
            ),
            ("Descrição completa do artigo.", "JSON-LD description", True),
        )

    def test_manual_fallback_is_preferred_to_truncated_metadata(self):
        clipped = "Descrição de teste " + "conteúdo " * 36 + "incomp"
        self.assertTrue(newsletter.is_likely_truncated_description(clipped))
        self.assertEqual(
            newsletter.choose_description(
                [("og:description", clipped)], "Resumo manual revisado."
            ),
            ("Resumo manual revisado.", "fallback manual informado", False),
        )

    def test_preserves_short_description_without_terminal_period(self):
        self.assertEqual(
            newsletter.choose_description(
                [("og:description", "Descrição curta sem ponto final")], ""
            ),
            ("Descrição curta sem ponto final", "og:description", True),
        )

    def test_preserves_long_description_with_terminal_punctuation(self):
        value = "Descrição longa de exemplo. " * 16
        self.assertGreater(len(value.strip()), 280)
        self.assertEqual(
            newsletter.choose_description([("og:description", value)], ""),
            (value.strip(), "og:description", True),
        )

    def test_160_character_metadata_preview_is_also_normalized(self):
        clipped = "Um resumo sobre arquitetura, decisões de projeto e documentação. "
        clipped += "Cenários e alternativas " * 3
        clipped = (clipped + "texto " * 40)[:155] + "princ"
        self.assertEqual(len(clipped), 160)
        value, source, _ = newsletter.choose_description(
            [("meta description", clipped)], ""
        )
        self.assertTrue(value.endswith("…"))
        self.assertNotIn("princ", value)
        self.assertIn("normalizada", source)



class DuplicateImportTests(unittest.TestCase):
    def test_equivalent_linkedin_domains_are_duplicates(self):
        articles = [{
            "url": "https://www.linkedin.com/pulse/example-article/",
            "title": "Existing article",
        }]
        found = newsletter.find_existing_article(
            articles, "https://pt.linkedin.com/pulse/example-article/"
        )
        self.assertIs(found, articles[0])

    def test_redirect_target_already_imported_is_duplicate(self):
        articles = [{
            "url": "https://www.linkedin.com/pulse/existing/",
            "title": "Existing article",
        }]
        found = newsletter.find_existing_article(
            articles,
            "https://example.com/link",
            "https://www.linkedin.com/pulse/existing/",
        )
        self.assertIs(found, articles[0])

    def test_new_article_is_not_duplicate(self):
        self.assertIsNone(
            newsletter.find_existing_article([], "https://example.com/new")
        )

    def test_existing_article_is_preserved_when_refresh_source_is_unavailable(self):
        import json
        import tempfile
        from unittest.mock import patch

        url = "https://www.linkedin.com/pulse/already-imported/"
        catalog = [{
            "url": url, "finalUrl": url, "title": "Already imported",
            "description": "Existing description", "publishedAt": "2026-11-03",
            "language": "pt-BR",
        }]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "newsletter-articles.json"
            path.write_text(json.dumps(catalog, ensure_ascii=False) + "\n", encoding="utf-8")
            initial_content = path.read_bytes()
            output_path = root / "github-output.txt"
            summary_path = root / "summary.md"
            with (
                patch.object(newsletter, "DATA_PATH", path),
                patch.object(newsletter, "OUTPUT_PATH", str(output_path)),
                patch.object(newsletter, "SUMMARY_PATH", str(summary_path)),
                patch.dict(newsletter.os.environ, {
                    "ARTICLE_URL": url,
                    "FALLBACK_TITLE": "",
                    "FALLBACK_DESCRIPTION": "",
                    "FALLBACK_PUBLISHED_AT": "",
                }),
                patch.object(newsletter.urllib.request, "urlopen", side_effect=newsletter.urllib.error.URLError("temporary failure")),
            ):
                newsletter.main()

            self.assertEqual(path.read_bytes(), initial_content)
            self.assertIn("json_action=duplicate", output_path.read_text(encoding="utf-8"))
            self.assertIn("sem alterações", summary_path.read_text(encoding="utf-8"))

    def test_existing_article_can_change_only_its_language_when_source_is_unavailable(self):
        import json
        import tempfile
        from unittest.mock import patch

        url = "https://www.linkedin.com/pulse/reclassify/"
        original = {"url": url, "finalUrl": url, "title": "Artigo existente",
                    "description": "Resumo existente", "publishedAt": "2026-11-03", "language": "und"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.json"
            output = root / "output.txt"
            catalog.write_text(json.dumps([original]), encoding="utf-8")
            with (patch.object(newsletter, "ROOT", root), patch.object(newsletter, "DATA_PATH", catalog),
                  patch.object(newsletter, "OUTPUT_PATH", str(output)), patch.object(newsletter, "SUMMARY_PATH", ""),
                  patch.dict(newsletter.os.environ, {"ARTICLE_URL": url, "ARTICLE_LANGUAGE": "pt-BR",
                  "FALLBACK_TITLE": "", "FALLBACK_DESCRIPTION": "", "FALLBACK_PUBLISHED_AT": ""}),
                  patch.object(newsletter.urllib.request, "urlopen", side_effect=newsletter.urllib.error.URLError("unavailable"))):
                newsletter.main()
            self.assertEqual(json.loads(catalog.read_text(encoding="utf-8")), [{**original, "language": "pt-BR"}])
            self.assertIn("json_action=updated", output.read_text(encoding="utf-8"))

    def test_generic_html_preserves_existing_article_metadata_and_final_url(self):
        import json
        import tempfile
        from unittest.mock import patch

        url = "https://www.linkedin.com/pulse/existing-article/"
        original = {"url": url, "finalUrl": url, "title": "Título do artigo",
                    "description": "Resumo do artigo", "publishedAt": "2026-11-03", "language": "pt-BR"}

        class Response:
            status = 200
            headers = type("Headers", (), {"get_content_charset": lambda self: "utf-8"})()

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def geturl(self):
                return "https://www.linkedin.com/login"

            def read(self, *_):
                return ("<html><head><title>Sign In | LinkedIn</title>"
                        "<meta name='description' content='Sign in to LinkedIn'></head></html>").encode()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.json"
            output = root / "output.txt"
            catalog.write_text(json.dumps([original]), encoding="utf-8")
            with (patch.object(newsletter, "ROOT", root), patch.object(newsletter, "DATA_PATH", catalog),
                  patch.object(newsletter, "OUTPUT_PATH", str(output)), patch.object(newsletter, "SUMMARY_PATH", ""),
                  patch.dict(newsletter.os.environ, {"ARTICLE_URL": url, "ARTICLE_LANGUAGE": "en",
                  "FALLBACK_TITLE": "", "FALLBACK_DESCRIPTION": "", "FALLBACK_PUBLISHED_AT": ""}),
                  patch.object(newsletter.urllib.request, "urlopen", return_value=Response())):
                newsletter.main()
            self.assertEqual(json.loads(catalog.read_text(encoding="utf-8")), [{**original, "language": "en"}])
            self.assertIn("json_action=updated", output.read_text(encoding="utf-8"))

    def test_existing_article_updates_without_discarding_older_history(self):
        import json
        import tempfile
        from unittest.mock import patch

        url = "https://www.linkedin.com/pulse/revised/"
        old = {"url": url, "finalUrl": url, "title": "Old title", "description": "Old summary",
               "publishedAt": "2026-11-03", "language": "pt-BR", "addedAt": "2026-11-03T00:00:00Z"}
        older = {"url": "https://www.linkedin.com/pulse/older/", "title": "Older", "language": "pt-BR",
                 "publishedAt": "2025-01-01"}

        class Response:
            status = 200
            headers = type("Headers", (), {"get_content_charset": lambda self: "utf-8"})()

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def geturl(self):
                return url

            def read(self, *_):
                return ("<html><head><meta property='og:title' content='Revised title'>"
                        "<meta property='og:description' content='Revised title: A useful summary'>"
                        "<meta property='article:published_time' content='2026-11-03'></head></html>").encode()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.json"
            output = root / "output.txt"
            catalog.write_text(json.dumps([old, older]), encoding="utf-8")
            with (patch.object(newsletter, "ROOT", root), patch.object(newsletter, "DATA_PATH", catalog), patch.object(newsletter, "OUTPUT_PATH", str(output)),
                  patch.object(newsletter, "SUMMARY_PATH", ""), patch.dict(newsletter.os.environ, {"ARTICLE_URL": url,
                  "ARTICLE_LANGUAGE": "en", "FALLBACK_TITLE": "", "FALLBACK_DESCRIPTION": "", "FALLBACK_PUBLISHED_AT": ""}),
                  patch.object(newsletter.urllib.request, "urlopen", return_value=Response())):
                newsletter.main()
            rows = json.loads(catalog.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["title"], "Revised title")
            self.assertEqual(rows[0]["description"], "A useful summary")
            self.assertEqual(rows[0]["language"], "en")
            self.assertEqual(rows[0]["addedAt"], old["addedAt"])
            self.assertEqual(rows[1], older)
            self.assertIn("json_action=updated", output.read_text(encoding="utf-8"))



class NewsletterRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "render_newsletter", Path(__file__).with_name("render-newsletter.py")
        )
        assert spec is not None and spec.loader is not None
        cls.renderer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.renderer)

    def test_render_accepts_mixed_marker_indentation(self):
        import json
        import tempfile
        from unittest.mock import patch

        renderer = self.renderer
        for start_indent, end_indent in (("        ", ""), ("", ""), ("\t", "  "), ("        ", "        ")):
            with self.subTest(start_indent=start_indent, end_indent=end_indent), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                index = root / "index.html"
                catalog = root / "newsletter-articles.json"
                start = start_indent + renderer.START
                end = end_indent + renderer.END
                prefix = "<main>\n" + start + "\n"
                suffix = "\n" + end + "\n</main>\n"
                index.write_text(prefix + "old article" + suffix, encoding="utf-8")
                catalog.write_text(json.dumps([
                    {"title": "New & updated", "url": "https://www.linkedin.com/pulse/example/",
                     "publishedAt": "2026-12-08", "language": "pt-BR"}
                ]), encoding="utf-8")
                with (patch.object(renderer, "ROOT", root),
                      patch.object(renderer, "DATA_PATH", catalog),
                      patch.object(renderer, "INDEX_PATH", index)):
                    renderer.main()
                    rendered = index.read_text(encoding="utf-8")
                    self.assertTrue(rendered.startswith(prefix))
                    self.assertTrue(rendered.endswith(suffix))
                    self.assertIn("New &amp; updated", rendered)
                    self.assertNotIn("old article", rendered)
                    renderer.main()
                    self.assertEqual(index.read_text(encoding="utf-8"), rendered)

    def test_rejects_missing_duplicate_and_reversed_markers(self):
        renderer = self.renderer
        start, end = renderer.START, renderer.END
        for document in (start, end, f"{end}\n{start}", f"{start}\n{start}\n{end}",
                         f"{start}\n{end}\n{end}"):
            with self.subTest(document=document), self.assertRaises(SystemExit):
                renderer.replace_newsletter_block(document, "<article></article>")


if __name__ == "__main__":
    unittest.main()
