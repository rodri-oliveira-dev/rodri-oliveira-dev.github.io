import importlib.util
import re
import json
import shutil
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("assemble_site", Path(__file__).with_name("assemble-site.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
fixture_spec = importlib.util.spec_from_file_location(
    "prepare_web_push_manual_fixture",
    Path(__file__).with_name("prepare-web-push-manual-fixture.py"),
)
fixture_module = importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixture_module)
server_spec = importlib.util.spec_from_file_location(
    "serve_test_site",
    Path(__file__).with_name("serve-test-site.py"),
)
server_module = importlib.util.module_from_spec(server_spec)
server_spec.loader.exec_module(server_module)
revision_spec = importlib.util.spec_from_file_location("pwa_revision", Path(__file__).with_name("pwa_revision.py"))
revision_module = importlib.util.module_from_spec(revision_spec)
revision_spec.loader.exec_module(revision_module)


class AssembleSiteTests(unittest.TestCase):
    def make_source(self, root: Path) -> Path:
        source = root / "source"
        source.mkdir()
        for relative in module.PUBLIC_PATHS:
            path = source / relative
            if relative != ".well-known" and "." in Path(relative).name:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("public", encoding="utf-8")
            else:
                path.mkdir(parents=True, exist_ok=True)
                public_file = "ard.json" if relative == ".well-known" else "index.html"
                (path / public_file).write_text("public", encoding="utf-8")
                if relative == ".well-known":
                    (path / "ai-catalog.json").write_text("catalog", encoding="utf-8")
                    public_skill = path / "agent-skills/discover-portfolio/SKILL.md"
                    public_skill.parent.mkdir(parents=True)
                    public_skill.write_text("public discovery skill", encoding="utf-8")
        for relative in module.PUBLIC_DOCS:
            path = source / "docs" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("public", encoding="utf-8")
        (source / "AGENTS.md").write_text("repository instructions", encoding="utf-8")
        internal_skill = source / ".agents/skills/portfolio-agent-readiness/SKILL.md"
        internal_skill.parent.mkdir(parents=True)
        internal_skill.write_text("internal maintenance skill", encoding="utf-8")
        (source / "backend").mkdir()
        (source / "backend" / "secret.txt").write_text("private", encoding="utf-8")
        draft = source / "content/articles/pt-BR/draft.md"
        draft.parent.mkdir(parents=True)
        draft.write_text("draft source", encoding="utf-8")
        (draft.parent / "draft-cover.webp").write_bytes(b"draft asset fixture")
        for directory in ("artigos", "en/articles", "es/articulos"):
            feed = source / directory / "feed.xml"
            feed.parent.mkdir(parents=True, exist_ok=True)
            feed.write_text("<rss><channel/></rss>", encoding="utf-8")
            rss_page = source / directory / "rss/index.html"
            rss_page.parent.mkdir()
            rss_page.write_text("<main>RSS</main>", encoding="utf-8")
        return source

    def test_copies_allowlist_and_excludes_repository_internals(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_source(root)
            destination = root / "site"
            module.assemble(source, destination)
            self.assertTrue((destination / "index.html").is_file())
            self.assertEqual((destination / "404.html").read_bytes(), (source / "404.html").read_bytes())
            self.assertEqual((destination / "llms.txt").read_bytes(), (source / "llms.txt").read_bytes())
            self.assertTrue((destination / "privacidade-web-push/index.html").is_file())
            self.assertTrue((destination / "notificacoes/index.html").is_file())
            self.assertFalse((destination / "publicacoes/index.html").exists())
            self.assertTrue((destination / "artigos/index.html").is_file())
            self.assertTrue((destination / "artigos/feed.xml").is_file())
            self.assertTrue((destination / "en/articles/feed.xml").is_file())
            self.assertTrue((destination / "es/articulos/feed.xml").is_file())
            for directory in ("artigos", "en/articles", "es/articulos"):
                self.assertTrue((destination / directory / "rss/index.html").is_file())
            self.assertTrue((destination / ".well-known/ard.json").is_file())
            self.assertEqual((destination / ".well-known/ai-catalog.json").read_text(encoding="utf-8"), "catalog")
            public_skill = ".well-known/agent-skills/discover-portfolio/SKILL.md"
            self.assertEqual((destination / public_skill).read_bytes(), (source / public_skill).read_bytes())
            self.assertFalse((destination / ".agents").exists())
            self.assertTrue((destination / "docs/contracts/webmcp-services.v1.json").is_file())
            self.assertFalse((destination / "backend").exists())
            self.assertFalse((destination / "content").exists())
            self.assertFalse((destination / "content/articles/pt-BR/draft-cover.webp").exists())
            self.assertFalse((destination / "AGENTS.md").exists())

    def test_rejects_symlink_in_public_tree(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_source(root)
            try:
                (source / "assets" / "link").symlink_to(source / "index.html")
            except OSError:
                self.skipTest("Symlinks are unavailable")
            with self.assertRaisesRegex(RuntimeError, "symlinks"):
                module.assemble(source, root / "site")

    def test_rejects_symlink_in_public_file_ancestor(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_source(root)
            external = root / "external-contracts"
            external.mkdir()
            (external / "webmcp-services.v1.json").write_text("private", encoding="utf-8")
            contracts = source / "docs" / "contracts"
            (contracts / "webmcp-services.v1.json").unlink()
            contracts.rmdir()
            try:
                contracts.symlink_to(external, target_is_directory=True)
            except OSError:
                self.skipTest("Symlinks are unavailable")
            with self.assertRaisesRegex(RuntimeError, "symlinks"):
                module.assemble(source, root / "site")

    def test_manual_web_push_fixture_is_mock_only_and_not_public(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "fixture"
            fixture_module.prepare(destination)
            files = sorted(
                path.relative_to(destination).as_posix()
                for path in destination.rglob("*")
                if path.is_file()
            )
            self.assertEqual(files, sorted(fixture_module.FILES.values()))
            html = (destination / "index.html").read_text(encoding="utf-8")
            for stylesheet in re.findall(r'<link rel="stylesheet" href="/([^"]+)"', html):
                self.assertIn(stylesheet, files)
            script = (destination / "web-push-manual.mjs").read_text(encoding="utf-8")
            self.assertNotIn("Notification.requestPermission", script)
            self.assertNotIn("PushManager", script)
            self.assertNotIn("fetch(", script)
            self.assertNotIn(".github", module.PUBLIC_PATHS)
            self.assertTrue(server_module.TestSiteHandler.extensions_map[".mjs"].startswith("text/javascript"))

    def test_manual_web_push_fixture_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(FileExistsError):
                fixture_module.prepare(Path(temporary))

    def test_shell_revision_detects_changed_and_missing_resources(self):
        root = Path(__file__).resolve().parents[2]
        revision_module.verify(root)
        with tempfile.TemporaryDirectory() as temporary:
            copy = Path(temporary)
            shutil.copy2(root / "sw.js", copy / "sw.js")
            (copy / ".github").mkdir()
            shutil.copy2(root / revision_module.POLICY, copy / revision_module.POLICY)
            policy = json.loads((root / revision_module.POLICY).read_text(encoding="utf-8"))
            for route in ("/artigos/", "/en/articles/", "/es/articulos/", "/case-studies/adr-guard/",
                          *policy["excluded_redirects"]):
                source = revision_module.public_file(root, route)
                target = copy / source.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            for url in revision_module.shell_paths((root / "sw.js").read_text(encoding="utf-8")):
                source = revision_module.public_file(root, url)
                target = copy / source.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            revision_module.verify(copy)
            english = copy / "en/index.html"
            english.write_bytes(english.read_bytes().replace(b"\n", b"\r\n"))
            with self.assertRaisesRegex(ValueError, "CRLF"):
                revision_module.verify(copy)
            revision_module.normalize_shell_line_endings(copy)
            revision_module.verify(copy)
            (copy / "index.html").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale"):
                revision_module.verify(copy)
            (copy / "en/index.html").unlink()
            with self.assertRaisesRegex(ValueError, "inventory"):
                revision_module.verify(copy)


if __name__ == "__main__":
    unittest.main()
