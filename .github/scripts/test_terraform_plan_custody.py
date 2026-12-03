import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("terraform_plan_custody", Path(__file__).with_name("terraform-plan-custody.py"))
custody = importlib.util.module_from_spec(spec)
spec.loader.exec_module(custody)

SHA = "a" * 40
PLAN_HASH = "b" * 64
MANIFEST_HASH = "c" * 64
VERSION_ID = "2026-12-03T16:00:00.0000000Z"
CTX = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": SHA,
       "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "scope": "workload"}


def manifest():
    now = datetime(2026, 12, 3, 16, tzinfo=timezone.utc)
    return {**CTX, "plan_sha256": PLAN_HASH, "plan_version": VERSION_ID,
            "state": {"lineage": "state-lineage", "serial": 3},
            "configuration_sha256": "d" * 64, "terraform_version": "1.17.2",
            "created_at": now.isoformat(), "expires_at": (now + custody.MAX_AGE).isoformat()}


class TerraformPlanCustodyTests(unittest.TestCase):
    def test_approved_binary_is_bound_to_version_state_configuration_and_time(self):
        m = manifest()
        expected = {"plan_digest": PLAN_HASH, "plan_version": VERSION_ID}
        now = datetime(2026, 12, 3, 17, tzinfo=timezone.utc)
        custody.validate_manifest(m, CTX, expected, m["state"], m["configuration_sha256"], now)
        variants = (
            ({**m, "plan_version": "2026-12-03T16:01:00Z"}, m["state"], m["configuration_sha256"], now),
            (m, {"lineage": "different", "serial": 3}, m["configuration_sha256"], now),
            (m, m["state"], "e" * 64, now),
            (m, m["state"], m["configuration_sha256"], datetime(2026, 12, 3, 17, 55, tzinfo=timezone.utc)),
            (m, m["state"], m["configuration_sha256"], now + timedelta(hours=1)),
            ({**m, "GITHUB_RUN_ATTEMPT": "2"}, m["state"], m["configuration_sha256"], now),
        )
        for value, state, config, moment in variants:
            with self.subTest(value=value, state=state, moment=moment), self.assertRaises(RuntimeError):
                custody.validate_manifest(value, CTX, expected, state, config, moment)

    def test_restore_rejects_tampered_manifest_before_downloading_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            def fake_download(account, container, name, version, path):
                if name.endswith("manifest.json"):
                    path.write_bytes(b'{"tampered":true}')
                else:
                    raise AssertionError("plan must not be downloaded")
            env = {"APPROVED_PLAN_DIGEST": PLAN_HASH, "APPROVED_PLAN_VERSION": VERSION_ID,
                   "APPROVED_MANIFEST_DIGEST": MANIFEST_HASH, "APPROVED_MANIFEST_VERSION": VERSION_ID}
            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=fake_download):
                with self.assertRaisesRegex(RuntimeError, "manifest digest"):
                    custody.restore("workload", Path(directory) / "plan.tfplan")

    def test_private_blob_version_is_required(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.tfplan"
            path.write_bytes(b"private plan")
            with patch.object(custody, "run_private", side_effect=[{}, {"versionId": None}]):
                with self.assertRaisesRegex(RuntimeError, "version"):
                    custody.upload("account", "container", "42/1/workload/plan.tfplan", path)

    def test_container_privacy_must_be_explicit(self):
        with patch.dict(custody.os.environ, {"TF_PLAN_STORAGE_ACCOUNT": "account",
                                         "TF_PLAN_STORAGE_CONTAINER": "private-plans"}):
            for response in ({}, {"properties": {"publicAccess": "blob"}}):
                with self.subTest(response=response), patch.object(custody, "run_private", return_value=response):
                    with self.assertRaisesRegex(RuntimeError, "private"):
                        custody.storage()

    def test_review_requires_human_current_attempt_and_distinct_release_reviewer(self):
        def api(path):
            if path.endswith("actions/runs/42"):
                return {"head_sha": SHA, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
                        "repository": {"full_name": "owner/repo"}}
            if path.endswith("actions/runs/42/approvals"):
                return [
                    {"state": "approved", "user": {"id": 7, "type": "User"},
                     "environments": [{"name": "release-dev"}]},
                    {"state": "approved", "user": {"id": 7, "type": "User"},
                     "environments": [{"name": "terraform-workload-review-dev"}]},
                ]
            raise AssertionError(path)
        with patch.object(custody, "context", return_value=CTX), patch.object(custody, "github_api", side_effect=api):
            with self.assertRaisesRegex(RuntimeError, "Independent human"):
                custody.verify_approval("workload", PLAN_HASH)

    def test_review_requires_matching_current_attempt_deployment(self):
        def api(path):
            if path.endswith("actions/runs/42"):
                return {"head_sha": SHA, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
                        "repository": {"full_name": "owner/repo"}}
            if path.endswith("actions/runs/42/approvals"):
                return [
                    {"state": "approved", "user": {"id": 7, "type": "User"},
                     "environments": [{"name": "release-dev"}]},
                    {"state": "approved", "user": {"id": 8, "type": "User"},
                     "environments": [{"name": "terraform-workload-review-dev"}]},
                ]
            if "/jobs?" in path:
                return {"total_count": 1, "jobs": [{"id": 99, "name": "Authorize workload plan",
                                                    "run_attempt": 1, "conclusion": "success"}]}
            if "/deployments?" in path:
                return [{"id": 100, "environment": "terraform-workload-review-dev", "sha": SHA,
                         "ref": "main", "task": "deploy", "performed_via_github_app": {"slug": "github-actions"}}]
            if path.endswith("deployments/100/statuses?per_page=100"):
                return [{"state": "success", "log_url": "https://github.com/owner/repo/actions/runs/42/job/99"}]
            raise AssertionError(path)
        with patch.object(custody, "context", return_value=CTX), patch.object(custody, "github_api", side_effect=api):
            custody.verify_approval("workload", PLAN_HASH)
            with patch.dict(CTX, {"GITHUB_RUN_ATTEMPT": "2"}):
                with self.assertRaisesRegex(RuntimeError, "run context"):
                    custody.verify_approval("workload", PLAN_HASH)

    def test_apply_starts_only_after_last_approval_and_freshness_check(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory) / "plan.tfplan"
            log = Path(directory) / "apply.log"
            plan.write_bytes(b"reviewed plan")
            m = manifest()
            m["plan_sha256"] = custody.sha256(plan.read_bytes())
            encoded = json.dumps(m).encode()
            env = {"APPROVED_PLAN_DIGEST": m["plan_sha256"], "APPROVED_PLAN_VERSION": VERSION_ID,
                   "APPROVED_MANIFEST_DIGEST": custody.sha256(encoded), "APPROVED_MANIFEST_VERSION": VERSION_ID}
            order = []

            def download_manifest(account, container, name, version, path):
                path.write_bytes(encoded)
                order.append("download")

            def approve(scope, digest):
                order.append("approval")

            def validate(*args):
                order.append("freshness")
                self.assertEqual(m, args[0])

            def apply(*args, **kwargs):
                if args[0][0] == "git":
                    order.append("head")
                    return type("Result", (), {"returncode": 0, "stdout": SHA + "\n"})()
                order.append("apply")
                self.assertIn("-lock-timeout=0s", args[0])
                return type("Result", (), {"returncode": 0})()

            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=download_manifest), \
                    patch.object(custody, "verify_approval", side_effect=approve), \
                    patch.object(custody, "github_api", return_value={"object": {"sha": SHA}}), \
                    patch.object(custody, "state_identity", return_value=m["state"]), \
                    patch.object(custody, "configuration_digest", return_value=m["configuration_sha256"]), \
                    patch.object(custody, "validate_manifest", side_effect=validate), \
                    patch.object(custody.subprocess, "run", side_effect=apply):
                self.assertEqual(0, custody.start_apply("workload", plan, log))
            self.assertEqual(["download", "approval", "head", "freshness", "apply"], order)

            order.clear()
            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=download_manifest), \
                    patch.object(custody, "verify_approval", side_effect=approve), \
                    patch.object(custody, "github_api", return_value={"object": {"sha": SHA}}), \
                    patch.object(custody, "state_identity", return_value=m["state"]), \
                    patch.object(custody, "configuration_digest", return_value=m["configuration_sha256"]), \
                    patch.object(custody, "validate_manifest", side_effect=RuntimeError("expired")), \
                    patch.object(custody.subprocess, "run", side_effect=apply):
                with self.assertRaisesRegex(RuntimeError, "expired"):
                    custody.start_apply("workload", plan, log)
            self.assertEqual(["download", "approval", "head"], order)


if __name__ == "__main__":
    unittest.main()
