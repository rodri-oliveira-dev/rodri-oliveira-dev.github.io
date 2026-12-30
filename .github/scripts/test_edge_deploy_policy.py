"""No CI or unapproved revision may reach an environment secret."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("edge-deploy-policy.py")
spec = importlib.util.spec_from_file_location("edge_deploy_policy", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

SHA = "a" * 40
APPROVAL = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/364#issuecomment-12345"
ENV = {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REPOSITORY": module.REPOSITORY,
       "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true", "GITHUB_SHA": SHA,
       "EDGE_EXPECTED_SHA": SHA, "EDGE_TARGET": "production"}
POLICY = {"enabled": True, "production": True, "approval_reference": APPROVAL}


class EdgeDeployPolicyTests(unittest.TestCase):
    def test_approved_exact_revision(self):
        self.assertEqual(module.validate(POLICY, ENV), "production")

    def test_every_untrusted_or_incomplete_state_fails_closed(self):
        cases = [
            ({**ENV, "GITHUB_EVENT_NAME": "pull_request"}, POLICY),
            ({**ENV, "GITHUB_REF": "refs/heads/feature/cloudflare-edge-api-gateway"}, POLICY),
            ({**ENV, "GITHUB_REF_PROTECTED": "false"}, POLICY),
            ({**ENV, "GITHUB_REPOSITORY": "fork/repo"}, POLICY),
            ({**ENV, "EDGE_EXPECTED_SHA": "b" * 40}, POLICY),
            ({**ENV, "EDGE_TARGET": "validate"}, POLICY),
            ({**ENV, "EDGE_TARGET": "dev"}, POLICY),
            ({**ENV, "EDGE_TARGET": "staging"}, POLICY),
            (ENV, {**POLICY, "enabled": False}),
            (ENV, {**POLICY, "production": False}),
            (ENV, {**POLICY, "approval_reference": None}),
        ]
        for environ, policy in cases:
            with self.subTest(environ=environ, policy=policy), self.assertRaises(ValueError):
                module.validate(policy, environ)

    def test_repository_policy_is_consistent(self):
        import json
        policy = json.loads(module.POLICY.read_text(encoding="utf-8"))
        self.assertIsInstance(policy["enabled"], bool)
        self.assertEqual(set(policy), {"enabled", "production", "approval_reference"})
        self.assertIsInstance(policy["production"], bool)
        if policy["enabled"]:
            self.assertTrue(policy["production"])
            self.assertRegex(policy["approval_reference"], module.APPROVAL)
        else:
            self.assertFalse(policy["production"])
            self.assertIsNone(policy["approval_reference"])

    def test_workflow_never_publishes_on_untrusted_events(self):
        workflow = (SCRIPT.parents[1] / "workflows/edge-worker.yml").read_text(encoding="utf-8")
        self.assertIn("options: [validate, production]", workflow)
        self.assertIn("name: edge-worker-production", workflow)
        self.assertEqual(workflow.count("if: github.event_name == 'workflow_dispatch' && inputs.target == 'production'"), 2)
        self.assertNotIn("--env", workflow)
        self.assertNotIn("pull_request_target:", workflow)
        self.assertEqual(workflow.count("secrets.CLOUDFLARE_API_TOKEN"), 1)
        self.assertLess(workflow.index("  publish:"), workflow.index("secrets.CLOUDFLARE_API_TOKEN"))
        validation, publication = workflow.split("  authorize:")
        for forbidden in ("    environment:", "secrets.", "id-token:", "az login", "terraform apply"):
            self.assertNotIn(forbidden, validation)
        self.assertIn("terraform -chdir=infra/terraform/cloudflare-edge init -backend=false", validation)
        self.assertIn("needs: required", publication)

    def test_single_worker_and_no_extra_terraform_environment(self):
        import json
        root = SCRIPT.parents[2]
        worker = root / "edge/cloudflare-worker"
        wrangler = json.loads((worker / "wrangler.jsonc").read_text(encoding="utf-8"))
        package = json.loads((worker / "package.json").read_text(encoding="utf-8"))
        turnstile = json.loads((worker / "turnstile-policy.json").read_text(encoding="utf-8"))
        route = (root / "infra/terraform/cloudflare-edge/main.tf").read_text(encoding="utf-8")
        self.assertEqual(wrangler["name"], "portfolio-web-push-gateway-production")
        self.assertNotIn("env", wrangler)
        self.assertEqual(set(turnstile["production"]), {"widget", "hostnames"})
        self.assertNotIn("environments", turnstile)
        self.assertEqual(set(package["scripts"]) & {"dry-run:dev", "dry-run:staging"}, set())
        self.assertEqual(route.count('resource "'), 1)
        self.assertIn("count = var.activate_route ? 1 : 0", route)


if __name__ == "__main__":
    unittest.main()
