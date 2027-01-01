"""Offline fixtures for catalog reconciliation and fail-closed preparation."""

from copy import deepcopy
import importlib.util
from html.parser import HTMLParser
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import book_downloads as downloads
from book_catalog import BOOK_ID, LEGACY_SNAPSHOT, ROADMAP_PATH, blob_url, asset_url, load_snapshot, release_url, validate_snapshot
from book_release_notes import MAX_NOTES_BYTES, extract_notes, render_notes


spec = importlib.util.spec_from_file_location("sync_book", Path(__file__).with_name("sync-book.py"))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
feed_spec = importlib.util.spec_from_file_location("book_feed", Path(__file__).with_name("generate-book-feed.py"))
feed = importlib.util.module_from_spec(feed_spec)
feed_spec.loader.exec_module(feed)
render_spec = importlib.util.spec_from_file_location("render_book", Path(__file__).with_name("render-book.py"))
render = importlib.util.module_from_spec(render_spec)
render_spec.loader.exec_module(render)
pr_spec = importlib.util.spec_from_file_location("book_pr", Path(__file__).with_name("book-sync-pr.py"))
proposal = importlib.util.module_from_spec(pr_spec)
pr_spec.loader.exec_module(proposal)
BEFORE = "1" * 40
AFTER = "2" * 40
OLD_EDITION = "3" * 40
NEW_EDITION = "4" * 40
AREA = "linguagem-e-runtime"
INDEX = "docs/indice.md"
AREA_INDEX = f"docs/{AREA}/indice.md"
NOTES = "- **Capítulo revisado** sobre `async`.\n- Consulte o [índice](https://github.com/rodri-oliveira-dev/engenharia-dotnet)."


def release_body(notes):
    return f"## Novidades desta edição\n\n{notes}\n\n## Informações da edição\n\nProcedência técnica."


def chapter_file(cid):
    return f"docs/{AREA}/{cid.lower()}-fundamentos.md"


def release(sha, day):
    tag = "livro-" + sha
    names = [f"{BOOK_ID}.pdf", f"{BOOK_ID}.epub", f"{BOOK_ID}.pdf.sigstore.json",
             f"{BOOK_ID}.epub.sigstore.json", "SHA256SUMS"]
    return dict(tag_name=tag, published_at=f"{day}T12:30:00Z", draft=False, prerelease=False,
                assets=[dict(name=name, browser_download_url=asset_url(tag, name), size=420,
                             digest="sha256:" + "a" * 64, state="uploaded",
                             id=int(sha[0], 16) * 10 + index, download_count=count)
                        for index, (name, count) in enumerate(zip(names, (1200, 34, 750, 840, 950), strict=True))])


class BookSource:
    def __init__(self, ids=("C01",), revised=False):
        self.ids = ids
        self.revised = revised
        self.releases = [release(OLD_EDITION, "2026-11-26")]
        self.verified = []

    def head(self):
        return AFTER

    def ancestor(self, older, newer):
        return True

    def tree(self, commit):
        ids = self.ids if commit == AFTER else ("C01",)
        tree = {name: "b" * 40 for name in (INDEX, AREA_INDEX, "docs/roadmap-de-estudos.md", "LICENSE-CODE")}
        tree.update({chapter_file(cid): ("d" if self.revised and commit == AFTER else "c") * 40 for cid in ids})
        return tree

    def markdown(self, commit, path):
        if path == INDEX:
            return f"1. [Linguagem e runtime]({AREA}/indice.md)\n" + "\n".join(
                f"- [{cid} — Fundamentos {cid}]({chapter_file(cid).removeprefix('docs/')})" for cid in self.ids
            )
        if path == AREA_INDEX:
            return "\n".join(f"- **{cid} · Fundamental · Publicado:**\n  [Fundamentos {cid}]({Path(chapter_file(cid)).name})"
                             for cid in self.ids)
        if path == ROADMAP_PATH:
            links = " ".join(f"[{cid}]({chapter_file(cid).removeprefix('docs/')})" for cid in self.ids)
            return f"## Sequência de leitura\n\n### 1. Fundamentos\n\n{links}\n\n## Acompanhamento\n"
        cid = Path(path).name[:3].upper()
        day = "2026-12-26" if self.revised and commit == AFTER else "2026-11-26"
        return f"# {cid} — Fundamentos {cid}\n\n> **Última revisão:** {day}\n"

    def tags(self):
        return iter(self.releases)

    def tag_commit(self, tag):
        return tag[6:]

    def verify(self, edition, assets):
        self.verified.append(edition["tag"])


class BookCatalogTests(unittest.TestCase):
    def setUp(self):
        official = load_snapshot()
        fixture = deepcopy(official)
        fixture["licenses"]["code"] = blob_url(BEFORE, "LICENSE-CODE")
        fixture["catalog"] = dict(sourceCommit=BEFORE, indexPath=INDEX, areas=[
            dict(id=AREA, title="Linguagem e runtime", path=AREA_INDEX, chapterIds=["C01"]),
        ], studyPaths=[dict(id="roadmap-1", title="Fundamentos", chapterIds=["C01"])])
        fixture["chapters"] = [dict(id="C01", areaId=AREA, title="Fundamentos C01", path=chapter_file("C01"),
                                    revisionCommit=BEFORE, status="published", publishedOn=None, revisedOn=None, withdrawnOn=None)]
        edition, _ = sync.edition_from_release(BookSource(), release(OLD_EDITION, "2026-11-26"), BEFORE)
        edition["notesMarkdown"] = None
        fixture["editions"] = [edition]
        fixture["referenceEditionTag"] = edition["tag"]
        fixture["events"] = [sync.event("edition-published", edition["tag"], OLD_EDITION,
                                       "releases/tag/" + edition["tag"], "2026-11-26", edition["publishedAt"])]
        self.approved = validate_snapshot(fixture)

    def test_same_editorial_bytes_keep_the_old_pin_and_produce_no_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "snapshot.json"
            source = BookSource()
            self.assertIn("No editorial changes", sync.prepare(self.approved, source, output))
            self.assertEqual(source.verified, [self.approved["referenceEditionTag"]])
            self.assertFalse(output.exists())

    def test_download_counters_share_one_inventory_and_skip_book_downloads_for_metrics_only(self):
        source = BookSource()
        source.tags = Mock(wraps=source.tags)
        first = "2026-12-30T12:00:00Z"
        next_day = "2026-12-31T12:00:00Z"
        with tempfile.TemporaryDirectory() as directory:
            editorial = Path(directory) / "editorial.json"
            metric = Path(directory) / downloads.SNAPSHOT
            sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=first)
            approved = downloads.load_snapshot(Path(directory))
            self.assertEqual((approved["pdf"], approved["epub"], approved["total"]), (1200, 34, 1234))
            self.assertFalse(editorial.exists())
            self.assertEqual(source.verified, [])
            source.tags.assert_called_once()
            metric.unlink()
            sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=next_day,
                         previous_downloads=approved)
            self.assertFalse(metric.exists())
            source.releases[0]["assets"][0]["download_count"] = True
            with patch("builtins.print") as diagnostic:
                sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=next_day,
                             previous_downloads=approved)
                diagnostic.assert_called_once()
            self.assertFalse(metric.exists())
            source.tags.side_effect = ValueError("Book source returned HTTP 429")
            with self.assertRaisesRegex(ValueError, "HTTP 429"):
                sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=next_day,
                             previous_downloads=approved)
            self.assertFalse(metric.exists())
            self.assertFalse(editorial.exists())
            source.tags.side_effect = None
            source.releases[0]["assets"][0]["download_count"] = 1201
            source.releases[0]["body"] = release_body(NOTES)
            sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=next_day,
                         previous_downloads=approved)
            self.assertTrue(editorial.exists())
            self.assertEqual(downloads.load_snapshot(Path(directory))["total"], 1235)
            self.assertEqual(source.verified, [self.approved["referenceEditionTag"]])

    def test_download_inventory_rejects_incomplete_data_and_confirms_reductions(self):
        source = BookSource()
        first = "2026-12-30T12:00:00Z"
        next_day = "2026-12-31T12:00:00Z"
        edition = source.releases[0]
        ignored = [{**edition, "draft": True}, {**edition, "prerelease": True}, {**edition, "tag_name": "v1"}]
        previous = downloads.collect(None, self.approved, [edition, *ignored], first)
        for invalid in ([], [edition, edition], [{**edition, "assets": edition["assets"][1:]}]):
            with self.subTest(invalid=invalid[:1]), self.assertRaises(ValueError):
                downloads.collect(previous, self.approved, invalid, next_day)
        pdf, epub = edition["assets"][:2]
        pdf["download_count"] = -1
        with self.assertRaises(ValueError):
            downloads.collect(previous, self.approved, [edition], next_day)
        pdf["download_count"] = 0
        with self.assertRaisesRegex(ValueError, "same asset"):
            downloads.collect(previous, self.approved, [edition], next_day)
        pdf["id"] = epub["id"]
        epub["id"] = 90
        with self.assertRaisesRegex(ValueError, "changed position"):
            downloads.collect(previous, self.approved, [edition], next_day)
        epub["id"] = pdf["id"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            downloads.collect(previous, self.approved, [edition], next_day)
        pdf["id"] = 99
        replacement = downloads.collect(previous, self.approved, [edition], next_day)
        self.assertEqual((replacement["pdf"], replacement["total"]), (0, 34))
        changed = deepcopy(self.approved)
        changed["editions"][0]["status"] = "withdrawn"
        self.assertEqual(downloads.collect(previous, changed, [], next_day)["total"], 0)
        self.assertIsNone(downloads.collect(None, changed, [], next_day))
        with self.assertRaises(ValueError):
            downloads.validate({**replacement, "total": 35})

    def test_equal_count_replacement_preserves_the_new_id_for_the_next_observation(self):
        source = BookSource()
        first = "2026-12-29T12:00:00Z"
        next_day = "2026-12-30T12:00:00Z"
        previous = downloads.collect(None, self.approved, source.releases, first)
        pdf = source.releases[0]["assets"][0]
        pdf["id"] = 100
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            editorial = root / "editorial.json"
            metric = root / downloads.SNAPSHOT
            sync.prepare(self.approved, source, editorial, downloads_output=metric, observed_at=next_day,
                         previous_downloads=previous)
            self.assertFalse(editorial.exists())
            replacement = downloads.load_snapshot(root)
            self.assertEqual(replacement["total"], previous["total"])
            self.assertEqual(replacement["editions"][source.releases[0]["tag_name"]]["pdf"]["id"], 100)
            self.assertEqual(replacement["observedAt"], next_day)
            for lang in render.ROUTES:
                self.assertEqual(render.render(self.approved, lang, replacement),
                                 render.render(self.approved, lang, previous))
            metric.unlink()
            pdf["download_count"] -= 1
            with self.assertRaisesRegex(ValueError, "same asset"):
                downloads.collect(replacement, self.approved, source.releases, "2026-12-31T12:00:00Z")
            with patch("builtins.print") as diagnostic:
                sync.prepare(self.approved, source, editorial, downloads_output=metric,
                             previous_downloads=replacement, observed_at="2026-12-31T12:00:00Z")
            diagnostic.assert_called_once()
            self.assertFalse(metric.exists())

    def test_release_list_paginates_filters_and_rejects_repeated_pages(self):
        source = sync.GitHubSource()
        official = release(OLD_EDITION, "2026-11-26")
        draft = {**release(NEW_EDITION, "2026-12-26"), "draft": True}
        full = [{**draft, "tag_name": f"build-{index}"} for index in range(99)] + [draft]
        source.json = Mock(side_effect=[full, [official]])
        self.assertEqual(list(source.tags()), [official])
        self.assertEqual([item.args[0] for item in source.json.call_args_list],
                         ["/releases?per_page=100&page=1", "/releases?per_page=100&page=2"])
        source.json.side_effect = [full, full]
        with self.assertRaisesRegex(ValueError, "repeated"):
            list(source.tags())

    def test_download_totals_include_previous_official_editions(self):
        source = BookSource()
        source.releases.append(release(NEW_EDITION, "2026-12-26"))
        catalog, _ = sync.reconcile(self.approved, source)
        source.releases[0]["assets"].append({"name": "examples.zip", "id": 100, "download_count": 4000})
        snapshot = downloads.collect(None, catalog, reversed(source.releases), "2026-12-31T12:00:00Z")
        self.assertEqual((snapshot["pdf"], snapshot["epub"], snapshot["total"]), (2400, 68, 2468))
        self.assertEqual(list(snapshot["editions"]), sorted(row["tag"] for row in catalog["editions"]))

    def test_download_total_is_localized_between_edition_and_cards_without_editorial_changes(self):
        metric = downloads.collect(None, self.approved, BookSource().releases, "2026-12-31T12:00:00Z")
        for lang, number in (("pt-BR", "1.234"), ("en", "1,234"), ("es-419", "1,234")):
            with self.subTest(lang=lang):
                page = render.render(self.approved, lang, metric)
                row = render.download_total(metric, render.COPY[lang], lang)
                self.assertIn(f"<strong>{number}</strong> {render.COPY[lang]['downloads_total']}", row)
                self.assertLess(page.index('class="book-edition"'), page.index(row))
                self.assertLess(page.index(row), page.index('class="book-downloads"'))
                self.assertLess(page.index('class="book-downloads"'), page.index('class="book-disclosure book-webmcp"'))
                self.assertEqual(page.replace(row, ""), render.render(self.approved, lang))
                for count, label in ((0, "downloads_total"), (1, "one_download")):
                    self.assertIn(f"<strong>{count}</strong> {render.COPY[lang][label]}",
                                  render.render(self.approved, lang, {"total": count}))

    def test_public_study_paths_follow_the_verified_catalog(self):
        source = BookSource(("C01", "C02"))
        result, _ = sync.reconcile(self.approved, source)
        self.assertEqual(result["catalog"]["studyPaths"][0]["chapterIds"], ["C01", "C02"])
        before = deepcopy(self.approved)
        original = source.markdown
        source.markdown = lambda commit, path: (original(commit, path).replace("c02-fundamentos", "c02-draft")
                                                if path == ROADMAP_PATH else original(commit, path))
        with self.assertRaisesRegex(ValueError, "disagrees"):
            sync.reconcile(self.approved, source)
        self.assertEqual(self.approved, before)

    def test_new_chapter_neither_changes_edition_nor_fabricates_dates(self):
        source = BookSource(("C01", "C02"))
        result, _ = sync.reconcile(self.approved, source)
        self.assertEqual(result["referenceEditionTag"], self.approved["referenceEditionTag"])
        self.assertEqual(result["catalog"]["sourceCommit"], AFTER)
        self.assertEqual(result["chapters"][1]["publishedOn"], None)
        self.assertEqual(result["events"][-1]["kind"], "chapter-published")
        self.assertEqual(result["events"][-1]["sourcePath"], chapter_file("C02"))
        for language in render.ROUTES:
            html = render.render(result, language)
            recent = html.split('id="recent"', 1)[1].split("</section>", 1)[0]
            self.assertIn(blob_url(AFTER, chapter_file("C02")), recent)
            self.assertNotIn("<time", recent)
            self.assertNotIn("<h3>", recent)
            self.assertLess(html.index('id="recent"'), html.index('id="chapters"'))
        self.assertEqual(sync.reconcile(result, source)[0], result)

    def test_revision_keeps_chapter_identity_and_publication_date(self):
        result, _ = sync.reconcile(self.approved, BookSource(revised=True))
        self.assertEqual(result["chapters"][0]["id"], "C01")
        self.assertEqual(result["chapters"][0]["publishedOn"], None)
        self.assertEqual(result["chapters"][0]["revisedOn"], "2026-12-26")
        self.assertEqual(result["events"][0]["kind"], "chapter-revised")

    def test_highlight_links_to_current_chapter_and_history_links_to_event_evidence(self):
        result, _ = sync.reconcile(self.approved, BookSource(("C01", "C02")))
        published = sync.event("chapter-published", "C02", BEFORE, chapter_file("C02"))
        result["events"][-1] = published
        for language in render.ROUTES:
            copy = render.COPY[language]
            recent = render.recent_markup(result, language, copy)
            history = render.history_markup(result, language, copy)
            self.assertIn(blob_url(AFTER, chapter_file("C02")), recent)
            self.assertIn(blob_url(BEFORE, chapter_file("C02")), history)
            self.assertNotIn(blob_url(AFTER, chapter_file("C02")), history)

    def test_editorial_ux_keeps_generated_navigation_and_download_contracts(self):
        snapshot = load_snapshot()
        documents = []

        class StartTags(HTMLParser):
            def handle_starttag(self, tag, attributes):
                documents.append((tag, dict(attributes)))

        for language in render.ROUTES:
            with self.subTest(language=language):
                documents.clear()
                page = render.render(snapshot, language)
                StartTags().feed(page)
                self.assertEqual(page.count('data-book-download'), 2)
                self.assertIn('class="book-subtitle"', page)
                self.assertIn('data-rss-feed', page)
                self.assertIn('data-rss-fallback', page)
                self.assertNotIn('/assets/profile/rodrigo-about.webp', page)
                self.assertNotIn('id="author"', page)
                self.assertNotIn('href="#author"', page)
                self.assertIn('id="license" aria-labelledby="book-license-title"', page)
                self.assertIn('>CC BY-NC 4.0</a>', page)
                self.assertIn('>MIT</a>', page)
                areas = [attrs for tag, attrs in documents if tag == "details" and attrs.get("class") == "book-area"]
                self.assertEqual(len(areas), len(snapshot["catalog"]["areas"]))
                self.assertFalse(any("open" in attrs for tag, attrs in documents if tag == "details"))
                self.assertRegex(page, r'</ul>\s*<details class="book-disclosure book-webmcp">\s*<summary')
                disclosure = page.split('<details class="book-disclosure book-webmcp">', 1)[1].split("</details>", 1)[0]
                self.assertEqual(disclosure.count("<li>"), 5)
                self.assertIn('aria-labelledby="book-webmcp-title"', disclosure)
                self.assertIn('aria-describedby="book-webmcp-subtitle"', disclosure)
                self.assertIn('aria-hidden="true" focusable="false"', disclosure)
                self.assertIn(f'href="/docs/webmcp.{language}.md"', disclosure)
                self.assertTrue((render.ROOT / "docs" / f"webmcp.{language}.md").is_file())
                self.assertEqual(page.count("book-badge-current"), 2)
                self.assertEqual(page.count('data-book-connection'), 1)
                self.assertIn('<noscript>', page)
                self.assertTrue(all(f'id="{event["eventId"]}"' in page for event in snapshot["events"]))
                self.assertLess(page.index('class="container book-nav"'), page.index('id="recent"'))
                if 'id="edition-changes"' in page:
                    self.assertLess(page.index('id="history"'), page.index('id="edition-changes"'))
                    self.assertLess(page.index('id="edition-changes"'), page.index('class="book-history-actions book-rss"'))
                for tag, attrs in documents:
                    if tag != "a":
                        continue
                    parts = urlsplit(attrs["href"])
                    if parts.hostname != "github.com" or "/releases/download/" in parts.path:
                        self.assertNotIn("target", attrs)
                    else:
                        self.assertEqual(attrs.get("target"), "_blank")
                        self.assertEqual(attrs.get("rel"), "noopener noreferrer")
                        self.assertEqual(attrs.get("aria-describedby"), "book-new-context")

    def test_undated_chapters_do_not_acquire_the_edition_date(self):
        source = BookSource(("C01", "C02", "C03"))
        source.releases.append({**release(NEW_EDITION, "2026-12-28"), "body": release_body(NOTES)})
        snapshot, _ = sync.reconcile(self.approved, source)
        published = next(event for event in snapshot["events"] if event["subjectId"] == "C02")
        next(event for event in snapshot["events"] if event["subjectId"] == "C03")["occurredOn"] = "2026-12-18"
        snapshot["events"] = sync.sort_events(snapshot["events"])
        for language in render.ROUTES:
            with self.subTest(language=language):
                copy = render.COPY[language]
                recent = render.recent_markup(snapshot, language, copy)
                self.assertEqual(recent.count('class="book-recent"'), 2)
                self.assertEqual(recent.count("<time "), 1)
                self.assertNotIn("<h3>", recent)
                history = render.history_markup(snapshot, language, copy)
                undated = history.split(f'id="{published["eventId"]}"', 1)[1].split("</li>", 1)[0]
                self.assertNotIn("<time ", undated)
                self.assertIn(copy["undated_event"], undated)
                self.assertLess(history.index('datetime="2026-12-28"'), history.index('datetime="2026-12-18"'))
                self.assertLess(history.index('datetime="2026-12-18"'), history.index('datetime="2026-11-26"'))

    def test_changed_chapter_without_new_revision_date_has_undated_history(self):
        class ChangedSource(BookSource):
            def markdown(self, commit, path):
                if path == chapter_file("C01") and commit == AFTER:
                    return super().markdown(BEFORE, path) + "\n## Exemplo\n\nTexto atualizado.\n"
                return super().markdown(commit, path)

        result, _ = sync.reconcile(self.approved, ChangedSource(revised=True))
        self.assertEqual(result["events"][-1]["kind"], "chapter-revised")
        self.assertIsNone(result["events"][-1]["occurredOn"])
        self.assertIsNone(result["chapters"][0]["revisedOn"])
        self.assertNotIn(chapter_file("C01"), render.recent_markup(result, "pt-BR", render.COPY["pt-BR"]))

    def test_revised_date_never_moves_back_after_an_upstream_correction(self):
        days = {BEFORE: "2026-11-26", "5" * 40: "2026-12-26",
                "6" * 40: "2026-12-24", "7" * 40: "2026-12-25"}

        class CorrectionSource(BookSource):
            def head(self):
                return self.current

            def tree(self, commit):
                return super().tree(AFTER) | {chapter_file("C01"): commit}

            def markdown(self, commit, path):
                if path == chapter_file("C01"):
                    return f"# C01 — Fundamentos C01\n\n> **Última revisão:** {days[commit]}\n"
                return super().markdown(commit, path)

        source = CorrectionSource()
        snapshot = self.approved
        for commit in tuple(days)[1:]:
            source.current = commit
            snapshot, _ = sync.reconcile(snapshot, source)
            self.assertEqual(snapshot["chapters"][0]["revisedOn"], "2026-12-26")
            self.assertEqual([item["occurredOn"] for item in snapshot["events"]
                              if item["kind"] == "chapter-revised"], ["2026-12-26"])

    def test_new_edition_requires_attestation_and_keeps_chapter_pin(self):
        source = BookSource()
        source.releases.append({**release(NEW_EDITION, "2026-12-26"), "body": release_body(NOTES)})
        result, _ = sync.reconcile(self.approved, source)
        self.assertEqual(result["catalog"], self.approved["catalog"])
        self.assertEqual(source.verified, ["livro-" + NEW_EDITION])
        self.assertEqual(result["referenceEditionTag"], "livro-" + NEW_EDITION)
        self.assertEqual(result["events"][0]["occurredAt"], "2026-12-26T12:30:00Z")
        self.assertEqual(result["editions"][0]["notesMarkdown"], NOTES)

    def test_legacy_snapshot_migration_preserves_edition_identity_and_the_noop(self):
        legacy = deepcopy(self.approved)
        legacy["schemaVersion"] = 1
        del legacy["editions"][0]["notesMarkdown"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / LEGACY_SNAPSHOT
            path.parent.mkdir(parents=True)
            path.write_bytes(sync.serialized(legacy))
            self.assertEqual(load_snapshot(root), self.approved)
            self.assertEqual(load_snapshot(root), load_snapshot(root))
            output = root / "candidate.json"
            self.assertIn("No editorial changes", sync.prepare(legacy, BookSource(), output))
            self.assertFalse(output.exists())

    def test_legacy_and_empty_release_sections_do_not_change_published_artifacts(self):
        source = BookSource()
        for body in (None, "Somente a procedência técnica.", release_body(" \t\n")):
            with self.subTest(body=body):
                source.releases[0]["body"] = body
                snapshot, _ = sync.reconcile(self.approved, source)
                self.assertEqual(snapshot, self.approved)
                for language in render.ROUTES:
                    page = render.render(snapshot, language)
                    self.assertNotIn('id="edition-changes"', page)
                    self.assertIn(release_url(snapshot["referenceEditionTag"]), page)
                    self.assertIn('class="book-history-list"', page)
                    self.assertIn(render.COPY[language]["release_notes"] + "</a>", page)
                self.assertIsNone(ET.fromstring(feed.build_feed(snapshot)).find("./channel/item/description"))

    def test_existing_release_notes_update_html_and_rss_without_new_event(self):
        source = BookSource()
        source.releases[0]["body"] = release_body(NOTES)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.json"
            self.assertIn("Candidate prepared", sync.prepare(self.approved, source, path))
            result = validate_snapshot(json.loads(path.read_bytes()))
            self.assertEqual(source.verified, [result["referenceEditionTag"]])
            self.assertEqual(result["editions"][0], {**self.approved["editions"][0], "notesMarkdown": NOTES})
            self.assertEqual(result["events"], self.approved["events"])
            self.assertEqual(result["referenceEditionTag"], self.approved["referenceEditionTag"])
            self.assertEqual(result["catalog"], self.approved["catalog"])
            source.releases[0]["body"] = release_body(NOTES.replace("- ", "* ").replace("\n", "\r\n"))
            source.releases[0]["body"] += "\nTexto técnico atualizado."
            unchanged = path.with_name("unchanged.json")
            self.assertIn("No editorial changes", sync.prepare(result, source, unchanged))
            self.assertFalse(unchanged.exists())

        tag = result["referenceEditionTag"]
        for language in render.ROUTES:
            with self.subTest(language=language):
                copy = render.COPY[language]
                page = render.render(result, language)
                self.assertLess(page.index('data-book-download'), page.index('id="edition-changes"'))
                self.assertIn(f'<summary id="edition-changes-title">{copy["edition_changes"]}</summary>', page)
                self.assertIn('<div class="book-release-notes" lang="pt-BR">' +
                              render_notes(NOTES, link_attributes=render.github_navigation), page)
                if language != "pt-BR":
                    self.assertIn(copy["notes_language"], page)
                self.assertNotIn('href="#edition-changes"', page)
                self.assertIn(render.book_link(release_url(tag), copy["release_notes"]), page)
                self.assertEqual(page.count("Capítulo revisado</strong>"), 1)
                self.assertNotIn("Procedência técnica.", page)

        old_item = ET.fromstring(feed.build_feed(self.approved)).find("./channel/item")
        items = ET.fromstring(feed.build_feed(result)).findall("./channel/item")
        self.assertEqual(len(items), 1)
        for field in ("guid", "pubDate", "link"):
            self.assertEqual(items[0].findtext(field), old_item.findtext(field))
        description = items[0].findtext("description")
        self.assertTrue(description.startswith(render_notes(NOTES)))
        self.assertIn(release_url(tag), description)
        self.assertNotIn("Procedência técnica.", description)

        source.releases[0]["body"] = release_body("")
        self.assertEqual(sync.reconcile(result, source)[0], self.approved)

    def test_display_repair_preserves_valid_markdown_and_limits(self):
        first = "Revisão das abordagens de concorrência, cancelamento e tratamento de falhas."
        second = "Aprimoramento dos exemplos de consultas com Entity Framework Core e PostgreSQL."
        merged = f"{first} - {second}"
        copy = render.COPY["pt-BR"]

        def display(markdown):
            return render.edition_notes({"notesMarkdown": markdown}, copy)

        self.assertIn(f"<li>{first}</li><li>{second}</li>", display(f"- {merged}"))
        for markdown in (f"- **{merged}**", f"- `{merged}`", merged, "\n".join([f"- {merged}"] + ["- Texto"] * 79)):
            with self.subTest(markdown=markdown[:60]):
                self.assertIn(render_notes(markdown), display(markdown))

    def test_notes_for_an_older_edition_are_verified_and_render_in_the_history(self):
        source = BookSource()
        source.releases.append(release(NEW_EDITION, "2026-12-26"))
        approved, _ = sync.reconcile(self.approved, source)
        source.verified.clear()
        source.releases[0]["body"] = release_body(NOTES)
        result, _ = sync.reconcile(approved, source)
        self.assertCountEqual(source.verified, ["livro-" + OLD_EDITION, "livro-" + NEW_EDITION])
        self.assertEqual(result["events"], approved["events"])
        html = render.render(result, "pt-BR")
        self.assertNotIn('id="edition-changes"', html)
        self.assertIn('<details class="book-disclosure"><summary>O que mudou nesta edição</summary>', html)
        items = ET.fromstring(feed.build_feed(result)).findall("./channel/item")
        self.assertIsNone(items[0].find("description"))
        self.assertIn(NOTES.split("**")[1], items[1].findtext("description"))

    def test_invalid_notes_leave_the_approved_snapshot_and_candidate_untouched(self):
        for notes in ("<script>texto</script>", "![figura](https://example.org/a.png)", "[link](javascript:texto)",
                      "[link](https://user@example.org)", "[link](https://example.org/%0a)", "[link](/docs/)",
                      "[sem destino](", "- <iframe>", "&lt;script&gt;", "texto\u202e", "a" * (MAX_NOTES_BYTES + 1)):
            with self.subTest(notes=notes[:70]), tempfile.TemporaryDirectory() as directory:
                source = BookSource()
                source.releases[0]["body"] = release_body(notes)
                path = Path(directory) / "candidate.json"
                before = deepcopy(self.approved)
                with self.assertRaises(ValueError):
                    sync.prepare(self.approved, source, path)
                self.assertFalse(path.exists())
                self.assertEqual(self.approved, before)
                before["editions"][0]["notesMarkdown"] = notes
                with self.assertRaises(ValueError):
                    validate_snapshot(before)

    def test_extraction_ignores_heading_examples_and_rejects_ambiguous_sections(self):
        example = "```markdown\n## Novidades desta edição\nExemplo no código.\n```\n\n"
        comment = "<!--\n## Novidades desta edição\nComentário.\n-->\n\n"
        html = "<pre>\n\n## Novidades desta edição\nTexto em HTML.\n</pre>\n\n"
        self.assertIsNone(extract_notes(example + comment + html))
        self.assertEqual(extract_notes(example + comment + html + release_body(NOTES)), NOTES)
        self.assertEqual(extract_notes(release_body(NOTES) + "\n# Outro título\nIgnorado."), NOTES)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            extract_notes(release_body(NOTES) + "\n" + release_body(NOTES))

    def test_edition_withdrawal_requires_review_and_keeps_tombstone(self):
        source = BookSource()
        source.releases.clear()
        with self.assertRaisesRegex(ValueError, "disappearance"):
            sync.reconcile(self.approved, source)
        result, _ = sync.reconcile(self.approved, source, edition_withdrawals={"livro-" + OLD_EDITION})
        self.assertIsNone(result["referenceEditionTag"])
        self.assertEqual(result["editions"][0]["status"], "withdrawn")
        events = {event["kind"]: event["eventId"] for event in result["events"]}
        for locale, language in enumerate(render.ROUTES):
            with self.subTest(language=language):
                history = render.history_markup(result, language, render.COPY[language])
                publication = history.split(f'id="{events["edition-published"]}"', 1)[1].split("</li>", 1)[0]
                withdrawal = history.split(f'id="{events["edition-withdrawn"]}"', 1)[1].split("</li>", 1)[0]
                self.assertIn(render.EVENT_LABELS["edition-published"][locale], publication)
                self.assertIn('<time datetime="2026-11-26">', publication)
                self.assertIn(render.EVENT_LABELS["edition-withdrawn"][locale], withdrawal)
                self.assertNotIn("<time", withdrawal)

    def test_chapter_withdrawal_requires_review_and_omits_active_link(self):
        first, _ = sync.reconcile(self.approved, BookSource(("C01", "C02")))
        with self.assertRaisesRegex(ValueError, "disappearance"):
            sync.reconcile(first, BookSource())
        result, _ = sync.reconcile(first, BookSource(), chapter_withdrawals={"C02"})
        self.assertEqual(result["catalog"]["areas"][0]["chapterIds"], ["C01"])
        self.assertEqual(result["chapters"][1]["status"], "withdrawn")

    def test_bad_asset_never_replaces_snapshot(self):
        for invalid in ("missing", "host", "digest", "tag", "date", "attestation"):
            source = BookSource()
            row = deepcopy(source.releases[0])
            row["body"] = release_body(NOTES)
            if invalid == "missing":
                row["assets"].pop()
            if invalid == "host":
                row["assets"][0]["browser_download_url"] = "https://example.org/book.pdf"
            if invalid == "digest":
                row["assets"][0]["digest"] = "sha256:" + "d" * 64
            if invalid == "tag":
                source.tag_commit = lambda _: "0" * 40
            if invalid == "date":
                row["published_at"] = "2026-12-26T12:30:00Z"
            if invalid == "attestation":
                source.verify = Mock(side_effect=ValueError("Book edition attestation verification failed"))
            source.releases[0] = row
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "candidate.json"
                before = deepcopy(self.approved)
                with self.assertRaises(ValueError):
                    sync.prepare(self.approved, source, output)
                self.assertEqual(self.approved, before)
                self.assertFalse(output.exists())

    def test_rate_limit_and_rewritten_history_are_fail_closed(self):
        source = BookSource()
        source.ancestor = lambda older, newer: False
        with self.assertRaisesRegex(ValueError, "history changed"):
            sync.reconcile(self.approved, source)
        source.ancestor = lambda older, newer: True
        source.tags = lambda: (_ for _ in ()).throw(ValueError("Book source returned HTTP 429"))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidate.json"
            before = deepcopy(self.approved)
            with self.assertRaisesRegex(ValueError, "HTTP 429"):
                sync.prepare(self.approved, source, output)
            self.assertFalse(output.exists())
            self.assertEqual(self.approved, before)

    def test_malformed_path_and_duplicate_or_unknown_fields_are_rejected(self):
        for edit in (
            lambda item: item["chapters"][0].update(path="docs/../book.md"),
            lambda item: item["catalog"]["areas"][0]["chapterIds"].append("C01"),
            lambda item: item["chapters"][0].update(extra="unsafe"),
        ):
            invalid = deepcopy(self.approved)
            edit(invalid)
            with self.assertRaises(ValueError):
                validate_snapshot(invalid)

    def test_feed_is_deterministic_and_never_assigns_a_time_to_an_undated_chapter(self):
        snapshot, _ = sync.reconcile(self.approved, BookSource(("C01", "C02")))
        snapshot["chapters"][1]["title"] = "Serviços & dados"
        data = feed.build_feed(snapshot)
        self.assertEqual(data, feed.build_feed(deepcopy(snapshot)))
        channel = ET.fromstring(data).find("channel")
        self.assertEqual(channel.findtext("language"), "pt-BR")
        first, second = channel.findall("item")
        self.assertEqual(first.findtext("pubDate"), "Thu, 26 Nov 2026 12:30:00 GMT")
        self.assertIsNone(second.find("pubDate"))
        self.assertIn("Serviços &amp; dados".encode(), data)
        self.assertNotEqual(first.findtext("guid"), second.findtext("guid"))
        for item in (first, second):
            fragment = urlsplit(item.findtext("link")).fragment
            self.assertIn(f'id="{fragment}"', render.render(snapshot, "pt-BR"))

    def test_feed_names_only_the_reference_edition_as_current_and_preserves_identity(self):
        previous = ET.fromstring(feed.build_feed(self.approved)).find("./channel/item")
        self.assertEqual(previous.findtext("title"), "Edição atual")
        source = BookSource()
        source.releases.append(release(NEW_EDITION, "2026-12-26"))
        snapshot, _ = sync.reconcile(self.approved, source)
        current, historical = ET.fromstring(feed.build_feed(snapshot)).findall("./channel/item")
        self.assertEqual(current.findtext("title"), "Edição atual")
        self.assertEqual(historical.findtext("title"), "Edição oficial · 26/11/2026")
        for field in ("guid", "link", "pubDate"):
            self.assertEqual(previous.findtext(field), historical.findtext(field))
        self.assertNotEqual(current.findtext("guid"), historical.findtext("guid"))

    def test_edition_withdrawal_preserves_published_feed_anchor_without_download(self):
        source = BookSource()
        source.releases.clear()
        snapshot, _ = sync.reconcile(self.approved, source, edition_withdrawals={"livro-" + OLD_EDITION})
        items = ET.fromstring(feed.build_feed(snapshot)).findall("./channel/item")
        html = render.render(snapshot, "pt-BR")
        self.assertNotIn("/releases/download/", html)
        self.assertNotIn("Edição atual", [item.findtext("title") for item in items])
        self.assertTrue(all(f'id="{urlsplit(item.findtext("link")).fragment}"' in html for item in items))

    def test_rolling_back_a_candidate_restores_the_approved_html_and_feed_bytes(self):
        original = sync.serialized(self.approved)
        expected = ([render.render(self.approved, language) for language in render.ROUTES],
                    feed.build_feed(self.approved))
        candidate, _ = sync.reconcile(self.approved, BookSource(("C01", "C02")))
        self.assertNotEqual(sync.serialized(candidate), original)
        restored = validate_snapshot(sync.json.loads(original))
        self.assertEqual([render.render(restored, language) for language in render.ROUTES], expected[0])
        self.assertEqual(feed.build_feed(restored), expected[1])


class BookProposalTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.closed = []
        self.calls = []
        self.remote = ""
        self.base = BEFORE
        self.matches = True
        self.repo = "example/portfolio"
        self.url = "https://github.com/example/portfolio/pull/1"
        self.addCleanup(patch.stopall)
        patch.object(proposal, "command", self.command).start()
        patch.object(proposal, "changed_paths", return_value={proposal.SNAPSHOT}).start()
        patch.object(proposal, "worker_template", return_value="worker").start()
        patch.object(proposal, "run_script").start()
        self.compare_candidates = proposal.equivalent_candidate
        patch.object(proposal, "equivalent_candidate", side_effect=lambda _: self.matches).start()

    def command(self, *args):
        self.calls.append(args)
        if args[:2] == ("git", "rev-parse"):
            return BEFORE if args[2] == "HEAD" else self.remote
        if args[:2] == ("git", "ls-remote"):
            revision = self.base if args[-1] == "refs/heads/main" else self.remote
            return f"{revision}\t{args[-1]}" if revision else ""
        if args[:2] == ("git", "rev-list"):
            return f"{self.remote} {BEFORE}"
        if args[:2] == ("git", "show") and "--format=%an <%ae>%n%s" in args:
            return "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>\n" + proposal.TITLE
        if args[:3] == ("git", "show", "-s") and "--format=%b" in args:
            return f"Book-Sync-Run: https://github.com/{self.repo}/actions/runs/1"
        if args[:3] == ("gh", "pr", "list"):
            return json.dumps(self.closed if "closed" in args else self.rows)
        if args[:3] == ("gh", "pr", "create"):
            return self.url
        return ""

    def publish(self):
        return proposal.publish(self.repo, BEFORE, f"https://github.com/{self.repo}/actions/runs/1")

    def test_new_proposal_uses_a_lease_even_when_the_branch_does_not_exist(self):
        self.assertEqual(self.publish(), self.url)
        self.assertIn(("git", "push", f"--force-with-lease={proposal.REF}:", "origin", f"HEAD:{proposal.REF}"), self.calls)
        self.assertEqual(sum(call[:3] == ("gh", "pr", "create") for call in self.calls), 1)

    def test_retries_pr_creation_after_a_push_but_leaves_an_existing_pr_alone(self):
        self.remote = AFTER
        self.assertEqual(self.publish(), self.url)
        self.assertTrue(any(call[:3] == ("gh", "pr", "create") for call in self.calls))
        self.rows = [{"number": 1, "url": self.url, "baseRefName": "main", "isCrossRepository": False,
                      "body": f"<!-- book-sync:{AFTER} -->"}]
        self.calls.clear()
        self.assertEqual(self.publish(), self.url)
        self.assertFalse(any(call[:3] in {("gh", "pr", "create"), ("gh", "pr", "edit")} for call in self.calls))
        self.assertFalse(any(call[:2] == ("git", "push") for call in self.calls))

    def test_new_snapshot_updates_the_open_pr_with_a_lease(self):
        self.remote = AFTER
        self.matches = False
        self.rows = [{"number": 1, "url": self.url, "baseRefName": "main", "isCrossRepository": False}]
        self.assertEqual(self.publish(), self.url)
        self.assertIn(("git", "push", f"--force-with-lease={proposal.REF}:{AFTER}", "origin", f"HEAD:{proposal.REF}"), self.calls)
        self.assertTrue(any(call[:3] == ("gh", "pr", "edit") for call in self.calls))

    def test_retry_repairs_pr_provenance_after_a_successful_push_and_failed_edit(self):
        self.remote = AFTER
        self.rows = [{"number": 1, "url": self.url, "baseRefName": "main", "isCrossRepository": False,
                      "body": f"<!-- book-sync:{BEFORE} -->"}]
        self.assertEqual(self.publish(), self.url)
        self.assertTrue(any(call[:3] == ("gh", "pr", "edit") for call in self.calls))
        self.assertFalse(any(call[:2] == ("git", "push") for call in self.calls))

    def test_duplicate_or_stale_base_blocks_writes(self):
        self.base = AFTER
        with self.assertRaisesRegex(ValueError, "main advanced"):
            self.publish()
        self.base = BEFORE
        self.rows = [{"number": num, "url": self.url, "baseRefName": "main", "isCrossRepository": False}
                     for num in (1, 2)]
        with self.assertRaisesRegex(ValueError, "Unexpected open PR"):
            self.publish()
        self.assertFalse(any(call[:2] == ("git", "push") for call in self.calls))

    def test_automation_does_not_reopen_an_unchanged_candidate_closed_by_review(self):
        self.remote = AFTER
        self.closed = [{"url": self.url, "headRefOid": AFTER, "isCrossRepository": False}]
        self.assertEqual(self.publish(), self.url)
        self.assertFalse(any(call[:3] == ("gh", "pr", "create") for call in self.calls))

    def test_only_book_lastmods_can_vary_between_equivalent_candidates(self):
        def sitemap(day, other):
            return f"""<urlset><url><loc>{proposal.SITE_ORIGIN}/en/books/engenharia-dotnet/</loc>
            <lastmod>{day}</lastmod></url><url><loc>{proposal.SITE_ORIGIN}/other/</loc>
            <lastmod>{other}</lastmod></url></urlset>"""
        normalize = proposal.sitemap_without_book_days
        self.assertEqual(normalize(sitemap("2026-12-27", "2026-01-01")),
                         normalize(sitemap("2026-12-28", "2026-01-01")))
        self.assertNotEqual(normalize(sitemap("2026-12-27", "2026-01-02")),
                            normalize(sitemap("2026-12-28", "2026-01-01")))

    def test_metrics_only_candidate_scope_preserves_editorial_and_notification_inputs(self):
        paths = proposal.PAGES | {proposal.DOWNLOADS, proposal.SITEMAP, Path("sw.js")}
        proposal.check_scope(paths)
        for added in (proposal.FEED, Path(".github/workflows/deploy-site.yml"), Path("index.html")):
            with self.subTest(added=added), self.assertRaises(ValueError):
                proposal.check_scope(paths | {added})
        policy = json.loads((sync.ROOT / ".github/editorial-release-policy.json").read_text(encoding="utf-8"))
        self.assertNotIn(proposal.BRANCH, policy["branches"])
        self.assertNotIn(proposal.DOWNLOADS.as_posix(), policy["paths"])

    def test_retains_open_metrics_candidate_when_only_observation_changes(self):
        path = proposal.DOWNLOADS.as_posix()
        asset = {"pdf": {"id": 1, "count": 60}, "epub": {"id": 2, "count": 40}}
        metric = {"schemaVersion": 1, "observedAt": "2026-12-30T12:00:00Z",
                  "editions": {"livro-" + OLD_EDITION: asset}, "pdf": 60, "epub": 40, "total": 100}
        revised = {**metric, "observedAt": "2026-12-31T12:00:00Z"}
        different = deepcopy(revised)
        different.update(pdf=61, total=101)
        different["editions"]["livro-" + OLD_EDITION]["pdf"]["count"] = 61

        def read(*args):
            return {
                ("rev-parse", "--verify", "--quiet", f":{path}"): BEFORE,
                ("rev-parse", "--verify", "--quiet", f"{AFTER}:{path}"): AFTER,
                ("cat-file", "blob", BEFORE): json.dumps(metric),
                ("cat-file", "blob", AFTER): json.dumps(snapshot),
            }.get(args, "")

        for snapshot, expected in ((revised, True), (different, False)):
            with (patch.object(proposal, "git", side_effect=read),
                  patch.object(proposal, "changed_paths", side_effect=[set(), {proposal.DOWNLOADS}])):
                self.assertEqual(self.compare_candidates(AFTER), expected)
