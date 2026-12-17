"""Offline proof, scope and fail-closed evidence contracts."""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("editorial_validation", Path(__file__).with_name("editorial-validation.py"))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

BASE = "a" * 40
HEAD = "b" * 40
NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)
REPO = "owner/repo"
CATALOG = "assets/data/devto-articles.json"
ENV = {"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true",
       "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": HEAD, "GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "100",
       "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64",
       "EXPECTED_RUNNER": "ubuntu-26.04"}


def blob(value):
    return "100644 blob " + value * 40


def prior(gate, run_id=90, sha=BASE, **overrides):
    workflow = policy.GATES[gate][0]
    return dict(id=run_id, head_sha=sha, head_branch="main", event="push", path=".github/workflows/" + workflow,
                head_repository={"full_name": REPO}, status="completed", conclusion="success", run_attempt=2,
                updated_at=(NOW - timedelta(hours=1)).isoformat(), **{}) | overrides


def jobs(gate, sha=BASE, run_id=90, **overrides):
    _, name, required = policy.GATES[gate]
    return {"total_count": 1, "jobs": [dict(id=123, name=name, head_sha=sha, conclusion="success", run_id=run_id, run_attempt=2,
            labels=["ubuntu-26.04"], runner_group_name="GitHub Actions", completed_at=(NOW-timedelta(hours=1)).isoformat(),
            steps=[{"name": step, "conclusion": "success"} for step in required]) | overrides]}


class PolicyTests(unittest.TestCase):
    def test_matrix_requires_only_known_regular_editorial_inputs(self):
        old = {CATALOG: blob("a"), "en/index.html": blob("a"), "infra/main.tf": blob("a"), "sw.js": blob("a")}
        new = old | {CATALOG: blob("b"), "en/index.html": blob("b"), "sw.js": blob("b")}
        self.assertEqual(policy.classify(old, new), {CATALOG, "en/index.html", "sw.js"})
        self.assertEqual(policy.input_hash(old), policy.input_hash(new))
        for path in ("backend/a.cs", "infra/main.tf", "assets/css/site.css", ".github/workflows/lighthouse.yml", "unknown.txt"):
            with self.subTest(path=path):
                self.assertIsNone(policy.classify(old, new | {path: blob("c")}))
        self.assertIsNone(policy.classify(old, old))
        self.assertIsNone(policy.classify(old, {k: v for k, v in new.items() if k != CATALOG}))
        self.assertIsNone(policy.classify(old, new | {CATALOG: "120000 blob " + HEAD}))

    def test_schema_and_history_identity(self):
        url = "https://dev.to/rodri-oliveira-dev/a"
        row = dict(url=url, title="<script>text</script>", publishedAt="2026-12-08T10:00:00Z", language="en")
        valid = lambda value, source: value if value.startswith("https://dev.to/") else ""
        self.assertEqual(policy.catalog(json.dumps([row]), "devto", valid), {url: row})
        for rows in ([], [row, row], [row | {"url": "javascript:alert(1)"}], [row | {"language": "xx"}],
                     [row | {"publishedAt": "2026-12-08"}], [row | {"tags": "invalid"}], [row | {"unknown": True}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                policy.catalog(json.dumps(rows), "devto", valid)

    def test_generated_markers_and_sitemap_structure(self):
        home = "a<!-- NEWSLETTER_ARTICLES:START -->old<!-- NEWSLETTER_ARTICLES:END -->b<!-- SEO_STRUCTURED_DATA:START -->old<!-- SEO_STRUCTURED_DATA:END -->"
        self.assertEqual(policy.strip_home(home, "NEWSLETTER_ARTICLES"), policy.strip_home(home.replace("old", "new"), "NEWSLETTER_ARTICLES"))
        self.assertNotEqual(policy.strip_home(home, "NEWSLETTER_ARTICLES"), policy.strip_home(home.replace("-->b", "-->c"), "NEWSLETTER_ARTICLES"))
        with self.assertRaises(ValueError):
            policy.block(home + home, "NEWSLETTER_ARTICLES")
        xml = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.invalid/</loc><lastmod>2026-12-01</lastmod></url></urlset>'
        self.assertEqual(policy.sitemap_structure(xml), policy.sitemap_structure(xml.replace("12-01", "12-02")))
        self.assertNotEqual(policy.sitemap_structure(xml), policy.sitemap_structure(xml.replace("example.invalid", "other.invalid")))

    def test_real_git_scope_covers_language_changes_and_rejects_history_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = Path.cwd()
            os.chdir(tmp)
            try:
                def git(*args):
                    return subprocess.check_output(["git", *args], stderr=subprocess.STDOUT).decode().strip()

                def write(name, content):
                    path = Path(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content, encoding="utf-8")

                def commit():
                    git("add", ".")
                    git("commit", "-m", "fixture")
                    return git("rev-parse", "HEAD")

                git("init", "-b", "main")
                git("config", "user.name", "Fixture")
                git("config", "user.email", "fixture@example.invalid")
                row = dict(url="https://dev.to/rodri-oliveira-dev/a", title="A", language="es-419",
                           publishedAt="2026-12-08T10:00:00Z")
                write(CATALOG, json.dumps([row]))
                for home, marker in policy.HOME_MARKERS.items():
                    write(home, f"<main><!-- {marker}:START -->old<!-- {marker}:END --></main>"
                                "<!-- SEO_STRUCTURED_DATA:START -->old<!-- SEO_STRUCTURED_DATA:END -->")
                for pages in policy.PAGES.values():
                    for library in pages[1:]:
                        write(library, "library")
                write("sitemap.xml", '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.invalid/</loc><lastmod>2026-12-01</lastmod></url></urlset>')
                write("sw.js", "revision 1")
                write("backend/code.cs", "unchanged")
                base = commit()
                new = row | {"language": "pt-BR"}
                write(CATALOG, json.dumps([new]))
                write("publicacoes/index.html", "Updated library")
                write("sw.js", "revision 2")
                head = commit()
                renderer = Mock(valid_url=lambda value, source: value)
                pwa = Mock(worker_template=lambda value: "revision")
                with patch.object(policy, "validate_generated", return_value={CATALOG: {row["url"]: new}}), patch.object(policy, "load", side_effect=[renderer, pwa]):
                    scope = policy.prove_scope(base, head)
                    self.assertEqual(len(scope["urls"]), 4)
                    self.assertEqual(scope["input_hash"], scope["base_input_hash"])
                with patch.object(policy, "validate_generated", return_value={CATALOG: {}}), patch.object(policy, "load", return_value=renderer):
                    with self.assertRaisesRegex(ValueError, "history removed"):
                        policy.prove_scope(base, head)
                write("en/index.html", Path("en/index.html").read_text().replace("<main>", "<main><p>Manual</p>"))
                mixed = commit()
                with patch.object(policy, "validate_generated", return_value={CATALOG: {row["url"]: new}}), patch.object(policy, "load", return_value=renderer):
                    with self.assertRaisesRegex(ValueError, "Non-generated homepage"):
                        policy.prove_scope(base, mixed)
            finally:
                os.chdir(old_cwd)

    def test_each_integral_gate_requires_exact_successful_job_and_attempt(self):
        for gate in policy.GATES:
            with self.subTest(gate=gate), patch.object(policy, "api", side_effect=[{"workflow_runs": [prior(gate)]}, jobs(gate)]) as api:
                evidence = policy.recent_baseline(REPO, gate, HEAD, 100, NOW, "ubuntu-26.04")
                self.assertEqual(evidence["sha"], BASE)
                self.assertEqual(evidence["run_attempt"], 2)
                self.assertEqual(evidence["job_id"], 123)
                self.assertIn("/attempts/2/jobs", api.call_args.args[1])

    def test_failed_stale_foreign_and_ambiguous_runs_do_not_reuse(self):
        for override in ({"conclusion": "failure"}, {"status": "in_progress"}, {"head_branch": "feature"},
                         {"head_repository": {"full_name": "fork/repo"}}, {"updated_at": (NOW-timedelta(days=8)).isoformat()},
                         {"head_sha": HEAD}, {"event": "pull_request"}, {"run_attempt": 0}):
            with self.subTest(override=override), patch.object(policy, "api", return_value={"workflow_runs": [prior("backend", **override)]}):
                self.assertIsNone(policy.recent_baseline(REPO, "backend", HEAD, 100, NOW, "ubuntu-26.04"))
        for data in (jobs("backend", head_sha=HEAD), jobs("backend", conclusion="failure"), jobs("backend", steps=[]), jobs("backend", labels=["self-hosted"]),
                     jobs("backend", completed_at=(NOW-timedelta(days=8)).isoformat()), jobs("backend", run_attempt=1),
                     {"total_count": 2, "jobs": []}):
            with self.subTest(data=data), patch.object(policy, "api", side_effect=[{"workflow_runs": [prior("backend")]}, data]):
                self.assertIsNone(policy.recent_baseline(REPO, "backend", HEAD, 100, NOW, "ubuntu-26.04"))

    def test_noop_is_not_an_evidence_producer(self):
        gate = "backend"
        intermediate = "c" * 40
        partial = jobs(gate, sha=intermediate, run_id=95, steps=[{"name": policy.PROOF_STEP, "conclusion": "success"},
                    {"name": "Restore, build, test and audit", "conclusion": "skipped"},
                    {"name": "Refresh backend advisory audit", "conclusion": "success"}])
        response = {"workflow_runs": [prior(gate, 95, intermediate), prior(gate)]}
        with patch.object(policy, "api", side_effect=[response, partial, jobs(gate)]):
            self.assertEqual(policy.recent_baseline(REPO, gate, HEAD, 100, NOW, "ubuntu-26.04")["sha"], BASE)
        with patch.object(policy, "api", side_effect=[{"workflow_runs": [prior(gate, 95, intermediate)]}, partial]):
            self.assertIsNone(policy.recent_baseline(REPO, gate, HEAD, 100, NOW, "ubuntu-26.04"))

    def test_explicit_editorial_dispatch_and_production_run_is_not_ci_evidence(self):
        with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(
                policy, "api", return_value={"object": {"sha": HEAD}}), patch.object(
                policy, "recent_baseline", return_value={"sha": BASE}), patch.object(
                policy, "prove_scope", return_value={"input_hash": "same"}):
            result = policy.plan("backend", ENV | {"GITHUB_EVENT_NAME": "workflow_dispatch", "EDITORIAL_SHA": HEAD}, NOW)
            self.assertEqual(result["mode"], "reuse")
        for override in ({"EDITORIAL_SHA": BASE}, {"GITHUB_REF": "refs/heads/feature"}):
            with self.assertRaisesRegex(RuntimeError, "SHA/ref mismatch"):
                policy.plan("backend", ENV | {"GITHUB_EVENT_NAME": "workflow_dispatch", "EDITORIAL_SHA": HEAD} | override, NOW)
        gate = "backend"
        release_sha = "c" * 40
        release_run = prior(gate, 95, release_sha, event="workflow_dispatch")
        release_jobs = jobs(gate, sha=release_sha, run_id=95, conclusion="skipped")
        release_jobs["jobs"] += [{"name": name, "head_sha": release_sha, "conclusion": "success"}
                                 for name in ("Validate release candidate", "Verify complete release")]
        release_jobs["total_count"] = 3
        full_run = prior(gate, event="workflow_dispatch")
        with patch.object(policy, "api", side_effect=[{"workflow_runs": [release_run, full_run]}, release_jobs, jobs(gate)]):
            self.assertEqual(policy.recent_baseline(REPO, gate, HEAD, 100, NOW, "ubuntu-26.04")["sha"], BASE)
        release_jobs["jobs"][2]["conclusion"] = "failure"
        with patch.object(policy, "api", side_effect=[{"workflow_runs": [release_run, full_run]}, release_jobs]):
            self.assertIsNone(policy.recent_baseline(REPO, gate, HEAD, 100, NOW, "ubuntu-26.04"))

    def test_pr_manual_and_retry_preserve_full(self):
        for override in ({"GITHUB_EVENT_NAME": "pull_request"}, {"GITHUB_EVENT_NAME": "workflow_dispatch"},
                         {"GITHUB_REF": "refs/heads/feature"}, {"GITHUB_REF_PROTECTED": "false"}, {"GITHUB_RUN_ATTEMPT": "2"}):
            with patch.object(policy, "api") as api:
                self.assertEqual(policy.plan("backend", ENV | override, NOW)["mode"], "full")
                api.assert_not_called()

    def test_main_sha_mismatch_blocks_and_missing_proof_falls_back(self):
        with patch.object(policy, "git", return_value=BASE.encode()):
            with self.assertRaisesRegex(RuntimeError, "SHA mismatch"):
                policy.plan("backend", ENV, NOW)
        with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(policy, "api", return_value={"object": {"sha": BASE}}):
            with self.assertRaisesRegex(RuntimeError, "main advanced"):
                policy.plan("backend", ENV, NOW)
        with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(policy, "api", return_value={"object": {"sha": HEAD}}), patch.object(policy, "recent_baseline", return_value=None):
            self.assertEqual(policy.plan("backend", ENV, NOW)["mode"], "full")

    def test_reuse_and_incremental_require_scope_and_recheck(self):
        scope = {"input_hash": "same", "base_input_hash": "same", "changes": [CATALOG], "urls": ["http://127.0.0.1:8080/en/"]}
        for gate, mode in (("backend", "reuse"), ("terraform", "reuse"), ("accessibility", "incremental")):
            with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(policy, "api", return_value={"object": {"sha": HEAD}}), patch.object(policy, "recent_baseline", return_value={"sha": BASE}), patch.object(policy, "prove_scope", return_value=scope):
                self.assertEqual(policy.plan(gate, ENV, NOW)["mode"], mode)
        with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(policy, "api", return_value={"object": {"sha": HEAD}}), patch.object(policy, "recent_baseline", return_value={"sha": BASE}), patch.object(policy, "prove_scope", side_effect=ValueError("mixed")):
            self.assertEqual(policy.plan("backend", ENV, NOW)["mode"], "full")
        with patch.object(policy, "git", side_effect=[HEAD.encode(), b""]), patch.object(policy, "api", side_effect=[{"object": {"sha": HEAD}}, {"object": {"sha": BASE}}]), patch.object(policy, "recent_baseline", return_value={"sha": BASE}), patch.object(policy, "prove_scope", return_value=scope):
            with self.assertRaisesRegex(RuntimeError, "main advanced"):
                policy.plan("backend", ENV, NOW)


if __name__ == "__main__":
    unittest.main()
