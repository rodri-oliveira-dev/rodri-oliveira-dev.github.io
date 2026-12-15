"""Offline coverage of fingerprint and cache custody; no real GitHub cache writes."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("pdf_cache", Path(__file__).with_name("resume-pdf-cache.py"))
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


class PdfCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.directory = Path(self.temp.name) / "cache"
        for page in cache.HTML:
            relative = "../../curriculo/curriculo.css" if page.count("/") == 2 else "./curriculo.css"
            self.write(page, f'<html><head><link rel="stylesheet" href="{relative}"></head><body>Resume</body></html>')
        self.write("curriculo/curriculo.css", '@import "nested.css"; body { color: red; }')
        self.write("curriculo/nested.css", 'body { background: url("photo.png"); }')
        self.write("curriculo/photo.png", b"fixture image")
        for path in cache.TOOLS:
            self.write(path, "tool fixture")
        self.env = {"node": "24.1", "image": "test", "playwright": cache.PLAYWRIGHT}

    def write(self, path, data):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data if isinstance(data, bytes) else data.encode())

    def fingerprint(self):
        return cache.fingerprint(self.root, self.env)

    def populate(self):
        for i, path in enumerate(cache.PDFS.values()):
            self.write(path, b"%PDF-" + bytes([65+i]) * 12_000)
        cache.stage(self.root, self.directory, self.fingerprint(), cache.CHROMIUM)

    def test_unrelated_editorial_change_stable(self):
        first = self.fingerprint()
        self.write("assets/data/newsletter-articles.json", "new article")
        self.write("index.html", "new home")
        self.assertEqual(first, self.fingerprint())

    def test_transitive_content_and_environment_invalidate(self):
        first = self.fingerprint()
        self.write("curriculo/photo.png", "changed")
        second = self.fingerprint()
        self.assertNotEqual(first, second)
        self.env["node"] = "24.2"
        self.assertNotEqual(second, self.fingerprint())

    def test_every_html_and_tool_invalidate(self):
        for path in (*cache.HTML, *cache.TOOLS):
            old = self.fingerprint()
            original = (self.root / path).read_bytes()
            self.write(path, original + b"\n")
            self.assertNotEqual(old, self.fingerprint())
            self.write(path, original)

    def test_origin_trial_meta_keeps_the_resume_cache_key_exact(self):
        path = cache.HTML[0]
        original = (self.root / path).read_bytes()
        first = self.fingerprint()
        with_trial = original.replace(b"<head>", b'<head><meta http-equiv="origin-trial" content="trial">')
        self.write(path, with_trial)
        self.assertNotEqual(first, self.fingerprint())
        self.write(path, with_trial.replace(b"origin-trial", b"refresh"))
        with self.assertRaisesRegex(cache.Uncertain, "Active metadata"):
            self.fingerprint()

    def test_added_removed_and_renamed_dependency(self):
        first = self.fingerprint()
        self.write("curriculo/new.png", "new")
        self.write("curriculo/nested.css", 'body { background: url("new.png"); }')
        second = self.fingerprint()
        self.assertNotEqual(first, second)
        (self.root / "curriculo/new.png").rename(self.root / "curriculo/renamed.png")
        with self.assertRaises(cache.Uncertain):
            self.fingerprint()
        self.write("curriculo/nested.css", 'body { background: url("renamed.png"); }')
        self.assertNotEqual(second, self.fingerprint())

    def test_unproven_dependencies_bypass(self):
        for html in ('<script src="app.js"></script>', '<img src="https://example.org/photo.png">',
                     '<img srcset="photo.png 1x">', '<iframe src="local.html"></iframe>'):
            with self.subTest(html=html):
                self.write(cache.HTML[0], html)
                self.write("curriculo/app.js", "fetch('unknown')")
                with self.assertRaises(cache.Uncertain):
                    self.fingerprint()

    def test_svg_local_gradient_and_external_dependency(self):
        self.write("curriculo/icon.svg", '<svg xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="brand"><stop offset="0"/></linearGradient></defs><path fill="url(#brand)"/></svg>')
        self.write(cache.HTML[0], '<html><head><link rel="icon" href="icon.svg"></head></html>')
        first = self.fingerprint()
        self.write("curriculo/icon.svg", '<svg xmlns="http://www.w3.org/2000/svg"><path fill="url(#other)"/></svg>')
        self.assertNotEqual(first, self.fingerprint())
        self.write("curriculo/icon.svg", '<svg xmlns="http://www.w3.org/2000/svg"><path fill="url(https://example.org/paint)"/></svg>')
        with self.assertRaises(cache.Uncertain):
            self.fingerprint()

    def test_exact_valid_set_and_semantic_gate(self):
        self.populate()
        expected = self.fingerprint()
        cache.clear_outputs(self.root)
        with patch.object(cache, "semantic_check") as semantic:
            cache.restore(self.root, self.directory, expected)
            semantic.assert_called_once_with(self.root)
        self.assertEqual(len([p for p in cache.PDFS.values() if (self.root / p).exists()]), 3)

    def test_invalid_cache_variants(self):
        for variant in ("missing", "extra", "tampered", "wrong-key", "symlink", "short", "wrong-browser"):
            with self.subTest(variant=variant):
                self.populate()
                first = self.directory / "en.pdf"
                expected = self.fingerprint()
                if variant == "missing":
                    first.unlink()
                elif variant == "extra":
                    (self.directory / "unexpected").write_text("extra")
                elif variant == "tampered":
                    first.write_bytes(b"%PDF-" + b"x" * 12_000)
                elif variant == "wrong-key":
                    expected = "0" * 64
                elif variant == "wrong-browser":
                    path = self.directory / "manifest.json"
                    manifest = json.loads(path.read_bytes())
                    manifest["chromium"] = "123.0.1.2"
                    path.write_text(json.dumps(manifest))
                elif variant == "symlink":
                    first.unlink()
                    first.symlink_to(self.root / cache.PDFS["en.pdf"])
                else:
                    first.write_bytes(b"%PDF-")
                with self.assertRaises(ValueError):
                    cache.inspect_cache(self.directory, expected)

    def test_semantic_failure_removes_all_outputs(self):
        self.populate()
        with patch.object(cache, "semantic_check", side_effect=RuntimeError("invalid content")):
            with self.assertRaises(RuntimeError):
                cache.restore(self.root, self.directory, self.fingerprint())
        self.assertFalse(any((self.root / path).exists() for path in cache.PDFS.values()))

    def test_restore_miss_or_failure_discards_cache(self):
        self.populate()
        for hit, outcome in (("false", "success"), ("true", "failure"), ("", "skipped")):
            with self.subTest(hit=hit, outcome=outcome), patch.dict(cache.os.environ, {
                "CACHE_HIT": hit, "CACHE_OUTCOME": outcome, "FINGERPRINT": self.fingerprint()
            }), patch.object(cache, "cache_dir", return_value=self.directory), patch.object(cache, "outputs") as output:
                cache.try_restore(self.root)
                self.assertEqual(output.call_args.kwargs["valid"], "false")
                self.assertEqual(list(self.directory.iterdir()), [])
                self.assertFalse(any((self.root / path).exists() for path in cache.PDFS.values()))
            self.populate()

    def test_cache_trust_context(self):
        for event, branch, protected, revision, eligible in (
            ("push", "refs/heads/main", "true", "same", "true"),
            ("workflow_dispatch", "refs/heads/main", "true", "same", "true"),
            ("pull_request", "refs/pull/42/merge", "true", "same", "false"),
            ("pull_request_target", "refs/heads/main", "true", "same", "false"),
            ("push", "refs/heads/feature", "true", "same", "false"),
            ("push", "refs/heads/main", "false", "same", "false"),
            ("push", "refs/heads/main", "true", "stale", "false"),
        ):
            with self.subTest(event=event, branch=branch, protected=protected, revision=revision), patch.dict(cache.os.environ, {
                "GITHUB_EVENT_NAME": event, "GITHUB_REF": branch,
                "GITHUB_REF_PROTECTED": protected, "GITHUB_SHA": "same"
            }), patch.object(cache, "command", return_value=revision), patch.object(
                cache, "environment", return_value=self.env
            ), patch.object(cache, "cache_dir", return_value=self.directory), patch.object(cache, "outputs") as out:
                cache.plan(self.root)
                self.assertEqual(out.call_args.kwargs["eligible"], eligible)

    def test_scheduled_probe_trust_is_read_only_and_exact_main(self):
        for event, probe, branch, protected, revision, expected in (
            ("schedule", "true", "refs/heads/main", "true", "same", "true"),
            ("schedule", "false", "refs/heads/main", "true", "same", "false"),
            ("schedule", "true", "refs/heads/main", "true", "stale", "false"),
            ("schedule", "true", "refs/heads/main", "false", "same", "false"),
            ("pull_request", "true", "refs/heads/main", "true", "same", "false"),
        ):
            with self.subTest(event=event, probe=probe, revision=revision), patch.dict(cache.os.environ, {
                "GITHUB_EVENT_NAME": event, "CACHE_PROBE_ONLY": probe, "GITHUB_REF": branch,
                "GITHUB_REF_PROTECTED": protected, "GITHUB_SHA": "same"
            }), patch.object(cache, "command", return_value=revision), patch.object(
                cache, "environment", return_value=self.env
            ), patch.object(cache, "cache_dir", return_value=self.directory), patch.object(cache, "outputs") as out:
                cache.plan(self.root)
                self.assertEqual(out.call_args.kwargs["eligible"], expected)

    def test_generation_validity_and_environment_change_prevent_save(self):
        self.populate()
        expected = self.fingerprint()
        with patch.dict(cache.os.environ, {"CACHE_ELIGIBLE": "true", "FINGERPRINT": expected}), patch.object(
            cache, "environment", return_value={**self.env, "image": "changed"}
        ), patch.object(cache, "outputs") as out:
            cache.stage_generated(self.root)
            self.assertEqual(out.call_args.kwargs["save"], "false")
        (self.root / cache.PDFS["en.pdf"]).unlink()
        with patch.object(cache, "outputs") as out, self.assertRaises(ValueError):
            cache.stage_generated(self.root)
        out.assert_not_called()

    def test_generated_set_saved_and_restored_with_same_identity(self):
        self.populate()
        expected = self.fingerprint()
        tmp = Path(self.temp.name)
        (tmp / "resume-browser.json").write_text(json.dumps({
            "playwright": cache.PLAYWRIGHT, "chromium": cache.CHROMIUM,
            "revision": cache.CHROMIUM_REVISION
        }))
        with patch.dict(cache.os.environ, {"CACHE_ELIGIBLE": "true", "FINGERPRINT": expected,
                "RUNNER_TEMP": str(tmp), "CACHE_HIT": "true", "CACHE_OUTCOME": "success"}), patch.object(
                cache, "environment", return_value=self.env), patch.object(cache, "cache_dir", return_value=self.directory), patch.object(
                cache, "outputs") as out, patch.object(cache, "semantic_check") as semantic:
            cache.stage_generated(self.root)
            self.assertEqual(out.call_args.kwargs["save"], "true")
            cache.clear_outputs(self.root)
            cache.try_restore(self.root)
            self.assertEqual(out.call_args.kwargs["valid"], "true")
            semantic.assert_called_once_with(self.root)
            self.assertEqual(self.fingerprint(), expected)
            self.assertTrue(all((self.root / p).exists() for p in cache.PDFS.values()))

    def test_workflow_contract(self):
        root = Path(__file__).resolve().parents[2]
        action = (root / ".github/actions/resume-pdfs/action.yml").read_text()
        self.assertNotIn("restore-keys:", action)
        native = action.split("- name: Install pinned Playwright and prepare native dependencies", 1)[1].split("- name:", 1)[0]
        self.assertIn("playwright install-deps chromium", native)
        self.assertNotIn("if:", native)
        self.assertLess(action.index("playwright install-deps chromium"), action.index("resume-pdf-cache.py plan"))
        browser = action.split("- name: Download pinned Chromium on cache miss", 1)[1].split("- name:", 1)[0]
        self.assertIn("inputs.cache-only != 'true' && inputs.probe-only != 'true' && steps.restored.outputs.valid != 'true'", browser)
        self.assertIn("playwright install chromium", browser)
        self.assertNotIn("install --with-deps", action)
        self.assertIn("inputs.probe-only != 'true'", action)
        self.assertIn("CACHE_PROBE_ONLY:", action)
        self.assertIn("exact cache unavailable; probe did not generate PDFs", action)
        self.assertIn("actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9", action)
        self.assertIn("actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9", action)
        self.assertIn("steps.restored.outputs.valid != 'true'", action)
        self.assertIn("steps.plan.outputs.eligible == 'true' && steps.staged.outputs.save == 'true'", action)
        for name in ("deploy-pages", "deploy-site"):
            workflow = (root / f".github/workflows/{name}.yml").read_text()
            self.assertIn("uses: ./.github/actions/resume-pdfs", workflow)
            self.assertNotIn("npm install --no-save --no-package-lock --ignore-scripts playwright@", workflow)


if __name__ == "__main__":
    unittest.main()
