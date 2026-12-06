"""Validate the Environment origin contract and ARM readback gate."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import web_push_origins

SPEC = importlib.util.spec_from_file_location("verify_function_cors", Path(__file__).with_name("verify-function-cors.py"))
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)
ORIGIN = "https://rodrioliveira.com"
LEGACY = "https://rodri-oliveira-dev.github.io"


class PublicOriginTests(unittest.TestCase):
    def test_normalizes_and_removes_duplicates(self):
        with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": ORIGIN.upper(),
                                     "SITE_ADDITIONAL_ORIGINS": json.dumps([LEGACY.upper(), ORIGIN, LEGACY])}):
            self.assertEqual([ORIGIN, LEGACY], web_push_origins.expected_origins())

    def test_legacy_primary_can_keep_canonical_as_explicit_additional_origin(self):
        with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": LEGACY,
                                     "SITE_ADDITIONAL_ORIGINS": json.dumps([ORIGIN])}):
            self.assertEqual([LEGACY, ORIGIN], web_push_origins.expected_origins())

    def test_canonical_primary_needs_no_additional_origin(self):
        with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": ORIGIN, "SITE_ADDITIONAL_ORIGINS": "[]"}):
            self.assertEqual([ORIGIN], web_push_origins.expected_origins())

    def test_rejects_missing_and_unsafe_values(self):
        for primary, additional in (("", "[]"), (ORIGIN, ""), ("http://example.com", "[]"),
                                    ("https://user@example.com", "[]"), (ORIGIN, '["https://*.example.com"]'),
                                    (ORIGIN, '["https://example.com/path"]'), (ORIGIN, '["https://example.com:443"]'),
                                    ("https://rodrioliveira.com.evil.test", "[]"),
                                    (ORIGIN, '["https://www.rodrioliveira.com"]'),
                                    (ORIGIN, '["https://preview.example.com"]')):
            with self.subTest(primary=primary, additional=additional):
                with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": primary, "SITE_ADDITIONAL_ORIGINS": additional}):
                    with self.assertRaises(ValueError):
                        web_push_origins.expected_origins()

    def test_published_orchestration_origin_uses_published_contract_not_runtime_env(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            published = Path(directory)
            (published / ".github").mkdir()
            config = json.loads((root / ".github/site-domain.json").read_text(encoding="utf-8"))
            schema = json.loads((root / ".github/site-domain.schema.json").read_text(encoding="utf-8"))
            env_file = published / "github-env"
            for origin in (ORIGIN, LEGACY):
                with self.subTest(origin=origin):
                    config["canonicalOrigin"] = origin
                    schema["properties"]["canonicalOrigin"]["const"] = origin
                    (published / ".github/site-domain.json").write_text(json.dumps(config), encoding="utf-8")
                    (published / ".github/site-domain.schema.json").write_text(json.dumps(schema), encoding="utf-8")
                    env_file.write_text("", encoding="utf-8")
                    with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": "https://attacker.example"}):
                        web_push_origins.write_orchestration_env(published, env_file)
                    self.assertEqual(f'Notifications__AllowedOriginsJson=["{origin}"]\n',
                                     env_file.read_text(encoding="utf-8"))

    def test_published_orchestration_origin_fails_closed(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            published = Path(directory)
            (published / ".github").mkdir()
            env_file = published / "github-env"
            with self.assertRaises(ValueError):
                web_push_origins.write_orchestration_env(published, env_file)
            self.assertFalse(env_file.exists())
            config = json.loads((root / ".github/site-domain.json").read_text(encoding="utf-8"))
            schema = json.loads((root / ".github/site-domain.schema.json").read_text(encoding="utf-8"))
            config["canonicalOrigin"] = "https://attacker.example"
            schema["properties"]["canonicalOrigin"]["const"] = config["canonicalOrigin"]
            (published / ".github/site-domain.json").write_text(json.dumps(config), encoding="utf-8")
            (published / ".github/site-domain.schema.json").write_text(json.dumps(schema), encoding="utf-8")
            with self.assertRaises(ValueError):
                web_push_origins.write_orchestration_env(published, env_file)
            self.assertFalse(env_file.exists())

    def test_arm_readback_rejects_missing_or_credentialed_cors(self):
        argv = ["verify-function-cors.py", "--resource-id",
                "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-test/providers/Microsoft.Web/sites/func-test"]
        with patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": ORIGIN, "SITE_ADDITIONAL_ORIGINS": "[]"}), patch.object(sys, "argv", argv):
            for cors in ({"allowedOrigins": []},
                         {"allowedOrigins": [ORIGIN], "supportCredentials": True},
                         {"allowedOrigins": [ORIGIN, ORIGIN], "supportCredentials": False}):
                with self.subTest(cors=cors):
                    completed = type("Completed", (), {"stdout": json.dumps({"properties": {"cors": cors}})})()
                    with patch.object(VERIFY.subprocess, "run", return_value=completed):
                        with self.assertRaisesRegex(SystemExit, "Native CORS differs"):
                            VERIFY.main()


if __name__ == "__main__":
    unittest.main()
