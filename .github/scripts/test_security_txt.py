"""Validate the public security.txt contract without network access."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from site_domain import load_domain_config

ROOT = Path(__file__).resolve().parents[2]
SECURITY_TXT = ROOT / ".well-known" / "security.txt"
REPOSITORY = "rodri-oliveira-dev/rodri-oliveira-dev.github.io"


class SecurityTxtTests(unittest.TestCase):
    def test_rfc9116_fields_and_expiration(self):
        content = SECURITY_TXT.read_text(encoding="utf-8")
        self.assertNotIn("\r", content)
        self.assertTrue(content.endswith("\n"))
        fields = {}
        for line in content.splitlines():
            self.assertRegex(line, r"^[A-Za-z-]+: .+$")
            key, value = line.split(": ", 1)
            fields.setdefault(key, []).append(value)

        contact = f"https://github.com/{REPOSITORY}/security/advisories/new"
        self.assertEqual(fields["Contact"], [contact])
        origins = load_domain_config()
        expected = [origins["canonicalOrigin"]]
        if origins["legacyOrigin"] != origins["canonicalOrigin"]:
            expected.append(origins["legacyOrigin"])
        self.assertEqual(fields["Canonical"], [
            origin + "/.well-known/security.txt" for origin in expected
        ])
        self.assertEqual(fields["Policy"], [
            f"https://github.com/{REPOSITORY}/blob/main/SECURITY.md"
        ])
        self.assertEqual(fields["Preferred-Languages"], ["pt-BR, en, es"])
        self.assertEqual(len(fields["Expires"]), 1)
        self.assertRegex(fields["Expires"][0], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        expiry = datetime.fromisoformat(fields["Expires"][0].replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        self.assertGreater(expiry, now + timedelta(days=30))
        self.assertLess(expiry, now + timedelta(days=365))
        self.assertTrue((ROOT / "SECURITY.md").is_file())

    def test_public_allowlist_contains_security_txt(self):
        source = (ROOT / ".github" / "scripts" / "assemble-site.py").read_text(encoding="utf-8")
        self.assertIn('".well-known"', source)
        self.assertTrue(SECURITY_TXT.is_file())


if __name__ == "__main__":
    unittest.main()
