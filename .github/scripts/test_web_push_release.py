import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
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
