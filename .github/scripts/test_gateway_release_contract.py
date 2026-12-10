"""Regression contracts for the protected gateway release path."""

import importlib.util
import re
import unittest
from unittest.mock import Mock, call
from pathlib import Path
from unittest.mock import patch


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
                 capture_output=True, text=True, check=False)
            for sha in (self.FAILED_SHA, self.BASELINE_SHA, self.CURRENT_SHA, "HEAD")
        ], run.call_args_list)

    def test_incident_recognizes_masked_failure_only_from_verified_source(self):
        with (patch.object(recovery.gateway_policy, "authenticated_rollback", return_value=True),
              patch.object(recovery.subprocess, "run", side_effect=self.historical_source) as run):
            self.assertTrue(recovery.failed_protected_gateway_deploy(
                self.job(), self.FAILED_SHA, self.CURRENT_SHA))
            run.assert_any_call(["git", "show", f"{self.FAILED_SHA}:{recovery.WORKFLOW}"],
                                capture_output=True, text=True, check=False)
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
                                    capture_output=True, text=True, check=False)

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


if __name__ == "__main__":
    unittest.main()
