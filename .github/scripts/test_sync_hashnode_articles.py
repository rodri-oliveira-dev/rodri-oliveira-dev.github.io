"""Tests for deterministic and isolated Hashnode article synchronization."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("sync-hashnode-articles.py")
SPEC = importlib.util.spec_from_file_location("sync_hashnode_articles", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)

HOMEPAGE = b'<link rel="alternate" type="application/rss+xml" href="/es/articulos/feed.xml">\n'


def rss_item(title: str, url: str, published: str) -> str:
    return f"""<item><title>{title}</title><link>{url}</link>
      <description>Descripción &amp; detalles.</description>
      <category>Arquitectura</category><pubDate>{published}</pubDate></item>"""


class HashnodeParsingTests(unittest.TestCase):
    def test_parses_deduplicates_and_sorts_rss(self):
        older = rss_item("Anterior", "https://rodri-oliveira-dev.hashnode.dev/anterior", "Sun, 25 Oct 2026 10:00:00 GMT")
        newer = rss_item("¿Qué cambió &amp; por qué?", "https://rodri-oliveira-dev.hashnode.dev/nuevo", "Mon, 26 Oct 2026 10:00:00 GMT")
        articles = sync.parse_feed(f"<rss><channel>{older}{newer}{older}</channel></rss>".encode())
        self.assertEqual([article["url"] for article in articles], [
            "https://rodri-oliveira-dev.hashnode.dev/nuevo",
            "https://rodri-oliveira-dev.hashnode.dev/anterior",
        ])
        self.assertEqual(articles[0]["title"], "¿Qué cambió & por qué?")
        self.assertEqual(articles[0]["tags"], ["Arquitectura"])

    def test_new_feed_window_preserves_curated_history_and_quarantines_unknown_language(self):
        incoming = rss_item("# Artículo nuevo", "https://rodri-oliveira-dev.hashnode.dev/nuevo", "Mon, 26 Oct 2026 10:00:00 GMT")
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            homepage = Path(directory) / "index.html"
            catalog.write_text(json.dumps([{"title": "Artículo anterior", "url": "https://rodri-oliveira-dev.hashnode.dev/anterior",
                "publishedAt": "2026-09-01T10:00:00Z", "language": "es-419"}]) + "\n", encoding="utf-8")
            homepage.write_bytes(HOMEPAGE)
            with patch.object(sync, "DATA_PATH", catalog), patch.object(sync, "ES_INDEX", homepage, create=True), patch.object(sync, "fetch_feed",
                    return_value=f"<rss><channel>{incoming}</channel></rss>".encode()):
                sync.main()
            rows = json.loads(catalog.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["title"], "Artículo nuevo")
            self.assertEqual(rows[0]["language"], "und")
            self.assertEqual(rows[1]["title"], "Artículo anterior")
            self.assertEqual(homepage.read_bytes(), HOMEPAGE)

    def test_supports_atom_and_rejects_invalid_dates_and_origins(self):
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Valid</title><published>2026-10-26T10:00:00Z</published><link rel="alternate" href="https://rodri-oliveira-dev.hashnode.dev/valid" /></entry>
          <entry><title>Bad date</title><published>never</published><link href="https://rodri-oliveira-dev.hashnode.dev/bad" /></entry>
          <entry><title>Bad host</title><published>2026-10-26T10:00:00Z</published><link href="https://example.com/external" /></entry>
        </feed>"""
        articles = sync.parse_feed(atom)
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["title"], "Valid")

    def test_rejects_empty_invalid_and_unsupported_feeds(self):
        for payload in (b"<rss><channel /></rss>", b"not xml", b"<other />"):
            with self.subTest(payload=payload), self.assertRaises(SystemExit):
                sync.parse_feed(payload)

    def test_fetch_failure_does_not_replace_existing_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            catalog.write_text('[{"title":"preservado"}]\n', encoding="utf-8")
            with patch.object(sync, "DATA_PATH", catalog), patch.object(sync, "fetch_feed", side_effect=SystemExit("temporary failure")):
                with self.assertRaises(SystemExit):
                    sync.main()
            self.assertEqual(catalog.read_text(encoding="utf-8"), '[{"title":"preservado"}]\n')


if __name__ == "__main__":
    unittest.main()
