"""Offline fixtures and concurrency contracts for the consolidated RSS batch."""
import http.client
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import importlib.util

SCRIPT = Path(__file__).with_name("sync-rss-articles.py")
spec = importlib.util.spec_from_file_location("rss_sync", SCRIPT)
rss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rss)


def article(slug, language="en", title=None):
    return {"url": f"https://dev.to/rodri-oliveira-dev/{slug}",
            "title": title or slug, "publishedAt": "2026-12-08T10:00:00Z", "language": language}


def key(row):
    return row["url"]


class BatchTests(unittest.TestCase):
    def test_both_sources_and_partial_failure(self):
        for failed in (None, "devto", "hashnode"):
            with self.subTest(failed=failed):
                adapters = {source: Mock(return_value=[article(source)]) for source in rss.SOURCES}
                if failed:
                    adapters[failed].side_effect = SystemExit("invalid or empty feed")
                result = rss.collect_sources(adapters)
                for source, adapter in adapters.items():
                    adapter.assert_called_once()
                    self.assertEqual(result[source]["status"], "failed" if source == failed else "ok")

    def test_truncated_transport_isolated_in_either_source(self):
        for failed in rss.SOURCES:
            with self.subTest(failed=failed):
                adapters = {source: Mock(return_value=[article(source)]) for source in rss.SOURCES}
                adapters[failed].side_effect = http.client.IncompleteRead(b"partial", 100)
                result = rss.collect_sources(adapters)
                self.assertEqual(result[failed], {"status": "failed", "articles": []})
                for source, adapter in adapters.items():
                    adapter.assert_called_once()
                    if source != failed:
                        self.assertEqual(result[source], {"status": "ok", "articles": [article(source)]})
        with self.assertRaisesRegex(RuntimeError, "Both RSS"):
            rss.collect_sources({source: Mock(side_effect=http.client.IncompleteRead(b"", 1))
                                 for source in rss.SOURCES})

    def test_double_failure_and_unexpected_error(self):
        adapters = {"devto": Mock(side_effect=TimeoutError), "hashnode": Mock(side_effect=SystemExit)}
        with self.assertRaisesRegex(RuntimeError, "Both RSS"):
            rss.collect_sources(adapters)
        for adapter in adapters.values():
            adapter.assert_called_once()
        with self.assertRaises(TypeError):
            rss.collect_sources({"devto": Mock(side_effect=TypeError), "hashnode": Mock()})

    def test_no_change_duplicate_and_retry(self):
        old = [article("old")]
        self.assertEqual(rss.rebase_catalog(old, old, old, key), old)
        first = rss.rebase_catalog(old, old, [article("new")], key)
        self.assertEqual(rss.rebase_catalog(old, first, [article("new")], key), first)

    def test_history_and_concurrent_main_changes_preserved(self):
        old = [article("old")]
        current = [article("old", title="curated"), article("concurrent")]
        result = rss.rebase_catalog(old, current, [article("new")], key)
        self.assertEqual({row["title"] for row in result}, {"curated", "concurrent", "new"})
        with self.assertRaisesRegex(RuntimeError, "Concurrent change"):
            rss.rebase_catalog(old, current, [article("old", title="feed update")], key)

    def test_unknown_language_and_invalid_rows(self):
        old = [article("old")]
        result = rss.rebase_catalog(old, old, [article("new", "und")], key)
        self.assertEqual({row["language"] for row in result}, {"und", "en"})
        for incoming in ([], [article("x"), article("x")], [{"url": "bad"}],
                         [article("x", "invalid")]):
            with self.subTest(incoming=incoming), self.assertRaises(ValueError):
                rss.rebase_catalog(old, old, incoming, key)

    def test_real_rss_parsers_and_dev_api_metadata(self):
        adapters = rss.modules()
        for source, module in adapters.items():
            url = ("https://dev.to/rodri-oliveira-dev/post" if source == "devto"
                   else "https://rodri-oliveira-dev.hashnode.dev/post")
            payload = (f'<rss><channel><item><title>Post</title><link>{url}</link>'
                       '<pubDate>Tue, 08 Dec 2026 10:00:00 GMT</pubDate></item>'
                       '<item><title>Invalid</title><link>https://example.org/x</link>'
                       '<pubDate>bad</pubDate></item></channel></rss>').encode()
            with self.subTest(source=source), patch.object(module, "fetch_feed", return_value=payload):
                if source == "devto":
                    with patch.object(module, "fetch_api", return_value=[{
                        "url": url, "title": "Post", "publishedAt": "2026-12-08T10:00:00Z", "language": "en"
                    }]) as api:
                        rows = rss.fetch_source(source, module)
                        api.assert_called_once()
                        self.assertEqual(rows[0]["language"], "en")
                else:
                    rows = rss.fetch_source(source, module)
                    self.assertEqual(rows[0].get("language", "und"), "und")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["url"], url)

    def test_empty_and_invalid_feed_degrade(self):
        for source, module in rss.modules().items():
            for payload in (b"<rss><channel/></rss>", b"<broken"):
                with self.subTest(source=source, payload=payload), patch.object(module, "fetch_feed", return_value=payload):
                    with self.assertRaises(SystemExit):
                        rss.fetch_source(source, module)

    def test_collect_records_partial_transport_failure_and_manifest(self):
        for failed in rss.SOURCES:
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as tmp:
                batch = Path(tmp) / "batch.json"
                output = Path(tmp) / "outputs"
                adapters = {source: Mock(normalize_url=lambda url: url) for source in rss.SOURCES}
                def fetch(source, module):
                    if source == failed:
                        raise http.client.IncompleteRead(b"partial", 100)
                    return [article("new")]
                with patch.object(rss, "modules", return_value=adapters), patch.object(
                        rss, "git", return_value="a" * 40), patch.object(rss, "at_revision", return_value=[article("old")]), patch.object(
                        rss, "fetch_source", side_effect=fetch), patch.dict(rss.os.environ, {
                            "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": ""}):
                    rss.collect(batch)
                manifest = json.loads(batch.read_text())
                self.assertEqual(manifest["base"], "a" * 40)
                self.assertEqual(manifest["sources"][failed], {"status": "failed", "articles": []})
                healthy = next(source for source in rss.SOURCES if source != failed)
                self.assertEqual(manifest["sources"][healthy]["articles"], [article("new")])
                self.assertEqual(output.read_text(), "status=degraded\nchanged=true\n")

    def test_batch_rebase_selects_only_healthy_changed_sources(self):
        for changed in ((), ("devto",), ("hashnode",), ("devto", "hashnode")):
            for partial in (False, True):
                if partial and "hashnode" in changed:
                    continue
                with self.subTest(changed=changed, partial=partial), tempfile.TemporaryDirectory() as tmp:
                    batch_path = Path(tmp) / "batch.json"
                    adapters = {source: Mock(normalize_url=lambda url: url) for source in rss.SOURCES}
                    previous = [article("old")]
                    results = {source: {"status": "ok", "articles": [article("new")] if source in changed else previous}
                               for source in rss.SOURCES}
                    if partial:
                        results["hashnode"] = {"status": "failed", "articles": []}
                    batch_path.write_text(json.dumps({"version": 1, "base": "a" * 40, "sources": results}))
                    # Exercise application and rendering orchestration without a live repository.
                    with patch.object(rss, "modules", return_value=adapters), patch.object(rss, "at_revision", return_value=previous), \
                            patch.object(rss.subprocess, "run"), patch.object(rss, "sibling") as renderer, \
                            patch.object(rss, "git", return_value="") as git, \
                            patch.object(rss.Path, "read_text", autospec=True, side_effect=lambda p, **kw: json.dumps({"version": 1, "base": "a" * 40, "sources": results}) if p == batch_path else ""), \
                            patch.object(rss, "report"):
                        rss.apply(batch_path)
                        for source, module in adapters.items():
                            self.assertEqual(module.write_catalog.call_count, int(source in changed))
                        if changed:
                            renderer.return_value.main.assert_called_once_with("rss", changed)
                            git.return_value = "en/index.html"
                            with self.assertRaisesRegex(RuntimeError, "outside its editorial scope"):
                                rss.apply(batch_path)
                        else:
                            renderer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
