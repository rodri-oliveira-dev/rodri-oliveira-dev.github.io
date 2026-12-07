"""Static editorial presentation contracts; no feeds or push endpoints are called."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


editorial = load("render-editorial-library.py")


class EditorialLibraryTests(unittest.TestCase):
    def test_catalogs_are_sorted_by_publication_utc_and_exact_url(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixtures = {
                "assets/data/newsletter-articles.json": [
                    {"title": "Same title", "url": "https://www.linkedin.com/pulse/one", "publishedAt": "2026-11-30", "description": "Resumo", "language": "pt-BR"},
                    {"title": "Duplicate", "url": "https://www.linkedin.com/pulse/one", "publishedAt": "2026-12-01", "language": "pt-BR"},
                    {"title": "No date", "url": "https://www.linkedin.com/pulse/old", "language": "pt-BR"},
                    {"title": "English on LinkedIn", "url": "https://www.linkedin.com/pulse/english", "publishedAt": "2026-12-02", "language": "en"},
                    {"title": "Unknown", "url": "https://www.linkedin.com/pulse/unknown", "language": "und"},
                    {"title": "Unsafe", "url": "javascript:alert(1)", "publishedAt": "2026-12-02", "language": "pt-BR"},
                ],
                "assets/data/devto-articles.json": [
                    {"title": "Same title", "url": "https://dev.to/rodri-oliveira-dev/two", "publishedAt": "2026-11-30T01:00:00+02:00", "language": "en"},
                    {"title": "No summary", "url": "https://dev.to/rodri-oliveira-dev/three", "publishedAt": "2026-11-30T01:00:00Z", "language": "en"},
                    {"title": "Portuguese on DEV", "url": "https://dev.to/rodri-oliveira-dev/pt", "publishedAt": "2026-11-28T01:00:00Z", "language": "pt"},
                ],
                "assets/data/hashnode-articles.json": [
                    {"title": "Spanish", "url": "https://rodri-oliveira-dev.hashnode.dev/four?ref=home", "publishedAt": "2026-11-29T23:00:00-02:00", "language": "es"},
                ],
            }
            for filename, rows in fixtures.items():
                path = root / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(rows), encoding="utf-8")
            rows = editorial.load_publications(root)
            self.assertEqual(len(rows), 7)
            self.assertEqual([row["source"] for row in rows], ["linkedin", "devto", "hashnode", "linkedin", "devto", "devto", "linkedin"])
            self.assertIsNone(rows[-1]["published"])
            self.assertTrue(rows[2]["url"].endswith("?ref=home"))
            self.assertEqual(sum(row["title"] == "Same title" for row in rows), 2)
            self.assertEqual([row["language"] for row in rows if row["source"] == "devto"], ["en", "en", "pt-BR"])
            for locale, included, excluded in (("pt-BR", "Portuguese on DEV", "English on LinkedIn"),
                                                ("en", "English on LinkedIn", "Portuguese on DEV"),
                                                ("es-419", "Spanish", "English on LinkedIn")):
                page = editorial.page_html(locale, rows)
                self.assertIn('content="https://rodrioliveira.com/assets/social/' + editorial.SOCIAL_IMAGE[locale] + '"', page)
                self.assertIn(included, page)
                self.assertNotIn(excluded, page)
                self.assertNotIn("Unknown", page)
                self.assertEqual(page.count('class="editorial-entry"'), sum(row["language"] == locale for row in rows))

    def test_external_metadata_is_escaped_and_missing_fields_are_omitted(self):
        item = {"title": '<script>alert("x")</script>', "url": "https://dev.to/rodri-oliveira-dev/a?b=1&c=2",
                "description": "", "platform": "DEV Community", "language": "en", "published": None}
        card = editorial.render_card(item, "en")
        self.assertNotIn("<script>", card)
        self.assertIn("&lt;script&gt;", card)
        self.assertIn("b=1&amp;c=2", card)
        self.assertIn("Date unavailable", card)
        self.assertNotIn("<p></p>", card)
        self.assertNotIn("tags", card)

    def test_truncated_excerpt_ends_on_a_word_boundary(self):
        self.assertEqual(editorial.display_summary("previously required custom integratio…"),
                         "previously required custom…")
        self.assertEqual(editorial.display_summary("A complete summary."), "A complete summary.")
        item = {"title": "Shouldn't fail", "url": "https://dev.to/rodri-oliveira-dev/a",
                "description": "It doesn't require custom integratio…", "platform": "DEV Community",
                "language": "en", "published": None}
        card = editorial.render_card(item, "en")
        self.assertIn("Shouldn't fail", card)
        self.assertIn("doesn't require custom…", card)
        self.assertIn('article class="editorial-entry" lang="en"', card)
        self.assertIn('<h2 lang="en">', card)
        self.assertIn('<p lang="en">', card)
        self.assertIn('<span class="visually-hidden" lang="en">', card)
        self.assertIn('article class="editorial-entry" lang="pt-BR"', editorial.render_card(item, "pt-BR"))

    def test_empty_language_has_a_visible_localized_message_without_javascript(self):
        for language in ("pt-BR", "en", "es-419"):
            page = editorial.page_html(language, [])
            self.assertIn('<p class="editorial-no-results" role="status">', page)
            self.assertEqual(page.count('class="editorial-entry"'), 0)

    def test_reader_rejects_wrong_hosts_and_schemes(self):
        self.assertEqual(editorial.valid_url("https://dev.to.evil.test/rodri-oliveira-dev/x", "devto"), "")
        self.assertEqual(editorial.valid_url("http://dev.to/rodri-oliveira-dev/x", "devto"), "")
        self.assertEqual(editorial.valid_url("https://dev.to/other/x", "devto"), "")

if __name__ == "__main__":
    unittest.main()
