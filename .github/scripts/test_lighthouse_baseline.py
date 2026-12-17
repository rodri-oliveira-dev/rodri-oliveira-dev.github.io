"""Offline tests for exact-main Lighthouse baseline and dispatch."""
import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("lighthouse_baseline", Path(__file__).with_name("lighthouse-baseline.py"))
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)

BASE = "a" * 40
HEAD = "b" * 40


class LighthouseBaselineTests(unittest.TestCase):
    def setUp(self):
        self.publication = Mock()
        self.publication.latest_release.return_value = BASE
        self.publication.release.command.return_value = HEAD
        self.publication.release.api.return_value = HEAD
        self.run = {"id": 42, "run_attempt": 1, "head_sha": BASE, "head_branch": "main",
                    "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
                    "path": ".github/workflows/lighthouse.yml", "repository": {"full_name": "owner/repo"}}
        self.publication.runs.return_value = [self.run]
        self.job = {"name": "Lighthouse quality", "conclusion": "success", "head_sha": BASE,
                    "run_id": 42, "run_attempt": 1,
                    "steps": [{"name": baseline.COVERAGE_STEP, "conclusion": "success"}]}
        self.publication.api.return_value = {"total_count": 1, "jobs": [self.job]}

    def verify(self, base=BASE, head=HEAD, event=HEAD, ref="refs/heads/main"):
        return baseline.verified_baseline("owner/repo", base, head, event, ref, self.publication)

    def test_verified_release_and_ancestry(self):
        with patch.object(baseline.subprocess, "run") as run:
            self.assertEqual(self.verify(), BASE)
        run.assert_called_once_with(["git", "merge-base", "--is-ancestor", BASE, HEAD], check=True)
        self.publication.runs.assert_called_once_with("owner/repo", "lighthouse.yml", BASE)
        self.publication.api.assert_called_once_with("owner/repo", "actions/runs/42/attempts/1/jobs?per_page=100")

    def test_unverified_or_equal_baseline_falls_back(self):
        for base in ("", "invalid", HEAD, "c" * 40):
            self.assertEqual(self.verify(base=base), "")
        self.publication.runs.assert_not_called()

    def test_stale_or_wrong_checkout_blocks(self):
        with self.assertRaises(RuntimeError):
            self.verify(event=BASE)
        with self.assertRaises(RuntimeError):
            self.verify(ref="refs/heads/feature")
        self.publication.release.command.return_value = BASE
        with self.assertRaises(RuntimeError):
            self.verify()
        self.publication.release.command.return_value = HEAD
        self.publication.release.api.return_value = BASE
        with self.assertRaises(RuntimeError):
            self.verify()

    def test_failed_baseline_checks_or_ancestry_falls_back(self):
        self.publication.runs.return_value = []
        self.assertEqual(self.verify(), "")
        self.publication.runs.return_value = [self.run]
        self.publication.api.return_value = {"total_count": 2, "jobs": []}
        self.assertEqual(self.verify(), "")
        self.publication.api.return_value = {"total_count": 1, "jobs": [self.job | {"conclusion": "failure"}]}
        self.assertEqual(self.verify(), "")
        self.publication.api.return_value = {"total_count": 1, "jobs": [self.job]}
        with patch.object(baseline.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "git")):
            self.assertEqual(self.verify(), "")

    def test_success_without_exact_coverage_marker_is_not_a_baseline(self):
        for overrides in ({"steps": []}, {"steps": [{"name": baseline.COVERAGE_STEP, "conclusion": "skipped"}]},
                          {"head_sha": HEAD}, {"run_attempt": 2}, {"run_id": 99}):
            self.publication.api.return_value = {"total_count": 1, "jobs": [self.job | overrides]}
            self.assertEqual(self.verify(), "")
        self.publication.api.return_value = {"total_count": 1, "jobs": [self.job]}
        for overrides in ({"repository": {"full_name": "foreign/repo"}}, {"path": ".github/workflows/other.yml"}, {"event": "pull_request"}):
            self.publication.runs.return_value = [self.run | overrides]
            self.assertEqual(self.verify(), "")

    def test_paginated_batches_keep_exact_quality_marker_requirement(self):
        batches = [{"id": index, "name": f"Lighthouse batch {index}"} for index in range(100)]
        first = {"total_count": 101, "jobs": batches}
        quality = self.job | {"id": 100}
        for last, expected in [
            (quality, BASE),
            (quality | {"run_attempt": 2}, ""),
            (quality | {"steps": []}, ""),
            (quality | {"id": 0}, ""),
        ]:
            with self.subTest(last=last), patch.object(baseline.subprocess, "run"):
                self.publication.api.side_effect = [first, {"total_count": 101, "jobs": [last]}]
                self.assertEqual(self.verify(), expected)
        self.publication.api.side_effect = [first, {"total_count": 102, "jobs": [quality]}]
        self.assertEqual(self.verify(), "")


if __name__ == "__main__":
    unittest.main()
