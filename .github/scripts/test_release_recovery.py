import hashlib
import importlib
import io
import json
import os
import tempfile
import tarfile
import unittest
import zipfile
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch


recovery = importlib.import_module("recover-release")
custody = importlib.import_module("terraform-plan-custody")
SHA = "263769fd2e3aac5ea578d2435350c2251db93238"
ORIGIN = "50560382516"
REPO = "owner/portfolio"


def archive(files):
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as packed:
        for name, payload in files.items():
            entry = tarfile.TarInfo("./" + name)
            entry.size = len(payload)
            packed.addfile(entry, io.BytesIO(payload))
    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, mode="w") as zipped:
        zipped.writestr("artifact.tar", tar.getvalue())
    return bundle.getvalue()


class PartialReleaseRecovery(unittest.TestCase):
    def test_50560382516_approved_metadata_recovery_never_republishes_components(self):
        context = {"GITHUB_REPOSITORY": REPO, "GITHUB_SHA": "b" * 40, "GITHUB_RUN_ID": "50570000000",
                   "GITHUB_RUN_ATTEMPT": "1", "GITHUB_REF_PROTECTED": "true", "PUBLISHED_SHA": SHA,
                   "ORIGINAL_RUN": ORIGIN, "RELEASE_TAG": "1.21.0"}
        proof = {"source": ORIGIN, "tag": "1.21.0", "sha": SHA, "manifest": [], "tagged": False,
                 "published": None, "pages": 1, "backend_run": ORIGIN}
        approved = dict(proof, repository=REPO, workflow_sha=context["GITHUB_SHA"],
                        recovery_run=context["GITHUB_RUN_ID"], operation="metadata", web_push_mode="skip")
        context["EXPECTED_SCOPE_DIGEST"] = hashlib.sha256(json.dumps(approved, sort_keys=True).encode()).hexdigest()
        with (patch.dict(os.environ, context, clear=True), patch.object(recovery.sys, "argv", ["recovery", "apply"]),
              patch.object(recovery.subprocess, "run", return_value=CompletedProcess([], 0)) as git,
              patch.object(recovery, "prove", return_value=proof) as durable,
              patch.object(recovery, "public_check") as public, patch.object(recovery.smoke, "validate"),
              patch.object(recovery.release, "require_main"), patch.object(recovery.publication, "canonical_origin"),
              patch.object(recovery.authorization, "verify") as gate, patch.object(recovery.evidence, "append"),
              patch.object(recovery.release, "create_tag") as tag, patch.object(recovery.release, "publish_release") as publish):
            gate.side_effect = RuntimeError("No human approval")
            with self.assertRaisesRegex(RuntimeError, "No human approval"):
                recovery.main()
            gate.side_effect = None
            tag.assert_not_called()
            publish.assert_not_called()
            with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
                with self.assertRaisesRegex(RuntimeError, "RELEASE_REPLAY"):
                    recovery.main()
            with patch.dict(os.environ, {"EXPECTED_SCOPE_DIGEST": "a" * 64}):
                with self.assertRaisesRegex(RuntimeError, "RECOVERY_INTEGRITY"):
                    recovery.main()
                tag.assert_not_called()
            git.return_value = CompletedProcess([], 1)
            with self.assertRaisesRegex(RuntimeError, "protected main ancestry"):
                recovery.main()
            tag.assert_not_called()
            publish.assert_not_called()
            git.return_value = CompletedProcess([], 0)
            recovery.main()
            durable.assert_called_with(REPO, ORIGIN, SHA, "1.21.0")
            self.assertEqual(public.call_count, 3)
            gate.assert_called_with(SHA)
            tag.assert_called_once_with(REPO, SHA)
            publish.assert_called_once_with(REPO, SHA, receipt=recovery.metadata_marker(ORIGIN, context["GITHUB_RUN_ID"], SHA, "1.21.0"))
            git.assert_called_with(["git", "merge-base", "--is-ancestor", SHA, context["GITHUB_SHA"]], check=False)

    def test_50562159241_and_50562316970_distinguish_live_package_from_rollback(self):
        backend = recovery.backend
        deployed = {"run_attempt": 1, "steps": [{"name": name, "conclusion": "success"}
                                               for name in ("Deploy immutable package", "Smoke test")]}
        migration = [{"name": name, "run_attempt": 1, "conclusion": "skipped"} for name in (
            "Verify named Azure Function Keys after backend deploy", "Verify Worker secrets and 100 percent deployment",
            "Confirm owner-controlled registration and cancellation")]
        preflight = {"name": "Validate release candidate", "run_attempt": 1, "conclusion": "success",
                     "steps": [{"name": "Require explicit Function Key migration acknowledgment", "status": "completed",
                                "conclusion": "skipped"}]}
        for run_id in ("50562159241", "50562316970"):
            with (self.subTest(run=run_id), patch.object(backend, "deployed_backend", return_value=(ORIGIN, SHA, deployed, [])),
                  patch.object(backend, "all_run_jobs", return_value=[preflight, *migration]) as jobs, patch.object(backend, "artifact"),
                  patch.object(backend, "verified_package", return_value="a" * 64) as package):
                self.assertEqual(backend.active_package(REPO, SHA, current_run_id=run_id)[:3], (ORIGIN, SHA, "a" * 64))
                with self.assertRaisesRegex(RuntimeError, "distinct rollback"):
                    backend.candidate(REPO, SHA, current_run_id=run_id)
                package.side_effect = RuntimeError("checksum")
                with self.assertRaisesRegex(RuntimeError, "checksum"):
                    backend.active_package(REPO, SHA, current_run_id=run_id)
                package.side_effect = None
                required = dict(preflight, steps=[dict(preflight["steps"][0], conclusion="success")])
                jobs.return_value = [required, *migration]
                with self.assertRaisesRegex(RuntimeError, "migration disposition remains unproven"):
                    backend.active_package(REPO, SHA, current_run_id=run_id)

    def test_read_only_rollback_diagnosis_requires_a_distinct_candidate(self):
        backend = recovery.backend
        with tempfile.TemporaryDirectory() as directory:
            outputs, summary = Path(directory) / "outputs", Path(directory) / "summary"
            env = {"GITHUB_REPOSITORY": REPO, "GITHUB_SHA": SHA, "GITHUB_RUN_ID": "100",
                   "GITHUB_RUN_ATTEMPT": "1", "GITHUB_OUTPUT": str(outputs), "GITHUB_STEP_SUMMARY": str(summary)}
            active = (ORIGIN, SHA, "a" * 64, "b" * 64)
            with patch.dict(os.environ, env, clear=True), patch.object(backend, "active_package", return_value=active):
                with patch.object(backend.sys, "argv", ["backend-rollback.py", "resolve"]):
                    with self.assertRaisesRegex(RuntimeError, "distinct rollback"):
                        backend.main()
                    self.assertFalse(outputs.exists())
                with patch.object(backend.sys, "argv", ["backend-rollback.py", "observe"]):
                    backend.main()
                    self.assertIn("reuse_backend=true", outputs.read_text(encoding="utf-8"))

    def test_diagnostics_rejects_wrong_context_even_with_correct_confirmation(self):
        workflow = Path(__file__).parents[1] / "workflows" / "terraform-diagnostics-reusable.yml"
        guard = workflow.read_text(encoding="utf-8").split('case "$DIAGNOSTICS_OPERATION" in', 1)[1].split("esac", 1)[0]
        script = 'gh() { echo .github/workflows/deploy-pages.yml; }; case "$DIAGNOSTICS_OPERATION" in' + guard + "esac"
        for operation, context, confirmation in (("plan", "maintenance", ""), ("apply", "maintenance", "APPLY-DIAGNOSTICS"),
                                                 ("release-plan", "release", ""), ("release-apply", "release", "")):
            env = dict(os.environ, DIAGNOSTICS_OPERATION=operation, DIAGNOSTICS_CONFIRMATION=confirmation,
                       AUTHORIZATION_CONTEXT=context, GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY=REPO, GITHUB_RUN_ID="100")
            with self.subTest(operation=operation):
                self.assertEqual(recovery.subprocess.run(["bash", "-ec", script], env=env).returncode, 0)
                env["AUTHORIZATION_CONTEXT"] = "other"
                self.assertNotEqual(recovery.subprocess.run(["bash", "-ec", script], env=env).returncode, 0)

    def test_pages_recovery_requires_current_job_binding_and_app(self):
        row = {"id": 10, "sha": SHA, "ref": "main", "task": "deploy", "environment": "github-pages",
               "performed_via_github_app": {"slug": "github-actions"}}
        status = {"state": "success", "log_url": f"https://github.com/{REPO}/actions/runs/{ORIGIN}/job/20"}
        with patch.object(recovery.evidence, "read", side_effect=[[row], [status]]):
            self.assertEqual(10, recovery.active_deployment(REPO, "github-pages", SHA, ORIGIN, {"id": 20}))
        for item, history in ((row, [dict(status, state="failure")]), (row, [dict(status, log_url="other")]),
                              (dict(row, performed_via_github_app=None), [status]), (dict(row, sha="b" * 40), [status])):
            with self.subTest(item=item), patch.object(recovery.evidence, "read", side_effect=[[item], history]):
                with self.assertRaisesRegex(RuntimeError, "RECOVERY_PROVENANCE"):
                    recovery.active_deployment(REPO, "github-pages", SHA, ORIGIN, {"id": 20})

    def test_worker_archive_matches_source_and_pdf_is_proven_from_generated_bytes(self):
        names = ["sw.js", "index.html", "sitemap.xml", recovery.publication.AUTHORIAL_CATALOG]
        names.extend(path for path, _ in recovery.publication.CATALOGS.values())
        files = {name: name.encode() for name in names}
        files.update({path.lstrip("/"): b"%PDF-generated" for path in recovery.smoke.PDF_PATHS})
        with patch.object(recovery.subprocess, "check_output", side_effect=lambda args, **_: files[args[-1].split(":", 1)[1]]):
            digest = recovery.public_manifest(archive(files), SHA)
            self.assertEqual(digest[0][2], hashlib.sha256(files["sw.js"]).hexdigest())
            with patch.object(recovery.publication, "require_public_digest") as public:
                recovery.public_check(digest, "https://test.invalid")
                self.assertEqual(public.call_count, len(files))
            with self.assertRaisesRegex(RuntimeError, "archive and source differ for /sw.js"):
                recovery.public_manifest(archive(files | {"sw.js": b"other"}), SHA)

    def test_post_release_receipt_blocks_ambiguous_indexnow_replay(self):
        run = 50574440000
        published = {"published_at": "2026-12-20T00:55:00Z", "author": {"login": "github-actions[bot]"},
                     "body": recovery.metadata_marker(ORIGIN, run, SHA, "1.21.0")}
        finalized = {"name": f"Finalize approved release metadata for run {ORIGIN}", "conclusion": "cancelled",
                     "id": 1, "status": "completed",
                     "run_attempt": 1, "started_at": "2026-12-20T00:54:00Z", "completed_at": "2026-12-20T00:56:00Z"}
        submit = {"name": f"Resume IndexNow for run {ORIGIN} / Submit published public URLs", "conclusion": "failure"}
        proof = {"source": ORIGIN, "tag": "1.21.0", "sha": SHA, "published": 10}
        with (patch.object(recovery.publication, "published_release_for", return_value=published),
              patch.object(recovery, "recovery_runs", return_value=[{"id": run}]),
              patch.object(recovery.routing, "recovery_release_id", return_value=10),
              patch.object(recovery.backend, "all_run_jobs", return_value=[finalized, submit])):
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_UNCERTAIN"):
                recovery.post_release_proof(REPO, proof, "indexnow")
            self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), {"run": run, "job": 1, "release": 10})
            published["body"] = "Missing receipt"
            with self.assertRaisesRegex(RuntimeError, "approved recovery job"):
                recovery.post_release_proof(REPO, proof, "web-push")

    def test_editorial_recovery_retains_the_original_indexnow_baseline(self):
        plan = {"operation": "release", "target_tag": "1.21.0",
                "proof": {"head": SHA, "published_sha": "a" * 40, "deployment_id": 32}}
        with patch.object(recovery.subprocess, "run", return_value=CompletedProcess([], 0, json.dumps(plan))):
            self.assertEqual(recovery.original_plan(REPO, SHA, ORIGIN, {"id": 12, "conclusion": "success"}, "Editorial release"),
                             {"tag": "1.21.0", "indexnow_scope": "incremental",
                              "indexnow_base": "a" * 40, "indexnow_base_deployment": 32})

    def test_lifecycle_distinguishes_backend_pages_and_post_publication(self):
        for results, state in (({}, "RecoverableFailure"), ({"SCOPE": "success"}, "AwaitingApproval"),
                               ({"TERRAFORM": "success", "BACKEND": "failure"}, "RecoveryRequired"),
                               ({"BACKEND": "success"}, "BackendDeployed"),
                               ({"PAGES_DEPLOY": "success", "PAGES_SMOKE": "failure"}, "PublicVerificationPending"),
                               ({"PAGES_SMOKE": "success", "TAG": "failure"}, "PublicVerified"),
                               ({"RELEASE": "success", "WEB_PUSH": "failure"}, "PostReleasePending"),
                               ({"RELEASE": "success", "WEB_PUSH": "success", "INDEXNOW": "success"}, "Completed")):
            self.assertEqual(recovery.evidence.lifecycle(results)[0], state)

    def test_live_drift_and_changed_saved_plan_require_reconciliation(self):
        for code in (1, 2):
            with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], code, b"private")) as command:
                with self.assertRaisesRegex(RuntimeError, "INFRA_(DRIFT|PREFLIGHT)"):
                    custody.require_no_live_drift()
                self.assertIn("-refresh-only", command.call_args.args[0])
        unchanged = {"complete": True, "errored": False, "applyable": False}
        for plan, empty in ((unchanged, True), (unchanged | {"applyable": True}, False),
                            (unchanged | {"output_changes": {"name": {"actions": ["update"]}}}, False)):
            with patch.object(custody.subprocess, "run", return_value=CompletedProcess([], 0, json.dumps(plan).encode())):
                self.assertEqual(custody.approved_plan_is_empty(Path("approved.tfplan")), empty)


if __name__ == "__main__":
    unittest.main()
