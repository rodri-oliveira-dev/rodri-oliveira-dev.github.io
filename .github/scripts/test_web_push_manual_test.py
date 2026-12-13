import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("web-push-manual-test.py")
SPEC = importlib.util.spec_from_file_location("web_push_manual_test", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ManualWebPushWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.evidence_path = str(Path(temporary.name) / "evidence.json")

    def environment(self):
        return {
            "GITHUB_REF": "refs/heads/main",
            "CONFIRMATION": "SEND-TEST-PUSH",
            "WEB_PUSH_REAL_PROCESSING_ENABLED": "true",
            "WEB_PUSH_SENDER_ENABLED": "true",
            "WEB_PUSH_MANUAL_TEST_ENABLED": "true",
            "TITLE": "Teste de notificação",
            "BODY": "Validando o Web Push do meu portfólio.",
            "TARGET_URL": "https://rodrioliveira.com/",
            "WEB_PUSH_TEST_SUBSCRIPTION_ID": "sub_" + "A" * 43,
            "WEB_PUSH_MANUAL_TEST_API_URL": "https://function.azurewebsites.net",
            "WEB_PUSH_MANUAL_TEST_AUDIENCE": "22222222-2222-2222-2222-222222222222",
            "WEB_PUSH_MANUAL_TEST_RESOURCE": "api://00000000-0000-0000-0000-000000000000/portfolio-web-push-manual-test-dev",
            "GITHUB_RUN_ID": "12345678",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": "a" * 40,
            "WEB_PUSH_EVIDENCE_PATH": self.evidence_path,
        }

    def test_validates_the_protected_contract(self):
        with patch.dict(os.environ, self.environment(), clear=True):
            MODULE.validate()

    def test_rejects_non_main_and_wrong_confirmation(self):
        values = self.environment() | {"GITHUB_REF": "refs/heads/feature", "CONFIRMATION": "yes"}
        with patch.dict(os.environ, values, clear=True):
            with self.assertRaises(ValueError):
                MODULE.validate()

    def test_public_preflight_needs_no_environment_secret_or_switch(self):
        values = {
            "GITHUB_REF": "refs/heads/main",
            "CONFIRMATION": "SEND-TEST-PUSH",
            "TITLE": "Teste",
            "BODY": "Validando.",
            "TARGET_URL": "https://rodrioliveira.com/",
        }
        with patch.dict(os.environ, values, clear=True):
            MODULE.validate_public_inputs()

    def test_rejects_missing_recipient_and_disabled_switch(self):
        values = self.environment() | {"WEB_PUSH_TEST_SUBSCRIPTION_ID": "", "WEB_PUSH_MANUAL_TEST_ENABLED": "false"}
        with patch.dict(os.environ, values, clear=True):
            with self.assertRaises(ValueError):
                MODULE.validate()

    def test_rejects_destination_outside_the_allowlist(self):
        for target in ("https://example.com/", "https://rodrioliveira.com.evil.test/",
                       "https://user@rodrioliveira.com/", "https://rodrioliveira.com:443/",
                       "https://rodrioliveira.com/case-studies/../admin/"):
            with self.subTest(target=target), patch.dict(os.environ, self.environment() | {"TARGET_URL": target}, clear=True):
                with self.assertRaises(ValueError):
                    MODULE.validate()

    def test_legacy_destination_remains_an_explicit_compatibility_target(self):
        with patch.dict(os.environ, self.environment() | {"TARGET_URL": "https://rodri-oliveira-dev.github.io/"}, clear=True):
            MODULE.validate()

    def test_server_error_is_reported_as_uncertain_instead_of_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            values = self.environment() | {"GITHUB_STEP_SUMMARY": str(summary)}
            with patch.dict(os.environ, values, clear=True), \
                    patch.object(MODULE, "token", return_value="token"), \
                    patch.object(MODULE, "request_json", side_effect=[(200, {"enabled": True}), (503, {})]):
                with self.assertRaisesRegex(RuntimeError, "uncertain"):
                    MODULE.send()
            text = summary.read_text(encoding="utf-8")
            self.assertIn("resultado incerto", text)
            self.assertNotIn("Aceitação: rejeitada", text)
            evidence = json.loads(Path(self.evidence_path).read_text(encoding="utf-8"))
            self.assertEqual(evidence["observedStatus"], "RequestUncertain")
            self.assertIsNone(evidence["correlationId"])

    def test_accepted_response_without_correlation_remains_uncertain(self):
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            values = self.environment() | {"GITHUB_STEP_SUMMARY": str(summary)}
            with patch.dict(os.environ, values, clear=True), \
                    patch.object(MODULE, "token", return_value="token"), \
                    patch.object(MODULE, "request_json", side_effect=[(200, {"enabled": True}), (202, {})]):
                with self.assertRaisesRegex(RuntimeError, "uncertain"):
                    MODULE.send()
            self.assertEqual(json.loads(Path(self.evidence_path).read_text())["observedStatus"], "RequestUncertain")

    def test_accepted_correlation_is_written_before_polling_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            values = self.environment() | {"GITHUB_STEP_SUMMARY": str(summary)}
            responses = [(200, {"enabled": True}), (202, {"correlationId": "corr_" + "A" * 24, "status": "Accepted"})]
            with patch.dict(os.environ, values, clear=True), \
                    patch.object(MODULE, "token", return_value="token"), \
                    patch.object(MODULE, "request_json", side_effect=responses + [TimeoutError()]), \
                    patch.object(MODULE.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, "observation failed"):
                    MODULE.send()
            text = summary.read_text(encoding="utf-8")
            self.assertIn("corr_" + "A" * 24, text)
            self.assertIn("polling indisponível", text)
            evidence = json.loads(Path(self.evidence_path).read_text(encoding="utf-8"))
            self.assertEqual(evidence["correlationId"], "corr_" + "A" * 24)
            self.assertEqual(evidence["observedStatus"], "ObservationUnavailable")
            self.assertNotIn("subscriptionId", evidence)

    def test_closed_window_stops_before_post(self):
        with patch.dict(os.environ, self.environment(), clear=True), \
                patch.object(MODULE, "token", return_value="token"), \
                patch.object(MODULE, "request_json", return_value=(200, {"enabled": False})) as request:
            with self.assertRaisesRegex(RuntimeError, "window is closed"):
                MODULE.send()
            self.assertEqual(request.call_count, 1)
            self.assertEqual(request.call_args.args[0], "GET")

    def test_status_unauthorized_is_not_reported_as_successful_api_auth(self):
        with patch.dict(os.environ, self.environment(), clear=True), \
                patch.object(MODULE, "token", return_value="token"), \
                patch.object(MODULE, "request_json", return_value=(401, {})) as request:
            with self.assertRaisesRegex(RuntimeError, "check API authorization"):
                MODULE.send()
            self.assertEqual(request.call_count, 1)

    def test_closed_window_during_polling_is_uncertain(self):
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            responses = [(200, {"enabled": True}), (202, {"correlationId": "corr_" + "A" * 24}), (401, {})]
            with patch.dict(os.environ, self.environment() | {"GITHUB_STEP_SUMMARY": str(summary)}, clear=True), \
                    patch.object(MODULE, "token", return_value="token"), \
                    patch.object(MODULE, "request_json", side_effect=responses), \
                    patch.object(MODULE.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, "observation was rejected"):
                    MODULE.send()
            self.assertIn("resultado incerto", summary.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(Path(self.evidence_path).read_text())["observedStatus"], "ObservationUnavailable")

    def test_terminal_outcome_is_machine_readable_and_never_claims_visual_delivery(self):
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            responses = [(200, {"enabled": True}),
                         (202, {"correlationId": "corr_" + "B" * 24, "status": "Accepted"}),
                         (200, {"status": "ProviderAccepted"})]
            with patch.dict(os.environ, self.environment() | {"GITHUB_STEP_SUMMARY": str(summary)}, clear=True), \
                    patch.object(MODULE, "token", return_value="token"), \
                    patch.object(MODULE, "request_json", side_effect=responses), \
                    patch.object(MODULE.time, "sleep"):
                MODULE.send()
            evidence = json.loads(Path(self.evidence_path).read_text(encoding="utf-8"))
            self.assertEqual(evidence["observedStatus"], "ProviderAccepted")
            self.assertEqual(evidence["visualDelivery"], "not-verified-by-automation")
            self.assertEqual(evidence["run"], "12345678")

    def test_missing_evidence_path_blocks_before_sending(self):
        values = self.environment() | {"WEB_PUSH_EVIDENCE_PATH": ""}
        with patch.dict(os.environ, values, clear=True), patch.object(MODULE, "token") as token, self.assertRaises(ValueError):
            MODULE.send()
        token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
