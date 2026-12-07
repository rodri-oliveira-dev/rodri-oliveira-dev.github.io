"""Cumulative editorial catalog and explicit-language regression tests."""

import unittest
from datetime import datetime, timedelta, timezone

from editorial_catalog import article_language, merge_articles, without_repeated_title


class EditorialCatalogTests(unittest.TestCase):
    @staticmethod
    def identity(article):
        return article.get("url", "")

    def test_disjoint_overlapping_and_empty_windows_keep_history(self):
        first = [{"url": f"https://dev.to/rodri-oliveira-dev/{i}", "title": f"Article {i}",
                  "publishedAt": (datetime(2026, 9, 1, tzinfo=timezone.utc) + timedelta(days=i)).isoformat(),
                  "language": "en"} for i in range(60)]
        catalog = merge_articles([], first, self.identity)
        self.assertEqual(len(catalog), 60)
        second = [{"url": "https://dev.to/rodri-oliveira-dev/60", "title": "New",
                   "publishedAt": "2026-12-01T00:00:00Z", "language": "en"},
                  {"url": "https://dev.to/rodri-oliveira-dev/0", "title": "Revised",
                   "publishedAt": "2026-09-01T00:00:00Z", "language": "en"}]
        catalog = merge_articles(catalog, second, self.identity)
        self.assertEqual(len(catalog), 61)
        self.assertEqual(catalog[0]["title"], "New")
        self.assertEqual(next(item["title"] for item in catalog if item["url"].endswith("/0")), "Revised")
        self.assertEqual(merge_articles(catalog, [], self.identity), catalog)
        self.assertEqual(merge_articles(catalog, second, self.identity), catalog)

    def test_unknown_language_does_not_replace_curated_language(self):
        old = [{"url": "https://example.com/a", "title": "Anterior", "description": "Original", "language": "es-419"}]
        fetched = [{"url": "https://example.com/a", "title": "Actualizado", "description": "", "language": "und"},
                   {"url": "https://example.com/b", "title": "Novo", "language": "und"}]
        merged = merge_articles(old, fetched, self.identity)
        self.assertEqual(merged[0]["language"], "es-419")
        self.assertEqual(merged[0]["description"], "Original")
        self.assertEqual(merged[1]["language"], "und")
        self.assertEqual(article_language("es-MX"), "es-419")
        self.assertEqual(article_language("nonsense"), "und")

    def test_repeated_title_is_removed_without_changing_other_summaries(self):
        self.assertEqual(without_repeated_title("Example: A useful summary", "Example"), "A useful summary")
        self.assertEqual(without_repeated_title("A separate summary", "Example"), "A separate summary")


if __name__ == "__main__":
    unittest.main()
