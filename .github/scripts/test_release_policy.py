import importlib.util
import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config = load("release_config", "release-config.py")
rollback = load("backend_rollback", "backend-rollback.py")
go = load("web_push_authorization", "web-push-authorization.py")
site_only = load("site_only_policy", "site-only-release.py")
editorial_scope = load("editorial_scope", "editorial-validation.py")
ROOT = Path(__file__).parents[2]


class SiteOnlyEligibilityPolicyTests(unittest.TestCase):
    def test_path_categories_are_fail_closed_and_protected_first(self):
        cases = (
            ("index.html", "eligible", "site metadata/tooling"),
            ("assets/css/site.css", "eligible", "site content"),
            ("assets/data/newsletter-articles.json", "eligible", "site content"),
            ("case-studies/new-case/index.html", "eligible", "site content"),
            ("en/case-studies/new-case/index.html", "eligible", "site content"),
            ("es/case-studies/new-case/index.html", "eligible", "site content"),
            (".cspell.json", "eligible", "frontend quality"),
            (".cspell/site-terms.txt", "eligible", "frontend quality"),
            (".github/drafts/issue-171/render_previews.py", "eligible", "editorial draft"),
            (".github/scripts/test-pwa-installed.cjs", "eligible", "site tooling"),
            (".github/scripts/test-pwa-authorial-reading.cjs", "eligible", "site tooling"),
            ("content/articles/pt-BR/future-pt.md", "eligible", "authorial source"),
            ("content/articles/en/future-en.md", "eligible", "authorial source"),
            ("content/articles/es-419/future-es.md", "eligible", "authorial source"),
            ("assets/images/articles/future/cover.webp", "eligible", "site content"),
            ("en/articles/future/index.html", "eligible", "site content"),
            ("es/articulos/feed.xml", "eligible", "site content"),
            ("scripts/security/test_zap_dast.py", "eligible", "site tooling"),
            (".github/security-edge-policy.json", "eligible", "edge validation proposal"),
            ("sw.js", "protected", "service worker"),
            ("backend/notifications-functions/Program.cs", "protected", "backend"),
            ("infra/terraform/main.tf", "protected", "infrastructure"),
            ("infra/terraform/rbac/new-role.json", "protected", "infrastructure"),
            (".github/workflows/functions-oidc-validation.yml", "protected", "workflow"),
            (".github/workflows/sync-rss-articles.yml", "protected", "workflow"),
            ("assets/js/web-push-platform.mjs", "protected", "Web Push contract"),
            ("docs/contracts/web-push/new.json", "protected", "Web Push contract"),
            ("docs/privacy/web-push/operational-go.json", "protected", "Web Push privacy"),
            ("docs/adr/0025-harmonizar-releases-e-autorizacao-operacional.md", "protected", "Web Push authorization"),
            (".github/scripts/pwa_revision.py", "protected", "release operation"),
            (".github/scripts/editorial-release.py", "protected", "release operation"),
            (".github/scripts/test_editorial_release.py", "protected", "release operation"),
            (".github/scripts/sync-book.py", "protected", "release operation"),
            (".github/scripts/book_catalog.py", "protected", "release operation"),
            (".github/scripts/book_downloads.py", "protected", "release operation"),
            (".github/scripts/book_release_notes.py", "protected", "release operation"),
            ("livros/engenharia-dotnet/index.html", "eligible", "site metadata/tooling"),
            ("livros/engenharia-dotnet/feed.xml", "eligible", "site metadata/tooling"),
            ("assets/data/engenharia-dotnet-downloads.v1.json", "eligible", "site content"),
            ("livros/engenharia-dotnet/outro.html", "unknown", "unclassified"),
            (".github/scripts/editorial-deploy.py", "protected", "release operation"),
            (".github/scripts/editorial-routing.py", "protected", "release operation"),
            (".github/workflows/editorial-publication.yml", "protected", "workflow"),
            (".github/scripts/editorial-smoke.py", "protected", "release operation"),
            (".github/workflows/deploy-editorial.yml", "protected", "workflow"),
            (".github/editorial-release-policy.json", "protected", "release operation"),
            (".github/scripts/editorial-validation.py", "protected", "release operation"),
            (".github/scripts/resume-pdf-cache.py", "protected", "release operation"),
            (".github/scripts/test_resume_pdf_cache.py", "protected", "release operation"),
            (".github/scripts/test_gateway_release_contract.py", "protected", "release operation"),
            (".github/scripts/site-only-release.py", "protected", "release operation"),
            (".github/scripts/indexnow-mode.py", "protected", "release operation"),
            (".github/scripts/indexnow-payload.py", "protected", "release operation"),
            (".github/scripts/assemble-site.py", "protected", "release operation"),
            ("scripts/security/zap_dast.py", "protected", "release operation"),
            (".github/workflows/deploy-site.yml", "protected", "workflow"),
            (".github/scripts/test_terraform_release_plan.py", "protected", "backend/infrastructure tooling"),
            (".github/site-domain.json", "protected", "release operation"),
            (".github/site-language-order.json", "eligible", "site metadata"),
            (".github/webmcp-origin-trial.json", "eligible", "site metadata"),
            (".github/scripts/webmcp_origin_trial.py", "eligible", "site metadata/tooling"),
            (".github/scripts/test-analytics-unit.cjs", "eligible", "site metadata/tooling"),
            (".github/scripts/test-analytics.cjs", "eligible", "site metadata/tooling"),
            (".github/scripts/test-pwa-analytics-containment.cjs", "eligible", "site metadata/tooling"),
            (".github/scripts/test-analytics-other.cjs", "unknown", "unclassified"),
            (".github/scripts/test-new-script.py", "unknown", "unclassified"),
            (".github/scripts/test-pwa-authorial-reading-extra.cjs", "unknown", "unclassified"),
            ("scripts/new-helper.py", "unknown", "unclassified"),
            ("CHANGELOG.md", "eligible", "documentation"),
            ("CHANGELOG-extra.md", "unknown", "unclassified"),
            ("unknown.txt", "unknown", "unclassified"),
        )
        for path, decision, category in cases:
            with self.subTest(path=path):
                self.assertEqual(site_only.classify_path(path)[:2], (decision, category))

    def test_original_23_paths_are_eligible(self):
        paths = [".cspell.json", ".cspell/site-terms.txt"]
        paths += [f".github/drafts/issue-171/{name}" for name in (
            "README.md", "architecture.en.md", "arquitectura.es-419.md", "arquitetura.pt-BR.md",
            "containers.en.svg", "containers.es-419.svg", "containers.pt-BR.svg",
            "context.en.svg", "context.es-419.svg", "context.pt-BR.svg",
            "preview.en.html", "preview.es-419.html", "preview.pt-BR.html",
            "render_diagrams.py", "render_previews.py",
        )]
        paths += [".github/scripts/capture-issue-334-evidence.cjs",
                  ".github/scripts/test-pwa-installed.cjs",
                  ".github/scripts/test-security-edge-policy.cjs",
                  ".github/scripts/test_site_domain.py",
                  ".github/security-edge-policy.json", "scripts/security/test_zap_dast.py"]
        self.assertEqual(len(paths), 23)
        self.assertEqual([path for path in paths if not site_only.allowed_path(path)], [])

    def test_protected_precedence_and_combined_paths(self):
        reading_test = ".github/scripts/test-pwa-authorial-reading.cjs"
        for paths, required in (
            (["index.html", "backend/notifications-functions/Program.cs"], "Full"),
            (["index.html", "infra/terraform/main.tf"], "Full"),
            (["assets/js/web-push-future.mjs"], "Full"),
            (["backend/old.cs", "backend/new.cs"], "Full"),
            (["unknown/new-file.txt"], "blocked"),
            (["index.html", "assets/css/site.css"], "Site Only eligible"),
            (["CHANGELOG.md"], "Site Only eligible"),
            (["CHANGELOG.md", ".github/scripts/site-only-release.py"], "Full"),
            ([".github/webmcp-origin-trial.json", "index.html", "docs/webmcp.pt-BR.md"], "Site Only eligible"),
            ([".github/webmcp-origin-trial.json", ".github/scripts/site-only-release.py"], "Full"),
            ([reading_test, "artigos/futuro/index.html"], "Site Only eligible"),
            ([reading_test, ".github/scripts/test-pwa-authorial-reading-extra.cjs"], "blocked"),
            ([reading_test, ".github/scripts/site-only-release.py", ".github/workflows/sync-rss-articles.yml"], "Full"),
        ):
            with self.subTest(paths=paths):
                classes = {path: site_only.classify_path(path) for path in paths}
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    site_only.report_eligibility("b" * 40, {"id": 42, "head_sha": "a" * 40},
                                                 paths, classes)
                self.assertIn("Required release: " + required, output.getvalue())
                self.assertIn("Accumulated changed paths: " + str(len(paths)), output.getvalue())

    def test_eligible_imports_keep_editorial_only_scope(self):
        reading_test = ".github/scripts/test-pwa-authorial-reading.cjs"
        for catalogs in (["assets/data/newsletter-articles.json"],
                         ["assets/data/devto-articles.json", "assets/data/hashnode-articles.json"]):
            with self.subTest(catalogs=catalogs):
                paths = catalogs + ["sitemap.xml", "sw.js"]
                before = dict.fromkeys([*paths, reading_test], "100644 blob previous")
                after = before | dict.fromkeys(paths, "100644 blob generated")
                with patch.object(site_only, "generated_worker_only", return_value=True):
                    decisions = site_only.classify_changes("a" * 40, paths)
                self.assertTrue(all(decision[0] == "eligible" for decision in decisions.values()))
                self.assertEqual(editorial_scope.classify(before, after), set(paths))
                self.assertIsNone(editorial_scope.classify(before, after | {reading_test: "100644 blob edited"}))

    def test_invalid_baseline_and_stale_sha_block_before_classification(self):
        sha = "b" * 40
        with patch.object(site_only.release, "command", return_value=sha), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", side_effect=RuntimeError("Latest full release is not successful")
        ), self.assertRaisesRegex(RuntimeError, "baseline validation failed"):
            site_only.guard("owner/repo", sha)
        with patch.object(site_only.release, "command", return_value="a" * 40), patch.object(
            site_only, "latest_full_release"
        ) as baseline, self.assertRaisesRegex(RuntimeError, "Checkout does not match"):
            site_only.guard("owner/repo", sha)
        baseline.assert_not_called()

    def test_edge_policy_requires_disabled_proposal(self):
        self.assertTrue(site_only.declarative_edge_policy_only())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy = root / ".github/security-edge-policy.json"
            policy.parent.mkdir()
            original = Path.cwd()
            try:
                os.chdir(root)
                for value in ({"schemaVersion": 1, "status": "accepted", "enabled": False},
                              {"schemaVersion": 1, "status": "proposed", "enabled": True},
                              {"schemaVersion": True, "status": "proposed", "enabled": False}):
                    with self.subTest(value=value):
                        policy.write_text(json.dumps(value), encoding="utf-8")
                        self.assertFalse(site_only.declarative_edge_policy_only())
            finally:
                os.chdir(original)

    def test_guard_rejects_unknown_edge_activation_and_invalid_ancestry(self):
        sha = "b" * 40
        baseline = {"id": 42, "head_sha": "a" * 40}
        with patch.object(site_only.release, "command", return_value=sha), patch.object(
            site_only.release, "require_main"
        ), patch.object(site_only.release, "api", return_value="workflow"), patch.object(
            site_only, "latest_full_release", return_value=baseline
        ):
            with patch.object(site_only, "changed_paths", return_value=["new/ambiguous.txt"]):
                with self.assertRaisesRegex(RuntimeError, "unknown paths"):
                    site_only.guard("owner/repo", sha)
            with patch.object(site_only, "changed_paths", return_value=[".github/security-edge-policy.json"]), patch.object(
                site_only, "declarative_edge_policy_only", return_value=False
            ):
                with self.assertRaisesRegex(RuntimeError, "Full release required"):
                    site_only.guard("owner/repo", sha)
            with patch.object(site_only, "changed_paths", side_effect=subprocess.CalledProcessError(1, "merge-base")):
                with self.assertRaisesRegex(RuntimeError, "baseline validation failed"):
                    site_only.guard("owner/repo", sha)


class ReleasePolicyTests(unittest.TestCase):
    def test_authorial_app_flag_defaults_off_without_enabling_the_sender(self):
        values = dict.fromkeys(config.NAMES, "false")
        self.assertFalse(config.resolve(values)[config.AUTHORIAL_APP])
        self.assertFalse(config.resolve({**values, config.AUTHORIAL_APP: ""})[config.AUTHORIAL_APP])
        with self.assertRaisesRegex(ValueError, "public Web Push"):
            config.resolve({**values, config.AUTHORIAL_APP: "true"})
        public = {**values, "WEB_PUSH_PUBLIC_ENABLED": "true"}
        with self.assertRaisesRegex(ValueError, config.AUTHORIAL_APP):
            config.resolve({**public, config.AUTHORIAL_APP: "TRUE"})
        staged = config.resolve({**public, config.AUTHORIAL_APP: "true"})
        self.assertTrue(staged[config.AUTHORIAL_APP])
        self.assertFalse(staged["WEB_PUSH_REAL_PROCESSING_ENABLED"])
        self.assertFalse(staged["WEB_PUSH_SENDER_ENABLED"])

    def test_boolean_configuration_is_explicit_and_manual_endpoint_stays_off(self):
        values = {name: "true" for name in config.NAMES}
        values["MANUAL_WEB_PUSH_TEST_ENABLED"] = "false"
        self.assertTrue(config.resolve(values)["WEB_PUSH_PUBLIC_ENABLED"])
        for invalid in ("", "TRUE", "yes", "0"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                config.resolve({**values, "WEB_PUSH_SENDER_ENABLED": invalid})
        with self.assertRaisesRegex(ValueError, "separate administrative"):
            config.resolve({**values, "MANUAL_WEB_PUSH_TEST_ENABLED": "true"})

    def test_enqueue_requires_all_switches_and_dry_run_has_no_azure_path(self):
        values = {name: "true" for name in config.NAMES}
        values["MANUAL_WEB_PUSH_TEST_ENABLED"] = "false"
        with tempfile.TemporaryDirectory() as directory:
            env = {**values, "WEB_PUSH_MODE": "enqueue",
                   "GITHUB_OUTPUT": str(Path(directory) / "out"),
                   "GITHUB_STEP_SUMMARY": str(Path(directory) / "summary")}
            with patch.dict(os.environ, env, clear=True):
                config.main()
            for switch in ("WEB_PUSH_PUBLIC_ENABLED", "WEB_PUSH_REAL_PROCESSING_ENABLED", "WEB_PUSH_SENDER_ENABLED"):
                with patch.dict(os.environ, {**env, switch: "false"}, clear=True), self.assertRaises(ValueError):
                    config.main()
            with patch.dict(os.environ, {**env, "WEB_PUSH_MODE": "dry-run", "WEB_PUSH_PUBLIC_ENABLED": "false"}, clear=True):
                config.main()
        workflow = (ROOT / ".github/workflows/web-push-post-release.yml").read_text(encoding="utf-8")
        self.assertIn("if: inputs.mode == 'enqueue'", workflow)
        self.assertEqual(workflow.count("azure/login@"), 3)
        evidence = workflow.split("\n  real_processing_gate:", 1)[0]
        self.assertNotIn("azure/login@", evidence)
        self.assertNotIn("id-token: write", evidence)

    def test_release_inputs_and_ci_stays_non_deploying(self):
        public = {"bump": "patch", "web_push_mode": "enqueue", "indexnow_mode": "submit"}
        for filename, extra in (
            ("deploy-pages.yml", {"editorial_sha": '""', "validation_only": "false", "function_key_migration_confirmation": "''"}),
            ("deploy-site.yml", {"expected_sha": None}),
        ):
            with self.subTest(workflow=filename):
                source = (ROOT / ".github/workflows" / filename).read_text(encoding="utf-8")
                inputs = source.split("  workflow_dispatch:\n    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
                # Check exact input names and each optional/default contract,
                # not a shared count that misses workflow-specific adapters.
                blocks = {}
                for line in inputs.splitlines():
                    if line.startswith("      ") and not line.startswith("       ") and line.endswith(":"):
                        name = line.strip().removesuffix(":")
                        self.assertNotIn(name, blocks)
                        blocks[name] = []
                    elif line.startswith("        ") and blocks:
                        blocks[next(reversed(blocks))].append(line.strip())
                expected = public | extra
                self.assertEqual(set(blocks), set(expected))
                for name, default in expected.items():
                    self.assertIn("required: false", blocks[name])
                    self.assertNotIn("required: true", blocks[name])
                    if default is not None:
                        self.assertIn(f"default: {default}", blocks[name])
                if filename == "deploy-pages.yml":
                    self.assertIn("type: string", blocks["editorial_sha"])
                    self.assertIn("type: boolean", blocks["validation_only"])
        full = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("if: github.event_name != 'workflow_dispatch' || inputs.validation_only == true", full)
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.validation_only != true", full)

    def test_versioned_authorization_fails_closed_without_owner_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "go.json"
            record.write_text('{"authorized": false, "issue": 167}', encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ), self.assertRaisesRegex(RuntimeError, "absent"):
                go.verify()

    def test_authorized_enqueue_requires_versioned_owner_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "go.json"
            record.write_text(json.dumps({"authorized": True, "issue": 167,
                                          "decision": go.DECISION, "adr": go.ADR}), encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ):
                go.verify()
            record.write_text(json.dumps({"authorized": True, "issue": 167,
                                          "decision": "unknown", "adr": go.ADR}), encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ):
                with self.assertRaisesRegex(RuntimeError, "absent"):
                    go.verify()


class BackendRollbackTests(unittest.TestCase):
    current = "b" * 40
    deployed = "a" * 40
    run_id = "42"

    def evidence(self, *, expired=False, smoke="success", latest_state="success"):
        url = f"https://github.com/owner/repo/actions/runs/{self.run_id}/job/99"
        return [
            [{"id": 7, "environment": "functions-dev", "ref": "main", "task": "deploy", "sha": self.deployed,
              "performed_via_github_app": {"slug": "github-actions"}}],
            [{"state": latest_state, "log_url": url}],
            {"repository": {"full_name": "owner/repo"}, "event": "workflow_dispatch", "head_branch": "main",
             "head_sha": self.deployed, "path": rollback.WORKFLOW, "run_attempt": 1, "status": "completed"},
            {"total_count": 1, "jobs": [{"id": 99, "name": rollback.BACKEND_JOB, "conclusion": "success",
             "run_id": 42, "run_attempt": 1, "status": "completed",
             "steps": [{"name": "Deploy immutable package", "conclusion": "success"},
                       {"name": "Smoke test", "conclusion": smoke}]}]},
            {"total_count": 1, "artifacts": [{"name": f"notifications-function-{self.deployed}",
             "expired": expired, "workflow_run": {"id": 42}}]},
        ]

    def run_candidate(self, evidence, protected=False, current_sha=None, receipt=None, **context):
        def fake_run(command, **_kwargs):
            if command[:2] == ["gh", "run"]:
                root = Path(command[-1])
                if command[command.index("--name") + 1].startswith("backend-rollback-"):
                    (root / "rollback.json").write_text(json.dumps(receipt), encoding="utf-8")
                else:
                    (root / "notifications-function.zip").write_bytes(b"package")
                    (root / "manifest.json").write_text(json.dumps({
                        "revision": self.deployed, "run_id": self.run_id,
                        "package": "notifications-function.zip",
                        "sha256": rollback.package.digest(root / "notifications-function.zip"),
                    }), encoding="utf-8")
            return type("Result", (), {"returncode": 0})()
        with patch.object(rollback, "read", side_effect=evidence), patch.object(
            rollback.subprocess, "run", side_effect=fake_run
        ), patch.object(rollback.gateway_policy, "authenticated_rollback", return_value=protected):
            return rollback.candidate("owner/repo", current_sha or self.current, **context)

    def test_selects_backend_even_if_later_release_stages_failed(self):
        self.assertEqual(self.run_candidate(self.evidence())[:2], (self.run_id, self.deployed))

    def test_expired_artifact_and_failed_smoke_block_before_mutation(self):
        with self.assertRaisesRegex(RuntimeError, "expired"):
            self.run_candidate(self.evidence(expired=True))
        with self.assertRaisesRegex(RuntimeError, "Smoke test"):
            self.run_candidate(self.evidence(smoke="failure"))
        with self.assertRaisesRegex(RuntimeError, "did not succeed"):
            self.run_candidate(self.evidence(latest_state="failure"))
        with patch.object(rollback, "read", return_value=[]), self.assertRaisesRegex(RuntimeError, "No durable"):
            rollback.candidate("owner/repo", self.current)

    def with_newer(self, *, state="failure", run_id=43, attempt=1, run_attempt=1,
                   job_status="completed", run_status="completed", deploy="skipped",
                   rollback_step="skipped", smoke="skipped", trusted=True, omit_steps=False,
                   verify_result="failure"):
        evidence = self.evidence()
        deployment = {"id": 8, "environment": "functions-dev", "ref": "main",
                      "task": "deploy", "sha": self.current,
                      "performed_via_github_app": {"slug": "github-actions" if trusted else "other"}}
        evidence[0].append(deployment)
        steps = [
            {"name": name, "status": "completed" if conclusion is not None else "queued",
             "conclusion": conclusion}
            for name, conclusion in (("Deploy immutable package", deploy),
                                     ("Roll back failed backend deploy", rollback_step),
                                     ("Smoke test", smoke),
                                     ("Verify result and preserve failure", verify_result))
        ]
        newer = [
            [{"state": state, "log_url": f"https://github.com/owner/repo/actions/runs/{run_id}/job/100"}],
            {"repository": {"full_name": "owner/repo"}, "event": "workflow_dispatch",
             "head_branch": "main", "head_sha": self.current, "path": rollback.WORKFLOW,
             "run_attempt": run_attempt, "status": run_status},
            {"total_count": 1, "jobs": [
                {"id": 100, "name": rollback.BACKEND_JOB, "run_id": run_id,
                 "run_attempt": attempt, "status": job_status,
                 "conclusion": "failure" if job_status == "completed" else None,
                 "steps": [] if omit_steps else steps}
            ]},
        ]
        return [evidence[0], *newer, *evidence[1:]]

    def test_current_attempt_ignores_own_in_progress_deployment_only_during_verify(self):
        for omit in (False, True):
            with self.subTest(omit_future_steps=omit):
                evidence = self.with_newer(state="in_progress", job_status="in_progress",
                                           run_status="in_progress", deploy=None,
                                           rollback_step=None, smoke=None, omit_steps=omit)
                context = dict(current_run_id="43", current_attempt=1, verifying=True)
                self.assertEqual(self.run_candidate(evidence, **context)[:2], ("42", self.deployed))
                for invalid in (dict(context, verifying=False), dict(context, current_run_id="44"),
                                dict(context, current_attempt=2)):
                    with self.assertRaisesRegex(RuntimeError, "manual recovery"):
                        self.run_candidate(evidence, **invalid)

    def test_prior_failure_before_any_deploy_can_be_recovered(self):
        self.assertEqual(self.run_candidate(self.with_newer())[:2], ("42", self.deployed))
        earlier_attempt = self.with_newer(attempt=1, run_attempt=2, run_status="in_progress")
        self.assertEqual(self.run_candidate(earlier_attempt, current_run_id="43",
                                           current_attempt=2)[:2], ("42", self.deployed))

    def test_failed_protected_cutover_can_roll_forward_with_bound_evidence(self):
        evidence = self.with_newer(deploy="success", smoke="failure")
        candidate = self.run_candidate(evidence, protected=True, current_sha="c" * 40)
        self.assertEqual(candidate[:2], ("42", self.deployed))
        self.assertRegex(candidate[3], r"^[0-9a-f]{64}$")
        self.assertNotEqual(candidate[3], self.run_candidate(self.evidence())[3])
        for changes in (dict(rollback_step="success"), dict(verify_result="skipped"),
                        dict(trusted=False), dict(run_status="in_progress")):
            with self.subTest(changes=changes), self.assertRaisesRegex(RuntimeError, "manual recovery"):
                self.run_candidate(self.with_newer(deploy="success", smoke="failure", **changes),
                                   protected=True, current_sha="c" * 40)
        with self.assertRaisesRegex(RuntimeError, "manual recovery"):
            self.run_candidate(evidence, protected=False, current_sha="c" * 40)

    def restored_evidence(self):
        evidence = self.with_newer(deploy="success", smoke="failure", rollback_step="success")
        evidence[2]["conclusion"] = "failure"
        job = evidence[3]["jobs"][0]
        for name in ("Verify package lineage", "Reject anonymous backend package as automatic rollback",
                     "Verify approval before backend deployment", "Recheck approved revision before backend deploy",
                     rollback.ROLLBACK_CHECKS, rollback.ROLLBACK_RECORD, rollback.ROLLBACK_UPLOAD):
            job["steps"].append({"name": name, "status": "completed", "conclusion": "success"})
        job["steps"].append({"name": "Record successful backend deployment time", "status": "completed",
                             "conclusion": "skipped"})
        evidence[0][0]["performed_via_github_app"] = {"slug": "github-actions"}
        evidence.insert(4, {"total_count": 1, "artifacts": [
            {"name": "backend-rollback-43-1", "expired": False, "workflow_run": {"id": 43}}]})
        receipt = {"run_id": "43", "attempt": "1", "sha": self.current, "scope": "package-only",
                   "restored": {"run_id": self.run_id, "sha": self.deployed,
                                "sha256": hashlib.sha256(b"package").hexdigest()}}
        return evidence, receipt

    def test_verified_rollback_allows_new_full_with_the_original_ancestor_as_baseline(self):
        evidence, receipt = self.restored_evidence()
        release = self.run_candidate(evidence, receipt=receipt, protected=True, current_sha="c" * 40)
        self.assertEqual(release[:3], (self.run_id, self.deployed, receipt["restored"]["sha256"]))
        self.assertNotEqual(release[3], self.run_candidate(self.evidence())[3])
        # Re-read and bind the same rollback proof before the new deployment.
        self.assertEqual(release, self.run_candidate(
            evidence, receipt=receipt, protected=True, current_sha="c" * 40,
            current_run_id="44", current_attempt=1, verifying=True))

    def test_rollback_requires_approval_postchecks_and_a_completed_attempt(self):
        for step_name, outcome in (
            ("Roll back failed backend deploy", "failure"),
            ("Roll back failed backend deploy", "cancelled"),
            ("Verify approval before backend deployment", "skipped"),
            ("Verify package lineage", "failure"),
            (rollback.ROLLBACK_CHECKS, "failure"),
            (rollback.ROLLBACK_UPLOAD, "skipped"),
            ("Record successful backend deployment time", "success"),
        ):
            evidence, receipt = self.restored_evidence()
            job = evidence[3]["jobs"][0]
            next(step for step in job["steps"] if step["name"] == step_name)["conclusion"] = outcome
            with self.subTest(step=step_name, outcome=outcome), self.assertRaisesRegex(RuntimeError, "recovery required"):
                self.run_candidate(evidence, receipt=receipt, protected=True, current_sha="c" * 40)
        evidence, receipt = self.restored_evidence()
        evidence[2]["run_attempt"] = 2
        with self.assertRaisesRegex(RuntimeError, "attempt evidence"):
            self.run_candidate(evidence, receipt=receipt, protected=True, current_sha="c" * 40)

    def test_rollback_rejects_replaced_missing_or_mismatched_evidence(self):
        for update, error in (
            ({"attempt": "2"}, "failed deployment"),
            ({"scope": "infrastructure"}, "failed deployment"),
            ({"sha": "d" * 40}, "failed deployment"),
        ):
            evidence, receipt = self.restored_evidence()
            with self.subTest(update=update), self.assertRaisesRegex(RuntimeError, error):
                self.run_candidate(evidence, receipt=receipt | update, protected=True, current_sha="c" * 40)
        for update in ({"sha256": "0" * 64}, {"run_id": "45"}, {"sha": "d" * 40}):
            evidence, receipt = self.restored_evidence()
            receipt["restored"].update(update)
            with self.subTest(update=update), self.assertRaisesRegex(RuntimeError, "last successful backend"):
                self.run_candidate(evidence, receipt=receipt, protected=True, current_sha="c" * 40)
        evidence, receipt = self.restored_evidence()
        evidence[4]["artifacts"][0]["expired"] = True
        with self.assertRaisesRegex(RuntimeError, "expired"):
            self.run_candidate(evidence, receipt=receipt, protected=True, current_sha="c" * 40)

    def test_uncertain_or_mutating_failures_and_concurrent_runs_block(self):
        for changes in (dict(deploy="failure"), dict(deploy="success"), dict(rollback_step="success"),
                        dict(smoke="cancelled"), dict(omit_steps=True), dict(trusted=False),
                        dict(run_status="in_progress"), dict(state="in_progress"),
                        dict(state="inactive")):
            with self.subTest(changes=changes), self.assertRaisesRegex(RuntimeError, "manual recovery"):
                self.run_candidate(self.with_newer(**changes), current_run_id="44",
                                   current_attempt=1, verifying=True)

    def test_own_deployment_with_started_mutation_blocks(self):
        evidence = self.with_newer(state="in_progress", job_status="in_progress",
                                   run_status="in_progress", deploy="success",
                                   rollback_step=None, smoke=None)
        with self.assertRaisesRegex(RuntimeError, "manual recovery"):
            self.run_candidate(evidence, current_run_id="43", current_attempt=1, verifying=True)

    def test_combined_current_record_and_prior_nonmutating_failure(self):
        current = self.with_newer(state="in_progress", run_id=44,
                                  job_status="in_progress", run_status="in_progress",
                                  deploy=None, rollback_step=None, smoke=None)
        previous = self.with_newer()
        current[0][-1]["id"] = 9
        current[0].append(previous[0][-1])
        evidence = [*current[:4], *previous[1:4], *current[4:]]
        self.assertEqual(self.run_candidate(evidence, current_run_id="44",
                                           current_attempt=1, verifying=True)[:2],
                         ("42", self.deployed))

    def test_bound_job_reads_all_pages_before_matching(self):
        deployments, statuses, run, jobs, _ = self.evidence()
        target = jobs["jobs"][0]
        first = [{"id": 1000 + index} for index in range(100)]
        pages = [{"total_count": 101, "jobs": first},
                 {"total_count": 101, "jobs": [target]}]
        with patch.object(rollback, "read", side_effect=[run, *pages]) as api:
            run_id, bound_run, bound = rollback.bound_job("owner/repo", deployments[0], statuses[0])
        self.assertEqual((run_id, bound_run, bound), (self.run_id, run, target))
        self.assertEqual([call.args[1] for call in api.call_args_list], [
            "actions/runs/42",
            "actions/runs/42/jobs?filter=all&per_page=100&page=1",
            "actions/runs/42/jobs?filter=all&per_page=100&page=2",
        ])

    def test_job_pagination_rejects_inconsistent_or_incomplete_evidence(self):
        first = [{"id": 1000 + index} for index in range(100)]
        for second, message in (
            ({"total_count": 101, "jobs": []}, "Incomplete"),
            ({"total_count": 102, "jobs": [{"id": 99}]}, "Incomplete"),
            ({"total_count": 101, "jobs": [first[0]]}, "Ambiguous"),
            ({"total_count": 101, "jobs": [{"id": "99"}]}, "Incomplete"),
        ):
            with self.subTest(second=second), patch.object(rollback, "read", side_effect=[
                {"total_count": 101, "jobs": first}, second
            ]), self.assertRaisesRegex(RuntimeError, message):
                rollback.all_run_jobs("owner/repo", self.run_id)

    def test_invalid_package_checksum_is_rejected(self):
        evidence = self.evidence()
        def corrupt_run(command, **_kwargs):
            if command[:2] == ["gh", "run"]:
                root = Path(command[-1])
                (root / "notifications-function.zip").write_bytes(b"tampered")
                (root / "manifest.json").write_text(json.dumps({
                    "revision": self.deployed, "run_id": self.run_id,
                    "package": "notifications-function.zip", "sha256": "0" * 64,
                }), encoding="utf-8")
            return type("Result", (), {"returncode": 0})()
        with patch.object(rollback, "read", side_effect=evidence), patch.object(
            rollback.subprocess, "run", side_effect=corrupt_run
        ), self.assertRaisesRegex(ValueError, "checksum"):
            rollback.candidate("owner/repo", self.current)


if __name__ == "__main__":
    unittest.main()
