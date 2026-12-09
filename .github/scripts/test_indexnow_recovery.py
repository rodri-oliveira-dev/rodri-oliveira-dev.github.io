"""Offline contracts for isolated IndexNow recovery (#367)."""
import importlib.util
import json
import os
import tempfile
import unittest
import urllib.error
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


def receipt(run):
    recovery = RUN | {"id": 43, "head_sha": MAIN, "conclusion": "success",
                      "path": ".github/workflows/" + routing.INDEXNOW_RECOVERY}
    name = routing.recovery_job_name(run)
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
            self.assertEqual(http.call_count, 18)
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


class EvidenceTests(unittest.TestCase):
    def test_only_isolated_failure_for_all_profiles(self):
        for workflow in routing.PROFILES:
            run, jobs = original(workflow), original_jobs(workflow)
            self.assertTrue(routing.indexnow_only_failure(workflow, run, jobs))
            for key in (routing.PUBLICATION_JOBS[workflow][0], routing.INDEXNOW_JOB,
                        routing.WEB_PUSH_PREFIX[workflow] + "Validate durable publication evidence"):
                self.assertFalse(routing.indexnow_only_failure(workflow, run, jobs | {key: "cancelled"}))
            self.assertFalse(routing.indexnow_only_failure(workflow, run | {"run_attempt": 2}, jobs))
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
                evidence[routing.recovery_job_name(run)]["steps"][1]["conclusion"] = "skipped"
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


class RecoveryTests(unittest.TestCase):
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
        proof = {"deployment": 100, "status": 101, "tag": "1.13.5"}
        files = {".github/site-domain.json": json.dumps({"canonicalOrigin": p.ORIGIN}), KEY + ".txt": KEY + "\n",
                 "newsletter/feed.xml": "<rss><channel/></rss>",
                 "sitemap.xml": '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + p.ORIGIN + '/</loc></url></urlset>'}
        with patch.object(r, "context"), patch.object(r.publication, "api", return_value=run), patch.object(
                routing, "jobs_for", return_value=detailed), patch.object(
                routing, "indexnow_recovered", return_value=False) as recovered, patch.object(
                r.publication, "resolve_publication", return_value=(current, status, release)), patch.object(
                p, "publication", return_value=proof), patch.object(
                p, "read_at", side_effect=lambda sha, path: files[path]) as read:
            plan = r.plan(REPO, SOURCE, HEAD, KEY, ENV)
            self.assertEqual(plan["urls"], sorted([p.ORIGIN + "/", p.FEED]))
            self.assertTrue(all(call.args[0] == HEAD for call in read.call_args_list))
            recovered.return_value = True
            with self.assertRaisesRegex(RuntimeError, "already"):
                r.plan(REPO, SOURCE, HEAD, KEY, ENV)
            recovered.return_value = False
            status["log_url"] = status["log_url"].replace("/job/10", "/job/11")
            with self.assertRaisesRegex(RuntimeError, "original release job"):
                r.plan(REPO, SOURCE, HEAD, KEY, ENV)

    def test_recover_rechecks_before_post_and_rejects_drift(self):
        selected = {"urls": [p.ORIGIN + "/"], "proof": {"tag": "1.13.5"}}
        with tempfile.TemporaryDirectory() as directory:
            env = ENV | {"GITHUB_STEP_SUMMARY": str(Path(directory) / "summary")}
            def notify(urls, key, recheck):
                recheck()
                return "accepted-http-200"
            with patch.object(r, "plan", return_value=selected), patch.object(p, "notify", side_effect=notify) as http:
                r.recover(REPO, SOURCE, HEAD, KEY, env, selected)
                self.assertIn("accepted-http-200", Path(env["GITHUB_STEP_SUMMARY"]).read_text())
                http.assert_called_once()
            with patch.object(r, "plan", side_effect=[selected, selected | {"urls": []}]), patch.object(p, "notify") as http:
                with self.assertRaisesRegex(RuntimeError, "evidence changed"):
                    r.recover(REPO, SOURCE, HEAD, KEY, env, selected)
                http.assert_not_called()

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
