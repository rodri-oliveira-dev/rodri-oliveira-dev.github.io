"""Contract tests for the versioned domain roles and current public identity."""

import json
import os
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from editorial_content import ROUTES, load_articles
from book_catalog import ROUTES as BOOK_ROUTES, RSS_ROUTE as BOOK_RSS_ROUTE
from site_domain import (
    ROOT,
    SCHEMA_PATH,
    _read_json,
    load_domain_config,
    validate_domain_config,
)


class SiteDomainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_domain_config()
        cls.schema = _read_json(SCHEMA_PATH)

    def test_canonical_roles_preserve_legacy_hosting_and_target(self):
        legacy = "https://rodri-oliveira-dev.github.io"
        self.assertEqual(self.config["canonicalOrigin"], "https://rodrioliveira.com")
        self.assertEqual(self.config["legacyOrigin"], legacy)
        self.assertEqual(self.config["hostingOrigin"], legacy)
        self.assertEqual(self.config["migrationTargetOrigin"], "https://rodrioliveira.com")

    def test_rejects_missing_extra_and_invalid_origins(self):
        for role in self.config:
            with self.subTest(role=role, case="missing"):
                invalid = dict(self.config)
                del invalid[role]
                with self.assertRaises(ValueError):
                    validate_domain_config(invalid, self.schema)
        with self.assertRaises(ValueError):
            validate_domain_config({**self.config, "azureEndpoint": "secret"}, self.schema)
        attacks = [
            "",
            None,
            "http://rodrioliveira.com",
            "https://rodrioliveira.com/",
            "https://rodrioliveira.com.attacker.example",
            "https://user@rodrioliveira.com",
            "https://rodrioliveira.com:443",
            "https://rodrioliveira.com/path",
            "https://rodrioliveira.com?x=1",
            "https://rodrioliveira.com#fragment",
            "https://RODRIOLIVEIRA.COM",
        ]
        for value in attacks:
            with self.subTest(value=value):
                invalid = dict(self.config)
                invalid["canonicalOrigin"] = value
                with self.assertRaises(ValueError):
                    validate_domain_config(invalid, self.schema)

    def test_schema_change_cannot_silently_accept_other_host(self):
        invalid = json.loads(json.dumps(self.schema))
        invalid["properties"]["canonicalOrigin"]["const"] = "https://attacker.example"
        with self.assertRaises(ValueError):
            validate_domain_config(self.config, invalid)

    def test_backend_environment_cannot_change_public_identity(self):
        with patch.dict(
            os.environ,
            {
                "SITE_PUBLIC_ORIGIN": "https://rodrioliveira.com",
                "SITE_ADDITIONAL_ORIGINS": '["https://attacker.example"]',
            },
        ):
            self.assertEqual(load_domain_config(), self.config)

    def test_duplicate_keys_and_missing_file_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "site-domain.json"
            config_path.write_text(
                '{"canonicalOrigin":"https://a.example","canonicalOrigin":"https://b.example"}',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_domain_config(config_path)
            config_path.unlink()
            with self.assertRaises(ValueError):
                load_domain_config(config_path)

    def test_current_sitemap_html_and_derivatives_use_canonical_origin(self):
        canonical = self.config["canonicalOrigin"]
        legacy = self.config["legacyOrigin"]
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        alternate = "{http://www.w3.org/1999/xhtml}link"
        urls = sitemap.findall(namespace + "url")
        articles = load_articles(ROOT)
        editorial_routes = {article["url"] for article in articles}
        editorial_routes.update(ROUTES[article["language"]] for article in articles)
        editorial_routes.update(BOOK_ROUTES.values())
        locations = {entry.findtext(namespace + "loc") for entry in urls}
        self.assertEqual(len(locations), len(urls))
        self.assertEqual(len(urls), 32 + len(editorial_routes))
        for retired in ("/publicacoes/", "/en/publications/", "/es/publicaciones/"):
            self.assertNotIn(canonical + retired, locations)
            self.assertNotIn(canonical + retired, ET.tostring(sitemap, encoding="unicode"))
        self.assertLessEqual({canonical + route for route in editorial_routes}, locations)
        for entry in urls:
            loc = entry.findtext(namespace + "loc")
            self.assertTrue(loc.startswith(canonical + "/"), loc)
            self.assertNotIn(legacy, ET.tostring(entry, encoding="unicode"))
            for link in entry.findall(alternate):
                self.assertTrue(link.attrib["href"].startswith(canonical + "/"))
            route = urlsplit(loc).path
            html_path = ROOT / route.lstrip("/") / "index.html"
            html = html_path.read_text(encoding="utf-8")
            self.assertIn('rel="canonical" href="' + loc + '"', html)
            self.assertIn('property="og:url" content="' + loc + '"', html)
            self.assertIn('property="og:image" content="' + canonical + "/", html)
            if "/case-studies/" not in route:
                self.assertIn('name="twitter:image" content="' + canonical + "/", html)
        for relative in (
            "newsletter/feed.xml",
            BOOK_RSS_ROUTE.lstrip("/"),
            ".well-known/ard.json",
            ".well-known/poppy.json",
            ".well-known/ai-catalog.json",
            "assets/contact/rodrigo-de-oliveira-pt-br.vcf",
            "assets/contact/rodrigo-de-oliveira-en-us.vcf",
            "assets/contact/rodrigo-de-oliveira-es.vcf",
        ):
            content = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(canonical, content, relative)
            self.assertNotIn(legacy, content, relative)

    def test_resume_contact_link_text_matches_canonical_origin(self):
        canonical = self.config["canonicalOrigin"]
        for relative, suffix in (
            ("curriculo/index.html", ""),
            ("en/resume/index.html", "/en"),
            ("es/curriculo/index.html", "/es"),
        ):
            with self.subTest(page=relative):
                html = (ROOT / relative).read_text(encoding="utf-8")
                href = canonical + suffix + "/"
                label = urlsplit(canonical).netloc + suffix
                self.assertRegex(
                    html,
                    r'<a href="' + re.escape(href) + r'">(?:<svg\b[^>]*>[\s\S]*?</svg>)?'
                    + re.escape(label) + r'</a>',
                )

    def test_canonical_host_links_resolve_to_versioned_local_files(self):
        canonical = self.config["canonicalOrigin"]
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        pages = [ROOT / urlsplit(entry.findtext(namespace + "loc")).path.lstrip("/") / "index.html"
                 for entry in sitemap.findall(namespace + "url")]
        pages.append(ROOT / "pt-br/index.html")
        for page in pages:
            html = page.read_text(encoding="utf-8")
            # CSP source expressions are validated by the edge policy suite.
            html = re.sub(r'<meta\s+http-equiv="Content-Security-Policy"\s+content="[^"]*"\s*/?>', "", html)
            for raw in re.findall(re.escape(canonical) + r'[^\s"\'<>]*', html):
                with self.subTest(page=page.relative_to(ROOT), url=raw):
                    parsed = urlsplit(raw)
                    self.assertEqual(urlsplit(canonical).netloc, parsed.netloc)
                    self.assertFalse(parsed.query)
                    self.assertTrue(parsed.path.startswith("/"))
                    self.assertNotIn("//", parsed.path)
                    self.assertNotIn("%", parsed.path)
                    self.assertNotIn("\\", parsed.path)
                    self.assertFalse({".", ".."} & set(parsed.path.split("/")))
                    if parsed.path in {"/repo-status-dashboard/", "/dotnet-observability-lab/"}:
                        continue  # Separate project sites inherit this Pages custom domain.
                    target = ROOT / parsed.path.lstrip("/")
                    if parsed.path.endswith("/"):
                        target /= "index.html"
                    self.assertTrue(target.is_file(), raw)

    def test_project_pages_link_to_inherited_custom_domain(self):
        canonical = self.config["canonicalOrigin"]
        legacy = self.config["hostingOrigin"]
        for slug, project in (("repo-control-center", "repo-status-dashboard"),
                              ("dotnet-observability-lab", "dotnet-observability-lab")):
            for locale in ("", "en/", "es/"):
                page = ROOT / locale / "case-studies" / slug / "index.html"
                html = page.read_text(encoding="utf-8")
                self.assertEqual(2, html.count(f'href="{canonical}/{project}/"'), page)
                self.assertNotIn(f'href="{legacy}/{project}/"', html)


if __name__ == "__main__":
    unittest.main()
