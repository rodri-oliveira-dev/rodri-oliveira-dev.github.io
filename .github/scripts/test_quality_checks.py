"""Offline contracts for the candidate ruleset and Actions evidence."""

import json
import unittest
from pathlib import Path
from unittest.mock import Mock

import quality_checks as qc

GITHUB = Path(__file__).resolve().parents[1]
REPO = "owner/repo"
SHA = "a" * 40


def run(workflow, *, event="push", identifier=12, branch="main", conclusion="success", title=None):
    return {"id": identifier, "head_sha": SHA, "head_branch": branch, "status": "completed",
            "conclusion": conclusion, "run_attempt": 2, "event": event, "path": f".github/workflows/{workflow}",
            "display_title": title or f"{qc.VALIDATION_TITLES.get(workflow)} on {branch}",
            "head_repository": {"full_name": REPO}, "repository": {"full_name": REPO}}


def jobs(workflow, candidate, *, main=True):
    items = []
    for name in qc.WORKFLOW_CHECKS[workflow] + qc.VALIDATION_ONLY_JOBS.get(workflow, ()):
        marker = "Record trusted main audit coverage" if main and name == "Lighthouse quality" else qc.PROOF_STEPS.get(name)
        items.append({"id": len(items) + 1, "name": name, "head_sha": SHA, "run_id": candidate["id"],
                      "run_attempt": candidate["run_attempt"], "status": "completed",
                      "conclusion": "success" if name in qc.WORKFLOW_CHECKS[workflow] else "skipped",
                      "steps": [{"name": marker, "conclusion": "success"}] if marker else []})
    return items


def fetch_jobs(*items):
    return Mock(return_value={"total_count": len(items), "jobs": list(items)})


class WorkflowEvidenceTests(unittest.TestCase):
    def test_ruleset_has_exact_twelve_actions_checks_and_preserved_protections(self):
        policy = json.loads((GITHUB / "rulesets/main-required-quality-gates.json").read_bytes())
        self.assertEqual(policy["conditions"]["ref_name"], {"include": ["refs/heads/main"], "exclude": []})
        self.assertEqual(policy["enforcement"], "disabled")
        self.assertEqual(policy["bypass_actors"], [])
        rules = {rule["type"]: rule.get("parameters") for rule in policy["rules"]}
        self.assertEqual(set(rules), {"deletion", "non_fast_forward", "pull_request", "required_status_checks"})
        self.assertTrue(rules["pull_request"]["required_review_thread_resolution"])
        checks = rules["required_status_checks"]
        self.assertTrue(checks["strict_required_status_checks_policy"])
        self.assertEqual(len(checks["required_status_checks"]), 12)
        self.assertEqual({row["context"] for row in checks["required_status_checks"]}, set(qc.REQUIRED_CHECKS))
        self.assertEqual({row["integration_id"] for row in checks["required_status_checks"]}, {qc.GITHUB_ACTIONS_APP_ID})
        for workflow, contexts in qc.WORKFLOW_CHECKS.items():
            yaml = (GITHUB / "workflows" / workflow).read_text(encoding="utf-8")
            for context in contexts:
                self.assertEqual(yaml.splitlines().count(f"    name: {context}"), 1)

    def test_failed_push_cannot_be_replaced_by_manual_validation(self):
        for workflow in set(qc.WORKFLOW_CHECKS) - {"lighthouse.yml"}:
            with self.subTest(workflow=workflow):
                push = run(workflow, conclusion="failure")
                manual = run(workflow, event="workflow_dispatch", identifier=99)
                self.assertEqual(qc.latest_main_validation([manual, push], workflow, REPO, SHA), push)
                with self.assertRaisesRegex(RuntimeError, "Validation not successful"):
                    qc.require_run(Mock(), workflow, push, SHA, main=True)

    def test_workflow_provenance_or_operational_dispatch_is_not_validation(self):
        for workflow, title in qc.VALIDATION_TITLES.items():
            valid = run(workflow, event="workflow_dispatch")
            for change in ({"head_sha": "b" * 40}, {"head_branch": "feature"}, {"head_repository": None},
                           {"path": ".github/workflows/other.yml"}, {"display_title": "production on main"}):
                with self.subTest(workflow=workflow, change=change):
                    self.assertIsNone(qc.latest_main_validation([valid | change], workflow, REPO, SHA))
            items = jobs(workflow, valid)
            qc.require_run(fetch_jobs(*items), workflow, valid, SHA, main=True)
            items[-1]["conclusion"] = "success"
            with self.assertRaisesRegex(RuntimeError, "Unexpected outcome"):
                qc.require_run(fetch_jobs(*items), workflow, valid, SHA, main=True)

    def test_scheduled_or_dispatched_lighthouse_requires_trusted_coverage_marker(self):
        workflow = "lighthouse.yml"
        scheduled = run(workflow, event="schedule")
        self.assertEqual(qc.latest_main_validation([scheduled], workflow, REPO, SHA), scheduled)
        item, = jobs(workflow, scheduled)
        qc.require_run(fetch_jobs(item), workflow, scheduled, SHA, main=True)
        with self.assertRaisesRegex(RuntimeError, "Missing required evidence"):
            qc.require_run(fetch_jobs(item | {"steps": []}), workflow, scheduled, SHA, main=True)

    def test_green_workflow_with_missing_cancelled_or_stale_gate_is_denied(self):
        workflow = "site-validation.yml"
        candidate = run(workflow)
        site, sonar = jobs(workflow, candidate)
        qc.require_run(fetch_jobs(site, sonar), workflow, candidate, SHA, main=True)
        with self.assertRaisesRegex(RuntimeError, "Missing or ambiguous gate"):
            qc.require_run(fetch_jobs(site), workflow, candidate, SHA, main=True)
        for change in ({"run_attempt": 1}, {"head_sha": "b" * 40}, {"conclusion": "cancelled"}, {"conclusion": "skipped"}):
            with self.subTest(change=change), self.assertRaisesRegex(RuntimeError, "Unexpected outcome or attempt"):
                qc.require_run(fetch_jobs(site, sonar | change), workflow, candidate, SHA, main=True)

    def test_pagination_is_complete_and_deduplicated(self):
        first = {"total_count": 101, "jobs": [{"id": number} for number in range(1, 101)]}
        second = {"total_count": 101, "jobs": [{"id": 101}]}
        self.assertEqual(len(qc.inventory(Mock(side_effect=[first, second]), "jobs?event=push", "jobs")), 101)
        for invalid in ({"total_count": 101, "jobs": []}, {"total_count": 101, "jobs": [{"id": 1}]}):
            with self.assertRaisesRegex(RuntimeError, "GitHub jobs inventory"):
                qc.inventory(Mock(side_effect=[first, invalid]), "jobs", "jobs")


if __name__ == "__main__":
    unittest.main()
