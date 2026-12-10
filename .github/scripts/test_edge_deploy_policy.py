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
POLICY = {"enabled": True, "environments": {"production": True}, "approval_reference": APPROVAL}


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
            (ENV, {**POLICY, "enabled": False}),
            (ENV, {**POLICY, "environments": {"production": False}}),
            (ENV, {**POLICY, "approval_reference": None}),
        ]
        for environ, policy in cases:
            with self.subTest(environ=environ, policy=policy), self.assertRaises(ValueError):
                module.validate(policy, environ)

    def test_repository_policy_is_consistent(self):
        import json
        policy = json.loads(module.POLICY.read_text(encoding="utf-8"))
        self.assertIsInstance(policy["enabled"], bool)
        self.assertEqual(set(policy["environments"]), {"dev", "staging", "production"})
        self.assertTrue(all(isinstance(value, bool) for value in policy["environments"].values()))
        if policy["enabled"]:
            self.assertTrue(any(policy["environments"].values()))
            self.assertRegex(policy["approval_reference"], module.APPROVAL)
        else:
            self.assertTrue(all(value is False for value in policy["environments"].values()))
            self.assertIsNone(policy["approval_reference"])


if __name__ == "__main__":
    unittest.main()
