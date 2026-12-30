import importlib.util
from contextlib import chdir
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("site_release", Path(__file__).with_name("site-release.py"))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

runtime_spec = importlib.util.spec_from_file_location("runtime_iam", Path(__file__).with_name("verify-runtime-iam.py"))
runtime_iam = importlib.util.module_from_spec(runtime_spec)
runtime_spec.loader.exec_module(runtime_iam)
WORKFLOWS = Path(__file__).parents[1] / "workflows"
ROOT = Path(__file__).parents[2]


class RuntimeIamTests(unittest.TestCase):
    def test_direct_role_requires_exact_scope_principal_and_unconditional_access(self):
        principal, scope, role = "principal", "/subscriptions/sub/resourceGroups/rg/storage", runtime_iam.ROLES["blob"]
        assignment = {"principalId": principal.upper(), "scope": scope.upper(), "roleDefinitionId": "/roles/" + role}
        self.assertTrue(runtime_iam.has_role([assignment], principal, scope, role))
        for override in ({"scope": scope + "/child"}, {"principalId": "other"}, {"roleDefinitionId": "/roles/other"}, {"condition": "conditional"}):
            self.assertFalse(runtime_iam.has_role([{**assignment, **override}], principal, scope, role))

    def test_missing_assignments_block_release(self):
        with patch.dict(runtime_iam.os.environ, {"ARM_SUBSCRIPTION_ID": "sub"}), patch.object(
            runtime_iam, "az_json", side_effect=["principal", [], [], []]
        ):
            with self.assertRaisesRegex(SystemExit, "Runtime IAM incomplete: blob, queue, vault, cosmos"):
                runtime_iam.main()


class ReleaseWorkflowTests(unittest.TestCase):
    def test_terraform_plan_diagnostics_are_labeled_as_plan(self):
        workflow = (WORKFLOWS / "terraform-validation.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count("terraform-plan-diagnostics.py"), 2)
        self.assertEqual(workflow.count("--phase plan"), 2)

    def test_easy_auth_updates_the_existing_child_with_the_site_lock(self):
        configuration = (Path(__file__).parents[2] / "infra/terraform/functions.tf").read_text(encoding="utf-8")
        self.assertIn('resource "azapi_update_resource" "function_auth_settings"', configuration)
        self.assertIn('resource_id = "${azapi_resource.function_app[0].id}/config/authsettingsV2"', configuration)
        self.assertIn('locks       = [azapi_resource.function_app[0].id]', configuration)
        self.assertNotIn('resource "azapi_resource" "function_auth_settings"', configuration)

    def test_release_dependencies_and_final_result_are_fail_closed(self):
        workflow = (WORKFLOWS / "deploy-pages.yml").read_text(encoding="utf-8")
        expected = {
            "release_approval": "scope",
            "scope": "build",
            "terraform_apply": "release_approval",
            "diagnostics_apply": "terraform_apply",
            "backend_deploy": "backend_package",
            "backend_reuse": "diagnostics_apply",
            "pages_deploy": "release_approval",
            "pages_smoke": "pages_deploy",
            "tag": "pages_smoke",
            "release": "tag",
            "indexnow": "release",
            "web_push": "release",
        }
        blocks = dict(re.findall(r"(?ms)^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:\n|\Z)", workflow))
        for job, prerequisite in expected.items():
            self.assertRegex(blocks[job], rf"(?m)^    if: .*needs\.{prerequisite}\.result == 'success'")
        release_result = blocks["release_result"]
        self.assertRegex(release_result, r"(?m)^    if: always\(\) && github\.event_name == 'workflow_dispatch' && inputs.validation_only != true$")
        self.assertIn("backend_deploy, backend_reuse, build, pages_deploy, pages_smoke, tag, release, indexnow, web_push", release_result)
        self.assertIn('release-evidence.py result', release_result)

    def test_release_applies_only_the_consolidated_approved_workload_plan(self):
        workflow = (WORKFLOWS / "deploy-pages.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count("environment: release-dev"), 1)
        self.assertIn("needs: [preflight, scope]", workflow)
        self.assertIn("release-authorization.py verify", workflow)
        self.assertEqual(workflow.count("environment: terraform-dev"), 2)
        self.assertEqual(workflow.count("environment: terraform-plan-dev"), 1)
        self.assertEqual(workflow.count("environment: terraform-workload-review-dev"), 0)
        self.assertIn("\n  terraform_plan:", workflow)
        self.assertNotIn("\n  diagnostics_gate:", workflow)
        self.assertIn("name: Apply reviewed workload plan", workflow)
        self.assertIn("needs: [preflight, terraform_apply, backend_package, diagnostics_apply]", workflow)
        self.assertEqual(workflow.count("terraform plan -json -input=false"), 1)
        self.assertIn('terraform-plan-custody.py start-apply --scope workload --plan "$plan_file"', workflow)
        self.assertIn("WORKLOAD_MODE: full", workflow)
        self.assertIn('args=(--workload-mode "$WORKLOAD_MODE")', workflow)
        self.assertIn("grep -Fxq 'azapi_resource.function_auth_settings[0]' \"$state_addresses\"", workflow)
        self.assertIn('--phase plan --exit-code "$plan_status"', workflow)
        self.assertIn('terraform-plan-custody.py restore --scope workload', workflow)
        self.assertIn('terraform-plan-custody.py verify-approval --scope workload', workflow)
        self.assertIn("verify-easy-auth.py --resource-id", workflow)
        self.assertIn("verify-web-push-smoke.py --base-url", workflow)

    def test_manual_web_push_is_independent_and_fail_closed(self):
        workflow = (WORKFLOWS / "deploy-pages.yml").read_text(encoding="utf-8")
        self.assertNotIn("      enable_manual_web_push_test:", workflow)
        self.assertIn("function_key_migration_approval:", workflow)
        self.assertIn("function_key_migration_azure:", workflow)
        self.assertIn("function_key_migration_worker:", workflow)
        self.assertIn("web-push-migration-evidence.py final", workflow)
        self.assertIn("migration-approved-${{ github.run_id }}-${{ github.run_attempt }}", workflow)
        self.assertIn("needs: [preflight, build, release_approval, backend_deploy, backend_reuse, function_key_migration_approval]", workflow)
        self.assertIn("needs.function_key_migration_approval.result == 'success'", workflow)
        self.assertIn("MIGRATE-FUNCTION-KEYS", workflow)
        self.assertIn("git diff --quiet \"$ACTIVE_SHA\" \"$RELEASE_SHA\" -- infra/terraform/function-switches.json", workflow)
        self.assertIn("TF_VAR_enable_manual_web_push_test: ${{ needs.preflight.outputs.manual_test_enabled }}", workflow)
        for name in (
            "MANUAL_TEST_API_AUDIENCE",
            "MANUAL_TEST_API_CLIENT_ID",
            "MANUAL_TEST_API_ISSUER",
            "MANUAL_TEST_CALLER_OBJECT_ID",
        ):
            terraform_name = name.lower()
            self.assertIn(f"TF_VAR_{terraform_name}: ${{{{ vars.{name} || 'disabled' }}}}", workflow)
        self.assertIn("name: Validate manual test Easy Auth configuration", workflow)
        self.assertIn("Manual test Easy Auth configuration is incomplete in terraform-dev.", workflow)
        self.assertIn("TF_VAR_enable_public_web_push: ${{ needs.preflight.outputs.public_enabled }}", workflow)

    def test_diagnostics_plan_and_apply_are_mutually_exclusive(self):
        workflow = (WORKFLOWS / "terraform-diagnostics-reusable.yml").read_text(encoding="utf-8")
        script = Path(__file__).with_name("run-diagnostics-terraform.sh").read_text(encoding="utf-8")
        self.assertIn("if: inputs.operation == 'plan' || inputs.operation == 'apply'", workflow)
        self.assertIn("needs.plan_approval.result == 'success'", workflow)
        self.assertIn("run-diagnostics-terraform.sh plan-seal", workflow)
        self.assertIn("run-diagnostics-terraform.sh apply-reviewed", workflow)
        self.assertNotIn("APPROVED_FINGERPRINT", workflow + script)
        self.assertIn('case "$mode" in plan|plan-seal|apply-reviewed)', script)
        self.assertEqual(script.count("terraform plan -json -detailed-exitcode"), 1)
        self.assertIn('terraform-plan-custody.py" start-apply --scope diagnostics --plan "$scratch/plan.tfplan"', script)


class ReleaseTests(unittest.TestCase):
    def test_semver(self):
        self.assertEqual(release.next_version(["1.9.9", "1.10.2", "v9.0.0"], "patch"), "1.10.3")
        self.assertEqual(release.next_version(["1.10.2"], "minor"), "1.11.0")
        self.assertEqual(release.next_version(["1.10.2"], "major"), "2.0.0")
        self.assertEqual(release.next_version([], "patch"), "0.0.1")
        with self.assertRaises(ValueError):
            release.next_version([], "invalid")

    def test_missing_required_gate_fails_closed(self):
        with patch.object(release, "api", return_value='{"workflow_runs": [], "total_count": 0}'):
            with self.assertRaisesRegex(RuntimeError, "Missing validation"):
                release.check_runs("owner/repo", "sha")

    def test_non_main_is_rejected(self):
        with patch.dict(release.os.environ, {"GITHUB_REF": "refs/heads/feature"}):
            with self.assertRaisesRegex(RuntimeError, "restricted to main"):
                release.require_main("owner/repo", "sha")

    def test_stale_sha_is_rejected(self):
        with patch.dict(release.os.environ, {"GITHUB_REF": "refs/heads/main"}):
            with patch.object(release, "api", return_value="new-sha"):
                with self.assertRaisesRegex(RuntimeError, "main advanced"):
                    release.require_main("owner/repo", "old-sha")

    def test_plan_ignores_removed_legacy_inputs(self):
        from unittest.mock import mock_open
        environment = {"BUMP": "patch", "GITHUB_OUTPUT": "unused",
                       "BOOTSTRAP_FOUNDATION_ONLY": "true", "ALLOW_DESTRUCTIVE": "true"}
        with patch.dict(release.os.environ, environment, clear=True), patch.object(
            release, "require_main"
        ), patch.object(release, "check_runs"), patch.object(
            release, "api", return_value="workflow"
        ), patch.object(release, "tags_at", return_value=[]), patch.object(
            release, "command", return_value=""
        ), patch.object(release.Path, "open", mock_open()) as output:
            release.plan("owner/repo", "a" * 40)
            self.assertTrue(output.called)

    def test_tag_is_idempotent_and_never_retargeted(self):
        environment = {"RELEASE_TAG": "1.2.3"}
        with patch.dict(release.os.environ, environment), patch.object(
            release, "remote_tag", return_value="a" * 40
        ), patch.object(release, "api") as api:
            release.create_tag("owner/repo", "a" * 40)
            api.assert_not_called()
        with patch.dict(release.os.environ, environment), patch.object(
            release, "remote_tag", return_value="b" * 40
        ):
            with self.assertRaisesRegex(RuntimeError, "different SHA"):
                release.create_tag("owner/repo", "a" * 40)

    def test_remote_tag_peels_annotated_tags_and_bounds_a_cycle(self):
        target = "a" * 40
        outer, inner = "b" * 40, "c" * 40
        ref = json.dumps([{"ref": "refs/tags/1.2.3", "object": {"sha": outer, "type": "tag"}}])
        nested = json.dumps({"object": {"sha": inner, "type": "tag"}})
        commit = json.dumps({"object": {"sha": target, "type": "commit"}})
        with patch.object(release, "api", side_effect=[ref, nested, commit]) as api:
            self.assertEqual(release.remote_tag("owner/repo", "1.2.3"), target)
            self.assertEqual([call.args[1] for call in api.call_args_list],
                             ["git/matching-refs/tags/1.2.3", f"git/tags/{outer}", f"git/tags/{inner}"])
        with patch.object(release, "api", side_effect=[ref] + [nested] * 8) as api:
            with self.assertRaisesRegex(RuntimeError, "does not resolve to a commit"):
                release.remote_tag("owner/repo", "1.2.3")
            self.assertEqual(api.call_count, 9)

    def test_release_resume_does_not_duplicate_existing_release(self):
        with patch.dict(release.os.environ, {"RELEASE_TAG": "1.2.3"}), patch.object(
            release, "remote_tag", return_value="a" * 40
        ), patch.object(release, "release_records", return_value=[{"tag_name": "1.2.3", "draft": False, "prerelease": False}]), patch("builtins.print") as output:
            release.publish_release("owner/repo", "a" * 40)
            output.assert_called_once_with("Release 1.2.3 already exists")



site_only_spec = importlib.util.spec_from_file_location(
    "site_only_release", Path(__file__).with_name("site-only-release.py")
)
site_only = importlib.util.module_from_spec(site_only_spec)
site_only_spec.loader.exec_module(site_only)


class SiteOnlyReleaseTests(unittest.TestCase):
    def test_publish_records_original_run_in_the_release_creation_request(self):
        env = {"GITHUB_RUN_ID": "100", "GITHUB_RUN_ATTEMPT": "1", "RELEASE_TAG": "1.2.3"}
        sha = "a" * 40
        previous = {"tag_name": "1.2.2", "draft": False, "prerelease": False}
        with (patch.dict(release.os.environ, env, clear=True),
              patch.object(site_only, "verify_publication") as verify,
              patch.object(site_only.release, "remote_tag", return_value=sha),
              patch.object(site_only.release, "release_records", return_value=[previous]),
              patch.object(site_only.release, "command", return_value="release URL") as command):
            site_only.publish("owner/repo", sha)
            verify.assert_called_once_with("owner/repo", sha)
            args = command.call_args.args
            self.assertEqual(args[:4], ("gh", "release", "create", "1.2.3"))
            self.assertEqual(args[args.index("--notes") + 1],
                             f"<!-- release-publication:v1 run=100 sha={sha} tag=1.2.3 -->\n")
            with patch.dict(release.os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
                with self.assertRaisesRegex(RuntimeError, "RELEASE_REPLAY"):
                    site_only.publish("owner/repo", sha)
            self.assertEqual(command.call_count, 1)

    def full_evidence(self):
        run = {
            "id": 42, "status": "completed", "conclusion": "success",
            "event": "workflow_dispatch", "head_branch": "main",
            "path": site_only.FULL_WORKFLOW, "head_sha": "a" * 40,
        }
        jobs = [{"name": name, "conclusion": "success"} for name in sorted(site_only.FULL_JOBS)]
        backend = next(job for job in jobs if job["name"] == "Deploy and verify notifications backend")
        backend["steps"] = [{"name": name, "status": "completed", "conclusion": "success"}
                            for name in ("Deploy immutable package", "Smoke test")]
        return run, {"total_count": len(jobs), "jobs": jobs}

    def test_path_allowlist_blocks_unknown_and_backend_changes(self):
        for path in ("index.html", "assets/contact/contact.vcf", ".well-known/ai-catalog.json",
                     ".github/scripts/generate-vcards.cjs", ".github/scripts/test-pwa-browser.cjs",
                     ".github/scripts/test-pwa-authorial-reading.cjs", "assets/images/articles/future/cover.webp",
                     "notificacoes/index.html", "assets/css/web-push.css", "docs/adr/0012.md",
                     "AGENTS.md", "content/articles/pt-BR/entry.md", "content/articles/en/entry.md",
                     "content/articles/es-419/entry.md", "artigos/index.html",
                     ".github/webmcp-origin-trial.json", ".github/scripts/webmcp_origin_trial.py",
                     ".agents/skills/portfolio-agent-readiness/SKILL.md",
                     "assets/data/authorial-articles.json", "assets/js/webmcp-articles-data.mjs"):
            self.assertTrue(site_only.allowed_path(path), path)
        for path in ("backend/notifications-functions/Program.cs", "infra/terraform/main.tf",
                     ".github/workflows/deploy-pages.yml", ".github/workflows/deploy-site.yml",
                     ".github/workflows/pwa.yml", ".github/scripts/function-release.py",
                     ".github/workflows/sync-rss-articles.yml", ".github/scripts/test-pwa-authorial-reading-local.cjs",
                     ".github/webmcp-origin-trial.local.json", ".github/scripts/site-only-release.py",
                     ".github/scripts/verify-runtime-iam.py", "global.json",
                     "assets/js/web-push-platform.mjs", "assets/js/web-push-new-module.mjs",
                     "docs/contracts/web-push/new-contract.json", "docs/privacy/web-push/operational-go.json",
                     ".agents/skills/azure-functions/SKILL.md", ".agents/skills/portfolio-agent-readiness/script.py",
                     "sw.js", "unknown.txt", "AGENTS.md.bak", "backend/AGENTS.md",
                     "infra/AGENTS.md", "content/articles/fr/entry.md", "content/articles/pt-BR/entry.html"):
            self.assertFalse(site_only.allowed_path(path), path)

    def test_recent_release_paths_are_reviewed_without_opening_operational_scope(self):
        for path in (".gitattributes", ".github/dependabot.yml",
                     ".github/scripts/test-homologate-domain-edge.ps1",
                     ".github/scripts/test_editorial_routing.py",
                     "edge/cloudflare-worker/src/index.ts",
                     "edge/cloudflare-worker/package-lock.json",
                     "edge/cloudflare-worker/test/gateway.test.mjs",
                     "edge/cloudflare-worker/scripts/audit-dependencies.mjs"):
            with self.subTest(path=path):
                self.assertEqual(site_only.classify_path(path)[0], "protected")
                self.assertFalse(site_only.allowed_path(path))
        self.assertTrue(site_only.allowed_path(".github/scripts/test-pwa-ux-regressions.cjs"))
        for path in (".github/scripts/test-pwa-ux-regressions-local.cjs", "edge/unknown/index.ts"):
            self.assertEqual(site_only.classify_path(path)[0], "unknown")

    def test_site_workflow_preserves_common_build_and_action_versions(self):
        full = (WORKFLOWS / "deploy-pages.yml").read_text(encoding="utf-8")
        site = (WORKFLOWS / "deploy-site.yml").read_text(encoding="utf-8")
        common_actions = (
            "actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09",
            "actions/configure-pages@45bfe0192ca1faeb007ade9deae92b16b8254a0d",
            "actions/upload-pages-artifact@184611a949513b20f61dfa428290541c8711cfdf",
            "actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346",
        )
        build_contract = (
            "uses: ./.github/actions/resume-pdfs",
            'python3 .github/scripts/assemble-site.py . "$RUNNER_TEMP/pages-site"',
            "include-hidden-files: true",
        )
        action = (WORKFLOWS.parent / "actions/resume-pdfs/action.yml").read_text(encoding="utf-8")
        for marker in ("actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1",
                       "node-version: 24", "playwright@1.65.0",
                       "node .github/scripts/generate-resume-pdf.mjs",
                       "python3 .github/scripts/test_resume_pdf_order.py"):
            self.assertIn(marker, action)
        for path in (".github/actions/resume-pdfs/action.yml", ".github/scripts/resume-pdf-cache.py"):
            self.assertFalse(site_only.allowed_path(path), path)
        for marker in common_actions + build_contract:
            self.assertIn(marker, full)
            self.assertIn(marker, site)

    def test_site_publication_order_and_consolidated_result_are_fail_closed(self):
        workflow = (WORKFLOWS / "deploy-site.yml").read_text(encoding="utf-8")
        jobs = ("preflight", "release_approval", "build", "pages_deploy", "pages_smoke",
                "tag", "release", "indexnow", "web_push", "release_result")
        positions = [workflow.index(f"\n  {job}:\n") for job in jobs]
        self.assertEqual(positions, sorted(positions))
        blocks = dict(re.findall(r"(?ms)^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:\n|\Z)", workflow))
        result = blocks["release_result"]
        self.assertIn("if: ${{ always() }}", result)
        self.assertIn("indexnow", result)
        self.assertIn("web_push", result)
        self.assertIn("site-only-release.py result", result)
        for required in ("PREFLIGHT_RESULT", "APPROVAL_RESULT", "BUILD_RESULT",
                         "PAGES_DEPLOY_RESULT", "PAGES_SMOKE_RESULT", "TAG_RESULT",
                         "RELEASE_RESULT", "INDEXNOW_RESULT", "WEB_PUSH_RESULT"):
            self.assertIn(required, result)

    def test_site_smoke_covers_published_contracts_without_mutating_web_push(self):
        workflow = (WORKFLOWS / "deploy-site.yml").read_text(encoding="utf-8")
        smoke = Path(__file__).with_name("site-only-smoke.py").read_text(encoding="utf-8")
        self.assertIn("site-only-smoke.py --base-url", workflow)
        for path in ("/notificacoes/", "/privacidade-web-push/", "/site.webmanifest",
                     "/sw.js", "/.well-known/ard.json", "/.well-known/ai-catalog.json",
                     "/.well-known/poppy.json", "/.well-known/agent-skills/index.json"):
            self.assertIn(path, smoke)
        self.assertNotIn('method="POST"', smoke)
        self.assertNotIn("subscriptions", smoke)

    def test_successful_full_release_requires_backend_and_smoke_evidence(self):
        run, jobs = self.full_evidence()
        with patch.object(site_only, "read_json", side_effect=[{"workflow_runs": [run]}, jobs]):
            self.assertEqual(site_only.latest_full_release("owner/repo"), run)
        jobs["jobs"] = [job for job in jobs["jobs"] if job["name"] != "Package notifications backend"]
        jobs["total_count"] = len(jobs["jobs"])
        with patch.object(site_only, "read_json", side_effect=[{"workflow_runs": [run]}, jobs]):
            with self.assertRaisesRegex(RuntimeError, "missing required preparation"):
                site_only.latest_full_release("owner/repo")

    def test_latest_failed_release_does_not_fall_back(self):
        run, jobs = self.full_evidence()
        newer = {**run, "id": 43, "conclusion": "failure"}
        with patch.object(site_only, "read_json", side_effect=[{"workflow_runs": [run, newer]}, jobs]):
            with self.assertRaisesRegex(RuntimeError, "Latest full release"):
                site_only.latest_full_release("owner/repo")

    def test_failed_backend_smoke_is_rejected(self):
        run, jobs = self.full_evidence()
        backend = next(job for job in jobs["jobs"] if job["name"] == "Deploy and verify notifications backend")
        backend["steps"][1]["conclusion"] = "failure"
        with patch.object(site_only, "read_json", side_effect=[{"workflow_runs": [run]}, jobs]):
            with self.assertRaisesRegex(RuntimeError, "missing successful backend step"):
                site_only.latest_full_release("owner/repo")

    def test_guard_allows_root_agents_with_site_changes_but_not_protected_paths(self):
        run, _ = self.full_evidence()
        paths = ["AGENTS.md", "index.html", "biblioteca-offline/index.html", "sw.js"]
        with patch.object(site_only.release, "command", return_value="b" * 40), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", return_value=run
        ), patch.object(site_only, "changed_paths", return_value=paths), patch.object(
            site_only, "generated_worker_only", return_value=True
        ):
            self.assertEqual(site_only.guard("owner/repo", "b" * 40), run)
            paths.append("infra/terraform/main.tf")
            with self.assertRaisesRegex(RuntimeError, "Full release required"):
                site_only.guard("owner/repo", "b" * 40)

    def test_guard_rejects_changed_protected_paths(self):
        run, _ = self.full_evidence()
        with patch.object(site_only.release, "command", return_value="b" * 40), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", return_value=run
        ), patch.object(site_only, "changed_paths", return_value=["infra/terraform/main.tf"]):
            with self.assertRaisesRegex(RuntimeError, "Full release required"):
                site_only.guard("owner/repo", "b" * 40)

    def test_site_only_accepts_only_generated_worker_revision(self):
        source = (ROOT / "sw.js").read_text(encoding="utf-8")
        previous = site_only.revision.VERSION_PATTERN.sub(
            'const CACHE_VERSION = "sha256-previous";', source, count=1
        )
        with tempfile.TemporaryDirectory() as temp:
            worker = Path(temp) / "sw.js"
            worker.write_text(source, encoding="utf-8")
            original = Path.cwd()
            try:
                os.chdir(temp)
                with patch.object(site_only.subprocess, "check_output", side_effect=[previous, source]), patch.object(
                    site_only.revision, "verify"
                ) as verify:
                    self.assertTrue(site_only.generated_worker_only("a" * 40))
                    verify.assert_called_once()
                modified = source.replace("await self.skipWaiting();", "await self.skipWaiting('changed');")
                worker.write_text(modified, encoding="utf-8")
                with patch.object(site_only.subprocess, "check_output", side_effect=[previous, modified]), patch.object(
                    site_only.revision, "verify"
                ):
                    self.assertFalse(site_only.generated_worker_only("a" * 40))
                worker.write_text(source, encoding="utf-8")
                with patch.object(site_only.subprocess, "check_output", side_effect=[previous, source]), patch.object(
                    site_only.revision, "verify", side_effect=ValueError("stale revision")
                ):
                    self.assertFalse(site_only.generated_worker_only("a" * 40))
            finally:
                os.chdir(original)

    def test_future_trilingual_article_passes_site_only_after_new_full_baseline(self):
        run, _ = self.full_evidence()
        revision = site_only.revision
        policy = {"schema_version": 1, "institutional": {"home": ["/en/"], "resume": [],
                  "services": [], "library": [], "web_push": [], "article_catalog": sorted(revision.ARTICLE_CATALOGS),
                  "rss": sorted(revision.RSS_PAGES)},
                  "fallbacks": [], "excluded_redirects": ["/pt-br/"], "assets": [revision.ARTICLE_MANIFEST]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def write(path, content):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8", newline="\n")

            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()

            def commit(message):
                git("add", "--all")
                git("-c", "commit.gpgsign=false", "-c", "core.hooksPath=.git/hooks-disabled", "commit", "-qm", message)
                return git("rev-parse", "HEAD")

            git("init", "-b", "main")
            git("config", "user.name", "Site Only fixture")
            git("config", "user.email", "site-only@example.invalid")
            git("config", "core.autocrlf", "false")
            write(revision.POLICY, json.dumps(policy))
            write("site.webmanifest", "{}")
            write(revision.ARTICLE_MANIFEST.lstrip("/"), "[]\n")
            for path in ("en", "artigos", "en/articles", "es/articulos"):
                write(f"{path}/index.html", "<p>Previous content</p>\n")
            for route in revision.RSS_PAGES:
                write(route.lstrip("/") + "index.html", "<main>RSS</main>\n")
            write("pt-br/index.html", (ROOT / "pt-br/index.html").read_text(encoding="utf-8"))
            write("sw.js", (ROOT / "sw.js").read_text(encoding="utf-8"))
            write("sw.js", revision.expected_source(root))
            old_full = commit("Existing Full baseline")

            protected = {".github/scripts/site-only-release.py", ".github/workflows/sync-rss-articles.yml"}
            for path in sorted(protected):
                write(path, "Reviewed policy or workflow change\n")
            write(".github/scripts/test-pwa-authorial-reading.cjs", "Frontend test fixture\n")
            new_full = commit("Reviewed release policy established by Full")

            article_paths = {"assets/images/articles/future/cover.webp", "sitemap.xml", "llms.txt",
                             "assets/data/authorial-articles.json", "assets/js/webmcp-articles-data.mjs"}
            article_paths.update(path.lstrip("/") for path in revision.OPTIONAL_SEARCH)
            for language, slug in (("pt-BR", "artigos/futuro"), ("en", "en/articles/future"),
                                   ("es-419", "es/articulos/futuro")):
                article_paths.update({f"content/articles/{language}/future.md", f"{slug}/index.html",
                                      f"{slug.rsplit('/', 1)[0]}/feed.xml"})
            for path in sorted(article_paths):
                write(path, "Published article fixture\n")
            write("en/index.html", "<p>New authorial article highlight</p>\n")
            write("sw.js", revision.expected_source(root))
            head = commit("Publish the next trilingual article")

            with chdir(root), patch.object(site_only.release, "require_main"), patch.object(
                site_only.release, "api", return_value="workflow"
            ), patch.object(site_only, "latest_full_release", return_value=run) as baseline:
                run["head_sha"] = old_full
                accumulated = site_only.changed_paths(old_full, head)
                decisions = site_only.classify_changes(old_full, accumulated)
                self.assertEqual({path for path, info in decisions.items() if info[0] == "protected"}, protected)
                self.assertNotIn("unknown", {info[0] for info in decisions.values()})
                with self.assertRaisesRegex(RuntimeError, "Full release required"):
                    site_only.guard("owner/repo", head)

                run["head_sha"] = new_full
                self.assertEqual(set(site_only.changed_paths(new_full, head)), article_paths | {"en/index.html", "sw.js"})
                self.assertTrue(site_only.generated_worker_only(new_full))
                self.assertEqual(site_only.guard("owner/repo", head), run)
                self.assertEqual(baseline.call_count, 2)

    def test_guard_allows_generated_worker_but_rejects_other_worker_changes(self):
        run, _ = self.full_evidence()
        with patch.object(site_only.release, "command", return_value="b" * 40), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", return_value=run
        ), patch.object(site_only, "changed_paths", return_value=["index.html", "sw.js"]), patch.object(
            site_only, "generated_worker_only", return_value=True
        ):
            self.assertEqual(site_only.guard("owner/repo", "b" * 40), run)
        with patch.object(site_only.release, "command", return_value="b" * 40), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", return_value=run
        ), patch.object(site_only, "changed_paths", return_value=["index.html", "sw.js"]), patch.object(
            site_only, "generated_worker_only", return_value=False
        ):
            with self.assertRaisesRegex(RuntimeError, "Full release required"):
                site_only.guard("owner/repo", "b" * 40)

    def test_retry_rechecks_baseline(self):
        with patch.object(site_only, "guard", return_value={"id": 43}), patch.dict(
            site_only.os.environ, {"BASELINE_RUN_ID": "42"}
        ):
            with self.assertRaisesRegex(RuntimeError, "baseline changed"):
                site_only.recheck("owner/repo", "b" * 40)

    def test_consolidated_result_rejects_failures_skips_and_cancellations(self):
        successful = {name: "success" for name in site_only.REQUIRED_RESULT_ENV}
        with patch.dict(site_only.os.environ, successful, clear=False):
            site_only.validate_result("owner/repo", "a" * 40)
        for conclusion in ("failure", "skipped", "cancelled"):
            results = {**successful, "INDEXNOW_RESULT": conclusion}
            with self.subTest(conclusion=conclusion), patch.dict(
                site_only.os.environ, results, clear=False
            ):
                with self.assertRaisesRegex(RuntimeError, "INDEXNOW_RESULT"):
                    site_only.validate_result("owner/repo", "a" * 40)

    def test_metadata_rejects_superseded_pages_revision(self):
        with patch.dict(site_only.os.environ, {"GITHUB_REF": "refs/heads/main"}), patch.object(
            site_only.release, "command", return_value="a" * 40
        ), patch.object(site_only.publication, "latest_successful_pages_deployment",
                        return_value=({"sha": "b" * 40}, {})):
            with self.assertRaisesRegex(RuntimeError, "superseded"):
                site_only.verify_publication("owner/repo", "a" * 40)

    def test_site_workflow_is_manual_serialized_and_has_no_azure_jobs(self):
        workflow = (WORKFLOWS / "deploy-site.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertIn("format('production-release-{0}', github.repository)", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertNotIn("azure/login", workflow)
        self.assertNotIn("environment: terraform-dev", workflow)
        self.assertNotIn("environment: functions-dev", workflow)
        self.assertNotIn("terraform apply", workflow)
        self.assertEqual(workflow.count("id-token: write"), 2)
        self.assertEqual(workflow.count("environment: release-dev"), 1)
        self.assertIn("needs: [preflight, scope]", workflow)
        self.assertIn("site-only-release.py recheck", workflow)
        self.assertIn("needs: [preflight, pages_smoke]", workflow)
        self.assertIn("uses: ./.github/workflows/web-push-post-release.yml", workflow)
        self.assertIn("mode: ${{ inputs.web_push_mode }}", workflow)
        self.assertNotIn("AZURE_", workflow)
        self.assertNotIn("ARM_", workflow)


if __name__ == "__main__":
    unittest.main()
