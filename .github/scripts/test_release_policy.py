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

    def test_two_optional_public_inputs_and_ci_stays_non_deploying(self):
        for filename in ("deploy-pages.yml", "deploy-site.yml"):
            source = (ROOT / ".github/workflows" / filename).read_text(encoding="utf-8")
            inputs = source.split("  workflow_dispatch:\n    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
            self.assertEqual(inputs.count("      bump:"), 1)
            self.assertEqual(inputs.count("      web_push_mode:"), 1)
            self.assertEqual(inputs.count("        required: false"), 2)
            self.assertIn("default: patch", inputs)
            self.assertIn("default: enqueue", inputs)
            self.assertNotIn("        required: true", inputs)
        full = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("if: github.event_name != 'workflow_dispatch'", full)
        self.assertIn("github.event_name == 'workflow_dispatch'", full)

    def test_persistent_go_is_absent_until_real_evidence_is_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "go.json"
            record.write_text('{"authorized": false, "issue": 167, "evidence": []}', encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ), self.assertRaisesRegex(RuntimeError, "absent"):
                go.verify()

    def test_authorized_enqueue_requires_unedited_go_and_three_evidence_comments(self):
        refs = [f"https://github.com/{go.REPOSITORY}/issues/{number}#issuecomment-{number}"
                for number in (155, 156, 167)]
        def response(path):
            if path.endswith("/issues/comments/99"):
                return {"user": {"login": "rodri-oliveira-dev"}, "created_at": "now", "updated_at": "now",
                        "html_url": f"https://github.com/{go.REPOSITORY}/issues/167#issuecomment-99",
                        "body": "GO PRE-LAUNCH-VALIDATIONS-CONFIRMED " + " ".join(refs)}
            if "/issues/comments/" in path:
                number = int(path.rsplit("/", 1)[1])
                return {"user": {"login": "rodri-oliveira-dev"}, "created_at": "now", "updated_at": "now",
                        "html_url": refs[(155, 156, 167).index(number)], "body": "Evidence"}
            return {"state": "closed", "state_reason": "completed"}
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "go.json"
            record.write_text(json.dumps({"authorized": True, "issue": 167,
                                          "go_comment_id": 99, "evidence": refs}), encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ), patch.object(go, "api", side_effect=response):
                go.verify()
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": go.REPOSITORY}, clear=True), patch.object(
                go, "FILE", record
            ), patch.object(go, "api", side_effect=lambda path: {**response(path), "updated_at": "later"}):
                with self.assertRaisesRegex(RuntimeError, "edited"):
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
             "head_sha": self.deployed, "path": rollback.WORKFLOW},
            {"total_count": 1, "jobs": [{"id": 99, "name": rollback.BACKEND_JOB, "conclusion": "success",
             "steps": [{"name": "Deploy immutable package", "conclusion": "success"},
                       {"name": "Smoke test", "conclusion": smoke}]}]},
            {"total_count": 1, "artifacts": [{"name": f"notifications-function-{self.deployed}",
             "expired": expired, "workflow_run": {"id": 42}}]},
        ]

    def run_candidate(self, evidence):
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
            return rollback.candidate("owner/repo", self.current)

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
