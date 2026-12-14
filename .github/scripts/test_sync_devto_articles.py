"""Regression coverage for DEV Community catalog synchronization."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("sync-devto-articles.py")
SPEC = importlib.util.spec_from_file_location("sync_devto_articles", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)

class EnglishArticleSynchronizationTests(unittest.TestCase):
    def test_api_backfill_paginates_without_replacing_catalog_after_partial_error(self):
        def row(index, language="en"):
            return {"url": f"https://dev.to/rodri-oliveira-dev/article-{index}",
                    "title": f"Article {index}", "description": "Description with words.",
                    "published_at": f"2026-11-{index + 1:02d}T13:00:00Z", "language": language,
                    "tag_list": ["architecture"]}

        class Response:
            status = 200

            def __init__(self, rows):
                self.payload = json.dumps(rows).encode()

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, *_):
                return self.payload

        with patch.object(sync, "API_PAGE_SIZE", 2), patch.object(sync.urllib.request, "urlopen",
                side_effect=[Response([row(0), row(1)]), Response([row(2, "pt-BR")])]) as request:
            fetched = sync.fetch_api()
        self.assertEqual(len(fetched), 3)
        self.assertEqual([item["language"] for item in fetched], ["en", "en", "pt-BR"])
        self.assertEqual(request.call_count, 2)
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            original = json.dumps([{"url": row(0)["url"], "title": "Preserved", "language": "en"}]) + "\n"
            catalog.write_text(original, encoding="utf-8")
            with patch.object(sync, "DATA_PATH", catalog), patch.object(sync, "API_PAGE_SIZE", 2), patch.object(
                sync.urllib.request, "urlopen",
                side_effect=[Response([row(0), row(1)]), sync.urllib.error.URLError("page 2 failed")],
            ):
                with self.assertRaises(SystemExit):
                    sync.main()
            self.assertEqual(catalog.read_text(encoding="utf-8"), original)

    def test_refresh_preserves_catalog_history_and_authorial_homepage(self):
        old = {"title": "Historical", "url": "https://dev.to/rodri-oliveira-dev/old",
               "publishedAt": "2026-11-01T00:00:00Z", "language": "en"}
        new = {"title": "External", "url": "https://dev.to/rodri-oliveira-dev/new",
               "publishedAt": "2026-12-01T00:00:00Z", "language": "en"}
        homepage_bytes = b'<link rel="alternate" type="application/rss+xml" href="/en/articles/feed.xml">\n'
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            homepage = Path(directory) / "index.html"
            catalog.write_text(json.dumps([old]), encoding="utf-8")
            homepage.write_bytes(homepage_bytes)
            with patch.object(sync, "DATA_PATH", catalog), patch.object(sync, "EN_INDEX", homepage, create=True), \
                    patch.object(sync, "fetch_api", return_value=[new]):
                sync.main()
            rows = json.loads(catalog.read_text(encoding="utf-8"))
            self.assertEqual([item["url"] for item in rows], [new["url"], old["url"]])
            self.assertEqual(homepage.read_bytes(), homepage_bytes)


if __name__ == "__main__":
    unittest.main()
