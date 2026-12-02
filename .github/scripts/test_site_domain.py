"""Contract tests for the versioned domain roles and current public identity."""

import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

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

    def test_pre_cutover_roles_are_distinct_even_when_origins_match(self):
        legacy = "https://rodri-oliveira-dev.github.io"
        self.assertEqual(self.config["canonicalOrigin"], legacy)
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
            "http://rodri-oliveira-dev.github.io",
            "https://rodri-oliveira-dev.github.io/",
            "https://rodri-oliveira-dev.github.io.attacker.example",
            "https://user@rodri-oliveira-dev.github.io",
            "https://rodri-oliveira-dev.github.io:443",
            "https://rodri-oliveira-dev.github.io/path",
            "https://rodri-oliveira-dev.github.io?x=1",
            "https://rodri-oliveira-dev.github.io#fragment",
            "https://RODRI-OLIVEIRA-DEV.GITHUB.IO",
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
        target = self.config["migrationTargetOrigin"]
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        alternate = "{http://www.w3.org/1999/xhtml}link"
        urls = sitemap.findall(namespace + "url")
        self.assertEqual(len(urls), 26)
        for entry in urls:
            loc = entry.findtext(namespace + "loc")
            self.assertTrue(loc.startswith(canonical + "/"), loc)
            self.assertNotIn(target, ET.tostring(entry, encoding="unicode"))
            for link in entry.findall(alternate):
                self.assertTrue(link.attrib["href"].startswith(canonical + "/"))
            route = urlsplit(loc).path
            html_path = ROOT / route.lstrip("/") / "index.html"
            html = html_path.read_text(encoding="utf-8")
            self.assertIn('rel="canonical" href="' + loc + '"', html)
            self.assertIn('property="og:url" content="' + loc + '"', html)
            self.assertIn('name="twitter:image" content="' + canonical + "/", html)
        for relative in (
            "newsletter/feed.xml",
            ".well-known/ard.json",
            ".well-known/poppy.json",
            ".well-known/ai-catalog.json",
            "assets/contact/rodrigo-de-oliveira-pt-br.vcf",
            "assets/contact/rodrigo-de-oliveira-en-us.vcf",
            "assets/contact/rodrigo-de-oliveira-es.vcf",
        ):
            content = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(canonical, content, relative)
            self.assertNotIn(target, content, relative)


if __name__ == "__main__":
    unittest.main()
