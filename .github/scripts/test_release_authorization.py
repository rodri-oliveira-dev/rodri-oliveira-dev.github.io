import importlib.util
import os
import tempfile
import unittest
from urllib.error import HTTPError
from pathlib import Path
from unittest.mock import MagicMock, patch

import release_http


SCRIPT = Path(__file__).with_name("release-authorization.py")
spec = importlib.util.spec_from_file_location("release_authorization", SCRIPT)
authorization = importlib.util.module_from_spec(spec)
spec.loader.exec_module(authorization)


class ReleaseAuthorizationTests(unittest.TestCase):
    revision = "a" * 40
    repository = "owner/repository"
    run_id = "42"

    def environment(self, summary):
        return {
            "GH_TOKEN": "token",
            "GITHUB_REPOSITORY": self.repository,
            "GITHUB_RUN_ID": self.run_id,
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": self.revision,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_REF_PROTECTED": "true",
            "GITHUB_WORKFLOW": "Release and Deploy",
            "GITHUB_STEP_SUMMARY": summary,
        }

    def deployment(self, identifier=7, **overrides):
        value = {
            "id": identifier,
            "environment": "release-dev",
            "sha": self.revision,
            "ref": "main",
            "task": "deploy",
            "performed_via_github_app": {"slug": "github-actions"},
        }
        value.update(overrides)
        return value

    def success_status(self, run_id=None):
        run_id = run_id or self.run_id
        return [{
            "state": "success",
            "log_url": f"https://github.com/{self.repository}/actions/runs/{run_id}/job/99",
        }]

    def workflow_run(self):
        return {"head_sha": self.revision, "event": "workflow_dispatch",
                "path": ".github/workflows/deploy-pages.yml",
                "head_branch": "main", "repository": {"full_name": self.repository},
                "run_attempt": 1}

    def jobs(self, attempt=1):
        return {"total_count": 1, "jobs": [{"id": 99, "name": "Authorize release",
                "conclusion": "success", "run_attempt": attempt}]}

    def approvals(self):
        return [{"state": "approved", "user": {"type": "User", "login": "operator"},
                 "environments": [{"name": "release-dev"}]}]

    def test_verify_accepts_exact_run_revision_and_environment(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[self.workflow_run(), self.jobs(), self.approvals(), [self.deployment()], self.success_status()]):
            self.assertEqual(authorization.verify(self.revision), 7)

    def test_editorial_authorization_requires_exact_sha_and_named_approval(self):
        run = self.workflow_run() | {"path": ".github/workflows/deploy-editorial.yml"}
        jobs = self.jobs()
        jobs["jobs"][0]["name"] = "Authorize editorial release"
        with tempfile.TemporaryDirectory() as directory:
            env = self.environment(str(Path(directory) / "summary")) | {
                "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true"}
            with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", side_effect=[
                    run, jobs, self.approvals(), [self.deployment()], self.success_status(), {"object": {"sha": self.revision}}]):
                self.assertEqual(authorization.verify(self.revision), 7)
            with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", side_effect=[
                    run, jobs, self.approvals(), [self.deployment()], self.success_status(), {"object": {"sha": "b" * 40}}]):
                with self.assertRaisesRegex(RuntimeError, "main advanced"):
                    authorization.verify(self.revision)
            with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", return_value=run):
                with self.assertRaisesRegex(RuntimeError, "exact protected main"):
                    authorization.verify("b" * 40)
            with patch.dict(os.environ, env | {"GITHUB_REF_PROTECTED": "false"}, clear=True), patch.object(authorization, "api", return_value=run):
                with self.assertRaisesRegex(RuntimeError, "exact protected main"):
                    authorization.verify(self.revision)
            with patch.dict(os.environ, env | {"GITHUB_WORKFLOW": "Release and Deploy (Editorial Only)"}, clear=True), patch.object(authorization, "api", return_value=self.workflow_run()):
                with self.assertRaisesRegex(RuntimeError, "workflow identity"):
                    authorization.verify(self.revision)
            jobs["jobs"][0]["name"] = "Authorize unrelated release"
            with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", side_effect=[
                    run, jobs, self.approvals(), [self.deployment()], self.success_status()]):
                with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                    authorization.verify(self.revision)

    def test_reconciler_cannot_authorize_release_mutations(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", return_value=self.workflow_run() | {
            "path": ".github/workflows/editorial-publication.yml"
        }):
            with self.assertRaisesRegex(RuntimeError, "request, not release authorization"):
                authorization.verify(self.revision)

    def test_verify_rejects_different_run_or_revision(self):
        cases = [
            ([self.deployment(sha="b" * 40)], self.success_status()),
            ([self.deployment()], self.success_status("41")),
        ]
        for deployments, statuses in cases:
            with self.subTest(deployments=deployments, statuses=statuses), tempfile.TemporaryDirectory() as directory, patch.dict(
                os.environ, self.environment(str(Path(directory) / "summary")), clear=True
            ), patch.object(authorization, "api", side_effect=[self.workflow_run(), self.jobs(), self.approvals(), deployments, statuses]):
                with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                    authorization.verify(self.revision)

    def test_verify_allows_recovery_target_different_from_workflow_sha(self):
        target = "c" * 40
        for workflow, name in (("recover-indexnow.yml", "Authorize IndexNow recovery"),
                               ("reconcile-web-push.yml", "Authorize Web Push recovery")):
            run = self.workflow_run() | {"path": ".github/workflows/" + workflow}
            jobs = self.jobs()
            jobs["jobs"][0]["name"] = name
            with tempfile.TemporaryDirectory() as directory:
                env = self.environment(str(Path(directory) / "summary")) | {
                    "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true"}
                with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", side_effect=[
                        run, jobs, self.approvals(), [self.deployment()], self.success_status()]):
                    self.assertEqual(authorization.verify(target), 7)
                jobs["jobs"][0]["name"] = "Authorize release"
                with patch.dict(os.environ, env, clear=True), patch.object(authorization, "api", side_effect=[
                        run, jobs, self.approvals(), [self.deployment()], self.success_status()]):
                    with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                        authorization.verify(target)

    def test_verify_rejects_multiple_matching_approvals(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[
            self.workflow_run(), self.jobs(), self.approvals(), [self.deployment(7), self.deployment(8)], self.success_status(), self.success_status()
        ]):
            with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                authorization.verify(self.revision)

    def test_verify_rejects_replay_from_previous_attempt(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {**self.environment(str(Path(directory) / "summary")), "GITHUB_RUN_ATTEMPT": "2"}, clear=True
        ), patch.object(authorization, "api", side_effect=[
            {**self.workflow_run(), "run_attempt": 2}, self.jobs(attempt=1), self.approvals(),
            [self.deployment()], self.success_status()
        ]):
            with self.assertRaisesRegex(RuntimeError, "fresh dispatch"):
                authorization.verify(self.revision)

    def test_verify_rejects_missing_human_review_even_if_job_succeeded(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[self.workflow_run(), self.jobs(), []]):
            with self.assertRaisesRegex(RuntimeError, "No human approval"):
                authorization.verify(self.revision)

    def test_github_evidence_reads_retry_transient_errors_without_repeating_writes(self):
        for status in (408, 429, 500, 502, 503, 504, 403):
            with self.subTest(status=status), patch.dict(os.environ, {"GH_TOKEN": "fixture"}), patch.object(
                    release_http.urllib.request, "build_opener") as opener, patch.object(release_http.time, "sleep") as sleep:
                failed = HTTPError("https://api.github.com/fixture", status, "fixture", None, None)
                response = MagicMock()
                entered = response.__enter__.return_value
                entered.status = 200
                entered.geturl.return_value = "https://api.github.com/fixture"
                entered.read.return_value = b"{}"
                request = opener.return_value.open
                request.side_effect = [failed, response]
                if status == 403:
                    with self.assertRaises(release_http.ProbeError):
                        authorization.api("fixture")
                    sleep.assert_not_called()
                else:
                    self.assertEqual(authorization.api("fixture"), {})
                    sleep.assert_called_once_with(1)
                self.assertTrue(all(call.args[0].get_method() == "GET" for call in request.call_args_list))

    def test_summary_is_sanitized_and_bound_to_context(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary"
            environment = self.environment(str(summary)) | {
                "AUTHORIZATION_SCOPE": "release completa",
                "AUTHORIZATION_OPERATIONS": "Terraform;deploy;Pages",
                "AUTHORIZATION_RISKS": "destruição bloqueada;plano privado revisado e aplicado em job separado",
                "ROLLBACK_RECOVERY_DIGEST": "a" * 64,
            }
            with patch.dict(os.environ, environment, clear=True):
                authorization.summarize(self.revision)
            content = summary.read_text(encoding="utf-8")
            self.assertIn(self.revision, content)
            self.assertIn("`42` / `1`", content)
            self.assertIn("Environment `release-dev`", content)
            self.assertIn("Falhas protegidas reconciliadas", content)
            self.assertIn("a" * 64, content)
            self.assertNotIn("token", content)


if __name__ == "__main__":
    unittest.main()
