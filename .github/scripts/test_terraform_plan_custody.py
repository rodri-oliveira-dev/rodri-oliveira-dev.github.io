import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch
from zipfile import ZipFile

spec = importlib.util.spec_from_file_location("terraform_plan_custody", Path(__file__).with_name("terraform-plan-custody.py"))
custody = importlib.util.module_from_spec(spec)
spec.loader.exec_module(custody)

SHA = "a" * 40
PLAN_HASH = "b" * 64
MANIFEST_HASH = "c" * 64
VERSION_ID = "2026-12-03T16:00:00.0000000Z"
CTX = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": SHA,
       "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "scope": "workload"}
STATE = {"lineage": "state-lineage", "serial": 3, "sha256": "e" * 64}
PLAN_JSON = {"format_version": "1.2", "terraform_version": "1.17.2", "complete": True,
             "errored": False, "applyable": False}
OBSERVATION = {"managed": "1" * 64, "data": "2" * 64, "skip_apply": False}


def manifest():
    now = datetime(2026, 12, 3, 16, tzinfo=timezone.utc)
    return {**CTX, "plan_sha256": PLAN_HASH, "plan_version": VERSION_ID,
            "schema": 2, "state": STATE, "observation": OBSERVATION,
            "configuration_sha256": "d" * 64, "terraform_version": "1.17.2",
            "created_at": now.isoformat(), "expires_at": (now + custody.MAX_AGE).isoformat()}


def lifecycle_rule(prefix="terraform-release-plans/"):
    return {"policy": {"rules": [{"enabled": True, "type": "Lifecycle",
            "definition": {"filters": {"prefixMatch": [prefix]}, "actions": {
                "baseBlob": {"delete": {"daysAfterModificationGreaterThan": 7}},
                "version": {"delete": {"daysAfterCreationGreaterThan": 7}}}}}]}}


def snapshot(value, *, serial=3, lineage="state-lineage", mode="managed", **instance):
    resources = [] if value is None else [
        {"mode": mode, "type": "example", "name": "test", "provider": "provider", "instances": [
            {"schema_version": 0, "attributes": {"synthetic": value}, **instance}]}]
    return {"version": 4, "terraform_version": "1.17.2", "serial": serial,
            "lineage": lineage, "outputs": {}, "resources": resources}


def write_plan(path, before, observed):
    with ZipFile(path, "w") as plan:
        plan.writestr("tfstate-prev", json.dumps(before))
        plan.writestr("tfstate", json.dumps(observed))


class TerraformPlanCustodyTests(unittest.TestCase):
    def test_approved_binary_is_bound_to_version_state_configuration_and_time(self):
        m = manifest()
        expected = {"plan_digest": PLAN_HASH, "plan_version": VERSION_ID}
        now = datetime(2026, 12, 3, 17, tzinfo=timezone.utc)
        custody.validate_manifest(m, CTX, expected, m["state"], m["configuration_sha256"], now)
        variants = (
            ({**m, "plan_version": "2026-12-03T16:01:00Z"}, m["state"], m["configuration_sha256"], now),
            (m, STATE | {"lineage": "different"}, m["configuration_sha256"], now),
            (m, STATE | {"serial": 4}, m["configuration_sha256"], now),
            (m, STATE | {"sha256": "f" * 64}, m["configuration_sha256"], now),
            (m, m["state"], "e" * 64, now),
            (m, m["state"], m["configuration_sha256"], datetime(2026, 12, 3, 17, 55, tzinfo=timezone.utc)),
            (m, m["state"], m["configuration_sha256"], now + timedelta(hours=1)),
            ({**m, "GITHUB_RUN_ATTEMPT": "2"}, m["state"], m["configuration_sha256"], now),
            ({**m, "scope": "diagnostics"}, m["state"], m["configuration_sha256"], now),
            ({**m, "observation": None}, m["state"], m["configuration_sha256"], now),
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
                                         "TF_PLAN_STORAGE_CONTAINER": "terraform-release-plans"}), \
                patch.object(custody, "backend_storage_account", return_value="account"):
            for response in ({}, {"properties": {"publicAccess": "blob"}}):
                account = {"kind": "StorageV2", "resourceGroup": "state-rg", "allowBlobPublicAccess": False,
                           "allowSharedKeyAccess": False}
                blob = {"isVersioningEnabled": True}
                with self.subTest(response=response), patch.object(custody, "run_private",
                                                               side_effect=[account, blob, lifecycle_rule(), response]):
                    with self.assertRaisesRegex(RuntimeError, "private"):
                        custody.storage()

    def test_plan_storage_rejects_runtime_account_and_absent_versioning(self):
        with patch.dict(custody.os.environ, {"TF_PLAN_STORAGE_ACCOUNT": "workloadaccount",
                                         "TF_PLAN_STORAGE_CONTAINER": "terraform-release-plans"}), \
                patch.object(custody, "backend_storage_account", return_value="stateaccount"):
            with self.assertRaisesRegex(RuntimeError, "State account"):
                custody.storage()
        with patch.dict(custody.os.environ, {"TF_PLAN_STORAGE_ACCOUNT": "stateaccount",
                                         "TF_PLAN_STORAGE_CONTAINER": "terraform-release-plans"}), \
                patch.object(custody, "backend_storage_account", return_value="stateaccount"), \
                patch.object(custody, "run_private", side_effect=[
                    {"kind": "StorageV2", "allowBlobPublicAccess": False, "allowSharedKeyAccess": False},
                    {"isVersioningEnabled": False}]):
            with self.assertRaisesRegex(RuntimeError, "versioning"):
                custody.storage()

    def test_plan_storage_requires_effective_dedicated_retention(self):
        account = {"kind": "StorageV2", "resourceGroup": "state-rg", "allowBlobPublicAccess": False,
                   "allowSharedKeyAccess": False}
        blob = {"isVersioningEnabled": True}
        container = {"properties": {"publicAccess": None}}
        with patch.dict(custody.os.environ, {"TF_PLAN_STORAGE_ACCOUNT": "stateaccount",
                                         "TF_PLAN_STORAGE_CONTAINER": "terraform-release-plans"}), \
                patch.object(custody, "backend_storage_account", return_value="stateaccount"):
            for policy in ({}, lifecycle_rule("other-container/")):
                with self.subTest(policy=policy), patch.object(custody, "run_private",
                                                               side_effect=[account, blob, policy, container]):
                    with self.assertRaisesRegex(RuntimeError, "retention"):
                        custody.storage()
            with patch.object(custody, "run_private", side_effect=[account, blob, lifecycle_rule(), container]):
                self.assertEqual(("stateaccount", "terraform-release-plans"), custody.storage())

    def test_review_requires_separate_human_approvals_even_for_one_owner(self):
        def api(path):
            if path.endswith("actions/runs/42"):
                return {"head_sha": SHA, "run_attempt": 1, "event": "workflow_dispatch", "head_branch": "main",
                        "repository": {"full_name": "owner/repo"}}
            if path.endswith("actions/runs/42/approvals"):
                return [
                    {"state": "approved", "user": {"id": 7, "type": "User"},
                     "environments": [{"name": "release-dev"}]},
                    {"state": "rejected", "user": {"id": 7, "type": "User"},
                     "environments": [{"name": "terraform-workload-review-dev"}]},
                ]
            raise AssertionError(path)
        with patch.object(custody, "context", return_value=CTX), patch.object(custody, "github_api", side_effect=api):
            with self.assertRaisesRegex(RuntimeError, "Separate human"):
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
                    {"state": "approved", "user": {"id": 7, "type": "User"},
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
            now = datetime.now(timezone.utc)
            m["created_at"] = now.isoformat()
            m["expires_at"] = (now + custody.MAX_AGE).isoformat()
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

            def read_state():
                order.append("state")
                return m["state"]

            def read_config():
                order.append("configuration")
                return m["configuration_sha256"]

            def read_remote(path):
                order.append("remote")
                return {"object": {"sha": SHA}}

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
                    patch.object(custody, "github_api", side_effect=read_remote), \
                    patch.object(custody, "state_identity", side_effect=read_state), \
                    patch.object(custody, "configuration_digest", side_effect=read_config), \
                    patch.object(custody, "validate_manifest", side_effect=validate), \
                    patch.object(custody, "require_unchanged_observation", side_effect=lambda *_: order.append("observe")), \
                    patch.object(custody.subprocess, "run", side_effect=apply):
                self.assertEqual(0, custody.start_apply("workload", plan, log))
            self.assertEqual(["download", "approval", "state", "configuration", "freshness", "observe", "state",
                              "configuration", "head", "remote", "apply"], order)

            order.clear()
            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=download_manifest), \
                    patch.object(custody, "verify_approval", side_effect=approve), \
                    patch.object(custody, "github_api", side_effect=read_remote), \
                    patch.object(custody, "state_identity", side_effect=read_state), \
                    patch.object(custody, "configuration_digest", side_effect=read_config), \
                    patch.object(custody, "validate_manifest", side_effect=RuntimeError("expired")), \
                    patch.object(custody.subprocess, "run", side_effect=apply):
                with self.assertRaisesRegex(RuntimeError, "expired"):
                    custody.start_apply("workload", plan, log)
            self.assertEqual(["download", "approval", "state", "configuration"], order)

    def test_main_change_during_state_read_blocks_apply(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory) / "plan.tfplan"
            plan.write_bytes(b"reviewed plan")
            m = manifest()
            now = datetime.now(timezone.utc)
            m["created_at"] = now.isoformat()
            m["expires_at"] = (now + custody.MAX_AGE).isoformat()
            m["plan_sha256"] = custody.sha256(plan.read_bytes())
            encoded = json.dumps(m).encode()
            env = {"APPROVED_PLAN_DIGEST": m["plan_sha256"], "APPROVED_PLAN_VERSION": VERSION_ID,
                   "APPROVED_MANIFEST_DIGEST": custody.sha256(encoded), "APPROVED_MANIFEST_VERSION": VERSION_ID}
            main = {"sha": SHA}

            def read_state():
                main["sha"] = "b" * 40
                return m["state"]

            def download_manifest(account, container, name, version, path):
                path.write_bytes(encoded)

            def run(command, **kwargs):
                if command[:3] == ["git", "rev-parse", "HEAD"]:
                    return type("Result", (), {"returncode": 0, "stdout": SHA + "\n"})()
                raise AssertionError("Terraform Apply must not start after main changes")

            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=download_manifest), \
                    patch.object(custody, "verify_approval"), \
                    patch.object(custody, "state_identity", side_effect=read_state), \
                    patch.object(custody, "configuration_digest", return_value=m["configuration_sha256"]), \
                    patch.object(custody, "require_unchanged_observation"), \
                    patch.object(custody, "github_api", side_effect=lambda path: {"object": {"sha": main["sha"]}}), \
                    patch.object(custody.subprocess, "run", side_effect=run):
                with self.assertRaisesRegex(RuntimeError, "Main revision changed"):
                    custody.start_apply("workload", plan, Path(directory) / "apply.log")

    def test_refresh_exit_code_only_describes_difference_from_persisted_state(self):
        cases = (
            ("no drift", "persisted", "persisted", 0, True),
            ("known drift remains", "known drift", "known drift", 2, True),
            ("since planning", "persisted", "different", 2, False),
            ("since approval with known drift", "known drift", "different", 2, False),
            ("known drift reversed", "known drift", "persisted", 0, False),
            ("known deletion remains", None, None, 2, True),
            ("deleted after planning", "persisted", None, 2, False),
        )
        for name, reviewed, live, code, matches in cases:
            with self.subTest(name=name):
                approved = custody.observation(snapshot(reviewed), STATE)

                def terraform(args, **kwargs):
                    self.assertTrue(kwargs["capture_output"])
                    if args[1] == "plan":
                        self.assertIn("-refresh-only", args)
                        self.assertIn("-lock-timeout=0s", args)
                        path = next(arg.removeprefix("-out=") for arg in args if arg.startswith("-out="))
                        write_plan(path, snapshot("persisted"), snapshot(live))
                        return CompletedProcess(args, code, b"private output")
                    self.assertEqual(args[1:3], ["show", "-json"])
                    info = PLAN_JSON | {"applyable": code == 2}
                    return CompletedProcess(args, 0, json.dumps(info).encode())

                with patch.object(custody.subprocess, "run", side_effect=terraform):
                    if matches:
                        custody.require_unchanged_observation(approved, STATE)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "INFRA_DRIFT.*managed"):
                            custody.require_unchanged_observation(approved, STATE)

    def test_observation_checks_provider_state_and_data_with_exact_numbers(self):
        baseline = snapshot("same", dependencies=["other"], sensitive_attributes=[["synthetic"]])
        changed_metadata = snapshot("same", create_before_destroy=True)
        self.assertEqual(custody.observation(baseline, STATE), custody.observation(changed_metadata, STATE))
        self.assertNotEqual(custody.observation(baseline, STATE),
                            custody.observation(snapshot("same", private="different"), STATE))
        data = snapshot("one", mode="data")
        edited = snapshot("two", mode="data")
        self.assertNotEqual(custody.observation(data, STATE)["data"], custody.observation(edited, STATE)["data"])
        self.assertNotEqual(custody.json_digest(custody.private_json(b'{"n": 1.00000000000000000001}', "test")),
                            custody.json_digest(custody.private_json(b'{"n": 1.00000000000000000002}', "test")))
        for independent in (snapshot("same", serial=4), snapshot("same", lineage="diagnostics")):
            with self.assertRaisesRegex(RuntimeError, "INFRA_STATE_CHANGED"):
                custody.observation(independent, STATE)

    def test_output_only_probe_reports_state_diff_without_values(self):
        stored = snapshot("same")
        observed = stored | {"outputs": {"test": {"value": "private-output", "sensitive": True}}}
        with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], 2)), \
                patch.object(custody, "inspect_plan", return_value=PLAN_JSON | {"applyable": True}), \
                patch.object(custody, "plan_snapshots", return_value=(stored, observed)), \
                patch("builtins.print") as message:
            custody.require_unchanged_observation(custody.observation(stored, STATE), STATE)
        self.assertIn("root outputs changed: True", message.call_args.args[0])
        self.assertNotIn("private-output", message.call_args.args[0])

    def test_state_only_plan_uses_the_reviewed_binary_and_true_noop_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "approved.tfplan"
            before = snapshot("stored")
            for after, applyable, skip in ((before, False, True), (before, True, False),
                                            (snapshot("observed"), False, False)):
                write_plan(path, before, after)
                evidence = custody.approved_plan_evidence(path, PLAN_JSON | {"applyable": applyable}, STATE)
                self.assertEqual(evidence["skip_apply"], skip)
            path.write_bytes(b"")
            with self.assertRaisesRegex(RuntimeError, "archive is invalid"):
                custody.approved_plan_evidence(path, PLAN_JSON, STATE)

    def test_persisted_state_digest_ignores_unordered_check_addresses_only(self):
        objects = [{"object_addr": "item[0]", "status": "pass"}, {"object_addr": "item[1]", "status": "pass"}]
        first = {"config_addr": "item", "status": "pass", "objects": objects}
        second = {"config_addr": "other", "status": "pass", "objects": None}
        original = snapshot("same") | {"check_results": [first, second]}
        reordered = snapshot("same") | {"check_results": [second, first | {"objects": list(reversed(objects))}]}
        updated = snapshot("same") | {"check_results": [first, second | {"status": "fail"}]}
        result = [CompletedProcess([], 0, json.dumps(state).encode()) for state in (original, reordered, updated)]
        with patch.object(custody.subprocess, "run", side_effect=result):
            self.assertEqual(custody.state_identity(), custody.state_identity())
            self.assertNotEqual(custody.state_identity()["sha256"], custody.json_digest(custody.normalize_check_results(original)))

    def test_seal_rejects_changes_to_inputs_while_the_plan_was_created(self):
        inputs = {"state": STATE, "configuration_sha256": "a" * 64}
        env = {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main"}
        with tempfile.TemporaryDirectory() as directory, patch.dict(custody.os.environ, env):
            path = Path(directory) / "approved.tfplan"
            recorded = Path(directory) / "inputs.json"
            path.write_bytes(b"Terraform plan")
            recorded.write_text(json.dumps(inputs), encoding="utf-8")
            for current, code in ((inputs | {"state": STATE | {"serial": 4}}, "INFRA_STATE_CHANGED"),
                                  (inputs | {"configuration_sha256": "b" * 64}, "INFRA_INTEGRITY")):
                with self.subTest(code=code), patch.object(custody, "context", return_value=CTX), \
                        patch.object(custody, "planning_inputs", return_value=current), \
                        patch.object(custody, "storage") as storage:
                    with self.assertRaisesRegex(RuntimeError, code):
                        custody.seal("workload", path, recorded)
                    storage.assert_not_called()

    def test_binary_digest_and_concurrent_state_change_block_before_apply(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "approved.tfplan"
            log = Path(directory) / "apply.log"
            path.write_bytes(b"Terraform plan")
            now = datetime.now(timezone.utc).replace(microsecond=0)
            approved = manifest() | {"plan_sha256": custody.sha256(path.read_bytes()),
                                     "created_at": now.isoformat(), "expires_at": (now + custody.MAX_AGE).isoformat()}
            encoded = json.dumps(approved).encode()
            env = {"APPROVED_PLAN_DIGEST": approved["plan_sha256"], "APPROVED_PLAN_VERSION": VERSION_ID,
                   "APPROVED_MANIFEST_DIGEST": custody.sha256(encoded), "APPROVED_MANIFEST_VERSION": VERSION_ID}

            def download_manifest(account, container, name, version, destination):
                destination.write_bytes(encoded)

            with patch.dict(custody.os.environ, env), patch.object(custody, "context", return_value=CTX), \
                    patch.object(custody, "storage", return_value=("account", "container")), \
                    patch.object(custody, "download", side_effect=download_manifest), \
                    patch.object(custody, "verify_approval"), patch.object(custody, "require_unchanged_observation"), \
                    patch.object(custody, "configuration_digest", return_value=approved["configuration_sha256"]), \
                    patch.object(custody, "state_identity", side_effect=[STATE, STATE | {"sha256": "f" * 64}]), \
                    patch.object(custody.subprocess, "run") as command:
                with self.assertRaisesRegex(RuntimeError, "persisted State changed during live verification"):
                    custody.start_apply("workload", path, log)
                path.write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "binary plan digest changed"):
                    custody.start_apply("workload", path, log)
                command.assert_not_called()
                self.assertFalse(log.exists())

    def test_missing_or_incomplete_observation_fails_closed(self):
        for info in ({}, PLAN_JSON | {"complete": False}, PLAN_JSON | {"errored": True},
                     PLAN_JSON | {"terraform_version": "different"}):
            with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], 0, json.dumps(info).encode())):
                with self.assertRaisesRegex(RuntimeError, "incomplete, errored or incompatible"):
                    custody.inspect_plan(Path("approved.tfplan"))
        for detail, category in (("401 (Unauthorized)", "authentication"), ("403 (Forbidden)", "authorization"),
                                 ("HTTP 503", "service-error"), ("Error acquiring the state lock", "state-lock")):
            failure = {"type": "diagnostic", "diagnostic": {"severity": "error", "detail": detail + " example-private-value"}}
            with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], 1, json.dumps(failure).encode())):
                with self.assertRaisesRegex(RuntimeError, rf"INFRA_PREFLIGHT.*\({category}\); raw output withheld$"):
                    custody.require_unchanged_observation(OBSERVATION, STATE)
        with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], 1, b"private State error")):
            with self.assertRaisesRegex(RuntimeError, "State read failed; raw output withheld$"):
                custody.state_identity()


if __name__ == "__main__":
    unittest.main()
