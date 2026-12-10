"""Regression contracts for the protected gateway release path."""

import importlib.util
import re
import unittest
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


if __name__ == "__main__":
    unittest.main()
