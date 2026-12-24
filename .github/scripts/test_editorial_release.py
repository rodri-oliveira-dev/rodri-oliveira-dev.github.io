"""Read-only classification with real Git and isolated deterministic fixture renderers."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlsplit


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load("editorial-release")
scope = load("editorial-validation")
site = load("site-only-release")
ROOT = Path(__file__).resolve().parents[2]
REPO = "owner/repo"
BASE, HEAD, FULL = (char * 40 for char in "abc")


def fixture_policy():
    return json.loads((ROOT / release.POLICY_PATH).read_text(encoding="utf-8"))


def valid_url(url, source):
    hosts = {"linkedin": "www.linkedin.com", "devto": "dev.to", "hashnode": "rodri-oliveira-dev.hashnode.dev"}
    parts = urlsplit(url)
    return url if parts.scheme == "https" and parts.hostname == hosts[source] else ""


class ClassificationTests(unittest.TestCase):
    def setUp(self):
        self.site = Mock()
        self.site.release.version.side_effect = lambda tag: tuple(map(int, tag.split(".")))
        self.site.publication.resolve_publication.return_value = (
            {"sha": BASE, "id": 10}, {"id": 11, "state": "success"}, {"id": 12, "tag_name": "1.2.3"})
        self.site.publication.tag_sha.return_value = BASE
        self.site.publication.api.side_effect = lambda repo, path: ([{"id": 10}] if path.startswith("deployments") else
            [{"tag_name": "1.2.3", "draft": False, "prerelease": False}])
        self.site.latest_full_release.return_value = {"id": 8, "run_attempt": 2, "head_sha": FULL}

    def test_baselines_require_exact_latest_publication_and_full_ancestry(self):
        with patch.object(release, "ancestor", return_value=True):
            result = release.baseline(REPO, HEAD, self.site)
            self.assertEqual((result["published_sha"], result["full_sha"], result["full_run_attempt"]), (BASE, FULL, 2))
            self.site.publication.api.side_effect = lambda repo, path: [{"id": 11}] if path.startswith("deployments") else []
            with self.assertRaisesRegex(ValueError, "superseded"):
                release.baseline(REPO, HEAD, self.site)
            self.site.publication.api.side_effect = lambda repo, path: [{"id": 10}] if path.startswith("deployments") else [{"tag_name": "1.2.4"}]
            with self.assertRaisesRegex(ValueError, "Latest stable release"):
                release.baseline(REPO, HEAD, self.site)
            self.site.publication.tag_sha.return_value = HEAD
            with self.assertRaisesRegex(ValueError, "tag"):
                release.baseline(REPO, HEAD, self.site)
        self.site.publication.tag_sha.return_value = BASE
        self.site.publication.api.side_effect = lambda repo, path: [{"id": 10}] if path.startswith("deployments") else [{"tag_name": "1.2.3"}]
        with patch.object(release, "ancestor", return_value=False), self.assertRaisesRegex(ValueError, "ancestry"):
            release.baseline(REPO, HEAD, self.site)

    def test_main_requires_exact_clean_protected_checkout(self):
        env = {"GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true", "GITHUB_SHA": HEAD}
        with patch.dict(os.environ, env, clear=True), patch.object(release, "git", side_effect=[HEAD, ""]), patch.object(self.site.release, "api", side_effect=[HEAD, "workflow"]):
            release.require_main(REPO, HEAD, self.site)
        for changes in ({"GITHUB_REF": "refs/heads/feature"}, {"GITHUB_REF_PROTECTED": "false"}, {"GITHUB_SHA": BASE}):
            with patch.dict(os.environ, env | changes, clear=True), self.assertRaises(RuntimeError):
                release.require_main(REPO, HEAD, self.site)
        for checkout, remote in ((BASE, HEAD), (HEAD, BASE)):
            with patch.dict(os.environ, env, clear=True), patch.object(release, "git", side_effect=[checkout, ""]), patch.object(self.site.release, "api", return_value=remote), self.assertRaises(RuntimeError):
                release.require_main(REPO, HEAD, self.site)
        with patch.dict(os.environ, env, clear=True), patch.object(release, "git", side_effect=[HEAD, " M index.html"]), self.assertRaises(RuntimeError):
            release.require_main(REPO, HEAD, self.site)

    def test_site_full_unknown_and_worker_classification(self):
        for path, category, expected in (("curriculo/index.html", "eligible", "site"), ("assets/css/site.css", "eligible", "site"),
                ("backend/a.cs", "protected", "full"), ("infra/main.tf", "protected", "full"),
                (".github/workflows/deploy-pages.yml", "protected", "full"), ("unknown.txt", "unknown", "blocked")):
            with self.subTest(path=path):
                self.site.changed_paths.return_value = [path]
                self.site.classify_changes.return_value = {path: (category, "fixture", "fixture")}
                self.assertEqual(release.classify_site(self.site, scope, FULL, HEAD)[0], expected)
        for categories, expected in (({"backend/a.cs": "protected", "unknown.txt": "unknown"}, "blocked"),
                                     ({"backend/a.cs": "protected", "infra/main.tf": "protected"}, "full")):
            with self.subTest(categories=categories):
                self.site.changed_paths.return_value = list(categories)
                self.site.classify_changes.return_value = {path: (category, "fixture", "fixture") for path, category in categories.items()}
                self.assertEqual(release.classify_site(self.site, scope, FULL, HEAD)[0], expected)
        self.site.changed_paths.return_value = ["sw.js"]
        for status, templates, expected in (("eligible", [], "site"), ("protected", ["same", "same"], "blocked"), ("protected", ["a", "b"], "full")):
            self.site.classify_changes.return_value = {"sw.js": (status, "worker", "fixture")}
            self.site.revision.worker_template.side_effect = templates
            with patch.object(scope, "read_at", side_effect=["old", "new"]):
                self.assertEqual(release.classify_site(self.site, scope, FULL, HEAD)[0], expected)

    def test_scheduled_classification_reports_protected_and_unknown_paths(self):
        protected = [".gitattributes", ".github/dependabot.yml", "edge/cloudflare-worker/src/index.ts"]
        for extra, expected in (([], "full"), (["unknown.txt"], "blocked")):
            with self.subTest(extra=extra):
                paths = protected + [".github/scripts/test-pwa-ux-regressions.cjs"] + extra
                self.site.changed_paths.return_value = paths
                self.site.classify_changes.return_value = {
                    path: site.classify_path(path) for path in paths}
                evidence = {"published_sha": BASE, "full_sha": FULL}
                with patch.object(release, "require_main"), patch.object(
                    release, "policy", return_value=(fixture_policy(), "policy")
                ), patch.object(release, "baseline", return_value=evidence):
                    result = release.classify(REPO, HEAD, self.site, scope)
                self.assertEqual(result["classification"], expected)
                self.assertEqual(result["protected_paths"], sorted(protected))
                self.assertEqual(result["unclassified_paths"], extra)
                self.assertEqual(result["path_findings"][".gitattributes"]["category"], "repository automation")
                self.assertEqual(result["path_findings"]["edge/cloudflare-worker/src/index.ts"]["category"], "edge worker")
                self.assertNotIn(".github/scripts/test-pwa-ux-regressions.cjs", result["path_findings"])
                self.assertNotIn("authorized", result)

    def test_classification_rechecks_baseline_and_main_and_never_authorizes(self):
        evidence = {"published_sha": BASE, "full_sha": FULL, "deployment_id": 10}
        snapshots = [{"index.html": "a"}, {"index.html": "b"}]
        with patch.object(release, "require_main") as main, patch.object(release, "policy", return_value=(fixture_policy(), "policy")), patch.object(release, "baseline", return_value=evidence) as baseline, patch.object(release, "classify_site", return_value=("site", {"index.html": ("eligible", "fixture", "fixture")}, "site")), patch.object(scope, "tree", side_effect=snapshots):
            result = release.classify(REPO, HEAD, self.site, scope)
            self.assertEqual(result["classification"], "site")
            self.assertEqual(main.call_count, 3)
            self.assertEqual(baseline.call_count, 2)
            self.assertNotIn("authorized", result)
        with patch.object(release, "require_main"), patch.object(release, "policy", return_value=(fixture_policy(), "policy")), patch.object(release, "baseline", side_effect=[evidence, evidence | {"deployment_id": 99}]), patch.object(release, "classify_site", return_value=("site", {}, "site")), patch.object(scope, "tree", side_effect=snapshots):
            self.assertEqual(release.classify(REPO, HEAD, self.site, scope)["classification"], "blocked")
        with patch.object(release, "require_main", side_effect=RuntimeError("stale")):
            self.assertEqual(release.classify(REPO, HEAD, self.site, scope)["failed_phase"], "candidate")

    def test_already_published_is_no_change_and_missing_baseline_blocks(self):
        with patch.object(release, "require_main"), patch.object(release, "policy", return_value=(fixture_policy(), "policy")), patch.object(release, "baseline", return_value={"published_sha": HEAD, "full_sha": FULL}), patch.object(release, "classify_site", return_value=("site", {}, "site")):
            self.assertTrue(release.classify(REPO, HEAD, self.site, scope)["no_change"])
        with patch.object(release, "require_main"), patch.object(release, "policy", return_value=(fixture_policy(), "policy")), patch.object(release, "baseline", side_effect=ValueError("missing")):
            self.assertEqual(release.classify(REPO, HEAD, self.site, scope)["classification"], "blocked")

    def test_read_only_query_reports_profiles_using_preflight_policy(self):
        catalog = "assets/data/newsletter-articles.json"
        for paths, expected, workflow in (
            ([catalog], "Editorial Only", "deploy-editorial.yml"),
            (["index.html"], "Site Only", "deploy-site.yml"),
            (["backend/a.cs"], "Full", "deploy-pages.yml"),
            (["unknown.txt"], None, None),
            (["backend/a.cs", "unknown.txt"], "Full, sujeito à revisão de caminhos não classificados", None),
        ):
            with self.subTest(paths=paths):
                self.site.changed_paths.return_value = paths
                self.site.classify_changes.side_effect = lambda base, changed: {
                    path: site.classify_path(path) for path in changed}
                baseline = {"published_sha": BASE, "full_sha": FULL, "full_run_id": 42, "tag": "1.2.3"}
                with (patch.object(release, "require_query_main") as main,
                      patch.object(release, "require_main") as action_context,
                      patch.object(release, "policy", return_value=(fixture_policy(), "policy")),
                      patch.object(release, "baseline", return_value=baseline),
                      patch.object(scope, "tree", side_effect=[{}, {path: "fixture" for path in paths}]),
                      patch.object(scope, "classify", return_value=paths if paths == [catalog] else None),
                      patch.object(scope, "read_at", return_value=b"same"),
                      patch.object(scope, "strip_home", return_value=b"same"),
                      patch.object(release, "editorial_history", return_value=[7])):
                    result = release.classify(REPO, HEAD, self.site, scope, query=True)
                report = release.query_report(REPO, result)
                self.assertEqual(report["head"], HEAD)
                self.assertEqual(report["full_sha"], FULL)
                self.assertEqual(report["changed_since_publication"], sorted(paths))
                self.assertEqual(report["protected_paths"], [path for path in paths if path.startswith("backend/")])
                self.assertEqual(report["unclassified_paths"], [path for path in paths if path == "unknown.txt"])
                self.assertEqual(report["required_profile"], expected)
                self.assertEqual(main.call_count, 3)
                action_context.assert_not_called()
                if workflow is None:
                    self.assertNotIn("dispatch_cli", report)
                else:
                    self.assertIn(f"gh workflow run {workflow} --repo {REPO}", report["dispatch_cli"])
                    if workflow != "deploy-pages.yml":
                        self.assertIn(f"expected_sha={HEAD}", report["dispatch_cli"])

    def test_query_does_not_trust_an_unprotected_or_stale_branch(self):
        for branch in ({"protected": False, "commit": {"sha": HEAD}},
                       {"protected": True, "commit": {"sha": BASE}}):
            self.site.publication.api.side_effect = None
            self.site.publication.api.return_value = branch
            with self.assertRaisesRegex(RuntimeError, "exact protected main"):
                release.require_query_main(REPO, HEAD, self.site)

    def test_query_cli_keeps_diagnostics_out_of_its_json(self):
        def classify(*args, **kwargs):
            print("Replay diagnostic")
            return {"classification": "editorial", "head": HEAD}

        stdout, stderr = StringIO(), StringIO()
        args = ["editorial-release.py", "query", "--repo", REPO, "--sha", HEAD]
        with (patch.object(sys, "argv", args), patch.dict(os.environ, {"GH_TOKEN": "fixture"}),
              patch.object(release, "classify", side_effect=classify),
              redirect_stdout(stdout), redirect_stderr(stderr)):
            self.assertEqual(release.main(), 0)
        self.assertEqual(json.loads(stdout.getvalue())["required_profile"], "Editorial Only")
        self.assertEqual(stderr.getvalue(), "Replay diagnostic\n")

    def test_rebase_replay_seam_preserves_normal_generation_order(self):
        rebase = load("editorial-rebase")
        expected = ["render-newsletter.py", "generate-newsletter-feed.py", "render-editorial-library.py", "sync-seo.py", "pwa_revision.py", "pwa_revision.py"]
        with patch.object(Path, "read_text", return_value='[{"title":"fixture"}]'), patch.object(rebase.subprocess, "run") as normal:
            rebase.main("newsletter")
        def scripts(calls):
            return [Path(call.args[0][1]).name for call in calls if call.args[0][0] == sys.executable]
        self.assertEqual(scripts(normal.call_args_list), expected)
        callback = Mock()
        with patch.object(Path, "read_text", return_value='[{"title":"fixture"}]'), patch.object(rebase.subprocess, "run") as replay:
            rebase.main("newsletter", seo_runner=callback)
        self.assertEqual(scripts(replay.call_args_list), [name for name in expected if name != "sync-seo.py"])
        callback.assert_called_once_with()
        self.assertEqual(normal.call_args_list[0], replay.call_args_list[0])
        self.assertEqual(normal.call_args_list[-1], replay.call_args_list[-1])

    def test_policy_exact_paths_and_sources(self):
        with patch.object(release, "POLICY_PATH", str(ROOT / release.POLICY_PATH)):
            data, digest = release.policy(scope)
        self.assertEqual(len(digest), 64)
        self.assertEqual(set(data["paths"]), scope.EDITORIAL)
        self.assertEqual(release.source_names(data, "automation/sync-rss-articles"), {"devto", "hashnode"})
        self.assertEqual(release.source_names(data, "automation/import-newsletter-article-42"), {"linkedin"})
        self.assertEqual(release.source_names(data, "automation/import-newsletter-article-42-extra"), set())


class GitProofTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = Path.cwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.data = fixture_policy()
        self.rows = {}
        for file, (source, lang) in scope.CATALOGS.items():
            base = {"linkedin": "https://www.linkedin.com/pulse/", "devto": "https://dev.to/rodri-oliveira-dev/", "hashnode": "https://rodri-oliveira-dev.hashnode.dev/"}[source]
            self.rows[file] = [{"title": "old", "url": base + "old", "language": lang,
                "publishedAt": "2026-12-01" if source == "linkedin" else "2026-12-01T00:00:00Z"}]
            self.write(file, json.dumps(self.rows[file]))
        for home, marker in scope.HOME_MARKERS.items():
            self.write(home, f"<main><!-- {marker}:START -->old<!-- {marker}:END --></main>\n<!-- SEO_STRUCTURED_DATA:START -->old<!-- SEO_STRUCTURED_DATA:END -->\n")
        self.write("newsletter/feed.xml", "feed\n")
        self.write("sitemap.xml", '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.invalid/</loc><lastmod>2026-12-01</lastmod></url></urlset>\n')
        self.write("sw.js", "worker revision\n")
        self.write(".github/scripts/editorial-rebase.py", '''from pathlib import Path
import json
import html
def main(source, rss_sources=(), seo_runner=None):
    sources = {'linkedin': 'newsletter', 'devto': 'devto', 'hashnode': 'hashnode'}
    for selected in (['linkedin'] if source == 'newsletter' else rss_sources):
        rows = json.loads(Path('assets/data/'+sources[selected]+'-articles.json').read_text())
        title = html.escape(rows[-1]['title'])
        if selected == 'linkedin':
            Path('index.html').write_text(f'<main><!-- NEWSLETTER_ARTICLES:START -->{title}<!-- NEWSLETTER_ARTICLES:END --></main>\\n<!-- SEO_STRUCTURED_DATA:START -->old<!-- SEO_STRUCTURED_DATA:END -->\\n')
    seo_runner()
    Path('sw.js').write_text('worker revision generated\\n')
''')
        self.write(".github/scripts/sync-seo.py", '''from datetime import datetime, timezone
from pathlib import Path
def main():
    day = datetime.now(timezone.utc).date().isoformat()
    p = Path('sitemap.xml')
    p.write_text(p.read_text().replace('2026-12-01', day))
''')
        self.write(".github/scripts/editorial-validation.py", "def validate_generated(): pass\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], stderr=subprocess.STDOUT, text=True).strip()

    def write(self, file, content):
        path = Path(file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        with patch.dict(os.environ, {"GIT_AUTHOR_DATE": "2026-12-08T10:00:00Z", "GIT_COMMITTER_DATE": "2026-12-08T10:00:00Z"}):
            self.git("commit", "-m", "fixture")
        return self.git("rev-parse", "HEAD")

    def edit(self, sources):
        for file, (source, _) in scope.CATALOGS.items():
            if source in sources:
                row = self.rows[file][0]
                self.write(file, json.dumps([row, row | {"title": "<script>safe</script>", "url": row["url"].replace("old", "new")}]))
        subprocess.run([sys.executable, "-B", "-c", release.REPLAY, "2026-12-08", *sorted(sources)], check=True)
        return self.commit()

    def api(self, commit_sha, branch, **changes):
        details = {"number": 42, "state": "closed", "merged": True, "merged_at": "2026-12-08T10:00:01Z", "merge_commit_sha": commit_sha,
                   "head": {"repo": {"full_name": REPO}, "ref": branch, "sha": commit_sha}, "base": {"repo": {"full_name": REPO}, "ref": "main"}}
        details.update(changes)
        def get(repo, path):
            if path.endswith("/pulls?per_page=100"):
                return [details]
            if path == "pulls/42":
                return details
            return {"sha": commit_sha, "parents": [{"sha": self.base}], "commit": {"tree": {"sha": self.git("rev-parse", commit_sha + "^{tree}")}, "committer": {"date": "2026-12-08T10:00:00Z"}}}
        return get

    def prove(self, commit_sha, branch, **changes):
        with patch.object(scope, "load", return_value=Mock(valid_url=valid_url)):
            return release.editorial_history(REPO, self.base, commit_sha, self.data, scope, self.api(commit_sha, branch, **changes))

    def test_each_source_and_combined_rss_reconstruct_exact_tree(self):
        for sources, branch in (({"linkedin"}, "automation/import-newsletter-article-42"), ({"devto"}, "automation/sync-rss-articles"), ({"hashnode"}, "automation/sync-rss-articles"), ({"devto", "hashnode"}, "automation/sync-rss-articles")):
            with self.subTest(sources=sources):
                self.git("reset", "--hard", self.base)
                head = self.edit(sources)
                proof = self.prove(head, branch)
                self.assertEqual(proof[0]["sources"], sorted(sources))
                self.assertEqual(proof[0]["merge_sha"], head)
                self.assertEqual(self.git("status", "--porcelain"), "")

    def test_tampered_generated_seo_worker_and_retired_route_are_rejected(self):
        for path, value in (("en/index.html", "arbitrary-seo"), ("sw.js", "forged-hash"), ("en/publications/index.html", "retired route")):
            with self.subTest(path=path):
                self.git("reset", "--hard", self.base)
                self.edit({"devto"})
                if path.endswith("index.html") and path == "en/index.html":
                    self.write(path, Path(path).read_text().replace("-->old<!-- SEO_STRUCTURED_DATA:END", "-->" + value + "<!-- SEO_STRUCTURED_DATA:END"))
                else:
                    self.write(path, value)
                self.git("add", "-A")
                self.git("commit", "--amend", "--no-edit")
                expected = "not pure editorial" if path == "en/publications/index.html" else "[Rr]econstruction|Non-generated homepage change"
                with self.assertRaisesRegex(ValueError, expected):
                    self.prove(self.git("rev-parse", "HEAD"), "automation/sync-rss-articles")

    def test_forged_pr_branch_foreign_repo_and_direct_commit_rejected(self):
        head = self.edit({"devto"})
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.prove(head, "automation/sync-newsletter-articles")
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.prove(head, "automation/sync-rss-articles", head={"repo": {"full_name": "fork/repo"}, "ref": "automation/sync-rss-articles", "sha": head})
        with self.assertRaisesRegex(ValueError, "merged PR"):
            release.editorial_history(REPO, self.base, head, self.data, scope, lambda repo, path: [])

    def test_pr_head_tree_and_parent_must_match_squash_merge(self):
        original = self.edit({"devto"})
        self.git("commit", "--amend", "-m", "squash merge")
        merged = self.git("rev-parse", "HEAD")
        self.assertNotEqual(original, merged)
        pr = {"number": 9, "state": "closed", "merged": True, "merged_at": "2026-12-08T10:00:01Z", "merge_commit_sha": merged,
              "head": {"repo": {"full_name": REPO}, "ref": "automation/sync-rss-articles", "sha": original},
              "base": {"repo": {"full_name": REPO}, "ref": "main"}}
        commit = {"sha": original, "parents": [{"sha": self.base}],
                  "commit": {"tree": {"sha": self.git("rev-parse", original + "^{tree}")}, "committer": {"date": "2026-12-08T10:00:00Z"}}}
        with patch.object(scope, "load", return_value=Mock(valid_url=valid_url)):
            proof = release.editorial_history(REPO, self.base, merged, self.data, scope, Mock(side_effect=[[pr], pr, commit]))
            self.assertEqual(proof[0]["pr_head"], original)
            for invalid in (commit | {"parents": [{"sha": BASE}]}, commit | {"commit": commit["commit"] | {"tree": {"sha": BASE}}}):
                with self.assertRaisesRegex(ValueError, "exact parent"):
                    release.editorial_history(REPO, self.base, merged, self.data, scope, Mock(side_effect=[[pr], pr, invalid]))

    def test_mixed_and_transient_noneditorial_changes_rejected(self):
        self.write("assets/css/site.css", "body{}")
        self.commit()
        self.git("rm", "assets/css/site.css")
        self.commit()
        head = self.edit({"devto"})
        with self.assertRaisesRegex(ValueError, "Non-editorial change"):
            self.prove(head, "automation/sync-rss-articles")

    def test_two_accumulated_merges_must_each_have_provenance_and_replay(self):
        first = self.edit({"devto"})
        second = self.edit({"hashnode"})
        calls = []
        def api(repo, path):
            for number, sha, parent in ((10, first, self.base), (11, second, first)):
                pr = {"number": number, "state": "closed", "merged": True, "merged_at": "2026-12-08T10:00:01Z", "merge_commit_sha": sha,
                      "head": {"repo": {"full_name": REPO}, "ref": "automation/sync-rss-articles", "sha": sha},
                      "base": {"repo": {"full_name": REPO}, "ref": "main"}}
                if path == f"commits/{sha}/pulls?per_page=100":
                    calls.append(number)
                    return [pr]
                if path == f"pulls/{number}":
                    return pr
                if path == f"commits/{sha}":
                    return {"sha": sha, "parents": [{"sha": parent}], "commit": {"tree": {"sha": self.git("rev-parse", sha + "^{tree}")}, "committer": {"date": "2026-12-08T10:00:00Z"}}}
            raise AssertionError(path)
        with patch.object(scope, "load", return_value=Mock(valid_url=valid_url)):
            proof = release.editorial_history(REPO, self.base, second, self.data, scope, api)
            self.assertEqual([row["number"] for row in proof], [10, 11])
            self.assertEqual(calls, [10, 11])
            def incomplete(repo, path):
                return [] if path == f"commits/{second}/pulls?per_page=100" else api(repo, path)
            with self.assertRaisesRegex(ValueError, "merged PR"):
                release.editorial_history(REPO, self.base, second, self.data, scope, incomplete)

    def test_classification_proves_pure_and_blocks_malformed_editorial_modes(self):
        site = Mock()
        head = self.edit({"hashnode"})
        base_evidence = {"published_sha": self.base, "full_sha": self.base}
        site.publication.api.side_effect = self.api(head, "automation/sync-rss-articles")
        with patch.object(release, "require_main"), patch.object(release, "policy", return_value=(self.data, "policy")), patch.object(release, "baseline", return_value=base_evidence), patch.object(release, "classify_site", return_value=("site", {}, "site")), patch.object(scope, "load", return_value=Mock(valid_url=valid_url)):
            result = release.classify(REPO, head, site, scope)
            self.assertEqual(result["classification"], "editorial")
            self.assertEqual(result["prs"][0]["sources"], ["hashnode"])
            self.git("rm", "assets/data/hashnode-articles.json")
            broken = self.commit()
            self.assertEqual(release.classify(REPO, broken, site, scope)["classification"], "blocked")
            self.git("reset", "--hard", head)
            self.write("assets/css/site.css", "body{}")
            mixed = self.commit()
            self.assertEqual(release.classify(REPO, mixed, site, scope)["classification"], "site")

    def test_catalog_history_and_non_generated_home_are_rejected(self):
        head = self.edit({"devto"})
        file = "assets/data/devto-articles.json"
        self.write(file, json.dumps(json.loads(Path(file).read_text())[1:]))
        self.git("add", "-A")
        self.git("commit", "--amend", "--no-edit")
        with self.assertRaisesRegex(ValueError, "history removed"):
            self.prove(self.git("rev-parse", "HEAD"), "automation/sync-rss-articles")
        self.git("reset", "--hard", head)
        self.write("en/index.html", Path("en/index.html").read_text().replace("<main>", "<main><p>Manual</p>"))
        self.git("add", "-A")
        self.git("commit", "--amend", "--no-edit")
        with self.assertRaisesRegex(ValueError, "Non-generated homepage"):
            self.prove(self.git("rev-parse", "HEAD"), "automation/sync-rss-articles")


if __name__ == "__main__":
    unittest.main()
