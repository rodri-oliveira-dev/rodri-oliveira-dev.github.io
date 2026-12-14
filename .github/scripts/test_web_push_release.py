import importlib.util
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from email.message import Message
from io import BytesIO
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("web_push_release", Path(__file__).with_name("web-push-release.py"))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

SHA = "a" * 40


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

    def test_authorial_proof_checks_the_exact_public_html_and_worker_only_when_enabled(self):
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
            evidence, _, _ = release.build_evidence("owner/repo", root, SHA, verify_authorial=True)
            self.assertTrue(evidence["authorialDestinationsVerified"])
            gateway.assert_called_once_with("https://rodrioliveira.com")
            probe.assert_any_call("https://rodrioliveira.com/sw.js", blobs["sw.js"],
                                  {"application/javascript", "text/javascript"})
            probe.assert_any_call("https://rodrioliveira.com" + url, page, {"text/html"})
            self.assertTrue(all(call.args[1] == SHA for call in read.call_args_list))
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

        for response in [Response(b"stale"), Response(b"expected", 404), Response(b"expected", redirected=True),
                         Response(b"expected", protected=False)]:
            with self.subTest(response=response), patch.object(release.urllib.request, "build_opener") as opener:
                opener.return_value.open.return_value = response
                with self.assertRaises(RuntimeError):
                    release.require_public_bytes(url, b"expected", {"text/html"})
        opener = release.NoRedirect()
        self.assertIsNone(opener.redirect_request(None, None, 302, "", headers, "https://example.invalid/"))
        with patch.object(release.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = Response(b"expected")
            release.require_public_bytes(url, b"expected", {"text/html"})

    def test_authorial_gateway_requires_single_capability_header_on_direct_json_response(self):
        origin = "https://rodrioliveira.com"
        url = origin + "/api/web-push/config"

        for status, final_url, media, values, enabled, accepted in (
            (200, url, "application/json", ["1"], True, True),
            (200, url, "application/json", [], True, False),
            (200, url, "application/json", [], False, True),
            (200, url, "application/json", ["1"], False, False),
            (200, url, "application/json", ["1", "1"], True, False),
            (200, url, "text/html", ["1"], True, False),
            (200, origin, "application/json", ["1"], True, False),
            (503, url, "application/json", ["1"], True, False),
        ):
            with self.subTest(status=status, final_url=final_url, media=media, values=values), \
                    patch.object(release.urllib.request, "build_opener") as opener:
                response = opener.return_value.open.return_value.__enter__.return_value
                response.status = status
                response.geturl.return_value = final_url
                response.headers = Message()
                response.headers["Content-Type"] = media
                for value in values:
                    response.headers["X-Web-Push-Authorial-Click"] = value
                if accepted:
                    release.require_authorial_gateway(origin, enabled=enabled)
                else:
                    with self.assertRaisesRegex(RuntimeError, "configuração autoral"):
                        release.require_authorial_gateway(origin, enabled=enabled)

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
