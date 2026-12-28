import contextlib
import errno
import hashlib
import importlib.util
import json
import os
import socket
import ssl
import tempfile
import unittest
import urllib.error
from pathlib import Path
from datetime import datetime, timezone
from email.message import Message
from io import BytesIO, StringIO
from unittest.mock import patch

import release_http
from book_catalog import AUTHOR, BOOK_ID, EDITORIAL_LICENSE, ROUTES, SITE_ORIGIN, SNAPSHOT, TITLE, blob_url, event_id

spec = importlib.util.spec_from_file_location("web_push_release", Path(__file__).with_name("web-push-release.py"))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

SHA = "a" * 40


class BookPublicationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        sha = "b" * 40
        tag = "livro-" + sha
        self.edition_at = "2026-12-27T12:00:00Z"
        self.cutoff = "2026-12-27T00:00:00Z"
        self.published_at = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)
        self.route = ROUTES["pt-BR"]
        self.snapshot = {
            "schemaVersion": 2, "bookId": BOOK_ID, "bookLanguage": "pt-BR", "title": TITLE, "author": AUTHOR,
            "licenses": {"editorial": EDITORIAL_LICENSE, "code": blob_url(sha, "LICENSE-CODE")},
            "catalog": {"sourceCommit": sha, "indexPath": "docs/indice.md", "areas": [
                {"id": "fundamentos", "title": "Fundamentos", "path": "docs/fundamentos/indice.md", "chapterIds": ["C01"]},
            ]},
            "chapters": [{"id": "C01", "areaId": "fundamentos", "title": "Fundamentos",
                          "path": "docs/fundamentos/c01-fundamentos.md", "revisionCommit": sha,
                          "status": "published", "publishedOn": None, "revisedOn": None, "withdrawnOn": None}],
            "editions": [{"tag": tag, "sourceCommit": sha, "publishedAt": self.edition_at, "status": "available",
                          "notesMarkdown": None, "assets": {
                              fmt: {"name": f"{BOOK_ID}.{fmt}", "sizeBytes": 100, "sha256": "c" * 64}
                              for fmt in ("pdf", "epub")
                          }}],
            "referenceEditionTag": tag,
            "events": [{"eventId": event_id("edition-published", tag, sha), "kind": "edition-published",
                        "subjectId": tag, "sourceCommit": sha, "sourcePath": f"releases/tag/{tag}",
                        "occurredOn": self.edition_at[:10], "occurredAt": self.edition_at}],
        }
        self.write_snapshot()
        page = self.root / self.route.lstrip("/") / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text("<!doctype html><title>Engenharia .NET</title>", encoding="utf-8")
        (self.root / "sw.js").write_text(
            f'const book = ["WEB_PUSH_BOOK_CLICK_VERSION", "{SITE_ORIGIN}{self.route}"];', encoding="utf-8")
        self.enterContext(patch.object(release, "canonical_origin", return_value=SITE_ORIGIN))
        self.enterContext(patch.object(release, "tracked_bytes", side_effect=lambda root, sha, name: (root / name).read_bytes()))

    def write_snapshot(self):
        path = self.root / SNAPSHOT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.snapshot, ensure_ascii=False), encoding="utf-8")

    def test_book_requires_an_explicit_utc_boundary_and_paired_switch(self):
        self.assertIsNone(release.book_cutoff({}))
        cutoff = "2026-12-28T12:43:08Z"
        config = {"WEB_PUSH_BOOK_DESTINATIONS_ENABLED": "true", "WEB_PUSH_BOOK_ELIGIBLE_AFTER_UTC": cutoff}
        self.assertEqual(cutoff, release.book_cutoff(config))
        for invalid in (
                {"WEB_PUSH_BOOK_DESTINATIONS_ENABLED": "true"},
                {"WEB_PUSH_BOOK_ELIGIBLE_AFTER_UTC": cutoff},
                {**config, "WEB_PUSH_BOOK_ELIGIBLE_AFTER_UTC": "2026-12-28T12:43:08-03:00"}):
            with self.subTest(invalid=invalid), self.assertRaises(RuntimeError):
                release.book_cutoff(invalid)

    def test_book_uses_only_verified_release_snapshot_and_canonical_worker_and_route(self):
        with patch.object(release, "require_public_bytes") as public, \
                patch.object(release, "require_click_gateway") as gateway:
            evidence = release.book_evidence(self.root, SHA, self.published_at, cutoff=self.cutoff, verify_public=True)
            self.assertEqual("engenharia-dotnet", evidence["bookId"])
            self.assertEqual(self.cutoff, evidence["eligibleAfterUtc"])
            self.assertTrue(evidence["editions"])
            self.assertTrue(all(set(edition) == {"tag", "publishedAtUtc", "available"} for edition in evidence["editions"]))
            self.assertEqual(
                ["https://rodrioliveira.com/assets/data/engenharia-dotnet.v2.json",
                 "https://rodrioliveira.com/livros/engenharia-dotnet/"],
                [call.args[0] for call in public.call_args_list])
            self.assertEqual(["X-Web-Push-Book-Click", "X-Web-Push-Book-Preferences"],
                             [call.args[1] for call in gateway.call_args_list])
            gateway.side_effect = release.ProbeError("header missing")
            with self.assertRaises(release.ProbeError):
                release.book_evidence(self.root, SHA, self.published_at, cutoff=self.cutoff, verify_public=True)

    def test_completion_preserves_book_evidence_without_reprobing_the_book_gateway(self):
        with patch.object(release, "require_public_bytes") as public, \
                patch.object(release, "require_click_gateway") as gateway:
            initial = release.book_evidence(self.root, SHA, self.published_at, cutoff=self.cutoff, verify_public=True)
            public.reset_mock(side_effect=True)
            public.side_effect = AssertionError("completion must not fetch assets")
            gateway.reset_mock()
            gateway.side_effect = release.ProbeError("gateway unavailable after enqueue")
            completion = release.book_evidence(self.root, SHA, self.published_at, cutoff=self.cutoff)
            self.assertEqual(initial, completion)
            public.assert_not_called()
            gateway.assert_not_called()

    def test_book_checkout_mismatch_fails_before_public_probe(self):
        with patch.object(release, "tracked_bytes", side_effect=RuntimeError("SHA mismatch")), \
                patch.object(release, "require_public_bytes") as public:
            with self.assertRaisesRegex(RuntimeError, "SHA mismatch"):
                release.book_evidence(self.root, SHA, self.published_at, verify_public=True)
            public.assert_not_called()

    def test_book_without_official_publication_event_fails_closed(self):
        self.snapshot["events"] = []
        self.write_snapshot()
        with patch.object(release, "require_public_bytes") as public:
            with self.assertRaisesRegex(RuntimeError, "histórico não comprova"):
                release.book_evidence(self.root, SHA, self.published_at, verify_public=True)
            public.assert_not_called()


def fixture_api(*, deployment_sha=SHA, status="success", with_release=True, deployment_ref="main"):
    def fake(repo, endpoint):
        if endpoint.startswith("deployments?"):
            return [{
                "id": 42,
                "sha": deployment_sha,
                "environment": "github-pages",
                "ref": deployment_ref,
                "task": "deploy",
            }]
        if endpoint == "deployments/42/statuses?per_page=1":
            return [{"state": status, "created_at": "2026-11-27T18:00:00Z"}]
        if endpoint == "releases?per_page=100":
            return [{"tag_name": "1.2.3", "draft": False, "prerelease": False}] if with_release else []
        if endpoint == "releases/tags/1.2.3":
            return {"tag_name": "1.2.3", "draft": False, "prerelease": False} if with_release else {}
        if endpoint == "git/ref/tags/1.2.3":
            return {"object": {"type": "commit", "sha": deployment_sha}}
        if endpoint.startswith("issues/"):
            return {"state": "closed", "state_reason": "completed"}
        raise AssertionError(endpoint)
    return fake


class WebPushReleaseTests(unittest.TestCase):
    def catalog_root(self):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        (root / "assets/data").mkdir(parents=True)
        (root / "assets/data/newsletter-articles.json").write_text('[{"title":"pt"}]', encoding="utf-8")
        (root / "assets/data/devto-articles.json").write_text('[{"title":"en"},{"title":"en2"}]', encoding="utf-8")
        (root / "assets/data/hashnode-articles.json").write_text('[]', encoding="utf-8")
        return temporary, root

    def test_effective_publication_uses_durable_deployment_and_release(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        with patch.object(release, "api", side_effect=fixture_api()):
            evidence, counts, _ = release.build_evidence("owner/repo", root, SHA)
        self.assertEqual(SHA, evidence["sha"])
        self.assertEqual(42, evidence["sequence"])
        self.assertEqual({"pt-BR": 1, "en": 2, "es-419": 0}, counts)

    def test_incomplete_publication_and_merge_without_release_are_rejected(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        with patch.object(release, "api", side_effect=fixture_api(status="failure")):
            with self.assertRaisesRegex(RuntimeError, "Nenhuma publicação"):
                release.build_evidence("owner/repo", root, SHA)
        with patch.object(release, "api", side_effect=fixture_api(with_release=False)):
            with self.assertRaisesRegex(RuntimeError, "não possui GitHub Release"):
                release.build_evidence("owner/repo", root, SHA)

    def test_exact_tag_is_verified_without_list_and_wrong_sha_fails(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        def exact_api(repo, endpoint):
            if endpoint == "releases?per_page=100":
                raise AssertionError("list lookup must not be used for the published tag")
            return fixture_api()(repo, endpoint)
        with patch.object(release, "api", side_effect=exact_api):
            evidence, _, found = release.build_evidence("owner/repo", root, SHA, "1.2.3")
        self.assertEqual(SHA, evidence["sha"])
        self.assertEqual("1.2.3", found["tag_name"])
        with patch.object(release, "api", side_effect=fixture_api(deployment_sha="b" * 40)):
            with self.assertRaisesRegex(RuntimeError, "não corresponde"):
                release.published_release_for("owner/repo", SHA, "1.2.3")

    def test_recovery_skips_an_unresolvable_unrelated_tag(self):
        def api(repo, endpoint):
            if endpoint == "releases?per_page=100":
                return [{"tag_name": "1.2.4"}, {"tag_name": "1.2.3"}]
            if endpoint == "git/ref/tags/1.2.4":
                return {"object": {"type": "blob", "sha": "b" * 40}}
            if endpoint == "releases/tags/1.2.4":
                return {"tag_name": "1.2.4"}
            return fixture_api()(repo, endpoint)
        with patch.object(release, "api", side_effect=api):
            self.assertEqual("1.2.3", release.published_release_for("owner/repo", SHA)["tag_name"])
            with self.assertRaisesRegex(RuntimeError, "não resolve"):
                release.published_release_for("owner/repo", SHA, "1.2.4")

    def test_wrong_or_superseded_sha_is_rejected(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        with patch.object(release, "api", side_effect=fixture_api()):
            with self.assertRaisesRegex(RuntimeError, "superado"):
                release.build_evidence("owner/repo", root, "b" * 40)

    def test_non_main_pages_deployment_is_rejected(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        with patch.object(release, "api", side_effect=fixture_api(deployment_ref="feature")):
            with self.assertRaisesRegex(RuntimeError, "main"):
                release.build_evidence("owner/repo", root, SHA)

    def test_authorial_checks_still_run_when_new_catalog_checks_are_skipped_at_completion(self):
        temporary, root = self.catalog_root()
        self.addCleanup(temporary.cleanup)
        page = b"expected public HTML"
        url = "/artigos/eventos/"
        manifest = [{"url": url, "sha256": hashlib.sha256(page).hexdigest()}]
        article = {"url": url, "language": "pt-BR", "id": "eventos-pt", "slug": "eventos",
                   "translation_id": "events", "title": "Eventos", "description": "Descrição",
                   "published_at": "2026-11-27"}
        blobs = {
            "artigos/eventos/index.html": page,
            "content/articles/pt-BR/eventos-pt.md": b"source",
            "sw.js": b"expected active-capable worker",
            release.AUTHORIAL_CATALOG: json.dumps(manifest).encode(),
        }
        blobs.update({path: b"[]" for path, _ in release.CATALOGS.values()})
        (root / release.AUTHORIAL_CATALOG).write_bytes(blobs[release.AUTHORIAL_CATALOG])
        with (
            patch.object(release, "api", side_effect=fixture_api()),
            patch.object(release, "load_articles", return_value=[article]),
            patch.object(release, "load_domain_config", return_value={"canonicalOrigin": "https://rodrioliveira.com"}),
            patch.object(release, "tracked_bytes", side_effect=lambda used_root, sha, path: blobs[path]) as read,
            patch.object(release, "require_public_bytes") as probe,
            patch.object(release, "require_authorial_gateway") as gateway,
        ):
            evidence, counts, _ = release.build_evidence("owner/repo", root, SHA)
            self.assertFalse(evidence["authorialDestinationsVerified"])
            self.assertEqual(2, counts["pt-BR"])
            self.assertEqual("events", json.loads(evidence["catalogs"]["authorialJson"])[0]["translationId"])
            probe.assert_not_called()
            gateway.assert_not_called()
            evidence, _, _ = release.build_evidence("owner/repo", root, SHA, verify_authorial=True, verify_assets=True)
            self.assertTrue(evidence["authorialDestinationsVerified"])
            gateway.assert_called_once_with("https://rodrioliveira.com")
            probe.assert_any_call("https://rodrioliveira.com/sw.js", blobs["sw.js"],
                                  {"application/javascript", "text/javascript"})
            probe.assert_any_call("https://rodrioliveira.com" + url, page, {"text/html"})
            for path in (release.AUTHORIAL_CATALOG, *(path for path, _ in release.CATALOGS.values())):
                probe.assert_any_call(f"https://rodrioliveira.com/{path}", blobs[path], {"application/json"})
            self.assertTrue(all(call.args[1] == SHA for call in read.call_args_list))

            def catalog_unavailable(public_url, expected, media_types):
                if "/assets/data/" in public_url:
                    raise release_http.ProbeError("Simulated unavailable catalog")

            probe.reset_mock(side_effect=True)
            probe.side_effect = catalog_unavailable
            output, summary = root / "evidence.json", root / "summary.md"
            cli = ["web-push-release.py", "evidence", "--repo", "owner/repo", "--root", str(root),
                   "--expected-sha", SHA, "--mode", "enqueue", "--output", str(output), "--summary", str(summary)]
            with patch.dict(os.environ, {"WEB_PUSH_AUTHORIAL_DESTINATIONS_ENABLED": "true"}, clear=True):
                with patch("sys.argv", cli), self.assertRaisesRegex(RuntimeError, "unavailable catalog"):
                    release.main()
                probe.reset_mock()
                with patch("sys.argv", cli + ["--completion"]):
                    release.main()
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), evidence)
            self.assertEqual([call.args[0] for call in probe.call_args_list],
                             ["https://rodrioliveira.com" + url, "https://rodrioliveira.com/sw.js"])
            gateway.side_effect = RuntimeError("configuração autoral")
            with self.assertRaisesRegex(RuntimeError, "configuração autoral"):
                release.build_evidence("owner/repo", root, SHA, verify_authorial=True)
            self.assertEqual([], release.authorial_catalog(root, SHA,
                             datetime(2026, 11, 26, tzinfo=timezone.utc), verify_public=False))
            blobs["artigos/eventos/index.html"] = b"unmatched article"
            with self.assertRaisesRegex(RuntimeError, "hash editorial"):
                release.build_evidence("owner/repo", root, SHA, verify_authorial=True)

    def test_200_redirect_unavailable_stale_and_unprotected_html_are_distinguished(self):
        url = "https://rodrioliveira.com/artigos/eventos/"
        headers = Message()
        headers["Content-Type"] = "text/html"
        headers["Content-Security-Policy"] = (
            "frame-ancestors 'none'; require-trusted-types-for 'script'; script-src 'self'; style-src 'self'")

        class Response(BytesIO):
            def __init__(self, content, status=200, redirected=False, protected=True):
                super().__init__(content)
                self.status = status
                self.final_url = url if not redirected else "https://rodrioliveira.com/"
                self.headers = headers if protected else Message()
                if not protected:
                    self.headers["Content-Type"] = "text/html"

            def geturl(self):
                return self.final_url

        for response in [Response(b"expected", 404), Response(b"expected", redirected=True),
                         Response(b"stale", protected=False)]:
            with self.subTest(response=response), patch.object(urllib.request, "build_opener") as opener:
                opener.return_value.open.return_value = response
                with self.assertRaises(RuntimeError):
                    release.require_public_bytes(url, b"expected", {"text/html"})
                opener.return_value.open.assert_called_once()
        opener = release_http.NoRedirect()
        self.assertIsNone(opener.redirect_request(None, None, 302, "", headers, "https://example.invalid/"))
        with patch.object(urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = Response(b"expected")
            release.require_public_bytes(url, b"expected", {"text/html"})

        for payloads, backoff in (([b"stale", b"expected"], [1]),
                                  ([b"stale"] * release.PUBLIC_PROOF_ATTEMPTS, [1, 2, 4, 8, 16, 32])):
            with (self.subTest(payloads=payloads), patch.object(urllib.request, "build_opener") as opener,
                  patch.object(release_http.time, "sleep") as sleep,
                  patch.object(release_http.random, "uniform", return_value=0.125)):
                request = opener.return_value.open
                request.side_effect = [Response(payload) for payload in payloads]
                if payloads[-1] == b"expected":
                    release.require_public_bytes(url, b"expected", {"text/html"})
                else:
                    with self.assertRaisesRegex(release_http.ProbeError, r"/artigos/eventos/: Bytes"):
                        release.require_public_bytes(url, b"expected", {"text/html"})
                self.assertEqual([call.args[0] for call in sleep.call_args_list], [delay + 0.125 for delay in backoff])
                self.assertEqual(request.call_count, len(payloads))
                self.assertTrue(all(call.args[0].get_method() == "GET" and call.args[0].full_url == url
                                    for call in request.call_args_list))

    def test_public_probe_observes_total_deadline_during_a_blocked_read(self):
        from threading import Event

        started, finish = Event(), Event()

        def blocked_request(*args, **kwargs):
            started.set()
            finish.wait(2)
            raise TimeoutError

        with patch.object(urllib.request, "build_opener") as opener, patch.object(
                release, "PUBLIC_PROOF_TIMEOUT", 0.1):
            request = opener.return_value.open
            request.side_effect = blocked_request
            try:
                with self.assertRaisesRegex(release_http.ProbeError, "/sw.js: Orçamento"):
                    release.require_public_bytes("https://example.test/sw.js", b"expected", {"text/javascript"})
                self.assertTrue(started.is_set())
                request.assert_called_once()
            finally:
                finish.set()

    def test_each_release_smokes_exact_web_push_assets_before_tag(self):
        workflows = Path(__file__).resolve().parents[1] / "workflows"
        for name in ("deploy-pages.yml", "deploy-site.yml", "deploy-editorial.yml"):
            with self.subTest(workflow=name):
                text = (workflows / name).read_text(encoding="utf-8")
                before_tag, after_tag = text.split("\n  tag:\n", 1)
                smoke = before_tag.split("\n  pages_smoke:\n", 1)[1]
                self.assertIn("verify-public-assets --expected-sha", smoke)
                self.assertIn("needs.preflight.outputs.sha", smoke)
                self.assertIn("actions: read", smoke)
                self.assertNotIn(": write", smoke)
                self.assertNotIn("GH_TOKEN", smoke.split("Match public Web Push assets", 1)[1])
                self.assertIn("needs.pages_smoke.result == 'success'", after_tag.split("\n  release:\n", 1)[0])

    def test_only_persistence_uses_completion_evidence(self):
        workflow = Path(__file__).resolve().parents[1] / "workflows" / "web-push-post-release.yml"
        before_completion, completion = workflow.read_text(encoding="utf-8").split("\n  complete:\n", 1)
        self.assertNotIn("--completion", before_completion)
        self.assertIn("--mode enqueue --completion", completion)
        self.assertIn('cmp "$RUNNER_TEMP/evidence/publication-evidence.json"', completion)

    def test_authorial_gateway_requires_single_capability_header_on_direct_json_response(self):
        origin = "https://rodrioliveira.com"
        url = origin + "/api/web-push/config"

        for final_url, media, values, enabled, failure in (
            (url, ["application/json; charset=utf-8"], ["1"], True, None),
            (url, ["application/json"], [], True, "ausente"),
            (url, ["application/json"], [], False, None),
            (url, ["application/json"], ["1"], False, "inválido"),
            (url, ["application/json"], ["1", "1"], True, "duplicado"),
            (url, ["application/json"], ["0"], True, "inválido"),
            (url, ["application/json"], ["1, 1"], True, "inválido"),
            (url, ["text/html"], ["1"], True, "Content-Type"),
            (url, [], ["1"], True, "Content-Type"),
            (url, ["application/json", "text/html"], ["1"], True, "Content-Type"),
            (origin, ["application/json"], ["1"], True, "Redirecionamento"),
        ):
            with self.subTest(final_url=final_url, media=media, values=values), \
                    patch.object(urllib.request, "build_opener") as opener:
                response = opener.return_value.open.return_value.__enter__.return_value
                response.status = 200
                response.geturl.return_value = final_url
                response.headers = Message()
                for content_type in media:
                    response.headers["Content-Type"] = content_type
                for value in values:
                    response.headers["X-Web-Push-Authorial-Click"] = value
                if failure is None:
                    release.require_authorial_gateway(origin, enabled=enabled)
                else:
                    with self.assertRaisesRegex(RuntimeError, failure):
                        release.require_authorial_gateway(origin, enabled=enabled)
                request = opener.return_value.open.call_args.args[0]
                self.assertEqual("RodriOliveira-ReleaseVerifier/1.0", request.get_header("User-agent"))
                opener.return_value.open.assert_called_once()
                response.read.assert_not_called()

    def test_edge_denials_and_redirects_stop_and_only_report_sanitized_metadata(self):
        url = "https://rodrioliveira.com/api/web-push/config"
        for status, ray, media, code, body, expected in (
            (403, "abcdef1234567890-GRU", "text/plain", None, b"error code: 1010 private-body",
             r"HTTP 403.*Cloudflare error 1010.*CF-Ray=abcdef1234567890-GRU"),
            (403, "abcdef1234567890-GRU", "application/json", None,
             b'{"cloudflare_error":true,"error_code":1010,"message":"private-body"}',
             r"HTTP 403.*Cloudflare error 1010"),
            (403, "private-ray", "text/html", "1010", b"private-body", r"HTTP 403.*Cloudflare error 1010"),
            (403, "private-ray", "text/plain", "1010 private-code", b"error code: 1010", r"HTTP 403$"),
            (401, "private-ray", "text/plain", None, b"private-body", r"HTTP 401$"),
            (302, "abcdef1234567890-GRU", "text/html", None, b"private-body", r"Redirecionamento.*HTTP 302"),
        ):
            headers = Message()
            headers["CF-Ray"] = ray
            headers["Content-Type"] = media
            headers["Location"] = "https://example.invalid/?credential=private-location"
            if code:
                headers["CF-Error-Type"] = code
            error = urllib.error.HTTPError(url, status, "private-reason", headers, BytesIO(body))
            with (self.subTest(status=status, media=media, ray=ray),
                  patch.object(urllib.request, "build_opener") as opener,
                  patch.object(release_http.time, "sleep") as sleep,
                  contextlib.redirect_stdout(StringIO()) as logs):
                opener.return_value.open.side_effect = error
                with self.assertRaisesRegex(RuntimeError, expected) as failure:
                    release.require_authorial_gateway("https://rodrioliveira.com")
                self.assertNotIn("private-", str(failure.exception) + logs.getvalue())
                self.assertIsNone(failure.exception.__cause__)
                opener.return_value.open.assert_called_once()
                sleep.assert_not_called()

    def test_only_transient_failures_retry_with_bounded_delay(self):
        for error, expected, attempts in (
            (TimeoutError("private-connection"), "Timeout", 3),
            (urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "private-host")), "DNS", 3),
            (urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "private-host")), "DNS", 1),
            (urllib.error.URLError(ssl.SSLCertVerificationError("private-certificate")), "TLS", 1),
            (ConnectionResetError(errno.ECONNRESET, "private-connection"), "transporte", 3),
        ):
            with (self.subTest(expected=expected, error=type(error)),
                  patch.object(urllib.request, "build_opener") as opener,
                  patch.object(release_http.time, "sleep") as sleep,
                  contextlib.redirect_stdout(StringIO()) as logs):
                opener.return_value.open.side_effect = error
                with self.assertRaisesRegex(RuntimeError, expected) as failure:
                    release.require_authorial_gateway("https://rodrioliveira.com")
                self.assertNotIn("private-", str(failure.exception) + logs.getvalue())
                self.assertEqual(opener.return_value.open.call_count, attempts)
                self.assertEqual([item.args[0] for item in sleep.call_args_list], list(range(1, attempts)))

    def test_transient_http_failure_can_recover(self):
        url = "https://rodrioliveira.com/api/web-push/config"
        with (patch.object(urllib.request, "build_opener") as opener,
              patch.object(release_http.time, "sleep") as sleep,
              contextlib.redirect_stdout(StringIO()) as logs):
            opened = opener.return_value.open
            response = opened.return_value.__enter__.return_value
            response.status = 200
            response.geturl.return_value = url
            response.headers = Message()
            response.headers["Content-Type"] = "application/json"
            response.headers["X-Web-Push-Authorial-Click"] = "1"
            opened.side_effect = [urllib.error.HTTPError(url, 503, "private-reason", Message(), BytesIO()),
                                  opened.return_value]
            release.require_authorial_gateway("https://rodrioliveira.com")
            sleep.assert_called_once_with(1)
            self.assertIn("HTTP 503", logs.getvalue())
            self.assertNotIn("private-reason", logs.getvalue())

    def test_real_gate_requires_all_switches_without_issue_state_dependency(self):
        with patch.object(release, "api", side_effect=AssertionError("issue API must not be called")):
            release.real_processing_gate("owner/repo", "true", "true", "true")
        for values in (("false", "true", "true"), ("true", "false", "true"), ("true", "true", "false")):
            with self.subTest(values=values), self.assertRaises(RuntimeError):
                release.real_processing_gate("owner/repo", *values)

    def test_dry_run_summary_declares_no_azure_effects(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "summary.md"
            release.write_summary(path, {"sha": SHA, "sequence": 42}, {"pt-BR": 1, "en": 2, "es-419": 0}, {"tag_name": "1.2.3"}, "dry-run")
            text = path.read_text(encoding="utf-8")
            self.assertIn("nenhum", text)
            self.assertNotIn("endpoint", text.lower())

if __name__ == "__main__":
    unittest.main()
