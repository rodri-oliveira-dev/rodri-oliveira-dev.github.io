import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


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

    def test_verify_accepts_exact_run_revision_and_environment(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[[self.deployment()], self.success_status()]):
            self.assertEqual(authorization.verify(self.revision), 7)

    def test_verify_rejects_different_run_or_revision(self):
        cases = [
            ([self.deployment(sha="b" * 40)], self.success_status()),
            ([self.deployment()], self.success_status("41")),
        ]
        for deployments, statuses in cases:
            with self.subTest(deployments=deployments, statuses=statuses), tempfile.TemporaryDirectory() as directory, patch.dict(
                os.environ, self.environment(str(Path(directory) / "summary")), clear=True
            ), patch.object(authorization, "api", side_effect=[deployments, statuses]):
                with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                    authorization.verify(self.revision)

    def test_verify_allows_recovery_target_different_from_workflow_sha(self):
        target = "c" * 40
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[[self.deployment()], self.success_status()]):
            self.assertEqual(authorization.verify(target), 7)

    def test_verify_rejects_multiple_matching_approvals(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, self.environment(str(Path(directory) / "summary")), clear=True
        ), patch.object(authorization, "api", side_effect=[
            [self.deployment(7), self.deployment(8)], self.success_status(), self.success_status()
        ]):
            with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
                authorization.verify(self.revision)

    def test_summary_is_sanitized_and_bound_to_context(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary"
            environment = self.environment(str(summary)) | {
                "AUTHORIZATION_SCOPE": "release completa",
                "AUTHORIZATION_OPERATIONS": "Terraform;deploy;Pages",
                "AUTHORIZATION_RISKS": "destruição bloqueada;plano efêmero aplicado no mesmo job",
            }
            with patch.dict(os.environ, environment, clear=True):
                authorization.summarize(self.revision)
            content = summary.read_text(encoding="utf-8")
            self.assertIn(self.revision, content)
            self.assertIn("`42` / `1`", content)
            self.assertIn("Environment `release-dev`", content)
            self.assertNotIn("token", content)


if __name__ == "__main__":
    unittest.main()
