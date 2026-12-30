"""No-network contract tests for editorial publication coordination."""
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).parents[2]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publication = load("editorial_publication", "editorial-publication.py")
gates = load("editorial_gates", "editorial-gates.py")
merge = load("editorial_merge", "editorial-merge.py")
rebase = load("editorial_rebase", "editorial-rebase.py")
SHA = "a" * 40
BASE = "b" * 40


class EditorialWorkflowTests(unittest.TestCase):
    def test_newsletter_flows_share_gates_merge_and_publication(self):
        workflows = ROOT / ".github/workflows"
        for name in ("import-newsletter-article", "sync-newsletter-articles"):
            text = (workflows / f"{name}.yml").read_text(encoding="utf-8")
            self.assertIn("uses: ./.github/workflows/editorial-pr.yml", text)
            self.assertNotIn("repos/${GH_REPO}/pages/builds", text)
            self.assertNotIn("rebuild_pages:", text)
            self.assertIn("editorial-rebase.py verify-main", text)
            self.assertIn("pwa_revision.py --write", text)
            self.assertIn("render-editorial-library.py", text)
            self.assertLess(text.index("render-editorial-library.py"), text.index("sync-seo.py"))
            self.assertRegex(text, r"(?m)^\s+git add [^\n]*sitemap\.xml sw\.js$")
        trigger = (workflows / "editorial-publication.yml").read_text(encoding="utf-8")
        shared = (workflows / "editorial-pr.yml").read_text(encoding="utf-8")
        self.assertIn("gh workflow run editorial-publication.yml", shared)
        self.assertNotIn("workflow_run:", trigger)
        self.assertIn("types: [closed]", trigger)
        self.assertIn("workflow_dispatch:", trigger)
        self.assertIn('7 * * * *', trigger)
        self.assertEqual((workflows / "sync-newsletter-articles.yml").read_text(encoding="utf-8").count("schedule:"), 0)
        self.assertFalse((workflows / "sync-devto-articles.yml").exists())
        self.assertFalse((workflows / "sync-hashnode-articles.yml").exists())

    def test_legacy_feed_importers_are_retired(self):
        self.assertFalse((ROOT / ".github/workflows/sync-rss-articles.yml").exists())
        for source in ("devto", "hashnode"):
            self.assertFalse((ROOT / f".github/scripts/sync-{source}-articles.py").exists())
            self.assertTrue((ROOT / f"assets/data/{source}-articles.json").is_file())

    def test_newsletter_and_authorial_publication_paths_stay_independent(self):
        workflows = ROOT / ".github/workflows"
        for path in ("import-newsletter-article.yml", "sync-newsletter-articles.yml"):
            text = (workflows / path).read_text(encoding="utf-8")
            self.assertIn("workflow_dispatch:", text)
            self.assertIn("render-newsletter.py", text)
            self.assertIn("generate-newsletter-feed.py", text)
            self.assertNotIn("sync-rss-articles.py", text)
        self.assertIn('cron: "7 * * * *"', (workflows / "editorial-publication.yml").read_text(encoding="utf-8"))
        authorial = load("editorial_content", "editorial_content.py")
        self.assertEqual(set(authorial.ROUTES), {"pt-BR", "en", "es-419"})
        self.assertNotIn("sync-rss-articles.py", (ROOT / ".github/scripts/build-authorial-site.py").read_text(encoding="utf-8"))

    def assert_merge_checkout_contract(self, workflow):
        merge_job = workflow.split("\n  merge:\n", 1)[1].split("\n  reconcile:\n", 1)[0]
        # Enforce the canonical block-style step without accepting comment text
        # or inputs from any other step. No YAML dependency is required.
        lines = [line for line in merge_job.splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        steps = re.split(r"(?m)^      - ", "\n".join(lines))[1:]
        checkouts = [(i, step) for i, step in enumerate(steps)
                     if re.search(r"(?m)^(?:uses:|        uses:) actions/checkout@", step)]
        scripts = [i for i, step in enumerate(steps)
                   if re.search(r"(?m)^        run: python3 \.github/scripts/editorial-merge\.py$", step)]
        self.assertEqual(len(checkouts), 1, "Expected exactly one checkout step")
        self.assertEqual(len(scripts), 1, "Expected exactly one merge script step")
        checkout_index, checkout_step = checkouts[0]
        self.assertLess(checkout_index, scripts[0])
        self.assertRegex(
            checkout_step.rstrip("\n"),
            r"\Aname: Checkout repository\n"
            r"        uses: actions/checkout@[0-9a-f]{40}(?: +#[^\n]*)?\n"
            r"        with:\n"
            r"          ref: \$\{\{ github\.sha \}\}\n"
            r"          persist-credentials: false\Z",
        )

    def test_merge_checks_out_trusted_revision_before_running_script(self):
        workflow = (ROOT / ".github/workflows/editorial-pr.yml").read_text(encoding="utf-8")
        self.assert_merge_checkout_contract(workflow)

    def test_merge_checkout_rejects_misleading_comments_and_other_steps(self):
        workflow = (ROOT / ".github/workflows/editorial-pr.yml").read_text(encoding="utf-8")
        valid_inputs = "          ref: ${{ github.sha }}\n          persist-credentials: false"
        unsafe_inputs = "          ref: main\n          persist-credentials: true"
        self.assertEqual(workflow.count(valid_inputs), 1)
        variants = {
            "credentials persisted": workflow.replace(valid_inputs, valid_inputs.replace("false", "true")),
            "untrusted ref": workflow.replace(valid_inputs, valid_inputs.replace("${{ github.sha }}", "main")),
            "comment spoofing": workflow.replace(
                valid_inputs, unsafe_inputs + "\n          # ref: ${{ github.sha }}\n          # persist-credentials: false"
            ),
            "other step spoofing": workflow.replace(
                valid_inputs, unsafe_inputs + "\n      - name: Unrelated step\n        run: |\n" + valid_inputs
            ),
            "missing inputs": workflow.replace(valid_inputs, ""),
            "duplicate credential input": workflow.replace(
                valid_inputs, valid_inputs + "\n          persist-credentials: true"
            ),
        }
        for scenario, invalid in variants.items():
            with self.subTest(scenario=scenario):
                self.assertNotEqual(invalid, workflow)
                with self.assertRaises(AssertionError):
                    self.assert_merge_checkout_contract(invalid)

    def test_full_release_validation_only_never_enters_release_jobs(self):
        full = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("inputs.validation_only != true", full)
        self.assertIn("inputs.validation_only == true", full)
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.validation_only != true", full)
        self.assertIn("if: always() && github.event_name == 'workflow_dispatch' && inputs.validation_only != true", full)
        self.assertIn("production-release-{0}", full)
        site = (ROOT / ".github/workflows/deploy-site.yml").read_text(encoding="utf-8")
        self.assertIn("environment: release-dev", site)
        self.assertIn("EXPECTED_SHA: ${{ inputs.expected_sha }}", site)

    def test_no_token_dispatches_every_gate_including_full_ci(self):
        self.assertEqual(len(gates.WORKFLOWS), 10)
        self.assertIn("deploy-pages.yml", gates.WORKFLOWS)
        self.assertIn("adr-guard.yml", gates.WORKFLOWS)
        self.assertIn("terraform-validation.yml", gates.WORKFLOWS)
        self.assertIn("Lighthouse quality", gates.checks.REQUIRED_CHECKS)
        self.assertIn("Terraform fmt and validate", gates.checks.REQUIRED_CHECKS)
        self.assertIn("SonarQube required validation", gates.checks.REQUIRED_CHECKS)
        self.assertIn("pwa.yml", gates.WORKFLOWS)
        self.assertIn("edge-worker.yml", gates.WORKFLOWS)

    def test_dedicated_and_default_tokens_follow_distinct_gate_paths(self):
        base = {"GH_REPO": "owner/repo", "PR_NUMBER": "31",
                "PR_BRANCH": "automation/sync-devto-articles", "GH_TOKEN": "test-token"}
        with patch.dict(os.environ, {**base, "DEDICATED_TOKEN": "true"}), patch.object(
            gates, "candidate", return_value=SHA
        ), patch.object(gates.checks, "wait_for_checks") as wait, patch.object(gates, "gh") as gh:
            gates.main()
            wait.assert_called_once()
            gh.assert_not_called()
        with patch.dict(os.environ, {**base, "DEDICATED_TOKEN": "false"}), patch.object(
            gates, "candidate", return_value=SHA
        ), patch.object(gates, "dispatched_run", return_value=42), patch.object(
            gates.checks, "wait_for_checks"
        ) as wait, patch.object(gates, "gh") as gh:
            gates.main()
            self.assertEqual(gh.call_count, 10)
            self.assertTrue(all(call.args[:2] == ("workflow", "run") for call in gh.call_args_list))
            self.assertTrue(any("validation_only=true" in call.args for call in gh.call_args_list))
            self.assertTrue(any("editorial_pr=31" in call.args for call in gh.call_args_list))
            self.assertTrue(any("target=validate" in call.args for call in gh.call_args_list))
            wait.assert_called_once_with("owner/repo", "31", "test-token", SHA,
                                         attempted=dict.fromkeys(gates.WORKFLOWS, 42))

    def test_shared_file_regeneration_restores_main_before_render(self):
        text = Path(rebase.__file__).read_text(encoding="utf-8")
        self.assertLess(text.index('subprocess.run(["git", "restore"'), text.index('render-newsletter.py'))
        self.assertTrue({"index.html", "en/index.html", "es/index.html",
                         "sitemap.xml"}
                        .issubset(set(rebase.SHARED)))
        self.assertLess(text.index('render-editorial-library.py'), text.index('sync-seo.py'))
        self.assertIn('subprocess.run([sys.executable, ".github/scripts/sync-seo.py"', text)
        self.assertIn('"newsletter/feed.xml", "sw.js"', text)
        self.assertIn('subprocess.run([sys.executable, ".github/scripts/pwa_revision.py", "--write"', text)
        with patch.object(rebase.subprocess, "check_output", side_effect=["a" * 40, "b" * 40]):
            with self.assertRaisesRegex(RuntimeError, "main advanced"):
                rebase.verify_main()


class EditorialDecisionTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"GH_REPO": "owner/repo", "EVENT_NAME": "workflow_dispatch"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_pending_auto_merge_and_manual_merge_provenance(self):
        self.assertTrue(publication.editorial_branch("automation/import-newsletter-article-123"))
        self.assertTrue(publication.editorial_branch("automation/sync-hashnode-articles"))  # legacy merges
        self.assertTrue(publication.editorial_branch("automation/sync-rss-articles"))
        self.assertFalse(publication.editorial_branch("automation/sync-rss-articles-evil"))
        self.assertFalse(publication.editorial_branch("automation/sync-hashnode-articles-evil"))
        self.assertFalse(publication.editorial_branch("feature/untrusted"))

    # The previous Site Only decision tests now exercise the actual two-stage
    # assess/request contract in test_editorial_routing.py.

    def test_merged_pr_requires_own_repository_branch_and_ancestry(self):
        candidate = {
            "number": 31, "merged_at": "2026-12-01T12:00:00Z",
            "merge_commit_sha": SHA,
            "head": {"ref": "automation/sync-devto-articles", "repo": {"full_name": "owner/repo"}},
            "base": {"ref": "main"},
        }
        with patch.object(publication, "api", side_effect=[
            [candidate], [{"filename": "assets/data/devto-articles.json"}]
        ]), patch.object(publication.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            self.assertEqual(publication.merged_editorial_pr("owner/repo", BASE, SHA), 31)
        candidate["head"]["repo"]["full_name"] = "attacker/fork"
        with patch.object(publication, "api", side_effect=[[candidate], []]), patch.object(
            publication.subprocess, "run"
        ) as ancestry:
            self.assertIsNone(publication.merged_editorial_pr("owner/repo", BASE, SHA))
            ancestry.assert_not_called()

    def test_candidate_checks_reject_foreign_or_changed_pr(self):
        pr = {"state": "open", "base": {"ref": "main"},
              "head": {"ref": "automation/sync-devto-articles", "sha": SHA,
                       "repo": {"full_name": "owner/repo"}}}
        with patch.object(gates.checks, "api_get", return_value=pr):
            self.assertEqual(gates.candidate("owner/repo", "31", pr["head"]["ref"], "token"), SHA)
        pr["head"]["repo"]["full_name"] = "attacker/fork"
        with patch.object(gates.checks, "api_get", return_value=pr):
            with self.assertRaisesRegex(RuntimeError, "origin"):
                gates.candidate("owner/repo", "31", pr["head"]["ref"], "token")

    def test_failed_push_cannot_be_masked_by_dispatched_gate(self):
        push = {"id": 1, "event": "push", "status": "completed", "conclusion": "failure",
                "head_sha": SHA, "head_branch": "main", "path": ".github/workflows/site-validation.yml",
                "repository": {"full_name": "owner/repo"}, "head_repository": {"full_name": "owner/repo"}}
        dispatched = {**push, "id": 2, "event": "workflow_dispatch", "conclusion": "success"}
        snapshot = {"site-validation.yml": push}
        with patch.object(publication, "api", return_value={"workflow_runs": [push, dispatched], "total_count": 2}) as api:
            self.assertEqual(publication.validation_snapshot("owner/repo", SHA, snapshot), snapshot)
            api.assert_called_once()
        with patch.object(publication, "dispatch_missing_validations"), patch.object(
            publication, "validation_snapshot", return_value={"site-validation.yml": {**push, "html_url": "https://example.invalid"}}
        ):
            with self.assertRaisesRegex(RuntimeError, "quality gate failed"):
                publication.await_validations("owner/repo", SHA)

    def test_lighthouse_dispatch_includes_published_base_and_exact_head(self):
        with patch.object(publication.release, "api", return_value=SHA), patch.object(publication.subprocess, "run") as run:
            publication.dispatch_validation("owner/repo", "lighthouse.yml", BASE, SHA)
            run.assert_called_once_with(["gh", "workflow", "run", "lighthouse.yml", "--repo", "owner/repo",
                                        "--ref", "main", "-f", "mode=incremental", "-f", f"base_sha={BASE}",
                                        "-f", f"head_sha={SHA}"], check=True)
        with patch.object(publication.release, "api", return_value=BASE), patch.object(publication.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "main advanced"):
                publication.dispatch_validation("owner/repo", "lighthouse.yml", BASE, SHA)
            run.assert_not_called()

    def test_active_lighthouse_can_complete_beyond_the_other_gates_deadline(self):
        success = {"status": "completed", "conclusion": "success"}
        with patch.object(publication, "dispatch_missing_validations"), patch.object(publication, "validation_snapshot", side_effect=[
            {"lighthouse.yml": {"status": "in_progress"}, "site-validation.yml": success},
            {"lighthouse.yml": success, "site-validation.yml": success},
        ]), patch.object(publication.time, "monotonic", side_effect=[0, 65 * 60]), patch.object(
            publication.time, "sleep"
        ) as sleep, patch.object(publication.release, "check_runs") as check_runs:
            self.assertTrue(publication.await_validations("owner/repo", SHA, BASE))
            sleep.assert_called_once_with(60)
            check_runs.assert_called_once_with("owner/repo", SHA)

    def test_only_an_active_lighthouse_run_can_defer_to_the_next_reconciliation(self):
        success = {"status": "completed", "conclusion": "success"}
        cases = (
            ({"status": "in_progress"}, success, 120, False),
            (None, success, 55, None),
            ({"status": "in_progress"}, {"status": "in_progress"}, 55, None),
        )
        for lighthouse, site, minutes, result in cases:
            with self.subTest(lighthouse=lighthouse, site=site), patch.object(
                publication, "dispatch_missing_validations"
            ), patch.object(
                publication, "validation_snapshot", return_value={"lighthouse.yml": lighthouse, "site-validation.yml": site}
            ), patch.object(publication.time, "monotonic", side_effect=[0, minutes * 60]), patch.object(
                publication.release, "check_runs"
            ) as check_runs, patch.object(publication, "summary") as summary:
                if result is None:
                    with self.assertRaisesRegex(RuntimeError, "Timed out"):
                        publication.await_validations("owner/repo", SHA, BASE)
                    summary.assert_not_called()
                else:
                    self.assertIs(publication.await_validations("owner/repo", SHA, BASE), result)
                    summary.assert_called_once()
                check_runs.assert_not_called()

    def test_push_visibility_grace_avoids_duplicate_full_validation(self):
        visible = {"status": "in_progress", "conclusion": None}
        calls = {}
        def snapshot(repo, sha, workflows):
            result = {}
            for workflow in workflows:
                calls[workflow] = calls.get(workflow, 0) + 1
                result[workflow] = visible if calls[workflow] > 1 else None
            return result
        with patch.object(publication, "validation_snapshot", side_effect=snapshot), patch.object(
            publication, "dispatch_validation"
        ) as dispatch, patch.object(publication.time, "sleep"):
            publication.dispatch_missing_validations("owner/repo", SHA, BASE)
            dispatch.assert_called_once_with("owner/repo", "lighthouse.yml", BASE, SHA)

    def test_missing_push_after_grace_uses_explicit_editorial_fallback(self):
        visible = {"status": "in_progress", "conclusion": None}
        with patch.object(publication, "validation_snapshot", side_effect=lambda repo, sha, workflows:
            {workflow: None if workflow == "deploy-pages.yml" else visible for workflow in workflows}
        ), patch.object(publication, "dispatch_validation") as dispatch, patch.object(publication.time, "sleep") as sleep:
            publication.dispatch_missing_validations("owner/repo", SHA, BASE)
            self.assertEqual(sleep.call_count, 6)
            dispatch.assert_called_once_with("owner/repo", "deploy-pages.yml", BASE, SHA)

    def test_editorial_fallback_dispatch_carries_sha_and_never_authorizes_release(self):
        with patch.object(publication.release, "api", return_value=SHA), patch.object(publication.subprocess, "run") as run:
            for workflow in ("deploy-pages.yml", "terraform-validation.yml", "accessibility.yml"):
                publication.dispatch_validation("owner/repo", workflow, BASE, SHA)
                args = run.call_args.args[0]
                self.assertIn(f"editorial_sha={SHA}", args)
                if workflow == "deploy-pages.yml":
                    self.assertIn("validation_only=true", args)
                elif workflow == "terraform-validation.yml":
                    self.assertIn("operation=validate", args)
            publication.dispatch_validation("owner/repo", "edge-worker.yml", BASE, SHA)
            self.assertIn("target=validate", run.call_args.args[0])

    def test_site_only_rejects_changed_or_published_sha_before_approval(self):
        with patch.dict(os.environ, {"EXPECTED_SHA": BASE, "BUMP": "patch"}), patch.object(
            publication.site_only, "guard"
        ) as guard:
            with self.assertRaisesRegex(RuntimeError, "does not match"):
                publication.site_only.plan("owner/repo", SHA)
            guard.assert_not_called()
        with patch.dict(os.environ, {"EXPECTED_SHA": SHA, "BUMP": "patch"}), patch.object(
            publication.site_only, "guard", return_value={"id": 42}
        ), patch.object(publication.release, "check_runs"), patch.object(
            publication.release, "tags_at", return_value=["1.2.3"]
        ), patch.object(publication.site_only, "read_json", return_value=[{"tag_name": "1.2.3"}]):
            with self.assertRaisesRegex(RuntimeError, "already has a published"):
                publication.site_only.plan("owner/repo", SHA)

    def test_merge_pending_does_not_claim_publication(self):
        state = {"state": "OPEN", "mergedAt": None, "mergeCommit": None,
                 "headRefName": "automation/sync-devto-articles", "headRefOid": SHA, "baseRefName": "main"}
        with tempfile.TemporaryDirectory() as temp:
            env = {"PR_NUMBER": "31", "PR_BRANCH": state["headRefName"], "EXPECTED_SHA": SHA,
                   "GITHUB_STEP_SUMMARY": str(Path(temp) / "summary")}
            with patch.dict(os.environ, env), patch.object(
                merge, "pr_state", side_effect=[state, state, state]
            ), patch.object(merge, "gh", side_effect=[subprocess.CalledProcessError(1, "gh"), ""]) as gh:
                merge.main()
                for call in gh.call_args_list:
                    self.assertEqual(call.args[call.args.index("--match-head-commit") + 1], SHA)
            self.assertIn("awaits auto-merge", Path(env["GITHUB_STEP_SUMMARY"]).read_text(encoding="utf-8"))
            with patch.dict(os.environ, env), patch.object(
                merge, "pr_state", side_effect=[state, state]
            ), patch.object(merge, "gh", side_effect=subprocess.CalledProcessError(1, "gh")):
                with self.assertRaises(subprocess.CalledProcessError):
                    merge.main()
            self.assertIn("remains blocked", Path(env["GITHUB_STEP_SUMMARY"]).read_text(encoding="utf-8"))
            with patch.dict(os.environ, env), patch.object(merge, "gh") as gh, patch.object(
                merge, "pr_state", return_value=state | {"headRefOid": BASE}
            ), self.assertRaisesRegex(RuntimeError, "changed after validation"):
                merge.main()
            gh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
