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
                self.assertLess(block.index(command), block.index('dotnet "$RUNNER_TEMP/web-push-build/payload/Notifications.Orchestration.dll"'))
        for job in ("evidence", "real_processing_gate", "enqueue"):
            self.assertNotIn(command, blocks[job])

    def test_web_push_build_is_unprivileged_and_shared(self):
        workflow = read("web-push-post-release.yml")
        blocks = jobs(workflow)
        build = blocks["build_orchestrator"]
        self.assertIn("needs: [evidence, real_processing_gate]", build)
        self.assertIn("if: inputs.mode == 'enqueue'", build)
        self.assertNotIn("id-token:", build)
        self.assertNotIn("azure/login", build)
        self.assertNotIn("environment:", build)
        self.assertEqual(workflow.count("dotnet publish "), 1)
        self.assertEqual(workflow.count("dotnet restore "), 1)
        self.assertNotIn("dotnet run ", workflow)
        self.assertIn("--locked-mode", build)
        self.assertIn("--no-restore --no-self-contained", build)
        self.assertIn("manifest_sha256", build)
        for name in ("prepare", "enqueue", "complete"):
            block = blocks[name]
            self.assertIn("build_orchestrator", block)
            self.assertIn("needs.build_orchestrator.outputs.manifest_sha256", block)
            self.assertLess(block.index("web-push-build.py verify"), block.index("uses: azure/login"))
            self.assertLess(block.index("release-authorization.py verify"), block.index("uses: azure/login"))
            self.assertLess(block.index("cmp \"$RUNNER_TEMP/evidence/publication-evidence.json\""), block.index("uses: azure/login"))
            self.assertIn('dotnet "$RUNNER_TEMP/web-push-build/payload/Notifications.Orchestration.dll"', block)
            self.assertIn("environment: web-push-notifications-dev", block)
            self.assertIn("id-token: write", block)
        self.assertIn("steps.no_work.outputs.no_work", blocks["prepare"])
        for name in ("enqueue", "complete"):
            self.assertIn("if: needs.prepare.outputs.no_work != 'true'", blocks[name])
        self.assertNotIn("id-token: write", blocks["evidence"])
        self.assertNotIn("azure/login", blocks["evidence"])
        self.assertNotIn("dotnet ", blocks["evidence"])

    def test_older_published_revision_cannot_select_an_orchestrator_that_ignores_book_work(self):
        blocks = jobs(read("web-push-post-release.yml"))
        build = blocks["build_orchestrator"]
        self.assertEqual(build.count("uses: actions/checkout@"), 1)
        self.assertIn("ref: ${{ github.sha }}", build)
        self.assertNotIn("ref: ${{ inputs.revision }}", build)
        self.assertNotIn("prove_recovery", build)
        self.assertLess(build.index('test "$(git rev-parse HEAD)" = "$GITHUB_SHA"'), build.index("dotnet restore "))
        self.assertIn("REVISION: ${{ inputs.revision }}", build.split("- name: Seal build", 1)[1])
        for job in ("evidence", "prepare", "enqueue", "complete"):
            with self.subTest(job=job):
                self.assertIn("ref: ${{ inputs.revision }}", blocks[job])
                self.assertIn('--expected-sha "$REVISION"', blocks[job])

    def test_management_plane_logins_keep_subscription_context(self):
        self.assertGreaterEqual(read("deploy-pages.yml").count("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}"), 2)
        self.assertEqual(read("terraform-diagnostics-reusable.yml").count("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}"), 2)
        self.assertIn("subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}", read("terraform-validation.yml"))

    def test_complete_release_approves_prepared_plans_and_artifacts_before_mutation(self):
        workflow = read("deploy-pages.yml")
        blocks = jobs(workflow)
        self.assertEqual(workflow.count("environment: release-dev"), 1)
        self.assertIn("needs: [preflight, scope]", blocks["release_approval"])
        self.assertIn("permissions: {}", blocks["release_approval"])
        self.assertNotIn("id-token: write", blocks["release_approval"])
        self.assertNotIn("terraform_plan_approval", blocks)
        for preparation in ("terraform_plan", "diagnostics_plan", "backend_package", "build"):
            self.assertIn(preparation, blocks["scope"])
            self.assertNotIn("needs.release_approval", blocks[preparation])
        self.assertIn("needs.release_approval.result == 'success'", blocks["terraform_apply"])
        self.assertIn("terraform-plan-custody.py verify-approval", blocks["terraform_apply"])

    def test_all_later_release_mutations_are_transitively_gated(self):
        blocks = jobs(read("deploy-pages.yml"))
        edges = {
            "scope": "terraform_plan",
            "release_approval": "scope",
            "terraform_apply": "release_approval",
            "diagnostics_apply": "terraform_apply",
            "backend_reuse": "diagnostics_apply",
            "backend_deploy": "diagnostics_apply",
            "pages_deploy": "backend_deploy",
            "tag": "pages_smoke",
            "release": "tag",
            "indexnow": "release",
            "web_push": "release",
        }
        for job, dependency in edges.items():
            with self.subTest(job=job):
                self.assertRegex(blocks[job], rf"(?m)^    needs: .*\b{dependency}\b")

    def test_authorial_app_setting_is_frozen_for_plan_apply_and_probed_before_pages(self):
        blocks = jobs(read("deploy-pages.yml"))
        self.assertIn("steps.config.outputs.web_push_authorial_app_enabled", blocks["preflight"])
        for job in ("terraform_plan", "terraform_apply"):
            with self.subTest(job=job):
                self.assertIn("TF_VAR_enable_authorial_web_push: ${{ needs.preflight.outputs.authorial_app_enabled }}", blocks[job])
                self.assertIn('test "$WEB_PUSH_AUTHORIAL_APP_ENABLED" = "$TF_VAR_enable_authorial_web_push"', blocks[job])
        smoke = blocks["backend_deploy"].split("      - name: Smoke test", 1)[1].split("      - name:", 1)[0]
        self.assertIn("needs.preflight.outputs.authorial_app_enabled", smoke)
        self.assertIn("verify-authorial-gateway --expected true", smoke)
        self.assertIn("needs.backend_deploy.result == 'success'", blocks["pages_deploy"])

    def test_reusable_mutations_require_api_backed_authorization(self):
        diagnostics = read("terraform-diagnostics-reusable.yml")
        web_push = read("web-push-post-release.yml")
        self.assertIn("Verify centralized authorization for Apply", diagnostics)
        self.assertIn("if: inputs.operation == 'apply'", diagnostics)
        self.assertIn("release-authorization.py verify", diagnostics)
        self.assertIn("release-authorization.py verify", web_push)
        self.assertIn("needs: evidence", jobs(web_push)["real_processing_gate"])

    def test_book_policy_is_frozen_in_full_and_revalidated_in_shared_post_release(self):
        full = jobs(read("deploy-pages.yml"))
        self.assertIn("steps.config.outputs.web_push_book_app_enabled", full["preflight"])
        for job in ("terraform_plan", "terraform_apply"):
            self.assertIn("TF_VAR_enable_book_web_push: ${{ needs.preflight.outputs.book_app_enabled }}", full[job])
            self.assertIn('test "$WEB_PUSH_BOOK_APP_ENABLED" = "$TF_VAR_enable_book_web_push"', full[job])
        for job in ("backend_deploy", "backend_reuse"):
            self.assertIn("verify-book-gateway --expected true", full[job])
        for profile in ("deploy-pages.yml", "deploy-site.yml", "deploy-editorial.yml"):
            self.assertIn("uses: ./.github/workflows/web-push-post-release.yml", read(profile))

        post_release = jobs(read("web-push-post-release.yml"))
        for job, body in post_release.items():
            if "web-push-release.py evidence" not in body:
                continue
            self.assertIn("WEB_PUSH_BOOK_DESTINATIONS_ENABLED", body)
            self.assertIn("WEB_PUSH_BOOK_ELIGIBLE_AFTER_UTC", body)
            if job != "evidence":
                self.assertIn('cmp "$RUNNER_TEMP/evidence/publication-evidence.json"', body)

    def test_recovery_loads_authorization_verifier_from_workflow_revision(self):
        gate = jobs(read("web-push-post-release.yml"))["real_processing_gate"]
        self.assertIn("ref: ${{ github.sha }}", gate)
        self.assertIn("path: .authorization-source", gate)
        self.assertNotIn("ref: ${{ inputs.revision }}", gate)
        self.assertIn('.authorization-source/.github/scripts/release-authorization.py verify --revision "$REVISION"', gate)

    def test_independent_mutating_workflows_have_one_gate(self):
        cases = {
            "deploy-site.yml": ("pages_deploy", "release_approval"),
            "deploy-editorial.yml": ("pages_deploy", "release_approval"),
            "recover-release.yml": ("finalize", "approval"),
            "terraform-diagnostics.yml": ("diagnostics", "release_approval"),
            "reconcile-web-push.yml": ("reconcile", "release_approval"),
            "web-push-manual-test.yml": ("send", "release_approval"),
            "web-push-diagnostic-window.yml": ("operate", "authorize"),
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

    def test_book_csp_homologation_precedes_each_pages_deployment(self):
        verifier = "node .github/scripts/book-edge-proof.cjs"
        for name in ("deploy-pages.yml", "deploy-site.yml", "deploy-editorial.yml"):
            with self.subTest(workflow=name):
                blocks = jobs(read(name))
                deploy = blocks["pages_deploy"]
                self.assertLess(deploy.index(verifier), deploy.index("uses: actions/deploy-pages@"))
                if name == "deploy-pages.yml":
                    self.assertIn(verifier, blocks["preflight"])
                    self.assertIn("${{ needs.preflight.outputs.book_edge_homologation }}", deploy)
                    self.assertIn(verifier + " --attestation-only", deploy)

    def test_diagnostic_window_serializes_with_production_release_and_uses_distinct_identity(self):
        workflow = read("web-push-diagnostic-window.yml")
        sender = read("web-push-manual-test.yml")
        self.assertIn("production-release-${{ github.repository }}", workflow)
        self.assertIn("AZURE_WEB_PUSH_WINDOW_CLIENT_ID", workflow)
        self.assertNotIn("AZURE_WEB_PUSH_WINDOW_CLIENT_ID", sender)
        self.assertIn("environment: terraform-dev", workflow)
        self.assertIn("environment: release-dev", workflow)


if __name__ == "__main__":
    unittest.main()
