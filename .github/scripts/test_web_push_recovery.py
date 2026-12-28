"""Offline evidence and workflow contracts for recovery of an isolated Web Push failure."""
import os
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from web_push_recovery import load, main, plan

routing = load("editorial-routing")
site = load("site-only-release")
editorial = load("editorial-publication")
REPO = "owner/repo"
PUBLISHED = "a" * 40
MAIN = "b" * 40
TAG = "1.2.3"


def at(seconds):
    return f"2026-01-01T00:00:{seconds:02}Z"


def record(name, conclusion="success"):
    return {"name": name, "status": "completed", "conclusion": conclusion}


class Fixture:
    def __init__(self, workflow, no_work=False):
        self.workflow = workflow
        self.original = self.run(42, workflow, PUBLISHED, "failure", at(0))
        self.recovery = self.run(43, routing.WEB_PUSH_RECOVERY, MAIN, "success", at(30))
        first = (*routing.PUBLICATION_JOBS[workflow], *routing.REQUIRED_RELEASE_JOBS[workflow], routing.INDEXNOW_JOB)
        self.original_jobs = {name: record(name) for name in first}
        self.pages = routing.PUBLICATION_JOBS[workflow][0]
        aggregate = routing.RESULT_JOBS[workflow]
        self.original_jobs[aggregate] = record(aggregate, "failure") | {
            "steps": [record(routing.RELEASE_AGGREGATE_STEPS[workflow], "failure")]}
        for name, state in zip(routing.WEB_PUSH_STAGES, ("success", "success", "failure", "skipped", "skipped", "skipped")):
            full_name = routing.WEB_PUSH_PREFIX[workflow] + name
            self.original_jobs[full_name] = record(full_name, state)
        self.original_jobs[routing.INDEXNOW_JOB]["steps"] = [record("Select and notify confirmed publication")]
        if workflow == routing.PROFILES[2]:
            name = "Build and test notifications backend"
            self.original_jobs[name] = record(name, "skipped")
            self.original_jobs["Deploy and verify notifications backend"]["steps"] = [
                record("Deploy immutable package"), record("Smoke test")]
        self.bind(self.original_jobs, self.original, at(10), at(20))
        for i, stage in enumerate(routing.WEB_PUSH_STAGES[:3]):
            self.original_jobs[routing.WEB_PUSH_PREFIX[workflow] + stage].update(
                started_at=at(16 + i), completed_at=at(17 + i))
        self.original_jobs[aggregate].update(started_at=at(21), completed_at=at(22))
        self.deployment = {"id": 91, "sha": PUBLISHED, "ref": "main", "environment": "github-pages",
                           "task": "deploy", "created_at": at(10), "performed_via_github_app": {"slug": "github-actions"}}
        self.status = {"id": 92, "state": "success", "created_at": at(12),
                       "log_url": f"https://github.com/{REPO}/actions/runs/42/job/{self.original_jobs[self.pages]['id']}"}
        self.release = {"id": 93, "tag_name": TAG, "published_at": at(15), "draft": False, "prerelease": False}
        self.deployments = [self.deployment]
        self.statuses = [self.status]
        self.tag_sha = PUBLISHED
        self.recoveries = [self.recovery]
        self.marker = routing.web_push_recovery_marker(self.api, REPO, workflow, self.original,
                                                       self.recovery, TAG, self.original_jobs)
        self.stages = [routing.WEB_PUSH_RECOVERY_PREFIX + name for name in routing.WEB_PUSH_STAGES]
        self.recovery_jobs = {
            name: record(name) for name in (*self.stages, routing.WEB_PUSH_RECOVERY_RESOLVE,
                                            routing.WEB_PUSH_RECOVERY_APPROVE, self.marker)
        }
        for name, proof in zip(self.stages, (
                "Validate mode and exact published SHA", "Fail closed until privacy gates and switches are explicit",
                "Seal build with revision and run identity", "Validate durable no-work proof",
                "Send campaign IDs only", "Verify recovery drained authorized enqueue work")):
            self.recovery_jobs[name]["steps"] = [record(proof)]
        if no_work:
            for name in self.stages[-2:]:
                self.recovery_jobs[name] = record(name, "skipped")
            self.recovery_jobs[self.stages[3]]["steps"].append(record("Record proven absence of recovery enqueue work"))
        for name, proof in ((routing.WEB_PUSH_RECOVERY_RESOLVE, "Prove isolated recovery before approval"),
                            (routing.WEB_PUSH_RECOVERY_APPROVE, "Record approved execution context"),
                            (self.marker, "Verify authorized isolated recovery proof")):
            self.recovery_jobs[name]["steps"] = [record(proof)]
        self.bind(self.recovery_jobs, self.recovery, at(31), at(40))
        self.recovery_jobs[self.marker].update(started_at=at(41), completed_at=at(42))
        self.env = {"GITHUB_REPOSITORY": REPO, "SOURCE_RUN_ID": "42", "PUBLISHED_SHA": PUBLISHED,
                    "PUBLISHED_TAG": TAG, "GITHUB_RUN_ID": "43", "GITHUB_SHA": MAIN, "GITHUB_RUN_ATTEMPT": "1",
                    "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main",
                    "GITHUB_REF_PROTECTED": "true", "MODE": "enqueue"}

    @staticmethod
    def run(identifier, workflow, sha, conclusion, created_at):
        return {"id": identifier, "path": ".github/workflows/" + workflow, "head_sha": sha, "head_branch": "main",
                "event": "workflow_dispatch", "run_attempt": 1, "repository": {"full_name": REPO},
                "status": "completed", "conclusion": conclusion, "created_at": created_at}

    @staticmethod
    def bind(jobs, run, started_at, completed_at):
        for identifier, job in enumerate(jobs.values(), start=1):
            job.update(id=identifier, run_id=run["id"], run_attempt=run["run_attempt"],
                       head_sha=run["head_sha"], started_at=started_at, completed_at=completed_at)

    def api(self, repo, endpoint):
        if endpoint == "git/ref/heads/main":
            return {"object": {"sha": MAIN}}
        assert repo == REPO
        if endpoint == "deployments?environment=github-pages&per_page=100":
            return self.deployments
        if endpoint.startswith("deployments/"):
            return self.statuses if endpoint.startswith("deployments/91/") else [{"state": "pending"}]
        if endpoint == f"releases/tags/{TAG}":
            return self.release
        if endpoint == f"git/ref/tags/{TAG}":
            return {"object": {"type": "commit", "sha": self.tag_sha}}
        if endpoint.startswith(f"actions/workflows/{routing.WEB_PUSH_RECOVERY}/runs?"):
            return {"total_count": len(self.recoveries), "workflow_runs": self.recoveries}
        if endpoint.startswith("actions/workflows/deploy-pages.yml/runs?"):
            return {"total_count": 1, "workflow_runs": [self.original]}
        if endpoint in ("actions/runs/42", "actions/runs/43"):
            return self.original if endpoint.endswith("42") else self.recovery
        if endpoint.startswith(("actions/runs/42/", "actions/runs/43/")):
            jobs = self.original_jobs if endpoint.startswith("actions/runs/42/") else self.recovery_jobs
            return {"total_count": len(jobs), "jobs": list(jobs.values())}
        raise AssertionError(f"Unexpected API request {endpoint}")

    def records(self):
        states = {name: job["conclusion"] for name, job in self.original_jobs.items()}
        return [(self.workflow, self.original, states)]

    def state(self):
        return routing.published_state(self.records(), api=self.api, repo=REPO)


class RecoveryTests(unittest.TestCase):
    def test_all_profiles_accept_enqueue_and_explicit_no_work(self):
        for profile in routing.PROFILES:
            for no_work in (True, False):
                with self.subTest(profile=profile, no_work=no_work):
                    self.assertEqual(Fixture(profile, no_work).state(), ("complete", 42))

    def test_full_baseline_accepts_recovery_and_can_outlive_current_publication(self):
        f = Fixture(routing.PROFILES[2])
        f.deployments.insert(0, f.deployment | {"id": 94, "created_at": at(49), "sha": MAIN})
        f.statuses.insert(0, f.status | {"id": 95, "created_at": at(50), "state": "inactive"})
        with patch.object(site, "read_json", f.api):
            self.assertEqual(site.latest_full_release(REPO), f.original)
        f.deployments[0]["created_at"] = at(33)
        with self.assertRaisesRegex(RuntimeError, "superseded"):
            f.state()

    def test_unproven_recovery_paths_remain_blocked(self):
        profile = routing.PROFILES[1]
        for change in (
            lambda f: f.recoveries.clear(),
            lambda f: f.recovery.update(run_attempt=2),
            lambda f: f.recovery.update(created_at=at(19)),
            lambda f: f.recovery.update(head_sha="c" * 40) or f.bind(f.recovery_jobs, f.recovery, at(30), at(40)),
            lambda f: f.recovery_jobs[routing.WEB_PUSH_RECOVERY_APPROVE].update(conclusion="skipped"),
            lambda f: f.recovery_jobs[f.stages[1]].update(conclusion="skipped"),
            lambda f: f.recovery_jobs[f.stages[-1]].update(conclusion="failure"),
            lambda f: f.recovery_jobs[f.stages[-1]]["steps"].clear(),
            lambda f: f.recovery_jobs[f.marker]["steps"].clear(),
            lambda f: f.recovery_jobs.update({"unknown": f.recovery_jobs[f.stages[0]] | {"name": "unknown", "id": 99}}),
            lambda f: f.recovery_jobs[f.marker].update(name=f.marker.replace("run 42", "run 41")),
        ):
            f = Fixture(profile)
            change(f)
            self.assertEqual(f.state(), ("manual-recovery", 42))

    def test_no_work_requires_a_successful_explicit_proof_step(self):
        f = Fixture(routing.PROFILES[0], no_work=True)
        f.recovery_jobs[f.stages[3]]["steps"].pop()
        self.assertEqual(f.state(), ("manual-recovery", 42))

    def test_durable_metadata_must_match_release_and_exact_pages_job(self):
        f = Fixture(routing.PROFILES[2])
        f.release["id"] += 1
        self.assertEqual(f.state(), ("manual-recovery", 42))
        f.tag_sha = MAIN
        with self.assertRaisesRegex(RuntimeError, "tag"):
            f.state()
        f.tag_sha = PUBLISHED
        f.status["log_url"] += "1"
        with self.assertRaisesRegex(RuntimeError, "exact original job"):
            f.state()

    def test_rejects_missing_mixed_and_ambiguous_original_gates(self):
        f = Fixture(routing.PROFILES[2])
        _, run, states = f.records()[0]
        for name in (*routing.PUBLICATION_JOBS[f.workflow], *routing.REQUIRED_RELEASE_JOBS[f.workflow],
                     routing.INDEXNOW_JOB, routing.RESULT_JOBS[f.workflow]):
            self.assertFalse(routing.web_push_only_failure(f.workflow, run, states | {name: "cancelled"}), name)
        self.assertTrue(routing.web_push_only_failure(f.workflow, run | {"run_attempt": 2}, states))
        self.assertFalse(routing.web_push_only_failure(f.workflow, run, states | {"unknown": "success"}))
        self.assertFalse(routing.web_push_only_failure(f.workflow, run, states | {routing.FULL_MIGRATION_JOBS[0]: "success"}))
        self.assertTrue(routing.web_push_only_failure(f.workflow, run, states | dict.fromkeys(routing.FULL_MIGRATION_JOBS, "success")))
        f.original_jobs[routing.INDEXNOW_JOB]["steps"][0]["conclusion"] = "skipped"
        with self.assertRaisesRegex(RuntimeError, "IndexNow"):
            f.state()

    def test_scoped_preflight_binds_published_revision_to_protected_workflow_revision(self):
        f = Fixture(routing.PROFILES[0])
        with patch("web_push_recovery.subprocess.check_output", return_value=MAIN), patch(
                "web_push_recovery.subprocess.run") as git:
            self.assertEqual(plan(routing, f.api, f.env)[0], f.marker)
        git.assert_called_once_with(["git", "merge-base", "--is-ancestor", PUBLISHED, MAIN], check=True)
        for override in ({"MODE": "dry-run"}, {"PUBLISHED_TAG": ""}, {"GITHUB_REF_PROTECTED": "false"},
                         {"SOURCE_RUN_ID": "0"}):
            with self.assertRaisesRegex(RuntimeError, "protected main"):
                plan(routing, f.api, f.env | override)
        with self.assertRaisesRegex(RuntimeError, "fresh workflow dispatch"):
            plan(routing, f.api, f.env | {"GITHUB_RUN_ATTEMPT": "2"})

    def test_final_receipt_survives_main_advancement_only_for_the_same_publication(self):
        f = Fixture(routing.PROFILES[0])

        def advanced_main(repo, endpoint):
            if endpoint == "git/ref/heads/main":
                return {"object": {"sha": "c" * 40}}
            return f.api(repo, endpoint)

        with patch("web_push_recovery.subprocess.check_output", return_value=MAIN), patch("web_push_recovery.subprocess.run"):
            with self.assertRaisesRegex(RuntimeError, "main advanced"):
                plan(routing, advanced_main, f.env)
            self.assertEqual(plan(routing, advanced_main, f.env, require_current_main=False)[0], f.marker)
            f.deployments.insert(0, f.deployment | {"id": 94, "sha": "c" * 40})
            with self.assertRaisesRegex(RuntimeError, "superseded"):
                plan(routing, advanced_main, f.env, require_current_main=False)

    def test_release_with_rerun_of_failed_web_push_stage_uses_original_publication(self):
        f = Fixture(routing.PROFILES[2])
        f.original["run_attempt"] = 2
        second = deepcopy(f.original_jobs)
        for job in second.values():
            job.update(id=job["id"] + 100, run_attempt=2)
        failed = routing.WEB_PUSH_PREFIX[f.workflow] + routing.WEB_PUSH_STAGES[2]
        second[failed].update(started_at=at(24), completed_at=at(25))
        second[routing.RESULT_JOBS[f.workflow]].update(started_at=at(26), completed_at=at(27))

        def api(repo, endpoint):
            if endpoint == "actions/runs/42/attempts/1":
                return f.original | {"run_attempt": 1, "run_started_at": at(1)}
            if endpoint == "actions/runs/42/attempts/2":
                return f.original | {"run_started_at": at(23)}
            if endpoint == "actions/runs/42/attempts/2/jobs?per_page=100":
                return {"total_count": len(second), "jobs": list(second.values())}
            return f.api(repo, endpoint)

        with patch("web_push_recovery.subprocess.check_output", return_value=MAIN), patch("web_push_recovery.subprocess.run"):
            marker, _, _ = plan(routing, api, f.env)
            self.assertIn("Web Push recovery v2 for run 42", marker)
            f.recovery_jobs[marker] = f.recovery_jobs.pop(f.marker) | {"name": marker}
            self.assertTrue(routing.web_push_recovered(api, REPO, f.workflow, f.original))
            second[f.pages]["started_at"] = at(23)
            with self.assertRaisesRegex(RuntimeError, "outside the failed stage"):
                plan(routing, api, f.env)

    def incident_history(self):
        # Sanitized shape of the two Full 1.20.0 attempts. Actions gives
        # carried jobs new IDs and regenerates timestamps on skipped jobs.
        f = Fixture(routing.PROFILES[2])
        f.original["run_attempt"] = 2
        evidence, privacy, build, *_ = [routing.WEB_PUSH_PREFIX[f.workflow] + stage
                                        for stage in routing.WEB_PUSH_STAGES]
        first = f.original_jobs
        first[evidence].update(conclusion="failure", steps=[record("Exact publication bytes", "failure")])
        for name in (privacy, build, *routing.FULL_MIGRATION_JOBS):
            first[name] = first.get(name, first[privacy] | {"name": name, "id": 100 + len(first)})
            first[name].update(conclusion="skipped", steps=[], started_at=at(20), completed_at=at(19))
        second = deepcopy(first)
        for job in second.values():
            job.update(id=job["id"] + 200, run_attempt=2)
            if job["conclusion"] == "skipped":
                job.update(started_at=at(27), completed_at=at(26))
        second[evidence].update(conclusion="success", steps=[record("Exact publication bytes")],
                                started_at=at(24), completed_at=at(25))
        second[privacy].update(conclusion="failure", steps=[record("Fresh dispatch required", "failure")],
                               started_at=at(25), completed_at=at(26))
        second[routing.RESULT_JOBS[f.workflow]].update(started_at=at(27), completed_at=at(28))
        attempts = {1: first, 2: second}

        def api(repo, endpoint):
            prefix = "actions/runs/42/attempts/"
            if endpoint.startswith(prefix):
                attempt = int(endpoint.removeprefix(prefix).split("/")[0])
                rows = attempts[attempt]
                if not endpoint.endswith("jobs?per_page=100"):
                    return f.original | {"run_attempt": attempt, "run_started_at": at(1 if attempt == 1 else 23)}
                return {"total_count": len(rows), "jobs": list(rows.values())}
            return f.api(repo, endpoint)

        return f, attempts, api, evidence, privacy

    def test_full_1200_progression_proves_original_publication_and_no_duplicate_recovery(self):
        f, attempts, api, _, _ = self.incident_history()
        preserved, failed_at = routing.original_web_push_evidence(api, REPO, f.workflow, f.original)
        self.assertIs(preserved[f.pages], attempts[1][f.pages])
        self.assertEqual(failed_at, routing.recovery_time(at(28)))
        with patch("web_push_recovery.subprocess.check_output", return_value=MAIN), patch("web_push_recovery.subprocess.run"):
            marker, _, _ = plan(routing, api, f.env)
        self.assertIn("Web Push recovery v2 for run 42", marker)
        self.assertFalse(routing.web_push_recovered(api, REPO, f.workflow, f.original))
        f.recovery_jobs[marker] = f.recovery_jobs.pop(f.marker) | {"name": marker}
        self.assertTrue(routing.web_push_recovered(api, REPO, f.workflow, f.original))
        with (patch("web_push_recovery.sys.argv", ["web_push_recovery.py", "plan"]),
              patch.dict(os.environ, f.env, clear=True),
              patch("web_push_recovery.load", side_effect=[routing, type("Publication", (), {"api": staticmethod(api)})]),
              patch("web_push_recovery.subprocess.check_output", return_value=MAIN),
              patch("web_push_recovery.subprocess.run")):
            with self.assertRaisesRegex(RuntimeError, "already has a successful Web Push recovery"):
                main()

    def test_historical_receipt_digests_keep_the_same_identity(self):
        f = Fixture(routing.PROFILES[2])
        self.assertTrue(f.marker.endswith("282bb79a285e142ca1f4a6ace4da372b66c4415bb7d4ead4dde214cfb8f18ae8"))
        f, attempts, api, _, _ = self.incident_history()
        marker = routing.web_push_recovery_marker(api, REPO, f.workflow, f.original, f.recovery, TAG, attempts[1])
        self.assertTrue(marker.endswith("53c385c80e1212430a341fa06a0d90a0c55033b839ee196f8231507533bfe272"))

    def test_incident_history_rejects_invalid_progression_and_unrelated_changes(self):
        for mutation in (
            lambda f, attempts, e, p: attempts[2][e].update(started_at=at(22)),
            lambda f, attempts, e, p: attempts[2][p].update(started_at=at(24)),
            lambda f, attempts, e, p: attempts[2][p].update(id=attempts[1][p]["id"]),
            lambda f, attempts, e, p: attempts[2][f.pages].update(completed_at=at(19)),
            lambda f, attempts, e, p: attempts[2][routing.INDEXNOW_JOB]["steps"].clear(),
            lambda f, attempts, e, p: attempts[2].pop(p),
            lambda f, attempts, e, p: [attempts[2].pop(name) for name in routing.FULL_MIGRATION_JOBS],
            lambda f, attempts, e, p: attempts[1][routing.INDEXNOW_JOB]["steps"].clear(),
            lambda f, attempts, e, p: (attempts[1][e].update(conclusion="success"),
                                      attempts[1][p].update(conclusion="success", started_at=at(17), completed_at=at(18)),
                                      attempts[1][routing.WEB_PUSH_PREFIX[f.workflow] + routing.WEB_PUSH_STAGES[2]]
                                      .update(conclusion="failure", started_at=at(18), completed_at=at(19))),
        ):
            with self.subTest(mutation=mutation):
                f, attempts, api, evidence, privacy = self.incident_history()
                mutation(f, attempts, evidence, privacy)
                with self.assertRaisesRegex(RuntimeError, "Ambiguous release|IndexNow"):
                    routing.original_web_push_evidence(api, REPO, f.workflow, f.original)

    def test_routing_after_recovery_uses_normal_diff_and_gates(self):
        f = Fixture(routing.PROFILES[2])
        path = "assets/data/newsletter-articles.json"
        with patch.dict(os.environ, {"EVENT_NAME": "schedule"}), patch.object(
                editorial, "exact_main", return_value=True), patch.object(
                editorial.routing, "active_release", return_value=None), patch.object(
                editorial, "api", f.api), patch.object(editorial, "published_base", return_value=PUBLISHED), patch.object(
                editorial.routing, "history", side_effect=lambda api, repo, sha: f.records() if sha == PUBLISHED else []), patch.object(
                editorial, "changed_paths", return_value=set()) as paths, patch.object(
                editorial.eligibility, "classify") as classify, patch.object(
                editorial, "merged_editorial_pr", return_value=7), patch.object(
                editorial.release, "tags_at", return_value=[]), patch.object(editorial, "summary"), patch.object(
                editorial, "prior_dispatch_state", return_value="clear"):
            self.assertIsNone(editorial.assess(REPO, MAIN, "", wait=False))
            classify.assert_not_called()
            paths.return_value = {path, ".github/workflows/deploy-site.yml"}
            classify.return_value = {"classification": "full"}
            self.assertIsNone(editorial.assess(REPO, MAIN, "", wait=False))
            paths.return_value = {path}
            classify.return_value = {"head": MAIN, "published_sha": PUBLISHED,
                                     "classification": "editorial", "paths": [path]}
            with patch.object(editorial, "await_validations", return_value=True) as validations, patch.object(
                    editorial.deploy, "check_gates") as checks:
                self.assertEqual(editorial.assess(REPO, MAIN, "", wait=True)["classification"], "editorial")
                validations.assert_called_once_with(REPO, MAIN, PUBLISHED)
                checks.assert_called_once()

    def test_workflow_keeps_proof_read_only_and_auth_segregated(self):
        workflows = Path(__file__).parents[1] / "workflows"
        recovery = (workflows / routing.WEB_PUSH_RECOVERY).read_text(encoding="utf-8")
        caller, final = recovery.split("\n  recovery_proof:\n")
        self.assertIn("production-release-{0}", caller)
        self.assertIn("environment: release-dev", caller)
        self.assertIn("prove_recovery:", caller)
        self.assertIn("needs: [resolve, release_approval, reconcile]", final)
        self.assertIn("inputs.mode == 'enqueue'", final)
        self.assertIn("needs.reconcile.result == 'success'", final)
        for value in ("workflow_run:", "actions/deploy-pages@", "terraform ", "azure/login@", "contents: write"):
            self.assertNotIn(value, recovery)
        self.assertNotIn("id-token:", final)
        worker = (workflows / "web-push-post-release.yml").read_text(encoding="utf-8")
        self.assertIn("web_push_recovery.py before-cloud", worker)
        self.assertIn("web_push_recovery.py verify", final)
        self.assertIn("inputs.prove_recovery && steps.no_work.outputs.no_work == 'true'", worker)
        self.assertLess(worker.index("Complete durable state"), worker.index("Verify recovery drained authorized enqueue work"))
        self.assertIn('verify-drained "$RUNNER_TEMP/complete-evidence.json" "$RUNNER_TEMP/complete-summary.json"', worker)


if __name__ == "__main__":
    unittest.main()
