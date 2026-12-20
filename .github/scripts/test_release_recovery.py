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
        status = {"id": 11, "state": "success", "log_url": f"https://github.com/{REPO}/actions/runs/{ORIGIN}/job/20"}
        with patch.object(recovery.evidence, "read", side_effect=[[row], [status]]):
            self.assertEqual((10, status), recovery.active_deployment(REPO, "github-pages", SHA, ORIGIN, {"id": 20}))
        for item, history in ((row, [dict(status, state="failure")]), (row, [dict(status, log_url="other")]),
                              (dict(row, performed_via_github_app=None), [status]), (dict(row, sha="b" * 40), [status])):
            with self.subTest(item=item), patch.object(recovery.evidence, "read", side_effect=[[item], history]):
                with self.assertRaisesRegex(RuntimeError, "RECOVERY_PROVENANCE"):
                    recovery.active_deployment(REPO, "github-pages", SHA, ORIGIN, {"id": 20})

    def test_cancelled_pages_uses_durable_job_and_archive_evidence(self):
        path = ".github/workflows/deploy-site.yml"
        preflight, pages, label = recovery.PROFILES[path]
        run = {"id": int(ORIGIN), "path": path, "head_sha": SHA, "head_branch": "main",
               "event": "workflow_dispatch", "status": "completed", "conclusion": "cancelled",
               "repository": {"full_name": REPO}, "head_repository": {"full_name": REPO}}
        job = {"name": pages, "id": 20, "run_attempt": 1, "status": "completed", "conclusion": "cancelled",
               "started_at": "2026-12-20T00:51:49Z", "completed_at": "2026-12-20T00:52:07Z",
               "steps": [{"name": "Run actions/deploy-pages@" + "a" * 40, "status": "completed",
                          "conclusion": "cancelled",
                          "started_at": "2026-12-20T00:51:56Z"}]}
        inventory = {"total_count": 2, "jobs": [job, dict(job, id=19, name=preflight, conclusion="success")]}
        deployment = {"id": 10, "sha": SHA, "ref": "main", "task": "deploy", "environment": "github-pages",
                      "performed_via_github_app": {"slug": "github-actions"}}
        status = {"id": 11, "state": "success", "created_at": "2026-12-20T00:52:06Z",
                  "log_url": f"https://github.com/{REPO}/actions/runs/{ORIGIN}/job/20"}
        artifact = {"id": 12, "digest": "sha256:" + "b" * 64, "created_at": "2026-12-20T00:51:38Z"}
        log = f"{label} candidate: 1.21.0 ({SHA})"
        with (patch.object(recovery.evidence, "read") as github,
              patch.object(recovery.subprocess, "run", return_value=CompletedProcess([], 0, log)),
              patch.object(recovery.evidence, "artifact", return_value=artifact),
              patch.object(recovery, "artifact_archive", return_value=b"bound archive") as download,
              patch.object(recovery, "public_manifest", return_value=[]) as manifest,
              patch.object(recovery.release, "remote_tag", return_value=None),
              patch.object(recovery.release, "release_records", return_value=[])):
            for conclusion in ("cancelled", "failure", "success"):
                github.side_effect = [run, inventory, [deployment], [status]]
                job["conclusion"] = conclusion
                proof = recovery.prove(REPO, ORIGIN, SHA, "1.21.0")
                self.assertEqual((proof["pages"], proof["pages_status"], proof["artifact"]), (10, 11, 12))
                download.assert_called_with(REPO, artifact)
                manifest.assert_called_with(b"bound archive", SHA)
            job["conclusion"] = "cancelled"
            for invalid in (dict(status, state="pending"), dict(status, log_url="wrong job"),
                            dict(status, created_at="2026-12-20T00:51:53Z"),
                            dict(status, created_at="2026-12-20T00:52:08Z")):
                with self.subTest(status=invalid), self.assertRaisesRegex(RuntimeError, "RECOVERY_PROVENANCE"):
                    github.side_effect = [run, inventory, [deployment], [invalid]]
                    recovery.prove(REPO, ORIGIN, SHA, "1.21.0")
            with self.assertRaisesRegex(RuntimeError, "RECOVERY_PROVENANCE"):
                github.side_effect = [run, inventory, [deployment], [status]]
                job["steps"][0]["conclusion"] = "skipped"
                recovery.prove(REPO, ORIGIN, SHA, "1.21.0")
            with self.assertRaisesRegex(RuntimeError, "uploaded after"):
                github.side_effect = [run, inventory, [deployment], [status]]
                job["steps"][0]["conclusion"] = "cancelled"
                artifact["created_at"] = "2026-12-20T00:52:00Z"
                recovery.prove(REPO, ORIGIN, SHA, "1.21.0")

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
        published = {"id": 10, "published_at": "2026-12-20T00:55:00Z", "author": {"login": "github-actions[bot]"},
                     "body": recovery.metadata_marker(ORIGIN, run, SHA, "1.21.0")}
        finalized = {"name": f"Finalize approved release metadata for run {ORIGIN}", "conclusion": "cancelled",
                     "id": 1, "status": "completed",
                     "run_attempt": 1, "started_at": "2026-12-20T00:54:00Z", "completed_at": "2026-12-20T00:56:00Z"}
        submit = {"name": f"Resume IndexNow for run {ORIGIN} / Submit published public URLs", "conclusion": "failure"}
        proof = {"source": ORIGIN, "tag": "1.21.0", "sha": SHA, "published": 10, "workflow": "deploy-pages.yml"}
        with (patch.object(recovery.publication, "published_release_for", return_value=published),
              patch.object(recovery, "recovery_runs", return_value=[{"id": run}]),
              patch.object(recovery.routing, "recovery_release_id", return_value=10),
              patch.object(recovery.routing, "run_rows", side_effect=[[], [{"id": run, "status": "completed"}]]),
              patch.object(recovery.routing, "jobs_for", return_value={submit["name"]: submit}),
              patch.object(recovery.backend, "all_run_jobs", return_value=[finalized, submit])):
            with self.assertRaisesRegex(RuntimeError, "Ambiguous previous"):
                recovery.post_release_proof(REPO, proof, "indexnow")
            self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), {"run": run, "job": 1, "release": 10})
            published["body"] = "Missing receipt"
            with self.assertRaisesRegex(RuntimeError, "exactly one publisher job"):
                recovery.post_release_proof(REPO, proof, "web-push")

    def test_original_release_receipt_survives_cancellation_for_all_profiles(self):
        marker = recovery.release.publication_marker(ORIGIN, SHA, "1.21.0")
        row = {"id": 10, "published_at": "2026-12-20T00:55:00Z", "author": {"login": "github-actions[bot]"},
               "body": "Changelog\n" + marker}
        step = {"name": "Publish release for deployed revision", "status": "completed",
                "conclusion": "cancelled", "started_at": "2026-12-20T00:54:30Z"}
        job = {"id": 21, "run_attempt": 1, "status": "completed", "conclusion": "cancelled",
               "started_at": "2026-12-20T00:54:00Z", "completed_at": "2026-12-20T00:56:00Z", "steps": [step]}
        submit = {"name": recovery.routing.INDEXNOW_JOB, "conclusion": "skipped"}
        proof = {"source": ORIGIN, "tag": "1.21.0", "sha": SHA, "published": 10}
        with (patch.object(recovery.publication, "published_release_for", return_value=row),
              patch.object(recovery, "recovery_runs", return_value=[]),
              patch.object(recovery.routing, "run_rows", return_value=[]),
              patch.object(recovery.routing, "recovery_release_id", return_value=10) as release_id,
              patch.object(recovery.backend, "all_run_jobs", return_value=[job, submit]) as jobs):
            expected = {"run": int(ORIGIN), "job": 21, "release": 10}
            for profile in recovery.routing.PROFILES:
                with self.subTest(profile=profile):
                    proof["workflow"] = profile
                    job["name"] = recovery.routing.PUBLICATION_JOBS[profile][-1]
                    self.assertEqual(recovery.post_release_proof(REPO, proof, "indexnow"), expected)
                    self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), expected)
                    release_id.assert_called_with(recovery.evidence.read, REPO, SHA, "1.21.0", job)
            for bad in (dict(job, run_attempt=2), dict(job, steps=[]),
                        dict(job, steps=[dict(step, conclusion="skipped")]),
                        dict(job, completed_at="2026-12-20T00:54:59Z")):
                with self.subTest(job=bad), self.assertRaisesRegex(RuntimeError, "exactly one publisher job"):
                    jobs.return_value = [bad]
                    recovery.post_release_proof(REPO, proof, "web-push")
            jobs.return_value = [job, submit]
            submit["conclusion"] = "cancelled"
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_UNCERTAIN"):
                recovery.post_release_proof(REPO, proof, "indexnow")
            self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), expected)
            row["body"] = ""
            with self.assertRaisesRegex(RuntimeError, "exactly one publisher job"):
                recovery.post_release_proof(REPO, proof, "web-push")
            step["conclusion"] = "success"
            self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), expected)
            row["body"] = marker.replace(ORIGIN, "123")
            with self.assertRaisesRegex(RuntimeError, "exactly one publisher job"):
                recovery.post_release_proof(REPO, proof, "web-push")
            row["body"] = marker
            row["author"] = {"login": "someone"}
            with self.assertRaisesRegex(RuntimeError, "publisher differs"):
                recovery.post_release_proof(REPO, proof, "web-push")

    def test_metadata_recovery_blocks_indexnow_replay_after_isolated_recovery(self):
        routing = recovery.routing
        row = {"id": 10, "published_at": "2026-12-20T00:55:00Z", "author": {"login": "github-actions[bot]"}}
        proof = {"source": ORIGIN, "tag": "1.21.0", "sha": SHA, "published": 10, "workflow": "deploy-pages.yml"}
        original = {"id": 21}
        earlier = {"id": int(ORIGIN) + 1, "status": "completed"}
        isolated = f"Recover IndexNow for run {ORIGIN} SHA {SHA} attempt 2"
        step = {"name": "Recover confirmed publication", "status": "completed", "conclusion": "success"}
        job = {"conclusion": "failure", "steps": [step]}
        with (patch.object(recovery.publication, "published_release_for", return_value=row),
              patch.object(recovery, "original_receipt", return_value=original),
              patch.object(recovery, "recovery_runs", return_value=[]),
              patch.object(routing, "recovery_release_id", return_value=10),
              patch.object(recovery.backend, "all_run_jobs", return_value=[]),
              patch.object(routing, "run_rows", side_effect=lambda _api, _repo, workflow, _query:
                           [earlier] if workflow == routing.INDEXNOW_RECOVERY else []),
              patch.object(routing, "jobs_for", return_value={isolated: job}) as inventory):
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_COMPLETE"):
                recovery.post_release_proof(REPO, proof, "indexnow")
            step["conclusion"] = "failure"
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_UNCERTAIN"):
                recovery.post_release_proof(REPO, proof, "indexnow")
            job["steps"].append({"name": routing.INDEXNOW_SAFE_FAILURE, "status": "completed", "conclusion": "success"})
            expected = {"run": int(ORIGIN), "job": 21, "release": 10}
            self.assertEqual(recovery.post_release_proof(REPO, proof, "indexnow"), expected)
            inventory.reset_mock()
            self.assertEqual(recovery.post_release_proof(REPO, proof, "web-push"), expected)
            inventory.assert_not_called()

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
