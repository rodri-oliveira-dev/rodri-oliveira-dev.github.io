import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("web-push-manual-test.py")
SPEC = importlib.util.spec_from_file_location("web_push_manual_test", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ManualWebPushWorkflowTests(unittest.TestCase):
    def environment(self):
        return {
            "GITHUB_REF": "refs/heads/main",
            "CONFIRMATION": "SEND-TEST-PUSH",
            "WEB_PUSH_REAL_PROCESSING_ENABLED": "true",
            "WEB_PUSH_SENDER_ENABLED": "true",
            "WEB_PUSH_MANUAL_TEST_ENABLED": "true",
            "TITLE": "Teste de notificação",
            "BODY": "Validando o Web Push do meu portfólio.",
            "TARGET_URL": "https://rodri-oliveira-dev.github.io/",
            "WEB_PUSH_TEST_SUBSCRIPTION_ID": "sub_" + "A" * 43,
            "WEB_PUSH_MANUAL_TEST_API_URL": "https://function.azurewebsites.net",
        }

    def test_validates_the_protected_contract(self):
        with patch.dict(os.environ, self.environment(), clear=True):
            MODULE.validate()

    def test_rejects_non_main_and_wrong_confirmation(self):
        values = self.environment() | {"GITHUB_REF": "refs/heads/feature", "CONFIRMATION": "yes"}
        with patch.dict(os.environ, values, clear=True):
            with self.assertRaises(ValueError):
                MODULE.validate()

    def test_rejects_missing_recipient_and_disabled_switch(self):
        values = self.environment() | {"WEB_PUSH_TEST_SUBSCRIPTION_ID": "", "WEB_PUSH_MANUAL_TEST_ENABLED": "false"}
        with patch.dict(os.environ, values, clear=True):
            with self.assertRaises(ValueError):
                MODULE.validate()

    def test_rejects_destination_outside_the_allowlist(self):
        with patch.dict(os.environ, self.environment() | {"TARGET_URL": "https://example.com/"}, clear=True):
            with self.assertRaises(ValueError):
                MODULE.validate()


if __name__ == "__main__":
    unittest.main()
