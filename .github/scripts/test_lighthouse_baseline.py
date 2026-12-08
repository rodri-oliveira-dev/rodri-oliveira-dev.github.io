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

    def verify(self, base=BASE, head=HEAD, event=HEAD, ref="refs/heads/main"):
        return baseline.verified_baseline("owner/repo", base, head, event, ref, self.publication)

    def test_verified_release_and_ancestry(self):
        with patch.object(baseline.subprocess, "run") as run:
            self.assertEqual(self.verify(), BASE)
        run.assert_called_once_with(["git", "merge-base", "--is-ancestor", BASE, HEAD], check=True)
        self.publication.release.check_runs.assert_called_once_with("owner/repo", BASE)

    def test_unverified_or_equal_baseline_falls_back(self):
        for base in ("", "invalid", HEAD, "c" * 40):
            self.assertEqual(self.verify(base=base), "")
        self.publication.release.check_runs.assert_not_called()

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
        self.publication.release.check_runs.side_effect = RuntimeError("missing evidence")
        self.assertEqual(self.verify(), "")
        self.publication.release.check_runs.side_effect = None
        with patch.object(baseline.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "git")):
            self.assertEqual(self.verify(), "")


if __name__ == "__main__":
    unittest.main()
