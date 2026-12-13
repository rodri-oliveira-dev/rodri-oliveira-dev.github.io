import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("web-push-migration-evidence.py")
SPEC = importlib.util.spec_from_file_location("web_push_migration_evidence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
IDENTITY = {"sha": "a" * 40, "run": "123456", "attempt": "2"}
DEPLOYED = "2026-12-13T13:00:00Z"
UUID_1 = "11111111-1111-1111-1111-111111111111"
UUID_2 = "22222222-2222-2222-2222-222222222222"


class MigrationEvidenceTests(unittest.TestCase):
    def test_azure_requires_both_functions_and_individual_named_keys(self):
        valid = {name: ({"name": "function-app/" + name}, {"default": "unused", MODULE.KEY_NAME: "private"})
                 for name in MODULE.FUNCTIONS}
        self.assertEqual(MODULE.validate_azure(valid), [
            {"function": name, "keyName": MODULE.KEY_NAME, "status": "present"} for name in MODULE.FUNCTIONS])
        for mutation in (
            lambda copy: copy.pop("RevokeSubscription"),
            lambda copy: copy["RegisterSubscription"][1].pop(MODULE.KEY_NAME),
            lambda copy: copy["RevokeSubscription"][1].update({MODULE.KEY_NAME: ""}),
            lambda copy: copy["RegisterSubscription"][0].update({"name": "old-register-subscription"}),
        ):
            with self.subTest(mutation=mutation):
                copy = json.loads(json.dumps(valid))
                copy = {name: (row[0], row[1]) for name, row in copy.items()}
                mutation(copy)
                with self.assertRaises((ValueError, KeyError)):
                    MODULE.validate_azure(copy)

    def test_worker_requires_every_secret_and_new_single_100_percent_version(self):
        secrets = {"success": True, "result": [{"name": name, "type": "secret_text"} for name in MODULE.WORKER_SECRETS]}
        deployments = {"success": True, "result": {"deployments": [
            {"id": UUID_1, "created_on": "2026-12-13T13:01:00Z", "versions": [
                {"version_id": UUID_2, "percentage": 100}]},
        ]}}
        version = {"success": True, "result": {"id": UUID_2,
                   "created_on": "2026-12-13T13:00:30Z",
                   "bindings": [{"name": name, "type": "secret_text"} for name in MODULE.WORKER_SECRETS]}}
        result = MODULE.validate_worker(secrets, deployments, version, DEPLOYED)
        self.assertEqual(result["trafficPercent"], 100)
        self.assertEqual(len(result["deploymentDigest"]), 64)
        self.assertNotIn(UUID_1, json.dumps(result))
        for change in (
            lambda s, d, v: s["result"].pop(),
            lambda s, d, v: d["result"]["deployments"][0]["versions"][0].update({"percentage": 50}),
            lambda s, d, v: d["result"]["deployments"][0].update({"created_on": DEPLOYED}),
            lambda s, d, v: d["result"]["deployments"][0]["versions"].append({"version_id": UUID_1, "percentage": 1}),
            lambda s, d, v: v["result"]["bindings"].pop(),
            lambda s, d, v: v["result"].update({"created_on": DEPLOYED}),
            lambda s, d, v: v["result"].update({"id": UUID_1}),
        ):
            with self.subTest(change=change):
                s, d, v = (json.loads(json.dumps(item)) for item in (secrets, deployments, version))
                change(s, d, v)
                with self.assertRaises(ValueError):
                    MODULE.validate_worker(s, d, v, DEPLOYED)

    def test_final_requires_exact_run_attempt_fresh_nonce_and_owner_review(self):
        azure = {**IDENTITY, "kind": "azure-function-keys", "checkedAt": "2026-12-13T13:01:00Z",
                 "backendDeployedAt": DEPLOYED,
                 "functions": [{"function": name, "keyName": MODULE.KEY_NAME, "status": "present"} for name in MODULE.FUNCTIONS]}
        worker = {**IDENTITY, "kind": "worker-migration", "checkedAt": "2026-12-13T13:02:00Z",
                  "worker": MODULE.WORKER, "trafficPercent": 100,
                  "backendDeployedAt": DEPLOYED, "deploymentCreatedAt": "2026-12-13T13:01:00Z",
                  "versionCreatedAt": "2026-12-13T13:00:30Z",
                  "requiredSecretsPresent": sorted(MODULE.WORKER_SECRETS),
                  "deploymentDigest": "a" * 64, "versionDigest": "b" * 64,
                  "approvalChallenge": "c" * 32}
        review = {"state": "approved", "comment": MODULE.approval_comment(IDENTITY, worker["approvalChallenge"]),
                  "user": {"login": "rodri-oliveira-dev"},
                  "environments": [{"name": "edge-worker-production"}]}
        result = MODULE.validate_final(azure, worker, [review], IDENTITY)
        self.assertEqual(result["approval"], "approved")
        for a, w, r, identity in (
            ({**azure, "run": "999"}, worker, review, IDENTITY),
            (azure, {**worker, "attempt": "1"}, review, IDENTITY),
            (azure, {**worker, "deploymentCreatedAt": DEPLOYED}, review, IDENTITY),
            (azure, {**worker, "requiredSecretsPresent": ["FUNCTION_KEY_REGISTER"]}, review, IDENTITY),
            (azure, worker, {**review, "comment": "approved"}, IDENTITY),
            (azure, worker, {**review, "user": {"login": "other"}}, IDENTITY),
            (azure, worker, {**review, "environments": [{"name": "release-dev"}]}, IDENTITY),
        ):
            with self.subTest(case=r):
                with self.assertRaises(ValueError):
                    MODULE.validate_final(a, w, [r], identity)

    def test_artifact_has_only_sanitized_fields_and_protected_context(self):
        env = {"GITHUB_SHA": IDENTITY["sha"], "GITHUB_RUN_ID": IDENTITY["run"],
               "GITHUB_RUN_ATTEMPT": IDENTITY["attempt"], "GITHUB_REPOSITORY": MODULE.REPOSITORY,
               "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true",
               "FUNCTION_APP_NAME": "function-test", "FUNCTION_APP_RESOURCE_GROUP": "group-test"}
        env["BACKEND_DEPLOYED_AT"] = DEPLOYED
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            env["MIGRATION_EVIDENCE_PATH"] = str(path)
            fake = {name: ({"name": "function-test/" + name}, {MODULE.KEY_NAME: "must-never-appear"})
                    for name in MODULE.FUNCTIONS}
            with patch.dict(os.environ, env, clear=True), patch.object(MODULE, "azure_json", side_effect=[
                    value for pair in fake.values() for value in pair]):
                MODULE.azure_evidence()
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("must-never-appear", content)
            self.assertEqual(json.loads(content)["run"], IDENTITY["run"])
            with patch.dict(os.environ, {**env, "GITHUB_REF_PROTECTED": "false"}, clear=True):
                with self.assertRaises(ValueError):
                    MODULE.context()


if __name__ == "__main__":
    unittest.main()
