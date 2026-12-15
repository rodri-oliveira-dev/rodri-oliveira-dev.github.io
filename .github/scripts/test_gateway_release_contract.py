"""Regression contracts for the protected gateway release path."""

import hashlib
import importlib.util
import io
import os
import re
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError, URLError


ROOT = Path(__file__).resolve().parents[2]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ids = load("gateway_ids", "validate-gateway-ids.py")
rollback = load("gateway_rollback", "gateway-rollback-policy.py")
recovery = load("backend_recovery", "backend-rollback.py")
CLIENT = "44444444-4444-4444-4444-444444444444"
CALLER = "55555555-5555-5555-5555-555555555555"
VARS = {"TF_VAR_gateway_client_id": CLIENT,
        "TF_VAR_gateway_caller_object_id": CALLER}


class GatewayReleaseContractTests(unittest.TestCase):
    def test_rollback_diagnostics_uses_only_the_read_only_release_preflight_resolver(self):
        workflows = ROOT / ".github/workflows"
        full = (workflows / "deploy-pages.yml").read_text(encoding="utf-8")
        preflight = full.split("  preflight:\n", 1)[1].split("  release_approval:\n", 1)[0]
        diagnostic = (workflows / "backend-rollback-diagnostics.yml").read_text(encoding="utf-8")
        job_access = r"(?m)^    runs-on: .*\n    timeout-minutes: [0-9]+\n    permissions:\n(?:      \S+: read\n)+"
        preflight_access = re.search(job_access, preflight)[0]
        self.assertEqual(preflight_access.replace("      pages: read\n", ""), re.search(job_access, diagnostic)[0])
        self.assertEqual(re.findall(r"(?m)^      - uses: .+$", preflight),
                         re.findall(r"(?m)^      - uses: .+$", diagnostic))
        self.assertEqual(re.findall(r"(?m)^        run: (.+)$", diagnostic),
                         ["python3 .github/scripts/backend-rollback.py resolve"])
        self.assertIn("on:\n  workflow_dispatch:\n\npermissions: {}\n", diagnostic)
        self.assertIn("concurrency:\n  group: backend-rollback-diagnostics-${{ github.ref }}\n"
                      "  cancel-in-progress: true\n", diagnostic)
        self.assertIn("persist-credentials: false", diagnostic)
        self.assertNotRegex(diagnostic, r"(?m)(?:^\s+environment:|: write\b|secrets\.)")

    def test_gateway_identifiers_require_a_complete_nonzero_uuid_pair(self):
        self.assertRegex(ids.digest(VARS), r"^[0-9a-f]{64}$")
        for changes in (
            {"TF_VAR_gateway_client_id": ""},
            {"TF_VAR_gateway_caller_object_id": "disabled"},
            {"TF_VAR_gateway_client_id": "44444444-44444-444-4444-444444444444"},
            {"TF_VAR_gateway_caller_object_id": "0" * 36},
            {"TF_VAR_gateway_client_id": "00000000-0000-0000-0000-000000000000"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ids.digest({**VARS, **changes})
        self.assertEqual(ids.digest(VARS), ids.digest({key: value.upper() for key, value in VARS.items()}))
        self.assertNotEqual(ids.digest(VARS), ids.digest({**VARS, "TF_VAR_gateway_caller_object_id": CLIENT}))

    def test_full_release_passes_same_repository_variables_to_plan_and_apply(self):
        workflow = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        plan = workflow.split("  terraform_plan:\n", 1)[1].split("  terraform_plan_approval:\n", 1)[0]
        apply = workflow.split("  terraform_apply:\n", 1)[1].split("  diagnostics_apply:\n", 1)[0]
        for job in (plan, apply):
            self.assertIn("TF_VAR_gateway_client_id: ${{ vars.GATEWAY_CLIENT_ID }}", job)
            self.assertIn("TF_VAR_gateway_caller_object_id: ${{ vars.GATEWAY_CALLER_OBJECT_ID }}", job)
            self.assertIn("validate-gateway-ids.py", job)
            self.assertNotIn("vars.GATEWAY_CLIENT_ID || 'disabled'", job)
        self.assertIn("gateway_ids_digest: ${{ steps.gateway_ids.outputs.gateway_ids_digest }}", plan)
        self.assertIn("--expected-digest \"$APPROVED_GATEWAY_IDS_DIGEST\"", apply)
        self.assertLess(apply.index("Recheck gateway Entra identifiers"), apply.index("azure/login@"))
        self.assertIn("terraform-plan-custody.py verify-approval", apply)
        self.assertIn("terraform-plan-custody.py restore", apply)
        self.assertIn("terraform-plan-custody.py start-apply", apply)
        self.assertIn("environment: release-dev", workflow)
        self.assertIn("environment: terraform-workload-review-dev", workflow)
        self.assertIn("id-token: write", apply)
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.validation_only != true", workflow)
        self.assertIn("if: github.event_name != 'workflow_dispatch' || inputs.validation_only == true", workflow)

    def test_old_anonymous_backend_cannot_be_restored_automatically(self):
        workflow = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("steps.rollback_policy.outputs.authenticated_rollback == 'true'", workflow)
        protected = {
            "SubscriptionFunctions.cs": '\n'.join((
                '[HttpTrigger(AuthorizationLevel.Function, "post", Route = "subscriptions")]',
                '[HttpTrigger(AuthorizationLevel.Function, "delete", Route = "subscriptions")]',
                "_gatewayIdentity.IsAuthorized(request)",
            )),
            "PublicWebPushConfigurationFunction.cs": '\n'.join((
                '[HttpTrigger(AuthorizationLevel.Function, "get", Route = "web-push/config")]',
                "gatewayIdentity.IsAuthorized(request)",
            )),
        }
        with patch.object(rollback, "source_at", side_effect=lambda _, name: protected[name]):
            self.assertTrue(rollback.authenticated_rollback("a" * 40))
            protected["SubscriptionFunctions.cs"] = re.sub("AuthorizationLevel.Function", "AuthorizationLevel.Anonymous", protected["SubscriptionFunctions.cs"])
            self.assertFalse(rollback.authenticated_rollback("a" * 40))


class ProtectedDeploymentRecoveryTests(unittest.TestCase):
    # Incident 48632962016 / job 149466872054: API conclusion masks smoke failure.
    FAILED_SHA = "824e0a4f2dac34e86ab9cc208e1b39569272d354"
    CURRENT_SHA = "b" * 40
    BASELINE_SHA = "3836a339115aba030fc4e3f18d0dfcc5c785723c"

    def job(self, deploy="success", smoke="success", rollback_step="skipped", final="failure"):
        return {"id": 149466872054, "run_attempt": 1, "status": "completed",
                "conclusion": "failure", "steps": [
                    {"name": name, "status": "completed", "conclusion": status}
                    for name, status in (
                        ("Deploy immutable package", deploy), ("Smoke test", smoke),
                        ("Roll back failed backend deploy", rollback_step),
                        ("Verify result and preserve failure", final))]}

    # Independent minimal fixture of the historical job contract, not HEAD.
    MASKED_WORKFLOW = """jobs:
  backend_deploy:
    steps:
      - name: Deploy immutable package
        id: deploy
        continue-on-error: true
      - name: Smoke test
        id: smoke
        if: steps.deploy.outcome == 'success'
        continue-on-error: true
      - name: Verify result and preserve failure
        if: ${{ !cancelled() && (steps.deploy.outcome == 'failure' || steps.smoke.outcome == 'failure') }}
        run: |
          exit 1
  build:
    steps: []
"""
    UNMASKED_WORKFLOW = MASKED_WORKFLOW.replace("continue-on-error: true",
                                                "continue-on-error: false")

    def historical_source(self, args, **kwargs):
        return self.source_for_revision(args, self.MASKED_WORKFLOW)

    def source_for_revision(self, args, failed_source):
        if args == ["git", "merge-base", "--is-ancestor", self.FAILED_SHA, self.CURRENT_SHA]:
            return Mock(returncode=0)
        sources = {f"{self.FAILED_SHA}:{recovery.WORKFLOW}": failed_source,
                   f"{self.BASELINE_SHA}:{recovery.WORKFLOW}": self.UNMASKED_WORKFLOW,
                   f"{self.CURRENT_SHA}:{recovery.WORKFLOW}": self.UNMASKED_WORKFLOW,
                   f"HEAD:{recovery.WORKFLOW}": self.UNMASKED_WORKFLOW}
        if len(args) == 3 and args[:2] == ["git", "show"] and args[2] in sources:
            return Mock(returncode=0, stdout=sources[args[2]])
        return Mock(returncode=1, stdout="")

    def test_historical_contract_reads_exact_sha_not_head_or_baseline(self):
        with patch.object(recovery.subprocess, "run", side_effect=self.historical_source) as run:
            self.assertTrue(recovery.has_masked_failure_contract(self.FAILED_SHA))
            self.assertFalse(recovery.has_masked_failure_contract(self.BASELINE_SHA))
            self.assertFalse(recovery.has_masked_failure_contract(self.CURRENT_SHA))
            self.assertFalse(recovery.has_masked_failure_contract("HEAD"))
        self.assertEqual([
            call(["git", "show", f"{sha}:{recovery.WORKFLOW}"],
                 capture_output=True, text=True, encoding="utf-8", check=False)
            for sha in (self.FAILED_SHA, self.BASELINE_SHA, self.CURRENT_SHA, "HEAD")
        ], run.call_args_list)

    def test_incident_recognizes_masked_failure_only_from_verified_source(self):
        with (patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=True),
              patch.object(recovery.subprocess, "run", side_effect=self.historical_source) as run):
            self.assertTrue(recovery.failed_protected_gateway_deploy(
                self.job(), self.FAILED_SHA, self.CURRENT_SHA))
            run.assert_any_call(["git", "show", f"{self.FAILED_SHA}:{recovery.WORKFLOW}"],
                                capture_output=True, text=True, encoding="utf-8", check=False)
            self.assertTrue(recovery.failed_protected_gateway_deploy(
                self.job(smoke="skipped"), self.FAILED_SHA, self.CURRENT_SHA))
            self.assertFalse(recovery.failed_protected_gateway_deploy(
                self.job(), self.FAILED_SHA, self.FAILED_SHA))
            for job in (self.job(final="skipped"), self.job(final="success"),
                        self.job(rollback_step="success"), self.job(smoke="cancelled")):
                self.assertFalse(recovery.failed_protected_gateway_deploy(
                    job, self.FAILED_SHA, self.CURRENT_SHA))
            duplicate = self.job()
            duplicate["steps"].append(duplicate["steps"][-1])
            self.assertFalse(recovery.failed_protected_gateway_deploy(
                duplicate, self.FAILED_SHA, self.CURRENT_SHA))

    def test_masked_failure_contract_fails_closed_for_missing_or_changed_gate(self):
        source = self.MASKED_WORKFLOW
        for altered in ("", source.replace("steps.smoke.outcome == 'failure'", "true"),
                        source.replace("        continue-on-error: true", "        continue-on-error: false"),
                        source.replace("          exit 1", "          exit 0")):
            with (self.subTest(source_length=len(altered)),
                  patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=True),
                  patch.object(recovery.subprocess, "run",
                               side_effect=lambda args, **kwargs: self.source_for_revision(args, altered)) as run):
                self.assertFalse(recovery.failed_protected_gateway_deploy(
                    self.job(), self.FAILED_SHA, self.CURRENT_SHA))
                run.assert_any_call(["git", "show", f"{self.FAILED_SHA}:{recovery.WORKFLOW}"],
                                    capture_output=True, text=True, encoding="utf-8", check=False)

    def test_anonymous_or_nonancestor_revisions_cannot_be_recovery_evidence(self):
        for authenticated, ancestor in ((False, True), (True, False)):
            with (patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=authenticated),
                  patch.object(recovery.subprocess, "run", return_value=Mock(returncode=0 if ancestor else 1))):
                self.assertFalse(recovery.failed_protected_gateway_deploy(
                    self.job(), self.FAILED_SHA, self.CURRENT_SHA))

    def test_incident_selects_previous_success_not_failed_package(self):
        failed = {"id": 2, "environment": "functions-dev", "ref": "main",
                  "task": "deploy", "sha": self.FAILED_SHA,
                  "performed_via_github_app": {"slug": "github-actions"}}
        baseline = {**failed, "id": 1, "sha": self.BASELINE_SHA}
        statuses = [[failed, baseline], [{"state": "failure"}], [{"state": "success"}]]
        prior_job = {"conclusion": "success"}
        bindings = [("48632962016", {"status": "completed"}, self.job()),
                    ("48545542891", {"status": "completed"}, prior_job)]
        with (patch.object(recovery, "read", side_effect=statuses),
              patch.object(recovery, "bound_job", side_effect=bindings),
              patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=True),
              patch.object(recovery.subprocess, "run", side_effect=self.historical_source)):
            run_id, sha, job, evidence = recovery.deployed_backend("owner/repo", self.CURRENT_SHA)
        self.assertEqual(("48545542891", self.BASELINE_SHA, prior_job), (run_id, sha, job))
        self.assertEqual([{"deployment_id": 2, "run_id": "48632962016",
                           "run_attempt": 1, "job_id": 149466872054,
                           "sha": self.FAILED_SHA, "state": "failure"}], evidence)


class RestoredDeploymentLegacyEvidenceTests(unittest.TestCase):
    RECEIPT = {"run_id": "42", "sha": "a" * 40, "sha256": "b" * 64}

    def log(self):
        lines = [
            recovery.LEGACY_VERIFY_GROUP,
            "\x1b[36;1mtest verified package\x1b[0m",
            "env:",
            f"  ROLLBACK_RUN_ID: {self.RECEIPT['run_id']}",
            f"  ROLLBACK_SHA: {self.RECEIPT['sha']}",
            f"  ROLLBACK_DIGEST: {self.RECEIPT['sha256']}",
            "##[endgroup]",
            recovery.LEGACY_HEALTH_GROUP,
            f"\x1b[36;1mecho '{recovery.LEGACY_HEALTH_MARKER}' >&2\x1b[0m",
            "shell: /usr/bin/bash -e {0}",
            "env:",
            f"  ROLLBACK_RUN_ID: {self.RECEIPT['run_id']}",
            "##[endgroup]",
            recovery.LEGACY_HEALTH_MARKER,
            "##[error]Process completed with exit code 1.",
        ]
        return "\n".join(f"2026-12-15T00:00:00Z {line}" for line in lines)

    def test_legacy_receipt_binds_post_rollback_health_to_the_verified_package(self):
        self.assertEqual(self.RECEIPT, recovery.legacy_receipt(self.log()))

    def test_legacy_receipt_rejects_ambiguous_missing_or_unchecked_health(self):
        source = self.log()
        for altered in (
            source + "\n" + source,
            source.rsplit(recovery.LEGACY_HEALTH_MARKER, 1)[0] + "##[error]private output",
            source.replace("/usr/bin/bash -e", "/usr/bin/bash"),
            source.replace("ROLLBACK_RUN_ID: 42", "ROLLBACK_RUN_ID: 43", 1),
            source.replace("ROLLBACK_DIGEST: " + "b" * 64, "ROLLBACK_DIGEST: private-value"),
        ):
            with self.subTest(length=len(altered)), self.assertRaises(RuntimeError) as error:
                recovery.legacy_receipt(altered)
            self.assertNotIn("private", str(error.exception))

    def restored_job(self):
        names = ("Verify package lineage", "Reject anonymous backend package as automatic rollback",
                 "Verify approval before backend deployment", "Recheck approved revision before backend deploy")
        return {"id": 99, "run_attempt": 1, "steps": [
            *({"name": name, "status": "completed", "conclusion": "success"} for name in names),
            {"name": "Record successful backend deployment time", "status": "completed", "conclusion": "skipped"},
        ]}

    def test_unrecognized_legacy_workflow_cannot_use_plaintext_logs(self):
        with (patch.object(recovery, "workflow_source", return_value="unrecognized workflow"),
              patch.object(recovery, "legacy_log_bytes") as read_log,
              self.assertRaisesRegex(RuntimeError, "manual recovery")):
            recovery.restored_package("owner/repo", "43", {"conclusion": "failure", "run_attempt": 1},
                                      self.restored_job(), "c" * 40)
        read_log.assert_not_called()

    def test_legacy_download_passes_ansi_bytes_to_the_bound_receipt_parser(self):
        source = "trusted legacy workflow"
        digest = hashlib.sha256(source.encode()).hexdigest()
        log = self.log().encode()
        for body, error in ((log, None), (b"\xffprivate-content", "invalid UTF-8"),
                            (b"private-content", "invalid log evidence")):
            with (self.subTest(error=error), patch.object(recovery, "workflow_source", return_value=source),
                  patch.object(recovery, "LEGACY_WORKFLOW_DIGEST", digest),
                  patch.object(recovery, "legacy_log_bytes", return_value=body) as read_log,
                  patch.object(recovery.package, "verify_lineage") as lineage,
                  patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=True)):
                args = ("owner/repo", "43", {"conclusion": "failure", "run_attempt": 1},
                        self.restored_job(), "c" * 40)
                if error:
                    with self.assertRaisesRegex(recovery.LegacyLogError, error) as caught:
                        recovery.restored_package(*args)
                    self.assertNotIn("private-content", str(caught.exception))
                    lineage.assert_not_called()
                else:
                    self.assertEqual(recovery.restored_package(*args), self.RECEIPT)
                    lineage.assert_called_once_with("c" * 40, self.RECEIPT["sha"])
                read_log.assert_called_once_with("owner/repo", 99)


class LegacyLogTransportTests(unittest.TestCase):
    api_url = "https://api.github.com/repos/owner/repo/actions/jobs/99/logs"
    signed_url = "https://storage.example.com/logs?signature=private-value"

    @staticmethod
    def headers(*pairs):
        headers = Message()
        for key, value in pairs:
            headers[key] = value
        return headers

    def redirect(self, *locations):
        return HTTPError(self.api_url, 302, "redirect", self.headers(
            *(("Location", value) for value in locations)), io.BytesIO())

    def download(self, body, *headers):
        response = io.BytesIO(body)
        response.status = 200
        response.headers = self.headers(*headers)
        return response

    def fetch(self, *responses):
        with (patch.dict(os.environ, {"GH_TOKEN": "workflow-token"}, clear=True),
              patch.object(recovery, "build_opener") as build):
            self.open = build.return_value.open
            self.open.side_effect = responses
            return recovery.legacy_log_bytes("owner/repo", 99)

    def test_bearer_stays_on_the_api_request_and_ansi_reaches_the_parser(self):
        body = b"plain log with \x1b[36;1mcolor\x1b[0m\n"
        self.assertEqual(self.fetch(self.redirect(self.signed_url), self.download(
            body, ("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body)))
        )), body)
        api, download = [call.args[0] for call in self.open.call_args_list]
        self.assertEqual(api.full_url, self.api_url)
        self.assertEqual(api.get_header("Authorization"), "Bearer workflow-token")
        self.assertEqual(download.full_url, self.signed_url)
        self.assertIsNone(download.get_header("Authorization"))
        self.assertIsNone(recovery.NoRedirect().http_error_302(None, None, 302, None,
                                                              self.headers(("Location", "https://[invalid"))))

    def test_api_errors_report_status_without_exposing_headers_or_body(self):
        for status, headers, message in (
            (401, (), "authorization failed"), (403, (), "authorization failed"),
            (403, (("X-RateLimit-Remaining", "0"),), "rate limit"), (429, (), "rate limit"),
            (404, (), "log unavailable"), (410, (), "log unavailable"), (503, (), "log unavailable"),
            (307, (), "unexpected redirect"),
        ):
            response = HTTPError(self.api_url, status, "private-value", self.headers(*headers),
                                 io.BytesIO(b"private-value"))
            with self.subTest(status=status, message=message), self.assertRaisesRegex(
                recovery.LegacyLogError, rf"GitHub API {message} \(HTTP {status}\)"
            ) as caught:
                self.fetch(response)
            self.assertNotIn("private-value", str(caught.exception))
            self.open.assert_called_once()

    def test_redirect_must_be_unique_https_and_download_must_not_redirect_again(self):
        for locations in ((), ("/private-value",), ("http://example.com/private-value",), ("https://[private-value",),
                          ("https://private-value@example.com/log",), (self.signed_url, self.signed_url)):
            with self.subTest(count=len(locations)), self.assertRaisesRegex(
                recovery.LegacyLogError, "invalid GitHub API redirect"
            ) as caught:
                self.fetch(self.redirect(*locations))
            self.assertNotIn("private-value", str(caught.exception))
            self.open.assert_called_once()
        for status, message in ((302, "redirect rejected"), (403, "redirect rejected"),
                                (404, "unavailable"), (503, "unavailable")):
            with self.subTest(status=status), self.assertRaisesRegex(
                recovery.LegacyLogError, rf"signed log download {message} \(HTTP {status}\)"
            ) as caught:
                self.fetch(self.redirect(self.signed_url), HTTPError(
                    self.signed_url, status, "private-value", self.headers(), io.BytesIO()))
            self.assertNotIn("private-value", str(caught.exception))
            self.assertEqual(self.open.call_count, 2)

    def test_limits_and_representation_fail_closed(self):
        limit = recovery.LEGACY_LOG_LIMIT
        plain = ("Content-Type", "text/plain")
        for body, headers, message in (
            (b"x", (plain, ("Content-Length", str(limit + 1))), "size exceeds"),
            (b"x" * (limit + 1), (plain,), "size exceeds"),
            (b"x", (plain, ("Content-Length", "2")), "incomplete log content"),
            (b"x", (plain, ("Content-Length", "unknown")), "invalid log content length"),
            (b"", (plain,), "empty or incomplete log content"),
            (b"<html>", (("Content-Type", "text/html"),), "invalid log content type"),
            (b"x", (), "invalid log content type"),
            (b"x", (plain, ("Content-Encoding", "gzip")), "invalid log content type or encoding"),
        ):
            with self.subTest(size=len(body), message=message), self.assertRaisesRegex(recovery.LegacyLogError, message):
                self.fetch(self.redirect(self.signed_url), self.download(body, *headers))
        data = b"x" * limit
        self.assertEqual(self.fetch(self.redirect(self.signed_url), self.download(data, plain)), data)

    def test_transport_errors_hide_signed_url_and_keep_the_failing_stage(self):
        for responses, message in (
            ((TimeoutError(self.signed_url),), "GitHub API timed out"),
            ((self.redirect(self.signed_url), URLError(self.signed_url)), "signed log download unavailable"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(recovery.LegacyLogError, message) as caught:
                self.fetch(*responses)
            self.assertNotIn("private-value", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
