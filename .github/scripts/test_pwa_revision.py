"""Negative contracts for the declarative institutional PWA shell."""

import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("pwa_revision", Path(__file__).with_name("pwa_revision.py"))
pwa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pwa)


class CheckoutByteTests(unittest.TestCase):
    def test_shell_checkout_matches_manifest_with_or_without_autocrlf(self):
        versioned_worker = subprocess.check_output(
            ["git", "show", ":sw.js"], cwd=SOURCE, text=True, encoding="utf-8"
        )
        hashes = json.loads(pwa.HASHES_PATTERN.search(versioned_worker)[0].split(" = ", 1)[1][:-1])
        paths = {url: pwa.public_file(SOURCE, url).relative_to(SOURCE).as_posix() for url in hashes}
        request = ("\0".join(paths.values()) + "\0").encode("utf-8")
        for autocrlf in ("true", "false"):
            with self.subTest(autocrlf=autocrlf), tempfile.TemporaryDirectory() as checkout:
                subprocess.run(
                    ["git", "-c", f"core.autocrlf={autocrlf}", "checkout-index", "--prefix",
                     Path(checkout).as_posix() + "/", "--stdin", "-z"],
                    cwd=SOURCE, input=request, check=True, timeout=30,
                )
                for url, relative in paths.items():
                    actual = hashlib.sha256((Path(checkout) / relative).read_bytes()).hexdigest()
                    self.assertEqual(actual, hashes[url], f"Checkout byte drift for {url}")


class RevisionPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = (SOURCE / "sw.js").read_text(encoding="utf-8")
        paths = pwa.shell_paths(source) + ["/curriculo/", "/en/resume/", "/es/curriculo/",
                                           "/servicos/", "/en/services/", "/es/servicios/", "/pt-br/",
                                           "/artigos/", "/en/articles/", "/es/articulos/",
                                           "/en/publications/", "/es/publicaciones/", "/case-studies/adr-guard/"]
        for path in set(paths):
            target = self.root / pwa.public_file(SOURCE, path).relative_to(SOURCE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pwa.public_file(SOURCE, path), target)
        (self.root / ".github").mkdir()
        shutil.copy2(SOURCE / pwa.POLICY, self.root / pwa.POLICY)
        shutil.copy2(SOURCE / "sw.js", self.root / "sw.js")
        pwa.normalize_shell_line_endings(self.root)
        (self.root / "sw.js").write_text(pwa.expected_source(self.root), encoding="utf-8")

    def policy(self):
        return json.loads((self.root / pwa.POLICY).read_text(encoding="utf-8"))

    def write_policy(self, policy):
        (self.root / pwa.POLICY).write_text(json.dumps(policy), encoding="utf-8")

    def test_deterministic_generation_and_artifact_verification(self):
        paths = pwa.shell_paths((self.root / "sw.js").read_text(encoding="utf-8"))
        self.assertIn("/assets/css/authorial.css", paths)
        self.assertIn("/assets/css/editorial.css", paths)
        self.assertIn("/assets/js/authorial.js", paths)
        self.assertIn("/assets/js/webmcp-articles-data.mjs", paths)
        self.assertTrue(pwa.ARTICLE_CATALOGS <= set(paths))
        self.assertIn(pwa.ARTICLE_MANIFEST, paths)
        self.assertTrue(pwa.OPTIONAL_SEARCH.isdisjoint(paths))
        for route in ("/en/publications/", "/es/publicaciones/"):
            self.assertNotIn(route, paths)
        first = pwa.expected_source(self.root)
        self.assertEqual(first, pwa.expected_source(self.root))
        pwa.verify(self.root)
        self.assertLessEqual(sum(pwa.public_file(self.root, path).stat().st_size
                                 for path in pwa.policy_paths(self.root)), pwa.MAX_SHELL_BYTES)

    def test_published_article_pages_stay_outside_institutional_shell(self):
        for route in ("artigos/exemplo", "en/articles/example", "es/articulos/ejemplo"):
            page = self.root / route / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text("published fixture", encoding="utf-8")
            self.assertNotIn("/" + route + "/", pwa.policy_paths(self.root))

    def test_rejects_replacing_a_catalog_with_a_reading_page(self):
        policy = self.policy()
        policy["institutional"]["article_catalog"][0] = "/artigos/exemplo/"
        self.write_policy(policy)
        with self.assertRaisesRegex(ValueError, "catalog routes"):
            pwa.policy_paths(self.root)

    def test_rejects_missing_resource_and_stale_hash(self):
        pwa.public_file(self.root, "/assets/css/site.css").unlink()
        with self.assertRaises(FileNotFoundError):
            pwa.verify(self.root)
        shutil.copy2(SOURCE / "assets/css/site.css", self.root / "assets/css/site.css")
        with (self.root / "assets/css/site.css").open("ab") as stream:
            stream.write(b"\n/* changed */")
        with self.assertRaisesRegex(ValueError, "stale"):
            pwa.verify(self.root)

    def test_rejects_duplicate_invalid_and_forbidden_paths(self):
        for value, expected in [
            ("/", "Duplicate"), ("//evil.test/a", "Unsafe"),
            ("/assets/../sw.js", "Unsafe"), ("/foo?token=1", "Unsafe"),
            ("/case-studies/adr-guard/", "Nonessential"), ("/api/private", "Nonessential"),
            ("/curriculo/rodrigo-de-oliveira.pdf", "Nonessential"),
            ("https://example.test/a.js", "Unsafe")
        ]:
            with self.subTest(value=value):
                policy = self.policy()
                policy["assets"].append(value)
                self.write_policy(policy)
                with self.assertRaisesRegex((ValueError, FileNotFoundError), expected):
                    pwa.policy_paths(self.root)
                shutil.copy2(SOURCE / pwa.POLICY, self.root / pwa.POLICY)

    def test_rejects_omitted_page_and_unreferenced_asset(self):
        policy = self.policy()
        policy["institutional"]["resume"].remove("/en/resume/")
        self.write_policy(policy)
        with self.assertRaisesRegex(ValueError, "inventory"):
            pwa.policy_paths(self.root)
        shutil.copy2(SOURCE / pwa.POLICY, self.root / pwa.POLICY)
        extra = self.root / "assets/js/unused.js"
        extra.write_text("", encoding="utf-8")
        policy = self.policy()
        policy["assets"].append("/assets/js/unused.js")
        self.write_policy(policy)
        with self.assertRaisesRegex(ValueError, "Unreferenced"):
            pwa.policy_paths(self.root)

    def test_rejects_policy_schema_and_duplicate_worker_list(self):
        policy = self.policy()
        policy["schema_version"] = 2
        self.write_policy(policy)
        with self.assertRaisesRegex(ValueError, "categories"):
            pwa.policy_paths(self.root)
        shutil.copy2(SOURCE / pwa.POLICY, self.root / pwa.POLICY)
        source = (self.root / "sw.js").read_text(encoding="utf-8")
        source = source.replace('  "/",', '  "/",\n  "/",', 1)
        (self.root / "sw.js").write_text(source, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unique"):
            pwa.verify(self.root)

    def test_rejects_missing_indirect_dependency(self):
        for missing in ["/assets/js/webmcp-services.mjs", "/curriculo/curriculo.css", "/assets/css/editorial.css",
                        "/assets/brand/shortcut-resume-192.png"]:
            with self.subTest(missing=missing):
                policy = self.policy()
                policy["assets"].remove(missing)
                self.write_policy(policy)
                with self.assertRaisesRegex(ValueError, "Essential dependency"):
                    pwa.policy_paths(self.root)
                shutil.copy2(SOURCE / pwa.POLICY, self.root / pwa.POLICY)

    def test_resolves_parent_and_root_module_imports(self):
        module = self.root / "assets/js/web-push.mjs"
        original = module.read_text(encoding="utf-8")
        for reference in ["../js/missing-module.mjs", "/assets/js/missing-module.mjs"]:
            with self.subTest(reference=reference):
                module.write_text(original + f'\nimport "{reference}";\n', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Essential dependency"):
                    pwa.policy_paths(self.root)
        module.write_text(original, encoding="utf-8")
        self.assertEqual(pwa.local_dependency("/en/resume/", "../../curriculo/curriculo.css"),
                         "/curriculo/curriculo.css")
        with self.assertRaisesRegex(ValueError, "Query or fragment"):
            pwa.local_dependency("/curriculo/", "./curriculo.css?old=1")

    def test_rejects_resource_and_total_budgets(self):
        image = self.root / "assets/brand/ro-architect-brand.webp"
        image.write_bytes(b"x" * (pwa.MAX_SHELL_RESOURCE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "2 MiB"):
            pwa.policy_paths(self.root)
        shutil.copy2(SOURCE / "assets/brand/ro-architect-brand.webp", image)
        for path in ["/assets/brand/android-icon-192x192.png",
                     "/assets/brand/android-icon-512x512.png",
                     "/assets/brand/maskable-icon.png"]:
            pwa.public_file(self.root, path).write_bytes(b"x" * (2 * 1024 * 1024 - 1))
        with self.assertRaisesRegex(ValueError, "5 MiB"):
            pwa.policy_paths(self.root)


if __name__ == "__main__":
    unittest.main()
