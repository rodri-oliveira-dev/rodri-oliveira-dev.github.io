"""Offline contracts for isolated IndexNow recovery (#367)."""
import importlib.util
import json
import os
import tempfile
import unittest
import urllib.error
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

spec = importlib.util.spec_from_file_location("recovery", Path(__file__).with_name("indexnow-recovery.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
p = r.index
routing = r.routing
REPO = "owner/repo"
HEAD = "a" * 40
MAIN = "b" * 40
KEY = "12345678abcdef"
SOURCE = "42"
RUN = {"id": 42, "head_sha": HEAD, "head_branch": "main",
       "event": "workflow_dispatch", "status": "completed", "conclusion": "failure",
       "run_attempt": 1, "repository": {"full_name": REPO}}
ENV = {"GITHUB_SHA": MAIN, "GITHUB_RUN_ID": "43", "GITHUB_RUN_ATTEMPT": "1",
       "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true",
       "GITHUB_EVENT_NAME": "workflow_dispatch", "CONFIRM_FULL_SITEMAP": "true"}


def original(workflow):
    return RUN | {"path": ".github/workflows/" + workflow}


def original_jobs(workflow):
    jobs = {name: "success" for name in
            (*routing.PUBLICATION_JOBS[workflow], *routing.REQUIRED_RELEASE_JOBS[workflow])}
    prefix = routing.WEB_PUSH_PREFIX[workflow]
    jobs[prefix + "Validate durable publication evidence"] = "success"
    jobs.update({prefix + name: "skipped" for name in (
        "Enforce privacy and kill-switch gates", "Build immutable Web Push orchestrator",
        "Reconcile campaigns and claim bounded work", "Enqueue validated campaign IDs",
        "Persist enqueue outcomes")})
    jobs.update({routing.INDEXNOW_JOB: "failure", routing.RESULT_JOBS[workflow]: "failure"})
    if workflow == routing.PROFILES[2]:
        jobs["Build and test notifications backend"] = "skipped"
    return jobs


def receipt(run, *, legacy=True):
    recovery = RUN | {"id": 43, "head_sha": MAIN, "conclusion": "success",
                      "path": ".github/workflows/" + routing.INDEXNOW_RECOVERY}
    name = routing.recovery_job_name(run, legacy=legacy)
    jobs = {job: {"conclusion": "success"} for job in (routing.RECOVERY_PLAN, routing.RECOVERY_APPROVAL, name)}
    jobs[name]["steps"] = [{"name": step, "conclusion": "success"} for step in (
        "Verify centralized recovery authorization", "Recover confirmed publication")]
    return recovery, jobs


class HttpTests(unittest.TestCase):
    def test_get_and_post_use_explicit_user_agent_and_no_redirect_handler(self):
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        response.status, response.read.return_value = 200, b"ok"
        with patch.object(p.urllib.request, "build_opener", return_value=opener) as build:
            p.request(p.ORIGIN + "/" + KEY + ".txt")
            p.request(p.ENDPOINT, b"{}")
            for call in build.call_args_list:
                self.assertIsInstance(call.args[0], p.NoRedirect)
            get, post = [call.args[0] for call in opener.open.call_args_list]
            for request in (get, post):
                self.assertEqual(request.get_header("User-agent"), "Portfolio-IndexNow/1.0")
            self.assertEqual(get.get_method(), "GET")
            self.assertEqual(post.get_method(), "POST")
            self.assertEqual(post.get_header("Content-type"), "application/json; charset=utf-8")
            self.assertIsNone(p.NoRedirect().redirect_request(None, None, 302, "", {}, p.ENDPOINT))

    def test_403_and_redirect_diagnostics_do_not_expose_body_or_url(self):
        for status in (403, 302):
            http = Mock(side_effect=urllib.error.HTTPError("https://example.invalid/secret", status, "secret", {}, None))
            with patch("builtins.print") as out, self.assertRaisesRegex(RuntimeError, "ownership"):
                p.notify([p.ORIGIN + "/"], KEY, Mock(), http, Mock())
            self.assertEqual(http.call_count, 1)
            logs = str(out.call_args_list)
            self.assertIn(f"HTTP {status}", logs)
            self.assertNotIn("secret", logs)
            self.assertNotIn(KEY, logs)

    def test_invalid_key_content_never_posts(self):
        http = Mock(return_value=(200, b"wrong"))
        with patch("builtins.print") as out, self.assertRaisesRegex(RuntimeError, "ownership"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(), http, Mock())
        self.assertIn("content-mismatch", str(out.call_args_list))
        self.assertTrue(all(len(call.args) == 1 for call in http.call_args_list))

    def test_transient_statuses_retry_reads_but_only_throttling_retries_posts(self):
        for status in (408, 429, 500, 502, 503, 504):
            with self.subTest(status=status):
                http = Mock(side_effect=[(status, b""), (200, KEY.encode()), (200, b"")])
                sleep = Mock()
                self.assertEqual(p.notify([p.ORIGIN + "/"], KEY, Mock(), http, sleep), "accepted-http-200")
                sleep.assert_called_once_with(5)
                if status == 429:
                    continue
                http = Mock(side_effect=[(200, KEY.encode()), (status, b"")])
                with self.assertRaisesRegex(RuntimeError, "Ambiguous IndexNow"):
                    p.notify([p.ORIGIN + "/"], KEY, Mock(), http, sleep)
                self.assertEqual(http.call_count, 2)

    def test_lost_response_after_server_accepts_does_not_send_again(self):
        accepted = []

        def provider(url, payload=None):
            if payload is None:
                return 200, KEY.encode()
            accepted.append(json.loads(payload)["urlList"])
            raise ConnectionResetError()

        with self.assertRaisesRegex(RuntimeError, "verify acceptance"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(), provider, Mock())
        self.assertEqual(accepted, [[p.ORIGIN + "/"]])


class EvidenceTests(unittest.TestCase):
    def test_only_isolated_failure_for_all_profiles(self):
        for workflow in routing.PROFILES:
            run, jobs = original(workflow), original_jobs(workflow)
            self.assertTrue(routing.indexnow_only_failure(workflow, run, jobs))
            for key in (routing.PUBLICATION_JOBS[workflow][0], routing.INDEXNOW_JOB,
                        routing.WEB_PUSH_PREFIX[workflow] + "Validate durable publication evidence"):
                self.assertFalse(routing.indexnow_only_failure(workflow, run, jobs | {key: "cancelled"}))
            self.assertTrue(routing.indexnow_only_failure(workflow, run | {"run_attempt": 2}, jobs))
            self.assertFalse(routing.indexnow_only_failure(workflow, run, jobs | {"unknown": "skipped"}))
            self.assertEqual(routing.published_state([(workflow, run, jobs)]), ("manual-recovery", 42))

    def test_recovery_evidence_matches_exact_source_and_steps(self):
        for workflow in routing.PROFILES:
            run, jobs = original(workflow), original_jobs(workflow)
            recovered, evidence = receipt(run)
            with patch.object(routing, "run_rows", return_value=[recovered]), patch.object(
                    routing, "jobs_for", return_value=evidence):
                self.assertTrue(routing.indexnow_recovered(Mock(), REPO, workflow, run, jobs))
                self.assertEqual(routing.published_state([(workflow, run, jobs)], api=Mock(), repo=REPO), ("complete", 42))
                evidence[routing.recovery_job_name(run, legacy=True)]["steps"][1]["conclusion"] = "skipped"
                self.assertFalse(routing.indexnow_recovered(Mock(), REPO, workflow, run, jobs))
            other, other_evidence = receipt(run | {"id": 41})
            with patch.object(routing, "run_rows", return_value=[other]), patch.object(
                    routing, "jobs_for", return_value=other_evidence):
                self.assertFalse(routing.indexnow_recovered(Mock(), REPO, workflow, run, jobs))

    def test_web_push_enqueue_success_and_no_work_but_not_partial(self):
        workflow = routing.PROFILES[2]
        jobs = original_jobs(workflow)
        prefix = routing.WEB_PUSH_PREFIX[workflow]
        jobs.update({prefix + name: "success" for name in (
            "Enforce privacy and kill-switch gates", "Build immutable Web Push orchestrator",
            "Reconcile campaigns and claim bounded work")})
        self.assertTrue(routing.indexnow_only_failure(workflow, original(workflow), jobs))
        jobs[prefix + "Enqueue validated campaign IDs"] = "success"
        self.assertFalse(routing.indexnow_only_failure(workflow, original(workflow), jobs))
        jobs[prefix + "Persist enqueue outcomes"] = "success"
        self.assertTrue(routing.indexnow_only_failure(workflow, original(workflow), jobs))


def job_step(name, conclusion):
    return {"name": name, "status": "completed", "conclusion": conclusion}


def timestamp(seconds):
    return f"2026-01-01T00:00:{seconds:02}Z"


class PartialRerunTests(unittest.TestCase):
    def fixture(self, profile):
        run = original(profile) | {"run_attempt": 2}
        states = original_jobs(profile)
        if profile == routing.PROFILES[2]:
            states.update(dict.fromkeys(routing.FULL_MIGRATION_JOBS, "skipped"))
        first = {
            name: {"name": name, "id": number, "run_id": run["id"], "run_attempt": 1, "head_sha": HEAD,
                   "status": "completed", "conclusion": state, "started_at": timestamp(1),
                   "completed_at": timestamp(9), "steps": []}
            for number, (name, state) in enumerate(states.items(), 100)
        }
        first[routing.INDEXNOW_JOB]["steps"] = [
            job_step("Checkout repository", "failure"), job_step(routing.INDEXNOW_SUBMIT, "skipped")]
        if profile == routing.PROFILES[2]:
            first["Deploy and verify notifications backend"]["steps"] = [
                job_step("Deploy immutable package", "success"), job_step("Smoke test", "success")]
        aggregate = routing.RESULT_JOBS[profile]
        first[aggregate].update(started_at=timestamp(10), completed_at=timestamp(11),
                                steps=[job_step(routing.RELEASE_AGGREGATE_STEPS[profile], "failure")])
        second = deepcopy(first)
        for job in second.values():
            job.update(id=job["id"] + 100, run_attempt=2)
        second[routing.INDEXNOW_JOB].update(started_at=timestamp(23), completed_at=timestamp(25), steps=[
            job_step("Checkout repository", "success"),
            job_step("Verify centralized release authorization", "failure"),
            job_step(routing.INDEXNOW_SUBMIT, "skipped")])
        second[aggregate].update(started_at=timestamp(26), completed_at=timestamp(27))

        def api(repo, endpoint):
            responses = {
                "actions/runs/42/attempts/1/jobs?per_page=100": first,
                "actions/runs/42/attempts/2/jobs?per_page=100": second,
            }
            if endpoint == "actions/runs/42/attempts/2":
                return run | {"run_started_at": timestamp(22)}
            if endpoint == "actions/runs/42/attempts/1":
                return run | {"run_attempt": 1, "run_started_at": timestamp(0)}
            jobs = responses[endpoint]
            return {"total_count": len(jobs), "jobs": list(jobs.values())}

        return run, first, second, api

    def test_preserves_original_pages_job_across_partial_rerun_in_all_profiles(self):
        for profile in routing.PROFILES:
            with self.subTest(profile=profile):
                run, first, second, api = self.fixture(profile)
                jobs, failed_at = routing.original_indexnow_evidence(api, REPO, profile, run)
                pages = routing.PUBLICATION_JOBS[profile][0]
                self.assertEqual(jobs[pages]["id"], first[pages]["id"])
                self.assertNotEqual(jobs[pages]["id"], second[pages]["id"])
                self.assertEqual(failed_at, routing.recovery_time(timestamp(27)))

    def test_recovered_attempt_is_recognized_by_router_only_with_matching_receipt(self):
        profile = routing.PROFILES[2]
        run, _, second, source_api = self.fixture(profile)
        recovered, evidence = receipt(run, legacy=False)

        def api(repo, endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {"total_count": 1, "workflow_runs": [recovered]}
            if endpoint == "actions/runs/43/attempts/1/jobs?per_page=100":
                jobs = [job | {"name": name, "run_id": 43, "run_attempt": 1, "head_sha": MAIN}
                        for name, job in evidence.items()]
                return {"total_count": len(jobs), "jobs": jobs}
            return source_api(repo, endpoint)

        states = {name: job["conclusion"] for name, job in second.items()}
        self.assertEqual(routing.published_state([(profile, run, states)], api=api, repo=REPO), ("complete", 42))
        name = routing.recovery_job_name(run)
        evidence[name + "1"] = evidence.pop(name)
        self.assertEqual(routing.published_state([(profile, run, states)], api=api, repo=REPO),
                         ("manual-recovery", 42))

    def test_missing_conflicting_or_ambiguous_source_fails_closed(self):
        profile = routing.PROFILES[2]
        pages = routing.PUBLICATION_JOBS[profile][0]
        for change in (
            lambda first, second: first.pop(pages),
            lambda first, second: second[pages].update(started_at=timestamp(24)),
            lambda first, second: second[pages].update(run_id=41),
            lambda first, second: second[routing.INDEXNOW_JOB]["steps"].pop(),
            lambda first, second: first[routing.INDEXNOW_JOB]["steps"].append(job_step(routing.INDEXNOW_SUBMIT, "failure")),
        ):
            run, first, second, api = self.fixture(profile)
            change(first, second)
            with self.assertRaisesRegex(RuntimeError, "Ambiguous"):
                routing.original_indexnow_evidence(api, REPO, profile, run)

    def test_run_that_may_have_posted_blocks_later_recovery_under_lock(self):
        source = original(routing.PROFILES[2]) | {"run_attempt": 2}
        name = routing.recovery_job_name(source)
        for outcome, message in (("success", "already completed"), ("failure", "Ambiguous previous")):
            with self.subTest(outcome=outcome), patch.object(
                    routing, "run_rows", return_value=[{"id": 45, "status": "completed"}]), patch.object(
                    routing, "jobs_for", return_value={name: {"conclusion": outcome, "steps": [
                        job_step("Recover confirmed publication", outcome)]}}):
                with self.assertRaisesRegex(RuntimeError, message):
                    routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)
        safe = {"conclusion": "failure", "steps": [job_step("Recover confirmed publication", "failure"),
                                                  job_step(routing.INDEXNOW_SAFE_FAILURE, "success")]}
        with patch.object(routing, "run_rows", return_value=[{"id": 44, "status": "queued"},
                                                            {"id": 45, "status": "completed"}]), patch.object(
                routing, "jobs_for", return_value={name: safe}):
            routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)
        with patch.object(routing, "run_rows", return_value=[{"id": 45, "status": "completed"}]), patch.object(
                routing, "jobs_for", return_value={routing.RECOVERY_APPROVAL: {"conclusion": "success"}}):
            with self.assertRaisesRegex(RuntimeError, "approved submission job is missing"):
                routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)

    def test_isolated_indexnow_blocks_replay_after_metadata_recovery(self):
        source = original(routing.PROFILES[2])
        name = f"Resume IndexNow for run {SOURCE} / Submit published public URLs"
        run = {"id": 45, "status": "completed"}
        job = {"conclusion": "failure"}
        with (patch.object(routing, "run_rows", side_effect=lambda _api, _repo, workflow, _query:
                           [run] if workflow == routing.RELEASE_RECOVERY else []),
              patch.object(routing, "jobs_for", return_value={name: job})):
            job["steps"] = [job_step(routing.INDEXNOW_SUBMIT, "success")]
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_COMPLETE"):
                routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)
            job["steps"] = [job_step(routing.INDEXNOW_SUBMIT, "cancelled")]
            with self.assertRaisesRegex(RuntimeError, "INDEXNOW_UNCERTAIN"):
                routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)
            job["steps"] = [job_step(routing.INDEXNOW_SUBMIT, "failure"),
                            job_step(routing.INDEXNOW_SAFE_FAILURE, "success")]
            routing.check_previous_indexnow_recoveries(r.publication.api, REPO, source, 43)


class RecoveryTests(unittest.TestCase):
    def test_plan_error_and_digest_mismatch_record_non_submission(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            env = ENV | {"GITHUB_OUTPUT": str(output), "GITHUB_REPOSITORY": REPO, "SOURCE_RUN_ID": SOURCE,
                         "PUBLISHED_SHA": HEAD, "INDEXNOW_KEY": KEY, "PLAN_DIGEST": "stale"}
            for result in (RuntimeError("API unavailable"), {"urls": []}):
                with patch.dict(os.environ, env, clear=True), patch.object(r.sys, "argv", ["recovery", "recover"]), patch.object(
                        r, "plan", side_effect=[result]), patch.object(r, "recover") as recover:
                    with self.assertRaisesRegex(RuntimeError, "API unavailable|approved preview"):
                        r.main()
                    recover.assert_not_called()
                    self.assertEqual(output.read_text(), "safe_to_retry=true\n")
                    output.unlink()

    def test_pre_post_recheck_marks_non_submission_but_lost_post_does_not(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            urls = [p.ORIGIN + "/"]
            with patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}):
                for prior_response in ([], [(429, b"")]):
                    http = Mock(side_effect=[(200, KEY.encode()), *prior_response])
                    recheck = Mock(side_effect=[None] * len(prior_response) + [RuntimeError("API unavailable")])
                    with self.assertRaisesRegex(RuntimeError, "API unavailable"):
                        p.notify(urls, KEY, recheck, http, Mock())
                    self.assertEqual(output.read_text(), "safe_to_retry=true\n")
                    output.unlink()
                http = Mock(side_effect=[(200, KEY.encode()), ConnectionResetError()])
                with self.assertRaisesRegex(RuntimeError, "Ambiguous"):
                    p.notify(urls, KEY, Mock(), http, Mock())
                self.assertFalse(output.exists())

    def test_context_rejects_unprotected_ref_nonmanual_rerun_or_missing_confirmation(self):
        for overrides in ({"GITHUB_REF_PROTECTED": "false"}, {"GITHUB_EVENT_NAME": "push"},
                          {"GITHUB_RUN_ATTEMPT": "2"}, {"CONFIRM_FULL_SITEMAP": "false"}):
            with patch.object(p, "git") as git, self.assertRaisesRegex(RuntimeError, "context"):
                r.context(REPO, SOURCE, HEAD, ENV | overrides)
            git.assert_not_called()

    def test_full_plan_uses_published_bytes_and_rejects_wrong_pages_job(self):
        workflow = routing.PROFILES[2]
        run, jobs = original(workflow), original_jobs(workflow)
        detailed = {name: {"conclusion": conclusion, "id": 10} for name, conclusion in jobs.items()}
        current = {"id": 100, "performed_via_github_app": {"slug": "github-actions"}}
        status = {"id": 101, "log_url": f"https://github.com/{REPO}/actions/runs/42/job/10"}
        release = {"tag_name": "1.13.5"}
        proof = {"deployment": 100, "status": 101, "release": 102, "tag": "1.13.5"}
        files = {".github/site-domain.json": json.dumps({"canonicalOrigin": p.ORIGIN}), KEY + ".txt": KEY + "\n",
                 "newsletter/feed.xml": "<rss><channel/></rss>",
                 "sitemap.xml": '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + p.ORIGIN + '/</loc></url></urlset>'}
        with patch.object(r, "context"), patch.object(r.publication, "api", side_effect=[
                run, {"id": 43, "created_at": timestamp(30)}] * 2), patch.object(
                routing, "original_indexnow_evidence", return_value=(detailed, routing.recovery_time(timestamp(27)))), patch.object(
                routing, "check_previous_indexnow_recoveries"), patch.object(
                r.publication, "resolve_publication", return_value=(current, status, release)), patch.object(
                routing, "recovery_pages_ids", return_value=(100, 101)), patch.object(
                routing, "recovery_release_id", return_value=102), patch.object(
                p, "publication", return_value=proof), patch.object(
                p, "read_at", side_effect=lambda sha, path: files[path]) as read:
            plan = r.plan(REPO, SOURCE, HEAD, KEY, ENV)
            self.assertEqual(plan["urls"], sorted([p.ORIGIN + "/", p.FEED]))
            self.assertTrue(all(call.args[0] == HEAD for call in read.call_args_list))
            status["log_url"] = status["log_url"].replace("/job/10", "/job/11")
            with self.assertRaisesRegex(RuntimeError, "original release job"):
                r.plan(REPO, SOURCE, HEAD, KEY, ENV)

    def test_recover_rechecks_before_post_and_rejects_drift(self):
        selected = {"urls": [p.ORIGIN + "/"], "proof": {"tag": "1.13.5"}, "source_attempt": 2}
        with tempfile.TemporaryDirectory() as directory:
            env = ENV | {"GITHUB_STEP_SUMMARY": str(Path(directory) / "summary")}
            def notify(urls, key, recheck):
                recheck()
                return "accepted-http-200"
            with patch.object(r, "plan", return_value=selected), patch.object(p, "notify", side_effect=notify) as http:
                r.recover(REPO, SOURCE, HEAD, KEY, env, selected)
                self.assertIn("accepted-http-200", Path(env["GITHUB_STEP_SUMMARY"]).read_text())
                http.assert_called_once()
            http = Mock(return_value=(200, KEY.encode()))
            notify = p.notify

            def notify_with_mock(urls, key, recheck):
                return notify(urls, key, recheck, http=http)

            with patch.object(r, "plan", return_value=selected | {"urls": []}), patch.object(
                    p, "notify", side_effect=notify_with_mock), self.assertRaisesRegex(RuntimeError, "evidence changed"):
                r.recover(REPO, SOURCE, HEAD, KEY, env, selected)
            self.assertEqual(http.call_count, 1)
            self.assertEqual(len(http.call_args.args), 1)

    def test_workflow_has_separate_approval_and_no_deploy_permissions(self):
        text = (Path(__file__).parents[1] / "workflows/recover-indexnow.yml").read_text()
        self.assertIn("environment: release-dev", text)
        self.assertIn("needs.release_approval.result == 'success'", text)
        self.assertIn("production-release-", text)
        self.assertIn("release-authorization.py verify", text)
        self.assertIn("github.ref_protected", text)
        for forbidden in ("id-token: write", "contents: write", "deployments: write", "azure/login", "deploy-pages@", "terraform apply", "gh release"):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
