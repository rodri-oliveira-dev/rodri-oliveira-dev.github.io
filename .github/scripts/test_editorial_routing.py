"""Offline decision, concurrency, dispatch and reconciliation regression tests."""
import importlib.util
import json
import os
import subprocess
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("publication", Path(__file__).with_name("editorial-publication.py"))
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
routing = publication.routing
REPO = "owner/repo"
HEAD, BASE, NEW = (c * 40 for c in "abc")
ENV = {"EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ID": "500", "GITHUB_REF": "refs/heads/main",
       "GITHUB_REF_PROTECTED": "true", "GITHUB_SHA": HEAD}
EDITORIAL = routing.PROFILES[0]
SITE = routing.PROFILES[1]
FULL = routing.PROFILES[2]


def row(workflow=EDITORIAL, run_id=10, head=HEAD, status="completed", conclusion="success"):
    return {"id": run_id, "head_sha": head, "head_branch": "main", "path": ".github/workflows/" + workflow,
            "event": "workflow_dispatch", "repository": {"full_name": REPO}, "status": status,
            "conclusion": conclusion, "run_attempt": 1}


def payload(rows):
    return {"total_count": len(rows), "workflow_runs": rows}


def job_payload(run, jobs):
    return {"total_count": len(jobs), "jobs": [{"name": name, "conclusion": conclusion,
            "head_sha": run["head_sha"], "run_id": run["id"], "run_attempt": run["run_attempt"]}
            for name, conclusion in jobs.items()]}


def published_jobs(workflow):
    return {name: "success" for name in (*routing.PUBLICATION_JOBS[workflow], routing.RESULT_JOBS[workflow])}


class RoutingTests(unittest.TestCase):
    def test_route_and_language_matrix(self):
        for paths, mode in (({"assets/data/devto-articles.json"}, "dry-run"),
                            ({"assets/data/hashnode-articles.json"}, "dry-run"),
                            ({"assets/data/devto-articles.json", "assets/data/hashnode-articles.json"}, "dry-run"),
                            ({"assets/data/newsletter-articles.json"}, "enqueue"),
                            ({"assets/data/newsletter-articles.json", "assets/data/hashnode-articles.json"}, "enqueue")):
            self.assertEqual(routing.mode_for(paths), mode)
            self.assertEqual(routing.decision("editorial", paths, True)[0], EDITORIAL)
            self.assertEqual(routing.decision("editorial", paths, False)[0], SITE)
        self.assertEqual(routing.decision("site", {"assets/css/site.css"}, True)[0], SITE)
        for mode in ("full", "blocked", None):
            self.assertIsNone(routing.decision(mode, set(), True)[0])

    def test_active_run_of_each_profile_for_different_sha_blocks(self):
        for workflow in routing.PROFILES:
            with self.subTest(workflow=workflow):
                def api(repo, endpoint):
                    if workflow in endpoint and "status=waiting" in endpoint:
                        return payload([row(workflow, head=NEW, status="waiting", conclusion=None)])
                    return payload([])
                self.assertIn(workflow, routing.active_release(api, REPO))
        self.assertIsNone(routing.active_release(lambda *_: payload([]), REPO))

    def test_inventory_rejects_truncation_foreign_identity_and_duplicate(self):
        for value in ({"total_count": 101, "workflow_runs": [row()]},
                      payload([row() | {"head_branch": "feature"}]), payload([row(), row()])):
            with self.assertRaises(RuntimeError):
                routing.run_rows(lambda *_: value, REPO, EDITORIAL, "event=workflow_dispatch")

    def test_exact_attempt_and_ci_only_filter(self):
        full = row(FULL)
        jobs = {"Validate release candidate": "skipped", "Verify complete release": "skipped",
                "Build and test notifications backend": "success", "Generate PDF and build static site": "success"}
        def api(repo, endpoint):
            if "attempts/1/jobs" in endpoint:
                return job_payload(full, jobs)
            return payload([full] if FULL in endpoint else [])
        self.assertEqual(routing.history(api, REPO, HEAD), [])
        jobs["Validate release candidate"] = "success"
        self.assertEqual(routing.history(api, REPO, HEAD)[0][0], FULL)
        data = job_payload(full, jobs)
        data["jobs"][0]["run_attempt"] = 2
        with self.assertRaisesRegex(RuntimeError, "job identity"):
            routing.jobs_for(lambda *_: data, REPO, full)

    def test_published_post_failure_and_recovery_without_redeploy(self):
        jobs = published_jobs(EDITORIAL) | {routing.RESULT_JOBS[EDITORIAL]: "failure"}
        original = (EDITORIAL, row(conclusion="failure"), jobs)
        rejected = (EDITORIAL, row(run_id=11, conclusion="failure"), {"Validate editorial release candidate": "failure"})
        self.assertEqual(routing.published_state([rejected, original]), ("recover-editorial", 10))
        recovered = (EDITORIAL, row(run_id=12), {name: "skipped" for name in routing.PUBLICATION_JOBS[EDITORIAL]}
                     | {routing.RESULT_JOBS[EDITORIAL]: "success", "Verify durable editorial release before post-processing": "success"})
        self.assertEqual(routing.published_state([recovered, rejected, original]), ("complete", 12))
        scoped = recovered[2].copy()
        del scoped["Verify durable editorial release before post-processing"]
        scoped.update({"Authorize editorial release": "success",
                       "Restore PDFs and assemble editorial Pages artifact": "skipped",
                       routing.editorial_recovery_guard(10): "success"})
        self.assertEqual(routing.published_state([(EDITORIAL, recovered[1], scoped), original]), ("complete", 12))
        scoped[routing.editorial_recovery_guard(10)] = "failure"
        self.assertEqual(routing.published_state([(EDITORIAL, recovered[1], scoped), original]), ("recover-editorial", 10))
        self.assertEqual(routing.published_state([rejected]), ("unknown", None))
        self.assertEqual(routing.published_state([(SITE, row(SITE, conclusion="failure"), published_jobs(SITE))]), ("manual-recovery", 10))

    def test_dispatch_is_one_post_with_exact_sha_patch_and_receipt(self):
        execute = Mock(return_value='{"workflow_run_id": 42}')
        self.assertEqual(routing.dispatch(REPO, EDITORIAL, HEAD, "dry-run", execute=execute), 42)
        execute.assert_called_once()
        args, kwargs = execute.call_args
        self.assertIn(f"repos/{REPO}/actions/workflows/{EDITORIAL}/dispatches", args[0])
        self.assertIn("X-GitHub-Api-Version: 2026-03-10", args[0])
        self.assertEqual(json.loads(kwargs["input"]), {"ref": "main", "inputs": {"expected_sha": HEAD,
                         "bump": "patch", "web_push_mode": "dry-run"}})
        self.assertEqual(routing.dispatch(REPO, EDITORIAL, HEAD, "enqueue", 10, execute=execute), 42)
        self.assertEqual(json.loads(execute.call_args.kwargs["input"])["inputs"]["recovery_run_id"], "10")
        for workflow, recovery in ((FULL, None), (SITE, 10)):
            with self.assertRaises(RuntimeError):
                routing.dispatch(REPO, workflow, HEAD, "enqueue", recovery, execute=execute)
        self.assertEqual(execute.call_count, 2)

    def test_uncertain_dispatch_never_retries_post(self):
        for execute in (Mock(return_value='{}'), Mock(side_effect=subprocess.TimeoutExpired("gh", 45))):
            with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                routing.dispatch(REPO, EDITORIAL, HEAD, "dry-run", execute=execute)
            execute.assert_called_once()


class GuardTests(unittest.TestCase):
    def test_exact_main_requires_event_sha_remote_and_protected_ref(self):
        with patch.dict(os.environ, ENV, clear=True), patch.object(publication.release, "command", return_value=HEAD), patch.object(publication.release, "api", return_value=HEAD) as api:
            self.assertTrue(publication.exact_main(REPO, HEAD))
            api.return_value = NEW
            self.assertFalse(publication.exact_main(REPO, HEAD))
            api.return_value = HEAD
            os.environ["GITHUB_REF_PROTECTED"] = "false"
            self.assertFalse(publication.exact_main(REPO, HEAD))

    def test_published_base_must_be_latest_settled_and_tagged(self):
        module = publication.site_only.publication
        with patch.object(module, "resolve_publication", return_value=({"id": 10, "sha": BASE}, {"state": "success"}, {})), patch.object(module, "api", return_value=[{"id": 10}]) as api, patch.object(publication, "latest_release", return_value=BASE) as latest:
            self.assertEqual(publication.published_base(REPO), BASE)
            api.return_value = [{"id": 11}, {"id": 10}]
            with self.assertRaisesRegex(RuntimeError, "baseline unsettled"):
                publication.published_base(REPO)
            api.return_value = [{"id": 10}]
            latest.return_value = HEAD
            with self.assertRaisesRegex(RuntimeError, "baseline unsettled"):
                publication.published_base(REPO)

    def test_newer_pre_pages_environment_failure_preserves_published_baseline(self):
        module = publication.site_only.publication
        failed = dict(id=11, sha=HEAD, ref="main", task="deploy", environment="github-pages",
                      performed_via_github_app={"slug": "github-actions"})
        previous = {"id": 10, "sha": BASE}
        url = f"https://github.com/{REPO}/actions/runs/42/job/5"
        status = {"state": "failure", "log_url": url}
        run = row(run_id=42, conclusion="failure")
        jobs = {name: {"conclusion": "skipped"} for name in routing.PUBLICATION_JOBS[EDITORIAL]}
        pages = routing.PUBLICATION_JOBS[EDITORIAL][0]
        jobs[pages] = {"id": 5, "status": "completed", "conclusion": "failure", "steps": [
            {"name": "Recheck", "number": 2, "conclusion": "failure"},
            {"name": "Run actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346", "number": 3, "conclusion": "skipped"}]}
        # Both routing and baseline use the same exact job proof.
        with patch.object(module, "resolve_publication", return_value=(previous, {"state": "success"}, {})), \
                patch.object(publication, "latest_release", return_value=BASE), \
                patch.object(routing, "jobs_for", return_value=jobs), \
                patch.object(module, "api") as api:
            api.side_effect = [[failed, previous], [status], run]
            self.assertEqual(publication.published_base(REPO), BASE)
            for statuses in ([status, {"state": "success"}], [{"state": "pending"}], [status | {"log_url": ""}]):
                api.side_effect = [[failed, previous], statuses]
                with self.assertRaisesRegex(RuntimeError, "baseline unsettled"):
                    publication.published_base(REPO)
            jobs[pages]["steps"][-1]["conclusion"] = "failure"
            api.side_effect = [[failed, previous], [status], run]
            with self.assertRaisesRegex(RuntimeError, "baseline unsettled"):
                publication.published_base(REPO)
            jobs[pages]["steps"][-1]["conclusion"] = "skipped"
            jobs[pages]["id"] = 6
            api.side_effect = [[failed, previous], [status], run]
            with self.assertRaisesRegex(RuntimeError, "baseline unsettled"):
                publication.published_base(REPO)

    def dispatch_state(self, jobs, *, records=(), attempt=1):
        previous = row("editorial-publication.yml", run_id=499, conclusion="failure") | {"run_attempt": attempt}
        with patch.dict(os.environ, ENV, clear=True), patch.object(
                publication, "api", return_value=payload([previous])), patch.object(
                routing, "jobs_for", return_value={"Request release profile": jobs}):
            return publication.prior_dispatch_state(REPO, HEAD, records)

    def test_failed_before_dispatch_requires_explicit_retry(self):
        for outcome in ("failure", "cancelled", "timed_out"):
            job = {"conclusion": outcome, "steps": [
                {"name": "Recheck classification and dispatch once", "conclusion": "skipped"},
                {"name": "Record accepted release request", "conclusion": "skipped"}]}
            self.assertEqual(self.dispatch_state(job), "retry")
            self.assertEqual(self.dispatch_state(job, attempt=2), "uncertain")
            job["steps"][0]["conclusion"] = "failure"
            self.assertEqual(self.dispatch_state(job), "uncertain")
        self.assertEqual(self.dispatch_state({"conclusion": "failure", "steps": []}), "uncertain")

    def test_uncertain_request_detected_even_after_skipped_reconciliation(self):
        previous = row("editorial-publication.yml", run_id=499, conclusion="failure")
        skipped = row("editorial-publication.yml", run_id=500, conclusion="success")
        relay = row("editorial-publication.yml", run_id=501) | {"event": "pull_request"}
        with patch.dict(os.environ, ENV | {"GITHUB_RUN_ID": "502"}, clear=True), patch.object(
                publication, "api", return_value=payload([relay, skipped, previous])), patch.object(
                routing, "jobs_for", side_effect=[{"Request release profile": {"conclusion": "skipped"}},
                    {"Request release profile": {"conclusion": "failure"}}]) as jobs:
            self.assertEqual(publication.prior_dispatch_state(REPO, HEAD, []), "uncertain")
            self.assertEqual(jobs.call_count, 2)
        noop = {"conclusion": "success", "steps": [
            {"name": "Recheck classification and dispatch once", "conclusion": "success"},
            {"name": "Record accepted release request", "conclusion": "skipped"}]}
        self.assertEqual(self.dispatch_state(noop), "clear")

    def test_accepted_receipt_requires_exact_release_run_not_older_failure(self):
        job = {"id": 42, "conclusion": "success", "steps": [
            {"name": "Recheck classification and dispatch once", "conclusion": "success"},
            {"name": "Record accepted release request", "conclusion": "success"}]}
        records = [(EDITORIAL, row(run_id=10, conclusion="failure"), {})]
        line = f"2026-12-01T12:00:00.0000000Z Requested {EDITORIAL} run 10 for {HEAD}; release-dev approval remains mandatory"
        with patch.object(publication.release, "api", return_value=line) as logs:
            self.assertEqual(self.dispatch_state(job, records=records), "retry")
            logs.assert_called_once_with(REPO, "actions/jobs/42/logs")
            self.assertEqual(self.dispatch_state(job), "uncertain")
            for invalid in (line.replace("run 10", "run 11"), line.replace(EDITORIAL, SITE),
                            line.replace(HEAD, NEW), line + "\n" + line, ""):
                logs.return_value = invalid
                self.assertEqual(self.dispatch_state(job, records=records), "uncertain")
            logs.side_effect = subprocess.CalledProcessError(1, "gh")
            self.assertEqual(self.dispatch_state(job, records=records), "uncertain")
        job["steps"][0]["conclusion"] = "failure"
        self.assertEqual(self.dispatch_state(job, records=records), "uncertain")
        self.assertEqual(self.dispatch_state({"conclusion": "success", "steps": []}), "uncertain")

    def test_concurrent_cancelled_first_attempt_without_jobs_is_clear(self):
        current = row("editorial-publication.yml", run_id=500, status="in_progress", conclusion=None)
        cancelled = row("editorial-publication.yml", run_id=501, conclusion="cancelled")
        endpoint = "actions/runs/501/attempts/1/jobs?per_page=100"
        with patch.dict(os.environ, ENV, clear=True), patch.object(
                publication, "api", side_effect=[payload([cancelled, current]), job_payload(cancelled, {})]) as api, patch.object(
                publication, "summary") as summary:
            self.assertEqual(publication.prior_dispatch_state(REPO, HEAD, []), "clear")
            self.assertEqual(api.call_count, 2)
            api.assert_called_with(REPO, endpoint)
            summary.assert_called_once_with("Ignoring cancelled reconciliation run 501: first attempt has zero jobs")

    def test_empty_inventory_is_safe_only_for_first_cancelled_attempt(self):
        previous = row("editorial-publication.yml", run_id=499, conclusion="cancelled")
        for run in (previous | {"run_attempt": 2}, previous | {"conclusion": "failure"},
                    previous | {"conclusion": "success"}, previous | {"conclusion": "timed_out"}):
            with self.subTest(run=run), patch.dict(os.environ, ENV, clear=True), patch.object(
                    publication, "api", side_effect=[payload([run]), job_payload(run, {})]):
                self.assertEqual(publication.prior_dispatch_state(REPO, HEAD, []), "uncertain")

    def test_cancelled_with_any_jobs_without_dispatch_proof_is_uncertain(self):
        previous = row("editorial-publication.yml", run_id=499, conclusion="cancelled")
        for jobs in ({"Prove scope and validate main": "cancelled"},
                     {"Request release profile": "cancelled"},
                     {"Request release profile": "failure"}):
            with self.subTest(jobs=jobs), patch.dict(os.environ, ENV, clear=True), patch.object(
                    publication, "api", side_effect=[payload([previous]), job_payload(previous, jobs)]):
                self.assertEqual(publication.prior_dispatch_state(REPO, HEAD, []), "uncertain")

    def test_cancelled_zero_jobs_requires_complete_exact_api_evidence(self):
        previous = row("editorial-publication.yml", run_id=499, conclusion="cancelled")
        for invalid in ({"total_count": 1, "jobs": []},
                        job_payload(previous | {"head_sha": NEW}, {"Request release profile": "skipped"}),
                        subprocess.CalledProcessError(1, "gh")):
            with self.subTest(invalid=invalid), patch.dict(os.environ, ENV, clear=True), patch.object(
                    publication, "api", side_effect=[payload([previous]), invalid]):
                with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                    publication.prior_dispatch_state(REPO, HEAD, [])

    def test_safe_cancelled_run_cannot_clear_older_uncertain_or_retry_required_run(self):
        older = row("editorial-publication.yml", run_id=498, conclusion="failure")
        cancelled = row("editorial-publication.yml", run_id=499, conclusion="cancelled")
        for outcome, expected in (("failure", "uncertain"), ("skipped", "retry")):
            jobs = job_payload(older, {"Request release profile": "failure"})
            jobs["jobs"][0]["steps"] = [{"name": "Recheck classification and dispatch once", "conclusion": outcome},
                                        {"name": "Record accepted release request", "conclusion": "skipped"}]
            with self.subTest(outcome=outcome), patch.dict(os.environ, ENV, clear=True), patch.object(
                    publication, "api", side_effect=[payload([cancelled, older]), job_payload(cancelled, {}), jobs]):
                self.assertEqual(publication.prior_dispatch_state(REPO, HEAD, []), expected)

    def test_ambiguous_inventory_cannot_be_used_for_retry(self):
        with patch.dict(os.environ, ENV, clear=True), patch.object(publication, "api", return_value={"total_count": 2, "workflow_runs": []}):
            with self.assertRaisesRegex(RuntimeError, "Incomplete reconciliation history"):
                publication.prior_dispatch_state(REPO, HEAD, [])


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, ENV, clear=True))
        self.paths = {"assets/data/devto-articles.json", "en/index.html", "sw.js"}
        self.proof = {"classification": "editorial", "head": HEAD, "published_sha": BASE, "paths": sorted(self.paths)}
        self.tags = stack.enter_context(patch.object(publication.release, "tags_at", return_value=[]))
        self.main = stack.enter_context(patch.object(publication, "exact_main", return_value=True))
        self.active = stack.enter_context(patch.object(routing, "active_release", return_value=None))
        self.base = stack.enter_context(patch.object(publication, "published_base", return_value=BASE))
        self.history = stack.enter_context(patch.object(routing, "history", return_value=[]))
        self.published = stack.enter_context(patch.object(routing, "published_state", return_value=("complete", 9)))
        self.diff = stack.enter_context(patch.object(publication, "changed_paths", return_value=self.paths))
        self.classify = stack.enter_context(patch.object(publication.eligibility, "classify", return_value=self.proof))
        self.pr = stack.enter_context(patch.object(publication, "merged_editorial_pr", return_value=31))
        self.real_prior_dispatch_state = publication.prior_dispatch_state
        self.uncertain = stack.enter_context(patch.object(publication, "prior_dispatch_state", return_value="clear"))
        self.wait = stack.enter_context(patch.object(publication, "await_validations"))
        self.gates = stack.enter_context(patch.object(publication.deploy, "check_gates"))
        self.recover = stack.enter_context(patch.object(publication.deploy, "recovery"))
        self.dispatch = stack.enter_context(patch.object(routing, "dispatch", return_value=42))
        self.summary = stack.enter_context(patch.object(publication, "summary"))

    def assess(self, retry="", wait=True):
        return publication.assess(REPO, HEAD, retry, wait=wait)

    def test_valid_editorial_cache_hit_or_miss_dispatches_once(self):
        plan = self.assess()
        self.wait.assert_called_once_with(REPO, HEAD, BASE)
        self.gates.assert_called_once()
        for valid, workflow in ((True, EDITORIAL), (False, SITE)):
            self.dispatch.reset_mock()
            publication.request_release(REPO, plan, valid, "")
            self.dispatch.assert_called_once_with(REPO, workflow, HEAD, "dry-run", None)

    def test_cancelled_concurrent_reconciliation_allows_normal_single_dispatch(self):
        # Use the real history guard inside assess and request_release; only
        # GitHub API responses and the final dispatch are simulated.
        current = row("editorial-publication.yml", run_id=500, status="in_progress", conclusion=None)
        cancelled = row("editorial-publication.yml", run_id=501, conclusion="cancelled")
        self.uncertain.side_effect = self.real_prior_dispatch_state
        with patch.object(publication, "api", side_effect=[
                payload([cancelled, current]), job_payload(cancelled, {}),
                payload([cancelled, current]), job_payload(cancelled, {})]):
            plan = self.assess()
            self.assertIsNotNone(plan)
            publication.request_release(REPO, plan, True, "")
        self.dispatch.assert_called_once_with(REPO, EDITORIAL, HEAD, "dry-run", None)

    def test_mixed_site_and_pt_batch_route(self):
        self.paths.update({"assets/css/site.css", "assets/data/newsletter-articles.json"})
        self.proof.update(classification="site", paths=sorted(self.paths))
        plan = self.assess()
        publication.request_release(REPO, plan, False, "")
        self.dispatch.assert_called_once_with(REPO, SITE, HEAD, "enqueue", None)

    def test_no_change_no_proven_pr_and_already_published(self):
        self.diff.return_value = set()
        self.assertIsNone(self.assess())
        self.diff.return_value = self.paths
        self.pr.return_value = None
        self.assertIsNone(self.assess())
        self.base.return_value = HEAD
        self.assertIsNone(self.assess())
        self.wait.assert_not_called()
        self.dispatch.assert_not_called()

    def test_full_never_automated_and_unknown_blocks(self):
        self.proof["classification"] = "full"
        self.assertIsNone(self.assess())
        self.proof["classification"] = "blocked"
        with self.assertRaisesRegex(RuntimeError, "routing blocked"):
            self.assess()
        self.wait.assert_not_called()
        self.dispatch.assert_not_called()

    def test_rejected_classification_reports_only_controlled_diagnostics(self):
        for classification in ("full", "blocked"):
            with self.subTest(classification=classification), patch.object(publication, "summary") as summary:
                self.proof.update(classification=classification, reason="fixture reason",
                                  protected_paths=["edge/cloudflare-worker/src/index.ts"],
                                  unclassified_paths=["unknown.txt"] if classification == "blocked" else [],
                                  secret_fixture="must not appear")
                if classification == "blocked":
                    with self.assertRaisesRegex(RuntimeError, "routing blocked"):
                        self.assess()
                else:
                    self.assertIsNone(self.assess())
                messages = [call.args[0] for call in summary.call_args_list]
                diagnostic = next(line for line in messages if line.startswith("Eligibility diagnostic: "))
                data = json.loads(diagnostic.split(": ", 1)[1])
                self.assertEqual(data["classification"], classification)
                self.assertEqual(data["protected_paths"], ["edge/cloudflare-worker/src/index.ts"])
                self.assertEqual(data["unclassified_paths"], self.proof["unclassified_paths"])
                self.assertNotIn("secret_fixture", data)
        self.wait.assert_not_called()
        self.dispatch.assert_not_called()

    def test_main_advances_during_gates_or_at_last_dispatch(self):
        self.main.side_effect = [True, False]
        self.assertIsNone(self.assess())
        self.main.side_effect = None
        self.main.return_value = True
        plan = self.assess()
        self.main.side_effect = [True, True, False]
        publication.request_release(REPO, plan, True, "")
        self.dispatch.assert_not_called()

    def test_new_import_or_baseline_drift_rejects_old_plan(self):
        plan = self.assess()
        self.proof = self.proof | {"policy_sha256": "changed"}
        self.classify.return_value = self.proof
        with self.assertRaisesRegex(RuntimeError, "proof changed"):
            publication.request_release(REPO, plan, True, "")
        self.dispatch.assert_not_called()

    def test_other_production_run_appears_between_assess_and_dispatch(self):
        plan = self.assess()
        self.active.side_effect = [None, "Production queue occupied"]
        publication.request_release(REPO, plan, True, "")
        self.dispatch.assert_not_called()

    def test_failed_before_publish_requires_explicit_sha_not_importer_dispatch(self):
        self.history.return_value = [(EDITORIAL, row(conclusion="failure"), {"Restore PDFs and assemble editorial Pages artifact": "failure"})]
        jobs = {name: {"conclusion": "skipped"} for name in routing.PUBLICATION_JOBS[EDITORIAL]}
        with patch.object(routing, "jobs_for", return_value=jobs):
            self.assertIsNone(self.assess())
            plan = self.assess(HEAD)
            publication.request_release(REPO, plan, False, HEAD)
        self.dispatch.assert_called_once_with(REPO, SITE, HEAD, "dry-run", None)
        with self.assertRaisesRegex(RuntimeError, "exact current main SHA"):
            self.assess(NEW)

    def test_unproven_pages_job_cannot_retry(self):
        self.history.return_value = [(EDITORIAL, row(conclusion="failure"), {})]
        jobs = {name: {"conclusion": "skipped"} for name in routing.PUBLICATION_JOBS[EDITORIAL]}
        jobs[routing.PUBLICATION_JOBS[EDITORIAL][0]] = {"conclusion": "failure", "status": "completed", "steps": []}
        with patch.object(routing, "jobs_for", return_value=jobs):
            with self.assertRaisesRegex(RuntimeError, "operator reconciliation"):
                self.assess(HEAD)
        self.dispatch.assert_not_called()

    def test_failed_before_pages_retry_with_exact_job_evidence(self):
        self.history.return_value = [(EDITORIAL, row(conclusion="failure"), {})]
        jobs = {name: {"conclusion": "skipped"} for name in routing.PUBLICATION_JOBS[EDITORIAL]}
        jobs[routing.PUBLICATION_JOBS[EDITORIAL][0]] = {"conclusion": "failure", "status": "completed", "steps": [
            {"name": "Revalidate exact editorial plan", "number": 2, "conclusion": "failure"},
            {"name": "Run actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346", "number": 3, "conclusion": "skipped"}]}
        with patch.object(routing, "jobs_for", return_value=jobs):
            plan = self.assess(HEAD)
            publication.request_release(REPO, plan, False, HEAD)
        self.dispatch.assert_called_once_with(REPO, SITE, HEAD, "dry-run", None)


    def test_partial_publish_or_full_failure_never_redeploys(self):
        for workflow, jobs in ((EDITORIAL, {routing.PUBLICATION_JOBS[EDITORIAL][0]: "success"}), (FULL, {})):
            self.history.return_value = [(workflow, row(workflow, conclusion="failure"), jobs)]
            with patch.object(routing, "jobs_for", return_value={name: {"conclusion": conclusion} for name, conclusion in jobs.items()}):
                with self.assertRaisesRegex(RuntimeError, "operator reconciliation"):
                    self.assess(HEAD)
        self.dispatch.assert_not_called()

    def test_published_failure_blocks_new_revision_and_recovers_same_sha_only(self):
        self.published.return_value = ("recover-editorial", 10)
        with self.assertRaisesRegex(RuntimeError, "processing is incomplete"):
            self.assess(HEAD)
        self.base.return_value = HEAD
        with self.assertRaisesRegex(RuntimeError, "processing is incomplete"):
            self.assess()
        self.recover.return_value = {"web_push_mode": "enqueue", "proof": self.proof}
        plan = self.assess(HEAD)
        publication.request_release(REPO, plan, False, HEAD)
        self.dispatch.assert_called_once_with(REPO, EDITORIAL, HEAD, "enqueue", 10)

    def test_ambiguous_prior_dispatch_requires_evidence_even_with_retry(self):
        self.uncertain.return_value = "uncertain"
        self.assertIsNone(self.assess())
        self.assertIsNone(self.assess(HEAD))
        self.dispatch.assert_not_called()

    def test_pre_dispatch_failure_without_release_allows_only_exact_retry(self):
        self.uncertain.return_value = "retry"
        self.assertIsNone(self.assess())
        plan = self.assess(HEAD)
        publication.request_release(REPO, plan, True, HEAD)
        self.dispatch.assert_called_once_with(REPO, EDITORIAL, HEAD, "dry-run", None)

    def test_older_pre_pages_failure_does_not_clear_later_uncertain_request(self):
        self.history.return_value = [(EDITORIAL, row(conclusion="failure"), {})]
        self.uncertain.return_value = "uncertain"
        jobs = {name: {"conclusion": "skipped"} for name in routing.PUBLICATION_JOBS[EDITORIAL]}
        with patch.object(routing, "jobs_for", return_value=jobs):
            self.assertIsNone(self.assess(HEAD))
        self.uncertain.assert_called_once_with(REPO, HEAD, self.history.return_value)
        self.dispatch.assert_not_called()

    def test_existing_tag_cannot_be_redeployed_automatically(self):
        self.tags.return_value = ["1.2.3"]
        with self.assertRaisesRegex(RuntimeError, "already tagged"):
            self.assess(HEAD)
        self.dispatch.assert_not_called()

    def test_failed_gate_or_invalid_diff_blocks(self):
        self.gates.side_effect = RuntimeError("failed checks")
        with self.assertRaisesRegex(RuntimeError, "failed checks"):
            self.assess()
        self.gates.side_effect = None
        self.proof["paths"] = ["index.html"]
        with self.assertRaisesRegex(RuntimeError, "accumulated publication diff"):
            self.assess()
        self.dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
