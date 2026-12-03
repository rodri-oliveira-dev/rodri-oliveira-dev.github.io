import importlib.util
import json
import os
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
ROOT = Path(__file__).parents[2]


class ReleasePolicyTests(unittest.TestCase):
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

    def test_three_optional_public_inputs_and_ci_stays_non_deploying(self):
        for filename in ("deploy-pages.yml", "deploy-site.yml"):
            source = (ROOT / ".github/workflows" / filename).read_text(encoding="utf-8")
            inputs = source.split("  workflow_dispatch:\n    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
            self.assertEqual(inputs.count("      bump:"), 1)
            self.assertEqual(inputs.count("      web_push_mode:"), 1)
            self.assertEqual(inputs.count("      indexnow_mode:"), 1)
            self.assertEqual(inputs.count("        required: false"), 4)
            self.assertIn("      validation_only:" if filename == "deploy-pages.yml"
                          else "      expected_sha:", inputs)
            self.assertIn("default: patch", inputs)
            self.assertIn("default: enqueue", inputs)
            self.assertIn("default: submit", inputs)
            self.assertNotIn("        required: true", inputs)
        full = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("if: github.event_name != 'workflow_dispatch'", full)
        self.assertIn("github.event_name == 'workflow_dispatch'", full)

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
            [{"id": 7, "environment": "functions-dev", "ref": "main", "task": "deploy", "sha": self.deployed}],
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

    def run_candidate(self, evidence, **context):
        def fake_run(command, **_kwargs):
            if command[:2] == ["gh", "run"]:
                root = Path(command[-1])
                (root / "notifications-function.zip").write_bytes(b"package")
                (root / "manifest.json").write_text(json.dumps({
                    "revision": self.deployed, "run_id": self.run_id,
                    "package": "notifications-function.zip",
                    "sha256": rollback.package.digest(root / "notifications-function.zip"),
                }), encoding="utf-8")
            return type("Result", (), {"returncode": 0})()
        with patch.object(rollback, "read", side_effect=evidence), patch.object(
            rollback.subprocess, "run", side_effect=fake_run
        ):
            return rollback.candidate("owner/repo", self.current, **context)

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
                   rollback_step="skipped", smoke="skipped", trusted=True, omit_steps=False):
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
                                     ("Smoke test", smoke))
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
