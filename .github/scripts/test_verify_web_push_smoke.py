"""Regression tests for read-only Web Push smoke checks."""

import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("verify_web_push_smoke", Path(__file__).with_name("verify-web-push-smoke.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class WebPushSmokeTests(unittest.TestCase):
    def run_main(self, enabled, responses):
        arguments = ["verify-web-push-smoke.py", "--base-url", "https://function.azurewebsites.net",
                     "--public-enabled", str(enabled).lower()]
        with (patch.object(sys, "argv", arguments),
              patch.object(MODULE, "request", side_effect=responses) as mocked,
              patch.object(MODULE.time, "sleep")):
            MODULE.main()
        return mocked

    def test_disabled_release_checks_routes_without_writes(self):
        mocked = self.run_main(False, [
            (200, json.dumps({"status": "healthy"}).encode()),
            (200, json.dumps({"enabled": False}).encode()),
            (401, b""),
            (404, b""),
        ])
        self.assertEqual(mocked.call_args_list[-1].args, ("https://function.azurewebsites.net/api/subscriptions", "OPTIONS"))

    def test_enabled_release_validates_public_vapid_key(self):
        self.run_main(True, [
            (200, json.dumps({"status": "healthy"}).encode()),
            (200, json.dumps({"enabled": True, "vapidPublicKey": "A" * 87}).encode()),
            (403, b""),
        ])

    def test_enabled_release_rejects_invalid_public_key(self):
        with self.assertRaisesRegex(SystemExit, "VAPID public key"):
            self.run_main(True, [
                (200, json.dumps({"status": "healthy"}).encode()),
                (200, json.dumps({"enabled": True, "vapidPublicKey": "short"}).encode()),
            ])

    def test_admin_endpoint_must_reject_unauthenticated_request(self):
        with self.assertRaisesRegex(SystemExit, "Administrative endpoint"):
            self.run_main(False, [
                (200, json.dumps({"status": "healthy"}).encode()),
                (200, json.dumps({"enabled": False}).encode()),
                (200, b""),
            ])

    def test_health_retries_when_json_is_not_an_object(self):
        mocked = self.run_main(False, [
            (200, b"[]"),
            (200, json.dumps({"status": "healthy"}).encode()),
            (200, json.dumps({"enabled": False}).encode()),
            (401, b""),
            (404, b""),
        ])
        self.assertEqual(mocked.call_count, 5)

    def test_configuration_rejects_json_that_is_not_an_object(self):
        with self.assertRaisesRegex(SystemExit, "configuration smoke check failed"):
            self.run_main(False, [
                (200, json.dumps({"status": "healthy"}).encode()),
                (200, b"null"),
            ])


if __name__ == "__main__":
    unittest.main()
