import re
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def read(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def jobs(workflow):
    body = workflow.split("\njobs:\n", 1)[1]
    return dict(re.findall(r"(?ms)^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:\n|\Z)", body))


class ReleaseWorkflowAuthorizationTests(unittest.TestCase):
    def test_data_plane_logins_are_tenant_level_and_keep_identity_split(self):
        workflow = read("web-push-post-release.yml")
        self.assertEqual(workflow.count("allow-no-subscriptions: true"), 3)
        self.assertNotIn("subscription-id:", workflow)
        self.assertEqual(workflow.count("AZURE_WEB_PUSH_COORDINATOR_CLIENT_ID"), 2)
        self.assertEqual(workflow.count("AZURE_WEB_PUSH_ENQUEUE_CLIENT_ID"), 1)
        orchestration = (ROOT / "backend/notifications-functions/src/Notifications.Orchestration/Program.cs").read_text(encoding="utf-8")
        self.assertIn("new DefaultAzureCredential()", orchestration)

    def test_orchestration_origin_is_configured_before_coordinator_login(self):
        blocks = jobs(read("web-push-post-release.yml"))
        command = 'python3 .authorization-source/.github/scripts/web_push_origins.py'
        for job in ("prepare", "complete"):
            with self.subTest(job=job):
                block = blocks[job]
                self.assertIn("ref: ${{ inputs.revision }}", block)
                self.assertIn("ref: ${{ github.sha }}", block)
                self.assertIn(command, block)
                self.assertIn('--published-root "$GITHUB_WORKSPACE" --github-env "$GITHUB_ENV"', block)
                self.assertLess(block.index("release-authorization.py verify"), block.index(command))
                self.assertLess(block.index(command), block.index("uses: azure/login"))
                self.assertLess(block.index(command), block.index("dotnet run"))
        for job in ("evidence", "real_processing_gate", "enqueue"):
            self.assertNotIn(command, blocks[job])

    def test_management_plane_logins_keep_subscription_context(self):
        self.assertGreaterEqual(read("deploy-pages.yml").count("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}"), 2)
        self.assertEqual(read("terraform-diagnostics-reusable.yml").count("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}"), 2)
        self.assertIn("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}", read("terraform-validation.yml"))

    def test_complete_release_has_release_and_exact_plan_gates_before_mutation(self):
        workflow = read("deploy-pages.yml")
        blocks = jobs(workflow)
        self.assertEqual(workflow.count("environment: release-dev"), 1)
        self.assertIn("needs: preflight", blocks["release_approval"])
        self.assertIn("permissions: {}", blocks["release_approval"])
        self.assertNotIn("id-token: write", blocks["release_approval"])
        self.assertIn("needs: [preflight, release_approval]", blocks["terraform_plan"])
        self.assertIn("needs.release_approval.result == 'success'", blocks["terraform_plan"])
        self.assertIn("terraform_plan_approval", blocks["terraform_apply"])
        self.assertIn("needs.terraform_plan_approval.result == 'success'", blocks["terraform_apply"])
        self.assertIn("permissions: {}", blocks["terraform_plan_approval"])
        self.assertNotIn("id-token: write", blocks["terraform_plan_approval"])
        self.assertIn("release-authorization.py verify", blocks["terraform_apply"])

    def test_all_later_release_mutations_are_transitively_gated(self):
        blocks = jobs(read("deploy-pages.yml"))
        edges = {
            "terraform_plan": "release_approval",
            "terraform_plan_approval": "terraform_plan",
            "terraform_apply": "terraform_plan_approval",
            "diagnostics_apply": "terraform_apply",
            "backend_package": "terraform_apply",
            "backend_deploy": "diagnostics_apply",
            "build": "backend_deploy",
            "pages_deploy": "build",
            "tag": "pages_smoke",
            "release": "tag",
            "indexnow": "release",
            "web_push": "release",
        }
        for job, dependency in edges.items():
            with self.subTest(job=job):
                self.assertRegex(blocks[job], rf"(?m)^    needs: .*\b{dependency}\b")

    def test_reusable_mutations_require_api_backed_authorization(self):
        diagnostics = read("terraform-diagnostics-reusable.yml")
        web_push = read("web-push-post-release.yml")
        self.assertIn("Verify centralized authorization for Apply", diagnostics)
        self.assertIn("if: inputs.operation == 'apply'", diagnostics)
        self.assertIn("release-authorization.py verify", diagnostics)
        self.assertIn("release-authorization.py verify", web_push)
        self.assertIn("needs: evidence", jobs(web_push)["real_processing_gate"])

    def test_recovery_loads_authorization_verifier_from_workflow_revision(self):
        gate = jobs(read("web-push-post-release.yml"))["real_processing_gate"]
        self.assertIn("ref: ${{ github.sha }}", gate)
        self.assertIn("path: .authorization-source", gate)
        self.assertNotIn("ref: ${{ inputs.revision }}", gate)
        self.assertIn('.authorization-source/.github/scripts/release-authorization.py verify --revision "$REVISION"', gate)

    def test_independent_mutating_workflows_have_one_gate(self):
        cases = {
            "deploy-site.yml": ("build", "release_approval"),
            "terraform-diagnostics.yml": ("diagnostics", "release_approval"),
            "reconcile-web-push.yml": ("reconcile", "release_approval"),
            "web-push-manual-test.yml": ("send", "release_approval"),
        }
        for name, (mutable, gate) in cases.items():
            with self.subTest(workflow=name):
                workflow = read(name)
                blocks = jobs(workflow)
                self.assertEqual(workflow.count("environment: release-dev"), 1)
                self.assertIn(gate, blocks[mutable])
                self.assertIn("result == 'success'", blocks[mutable])

    def test_kill_switches_and_idempotency_remain_enforced(self):
        post_release = read("web-push-post-release.yml")
        manual = read("web-push-manual-test.yml")
        client = (ROOT / ".github/scripts/web-push-manual-test.py").read_text(encoding="utf-8")
        for switch in ("WEB_PUSH_REAL_PROCESSING_ENABLED", "WEB_PUSH_SENDER_ENABLED"):
            self.assertIn(switch, post_release)
            self.assertIn(switch, manual)
        self.assertIn("WEB_PUSH_MANUAL_TEST_ENABLED", manual)
        self.assertIn("X-Idempotency-Key", client)
        self.assertIn("prepare idempotent enqueue manifest", post_release.lower())


if __name__ == "__main__":
    unittest.main()
