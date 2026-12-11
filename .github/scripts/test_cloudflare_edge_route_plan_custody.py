"""Check private Route plan custody boundaries without cloud access."""

import importlib.util
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("cloudflare-edge-route-plan-custody.py")
SPEC = importlib.util.spec_from_file_location("cloudflare_edge_route_plan_custody", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RoutePlanCustodyTests(unittest.TestCase):
    def test_context_requires_manual_main_with_exact_sha(self):
        values = {
            "GITHUB_REPOSITORY": "rodri-oliveira-dev/rodri-oliveira-dev.github.io",
            "GITHUB_SHA": "a" * 40,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
        }
        with patch.dict(MODULE.os.environ, values, clear=True):
            self.assertEqual(MODULE.context()["GITHUB_SHA"], "a" * 40)
        values["GITHUB_REF"] = "refs/heads/feature"
        with patch.dict(MODULE.os.environ, values, clear=True):
            with self.assertRaises(RuntimeError):
                MODULE.context()

    def test_plan_container_must_be_private(self):
        with patch.dict(MODULE.os.environ, {"STATE_STORAGE_ACCOUNT": "stateaccount"}):
            with patch.object(MODULE, "run_private", return_value=json.dumps({
                "properties": {"publicAccess": None},
            })):
                self.assertEqual(MODULE.storage_account(), "stateaccount")
            with patch.object(MODULE, "run_private", return_value=json.dumps({
                "properties": {"publicAccess": "blob"},
            })):
                with self.assertRaises(RuntimeError):
                    MODULE.storage_account()

    def test_upload_requires_blob_version(self):
        responses = ["{}", json.dumps({"versionId": "2026-12-11T12:34:56.0000000Z"})]
        with patch.object(MODULE, "run_private", side_effect=responses) as private:
            self.assertEqual(MODULE.upload("stateaccount", "run/plan.tfplan", Path("plan.tfplan")),
                             "2026-12-11T12:34:56.0000000Z")
            self.assertEqual(private.call_count, 2)
        with patch.object(MODULE, "run_private", side_effect=["{}", "{}"]):
            with self.assertRaises(RuntimeError):
                MODULE.upload("stateaccount", "run/plan.tfplan", Path("plan.tfplan"))

    def test_manifest_rejects_expiry_or_changed_state(self):
        now = datetime.now(timezone.utc) - timedelta(minutes=2)
        ctx = {"GITHUB_REPOSITORY": "rodri-oliveira-dev/rodri-oliveira-dev.github.io",
               "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}
        expected = {"plan_digest": "b" * 64, "plan_version": "2026-12-11T12:34:56Z"}
        manifest = {**ctx, "plan_sha256": expected["plan_digest"],
                    "plan_version": expected["plan_version"],
                    "state": {"lineage": "stable", "serial": 0},
                    "configuration_sha256": "c" * 64,
                    "terraform_version": "1.17.2",
                    "created_at": now.isoformat(),
                    "expires_at": (now + timedelta(hours=2)).isoformat()}
        with patch.object(MODULE, "state_identity", return_value=manifest["state"]), \
                patch.object(MODULE, "configuration_digest", return_value="c" * 64):
            MODULE.verify_manifest(manifest, ctx, expected)
            manifest["expires_at"] = (now + timedelta(minutes=1)).isoformat()
            with self.assertRaises(RuntimeError):
                MODULE.verify_manifest(manifest, ctx, expected)
            manifest["expires_at"] = (now + timedelta(hours=2)).isoformat()
            manifest["state"] = {"lineage": "changed", "serial": 1}
            with self.assertRaises(RuntimeError):
                MODULE.verify_manifest(manifest, ctx, expected)

    def test_apply_requires_human_route_environment_approval(self):
        ctx = {"GITHUB_REPOSITORY": "rodri-oliveira-dev/rodri-oliveira-dev.github.io",
               "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}
        run = {"head_sha": ctx["GITHUB_SHA"], "head_branch": "main",
               "event": "workflow_dispatch", "run_attempt": 1,
               "path": ".github/workflows/cloudflare-edge-route-plan.yml",
               "repository": {"full_name": ctx["GITHUB_REPOSITORY"]}}
        jobs = {"total_count": 1, "jobs": [{
            "name": "Seal one-Route Terraform plan in private storage",
            "conclusion": "success", "run_attempt": 1}]}
        with patch.object(MODULE, "github_api", side_effect=[run, [], jobs]):
            with self.assertRaises(RuntimeError):
                MODULE.verify_approval(ctx)
        approvals = [{"state": "approved", "user": {"login": "rodri-oliveira-dev", "type": "User"},
                      "environments": [{"name": "cloudflare-edge-route-production"}]}]
        with patch.object(MODULE, "github_api", side_effect=[run, approvals, jobs]):
            MODULE.verify_approval(ctx)


if __name__ == "__main__":
    unittest.main()
