"""Check private Route plan custody boundaries without cloud access."""

import importlib.util
import json
import unittest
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


if __name__ == "__main__":
    unittest.main()
