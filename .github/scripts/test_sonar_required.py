import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent
from unittest.mock import Mock

SCRIPT = Path(__file__).with_name("sonar-required.py")
SPEC = importlib.util.spec_from_file_location("sonar_required", SCRIPT)
sonar = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sonar)
HEAD = "b" * 40
BASE = "a" * 40
REPO = "owner/repo"
BRANCH = "automation/import-newsletter-article-123"
REPORT = f"projectKey={sonar.PROJECT}\nserverUrl=https://sonarcloud.io\nceTaskId=task-A\n"


class SonarEvidenceTests(unittest.TestCase):
    def test_quality_gate_is_queried_for_the_analysis_from_the_scanner_task(self):
        task = {"id": "task-A", "componentKey": sonar.PROJECT, "type": "REPORT",
                "status": "SUCCESS", "analysisId": "analysis-A", "revision": HEAD}
        api = Mock(side_effect=[{"task": task}, {"projectStatus": {"status": "OK"}}])
        sonar.verify_analysis(REPORT, HEAD, api)
        self.assertEqual(api.call_args_list[0].kwargs, {"id": "task-A"})
        self.assertEqual(api.call_args_list[1].kwargs, {"analysisId": "analysis-A"})
        for change in ({"status": "CANCELED"}, {"analysisId": ""}, {"revision": BASE}, {"id": "other"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sonar.verify_analysis(REPORT, HEAD, Mock(return_value={"task": task | change}))
        for status in ("ERROR", "NONE"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                sonar.verify_analysis(REPORT, HEAD, Mock(side_effect=[{"task": task}, {"projectStatus": {"status": status}}]))
        with self.assertRaises(OSError):
            sonar.verify_analysis(REPORT, HEAD, Mock(side_effect=OSError))

    def test_missing_ambiguous_or_wrong_project_report_is_denied(self):
        for report in ("", REPORT + "ceTaskId=other\n", REPORT.replace(sonar.PROJECT, "other")):
            with self.subTest(report=report), self.assertRaises(ValueError):
                sonar.verify_analysis(report, HEAD, Mock())

    def test_dispatch_matches_open_internal_bot_pr_and_current_main(self):
        head = {"ref": BRANCH, "sha": HEAD, "repo": {"full_name": REPO}}
        base = {"ref": "main", "sha": BASE, "repo": {"full_name": REPO}}
        pr = {"state": "open", "user": {"id": 41898282}, "head": head, "base": base}
        sonar.verify_editorial_pr(pr, REPO, BRANCH, HEAD, BASE)
        for variant in ({"state": "closed"}, {"user": {"id": 1}}, {"head": head | {"repo": None}},
                        {"head": head | {"sha": BASE}}, {"base": base | {"ref": "other"}}):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                sonar.verify_editorial_pr(pr | variant, REPO, BRANCH, HEAD, BASE)

    def test_dispatch_cannot_change_code_workflows_or_file_modes(self):
        original = {"index.html": "100644 blob old"}
        updated = {"index.html": "100644 blob new"}
        self.assertEqual(sonar.editorial_delta(original, updated, {"index.html"}), {"index.html"})
        for tree in (original, {}, {"index.html": "120000 blob symlink"}, updated | {"script.js": "100644 blob code"}):
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                sonar.editorial_delta(original, tree, {"index.html"})

    def test_required_check_accepts_only_positive_evidence_of_this_attempt(self):
        workflow = (SCRIPT.parents[1] / "workflows/site-validation.yml").read_text(encoding="utf-8")
        gate = dedent(workflow.split("  sonar-required:\n", 1)[1].split("        run: |\n", 1)[1])
        git = Path(shutil.which("git"))
        git_bash = git.parents[1] / "bin/bash.exe"
        bash = str(git_bash) if git_bash.is_file() else shutil.which("bash")
        with tempfile.TemporaryDirectory() as folder:
            positive = {"PRODUCT_TESTS_RESULT": "success", "SONAR_RESULT": "success",
                        "QUALITY_GATE": "OK", "ANALYZED_SHA": HEAD, "CANDIDATE_SHA": HEAD,
                        "ANALYSIS_ATTEMPT": "2", "GITHUB_RUN_ATTEMPT": "2",
                        "GITHUB_STEP_SUMMARY": (Path(folder) / "summary").as_posix()}
            cases = ({}, {"PRODUCT_TESTS_RESULT": "failure"}, {"SONAR_RESULT": "skipped"},
                     {"SONAR_RESULT": "cancelled"}, {"QUALITY_GATE": ""}, {"ANALYZED_SHA": BASE},
                     {"ANALYSIS_ATTEMPT": "1"})
            for change in cases:
                with self.subTest(change=change):
                    # Pass fixture values as a child environment, as GitHub Actions does.
                    result = subprocess.run([bash, "-c", gate], env=os.environ | positive | change,
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, int(bool(change)), result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
