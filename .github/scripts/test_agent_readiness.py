import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlparse
from editorial_content import load_articles as load_authorial_articles

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "sync_agent_readiness", Path(__file__).with_name("sync-agent-readiness.py")
)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class AgentReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = sync.load_config()
        cls.domain = sync.load_domain_config()
        cls.index = json.loads((ROOT / ".well-known/agent-skills/index.json").read_text(encoding="utf-8"))
        cls.ard = json.loads((ROOT / ".well-known/ard.json").read_text(encoding="utf-8"))
        cls.poppy = json.loads((ROOT / ".well-known/poppy.json").read_text(encoding="utf-8"))
        cls.catalog = json.loads((ROOT / ".well-known/ai-catalog.json").read_text(encoding="utf-8"))

    def test_generated_artifacts_are_deterministic(self):
        for path, expected in sync.build_outputs().items():
            self.assertEqual(path.read_bytes(), expected, path)

    def test_llms_indexes_all_localized_public_skill_pages(self):
        text = (ROOT / "llms.txt").read_text(encoding="utf-8")
        origin = self.domain["canonicalOrigin"]
        published = load_authorial_articles(ROOT)
        self.assertTrue(text.startswith(f"# {self.config['identity']['name']}\n\n> "))
        self.assertEqual(sum(line.startswith("## ") for line in text.splitlines()),
                         len(self.config["skills"]) + 2 + bool(published))
        for entry in self.index["skills"]:
            skill = (ROOT / entry["url"].lstrip("/")).read_text(encoding="utf-8")
            for path in re.findall(r"\]\((/[^)\s]*)\)", skill):
                self.assertIn(f"]({origin}{path})", text)
        urls = re.findall(r"\]\((https://[^)\s]+)\)", text)
        self.assertEqual(len(urls), 28 + len(published))
        for article in published:
            self.assertIn(f"]({origin}{article['url']})", text)
        self.assertTrue(all(url.startswith(origin + "/") for url in urls))
        self.assertIn(f"]({origin}/sitemap.xml)", text)
        self.assertIn(f"]({origin}/.well-known/agent-skills/index.json)", text)
        self.assertIn(f"]({origin}/.well-known/ard.json)", text)
        self.assertLess(urls.index(f"{origin}/.well-known/ai-catalog.json"),
                        urls.index(f"{origin}/.well-known/ard.json"))
        self.assertNotIn(self.domain["legacyOrigin"], text)
        self.assertNotIn("/.github/", text)
        self.assertNotIn("/.agents/", text)

    def test_llms_identifies_the_canonical_person_and_book(self):
        origin = self.domain["canonicalOrigin"]
        text = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("## Professional identity", text)
        for route in ("/#about", "/en/#about", "/es/#about", "/case-studies/engenharia-dotnet/",
                      "/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"):
            self.assertIn(f"]({origin}{route})", text)
            page = ROOT / urlparse(route).path.lstrip("/") / "index.html"
            self.assertTrue(page.is_file(), route)
            if urlparse(route).fragment:
                self.assertIn(f'id="{urlparse(route).fragment}"', page.read_text(encoding="utf-8"))
        self.assertIn("canonical Person JSON-LD", text)

    def test_authorial_titles_escape_markdown_link_delimiters(self):
        article = {"id": "escaped", "status": "published", "title": "A \\ [B]",
                   "language": "en", "url": "/en/articles/escaped/", "published_at": "2026-12-14"}
        text = sync.build_llms(self.config, self.domain["canonicalOrigin"], [article]).decode("utf-8")
        self.assertIn(r"[A \\ \[B\] (en)]", text)

    def test_discovery_index_and_digests_match_public_skills(self):
        self.assertEqual(
            self.index["$schema"],
            "https://schemas.agentskills.io/discovery/0.2.0/schema.json",
        )
        expected_names = [item["name"] for item in self.config["skills"]]
        public_dir = ROOT / ".well-known/agent-skills"
        self.assertEqual(set(expected_names), {skill.parent.name for skill in public_dir.glob("*/SKILL.md")})
        self.assertEqual([item["name"] for item in self.index["skills"]], expected_names)
        for entry in self.index["skills"]:
            self.assertEqual(entry["type"], "skill-md")
            self.assertRegex(entry["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            self.assertTrue(entry["url"].startswith("/.well-known/agent-skills/"))
            artifact = ROOT / entry["url"].lstrip("/")
            digest = "sha256:" + hashlib.sha256(artifact.read_bytes()).hexdigest()
            self.assertEqual(entry["digest"], digest)
            frontmatter = sync.parse_frontmatter(artifact)
            self.assertEqual(frontmatter["name"], entry["name"])
            self.assertEqual(frontmatter["description"], entry["description"])
            self.assertNotIn("scripts/", artifact.read_text(encoding="utf-8"))

    def test_skill_page_references_exist_and_cover_all_locales(self):
        origin = self.domain["canonicalOrigin"]
        for entry in self.index["skills"]:
            artifact = ROOT / entry["url"].lstrip("/")
            text = artifact.read_text(encoding="utf-8")
            self.assertIn("pt-BR", text)
            self.assertIn("en:", text)
            self.assertIn("es-419", text)
            paths = re.findall(r"\]\((/[^)\s]*)\)", text)
            self.assertEqual(len(paths), {"discover-articles": 4, "discover-projects": 6}.get(entry["name"], 3))
            for path in paths:
                url = origin + path
                parsed = urlparse(url)
                relative = parsed.path.lstrip("/")
                page = ROOT / relative / "index.html" if relative else ROOT / "index.html"
                self.assertTrue(page.is_file(), url)
                if parsed.fragment:
                    self.assertIn(f'id="{parsed.fragment}"', page.read_text(encoding="utf-8"))

    def test_portuguese_authorial_discovery_keeps_an_explicit_newsletter_link(self):
        origin = self.domain["canonicalOrigin"]
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        articles = llms.split("## Discover articles\n\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"[artigos autorais (pt-BR)]({origin}/artigos/)", articles.splitlines()[0])
        self.assertIn(f"[Café com código on LinkedIn (pt-BR)]({origin}/#writing)", articles)

    def test_ard_legacy_envelope_matches_index(self):
        entries = self.ard["entries"]
        self.assertEqual(len(entries), len(self.index["skills"]))
        self.assertEqual(set(self.ard), {"entries"})
        by_name = {entry["name"]: entry for entry in self.index["skills"]}
        identifiers = set()
        for entry in entries:
            self.assertEqual(entry["@context"], "https://agenticresourcediscovery.org/context/v1")
            canonical_host = urlparse(self.domain["canonicalOrigin"]).hostname
            self.assertRegex(entry["identifier"], rf"^urn:air:{re.escape(canonical_host)}:skill:[a-z0-9-]+$")
            self.assertNotIn(entry["identifier"], identifiers)
            identifiers.add(entry["identifier"])
            self.assertEqual(entry["type"], "application/agent-skills+md")
            self.assertEqual(urlparse(entry["url"]).scheme, "https")
            self.assertGreaterEqual(len(entry["representativeQueries"]), 2)
            self.assertLessEqual(len(entry["representativeQueries"]), 5)
            self.assertTrue(all(query.strip() for query in entry["representativeQueries"]))
            name = entry["identifier"].rsplit(":", 1)[1]
            self.assertEqual(entry["url"], self.domain["canonicalOrigin"] + by_name[name]["url"])
            self.assertEqual(entry["description"], by_name[name]["description"])
            self.assertEqual(entry["representativeQueries"],
                             next(skill["representative_queries"] for skill in self.config["skills"]
                                  if skill["name"] == name))

    def test_ai_catalog_v1_is_compatible_projection_of_ard(self):
        self.assertEqual(set(self.catalog), {"specVersion", "host", "entries"})
        self.assertEqual(self.catalog["specVersion"], "1.0")
        identity = self.config["identity"]
        origin = self.domain["canonicalOrigin"]
        self.assertEqual(
            self.catalog["host"],
            {"displayName": identity["name"], "logoUrl": origin + identity["logo_path"]},
        )
        expected = [
            {key: value for key, value in entry.items() if key != "@context"}
            for entry in self.ard["entries"]
        ]
        self.assertEqual(self.catalog["entries"], expected)
        self.assertEqual(len(self.catalog["entries"]), len(self.index["skills"]))
        self.assertEqual(len({entry["identifier"] for entry in expected}), len(expected))
        for entry in self.catalog["entries"]:
            self.assertEqual(
                set(entry),
                {"identifier", "displayName", "type", "url", "description",
                 "representativeQueries", "capabilities"},
            )
            self.assertNotIn("data", entry)
            self.assertEqual(entry["type"], "application/agent-skills+md")
            parsed = urlparse(entry["url"])
            self.assertEqual(f"{parsed.scheme}://{parsed.netloc}", origin)
            self.assertTrue(parsed.path.startswith("/.well-known/agent-skills/"))
            self.assertTrue((ROOT / parsed.path.lstrip("/")).is_file())
            self.assertGreaterEqual(len(entry["representativeQueries"]), 2)
            self.assertLessEqual(len(entry["representativeQueries"]), 5)
        self.assertNotIn(self.domain["legacyOrigin"], json.dumps(self.catalog))

    def test_book_skill_links_canonical_pages_and_names_the_language_of_the_work(self):
        origin = self.domain["canonicalOrigin"]
        skill = next(item for item in self.index["skills"] if item["name"] == "discover-book")
        text = (ROOT / skill["url"].lstrip("/")).read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("Brazilian Portuguese (pt-BR)", text)
        self.assertIn(f"]({origin}{skill['url']})", llms)
        for language, route in sync.BOOK_ROUTES.items():
            self.assertRegex(text, rf"(?m)^- {language}: \[[^\]]+\]\({re.escape(route)}\)$")
            page = (ROOT / route.lstrip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'<link rel="canonical" href="{origin}{route}">', page)
            structured = re.search(r'<script type="application/ld\+json">(.*?)</script>', page)
            nodes = json.loads(structured[1])["@graph"]
            self.assertEqual(next(node for node in nodes if node["@type"] == "Book")["inLanguage"], "pt-BR")

    def test_poppy_v1_is_website_only(self):
        self.assertEqual(self.poppy["protocol_version"], "1.0")
        self.assertEqual(
            self.poppy["organization"]["domain"],
            urlparse(self.domain["canonicalOrigin"]).hostname,
        )
        self.assertEqual(self.poppy["web"], {})
        self.assertEqual(set(self.poppy), {"protocol_version", "organization", "web"})
        self.assertEqual(urlparse(self.poppy["organization"]["logo_uri"]).scheme, "https")

    def test_robots_has_exactly_the_approved_policy(self):
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assert_valid_robots(robots)
        policy = "Content-Signal: search=yes, ai-input=yes, ai-train=no"
        self.assertEqual(robots.count("Content-Signal:"), 1)
        self.assertIn(policy, robots.splitlines())
        self.assertIn("Allow: /", robots.splitlines())
        self.assertIn(f"Sitemap: {self.domain['canonicalOrigin']}/sitemap.xml", robots.splitlines())

    def test_robots_rejects_an_empty_user_agent(self):
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        malformed = robots.replace("User-agent: *", "User-agent:")
        with self.assertRaises(AssertionError):
            self.assert_valid_robots(malformed)

    def assert_valid_robots(self, robots):
        directives = [
            line.strip()
            for line in robots.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertTrue(directives)
        for directive in directives:
            self.assertRegex(directive, r"^[A-Za-z][A-Za-z-]*:\s+\S.*$")
        self.assertIn("User-agent: *", directives)

    def test_pages_upload_includes_hidden_agent_contracts(self):
        workflow = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        upload = workflow.split("actions/upload-pages-artifact@", 1)[1].split("\n\n", 1)[0]
        self.assertIn("path: ${{ runner.temp }}/pages-site", upload)
        self.assertIn("include-hidden-files: true", upload)

    def test_lighthouse_delegates_only_the_incompatible_robots_audit(self):
        config = (ROOT / "lighthouserc.cjs").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/site-validation.yml").read_text(encoding="utf-8")
        self.assertIn('skipAudits: ["robots-txt"]', config)
        self.assertEqual(config.count("skipAudits:"), 1)
        self.assertIn('"categories:seo": ["error", { minScore: 0.95', config)
        self.assertIn("test_agent_readiness.py", workflow)

    def test_operational_skills_are_not_published(self):
        serialized = json.dumps(self.index) + json.dumps(self.ard) + json.dumps(self.catalog)
        self.assertNotIn(".agents/skills", serialized)


if __name__ == "__main__":
    unittest.main()
