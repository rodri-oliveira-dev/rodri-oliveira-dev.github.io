import importlib.util
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("payload", Path(__file__).with_name("indexnow-payload.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
BASE, HEAD = "a" * 40, "b" * 40
KEY = "12345678abcdef"
REPO = "owner/repo"


def sitemap(routes):
    return '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(
        f'<url><loc>{p.ORIGIN}{route}</loc><lastmod>{day}</lastmod></url>' for route, day in routes.items()) + '</urlset>'


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.routes = {route: "2026-12-01" for pair in p.PAGES.values() for route in pair}
        self.before = {"sitemap.xml": sitemap(self.routes), "newsletter/feed.xml": "<rss><channel/></rss>"}
        self.before.update({path: "[]" for path in p.CATALOGS})
        self.after = self.before.copy()

    def select(self, changes, fallback=False, worker=True):
        return p.select(BASE, HEAD, changes, lambda sha, path: (self.before if sha == BASE else self.after)[path], lambda: worker, fallback)

    def test_each_language_and_rss_batch_never_submit_external_articles(self):
        for languages in (("en",), ("es-419",), ("pt-BR",), ("en", "es-419")):
            with self.subTest(languages=languages):
                self.after = self.before.copy()
                changes = set()
                for path, language in p.CATALOGS.items():
                    if language in languages:
                        self.after[path] = json.dumps([{"url": "https://example.org/article", "language": language}])
                        changes.add(path)
                self.assertEqual(self.select(changes), ("incremental", sorted(p.ORIGIN + route for lang in languages for route in p.PAGES[lang])))

    def test_cross_language_update_and_removal(self):
        path = "assets/data/devto-articles.json"
        self.before[path] = json.dumps([{"url": "https://dev.to/a", "language": "en"}])
        self.after[path] = json.dumps([{"url": "https://dev.to/a", "language": "es-419"}])
        self.assertEqual(self.select({path})[1], sorted([p.ORIGIN + route for route in ("/en/",)]))
        self.after[path] = "[]"
        self.assertEqual(self.select({path})[1], sorted(p.ORIGIN + route for route in p.PAGES["en"]))

    def test_sitemap_add_update_remove_and_feed_deduplicate(self):
        self.before["sitemap.xml"] = sitemap(self.routes | {"/removed/": "2026-12-01"})
        self.after["sitemap.xml"] = sitemap(self.routes | {"/new/": "2026-12-08", "/": "2026-12-08"})
        self.after["newsletter/feed.xml"] = "<rss><channel><title>Updated</title></channel></rss>"
        mode, urls = self.select({"sitemap.xml", "index.html", "removed/index.html", "new/index.html", "newsletter/feed.xml"})
        self.assertEqual(mode, "incremental")
        self.assertEqual(urls, sorted([p.ORIGIN + route for route in ("/", "/removed/", "/new/")] + [p.FEED]))

    def test_unknown_requires_explicit_full_and_includes_deleted_routes(self):
        self.before["sitemap.xml"] = sitemap(self.routes | {"/removed/": "2026-12-01"})
        with self.assertRaisesRegex(ValueError, "Unmapped"):
            self.select({"assets/global.css"})
        self.assertEqual(self.select({"assets/global.css"}, True), ("full-fallback", sorted([p.ORIGIN + route for route in self.routes | {"/removed/": ""}] + [p.FEED])))
        with self.assertRaises(ValueError):
            self.select({"sw.js"}, worker=False)

    def test_no_change_including_generated_worker_and_internal_docs(self):
        self.assertEqual(self.select(set()), ("no-change", []))
        self.assertEqual(self.select({"README.md", "sw.js"}), ("no-change", []))

    def test_wrong_host_and_ambiguous_xml_block_even_with_fallback(self):
        for url in ("https://elsewhere.org/", p.ORIGIN + "/../evil", p.ORIGIN + "/?x=1", p.ORIGIN + "/%2e", p.ORIGIN + "//evil"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                p.canonical(url)
        for text in (self.before["sitemap.xml"].replace(p.ORIGIN, "https://elsewhere.org"), "<urlset/>", "<!DOCTYPE foo><foo/>"):
            self.after["sitemap.xml"] = text
            with self.assertRaises(ValueError):
                self.select({"assets/global.css"}, True)

    def test_real_git_diff_selects_same_day_html_update(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path.cwd()
            try:
                os.chdir(directory)
                p.git("init", "-b", "main")
                p.git("config", "user.name", "Fixture")
                p.git("config", "user.email", "fixture@example.invalid")
                for name, content in self.before.items():
                    path = Path(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content)
                Path("index.html").write_text("before")
                p.git("add", ".")
                p.git("commit", "-m", "base")
                base = p.git("rev-parse", "HEAD").decode().strip()
                Path("index.html").write_text("after")
                p.git("commit", "-am", "update")
                head = p.git("rev-parse", "HEAD").decode().strip()
                changes = set(p.git("diff", "--name-only", base, head).decode().splitlines())
                self.assertEqual(p.select(base, head, changes, p.read_at, lambda: True), ("incremental", [p.ORIGIN + "/"]))
            finally:
                os.chdir(cwd)


class PublicationTests(unittest.TestCase):
    def test_requires_adjacent_prior_deployment_release_and_ancestry(self):
        api = Mock()
        current = {"id": 42, "sha": HEAD}
        prior = {"id": 40, "sha": BASE, "ref": "main", "task": "deploy", "environment": "github-pages"}
        api.resolve_publication.return_value = (current, {"state": "success", "id": 43, "created_at": "2026-12-08T12:00:00Z"}, {"tag_name": "1.2.4", "id": 44})
        api.published_release_for.return_value = {"tag_name": "1.2.3", "id": 41}
        api.api.side_effect = [[current, prior], [{"state": "inactive"}, {"state": "success", "id": 39, "created_at": "2026-12-08T11:00:00Z"}]]
        with patch.object(p, "git") as git:
            proof = p.publication(REPO, HEAD, "1.2.4", BASE, "40", api)
            self.assertEqual(proof["previous_deployment"], 40)
            self.assertEqual(proof["previous_status"], 39)
            self.assertEqual(proof["previous_release"], 41)
            git.assert_called_once_with("merge-base", "--is-ancestor", BASE, HEAD)
        for inventory in ([{"id": 44}, current, prior], [current, {"id": 41}, prior], [current, prior | {"sha": HEAD}], [current]):
            api.api.side_effect = [inventory]
            with self.assertRaises(ValueError):
                p.publication(REPO, HEAD, "1.2.4", BASE, "40", api)
        api.api.side_effect = [[current, prior], [{"state": "inactive"}]]
        with self.assertRaises(ValueError):
            p.publication(REPO, HEAD, "1.2.4", BASE, "40", api)

        api.api.side_effect = [[current, prior], [{"state": "success", "id": 39, "created_at": "2026-12-08T13:00:00Z"}]]
        with self.assertRaisesRegex(ValueError, "after current"):
            p.publication(REPO, HEAD, "1.2.4", BASE, "40", api)

    def test_full_still_requires_current_confirmed_publication(self):
        api = Mock()
        api.resolve_publication.return_value = ({"id": 42}, {"state": "success", "id": 43, "created_at": "2026-12-08T12:00:00Z"}, {"tag_name": "1.2.4", "id": 44})
        api.api.return_value = [{"id": 42}]
        self.assertEqual(p.publication(REPO, HEAD, "", "", "", api)["deployment"], 42)
        api.resolve_publication.side_effect = RuntimeError("unpublished")
        with self.assertRaises(RuntimeError):
            p.publication(REPO, HEAD, "", "", "", api)


class MainTests(unittest.TestCase):
    def test_historical_recovery_rechecks_protected_main_without_rewriting_sha(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {"INDEXNOW_MODE": "submit", "INDEXNOW_SCOPE": "full", "INDEXNOW_FALLBACK": "block",
                   "INDEXNOW_KEY": KEY, "RELEASE_SHA": BASE, "RELEASE_TAG": "1.2.3", "GITHUB_SHA": HEAD,
                   "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true", "GITHUB_RUN_ATTEMPT": "1",
                   "GITHUB_WORKFLOW_REF": f"{REPO}/.github/workflows/recover-release.yml@refs/heads/main",
                   "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REPOSITORY": REPO,
                   "GITHUB_STEP_SUMMARY": str(Path(directory) / "summary.md")}
            api = Mock()
            api.load_domain_config.return_value = {"canonicalOrigin": p.ORIGIN}
            api.api.return_value = {"object": {"sha": HEAD}}
            files = {KEY + ".txt": KEY, "sitemap.xml": sitemap({"/": "2026-12-01"}),
                     "newsletter/feed.xml": "<rss><channel/></rss>"}
            with (patch.object(p, "git", side_effect=[BASE.encode(), b"", b""]) as git,
                  patch.object(p, "load", return_value=api),
                  patch.object(p, "publication", return_value={"deployment": 42}) as publication,
                  patch.object(p, "read_at", side_effect=lambda sha, path: files[path])):
                urls, key, recheck = p.plan(env)
                git.assert_any_call("merge-base", "--is-ancestor", BASE, HEAD)
                self.assertEqual(key, KEY)
                self.assertIn(p.ORIGIN + "/", urls)
                self.assertEqual(publication.call_args.args[1:3], (BASE, "1.2.3"))
                recheck()
                api.api.return_value = {"object": {"sha": "c" * 40}}
                with self.assertRaisesRegex(RuntimeError, "Main advanced"):
                    recheck()
            for override in ({"GITHUB_RUN_ATTEMPT": "2"}, {"GITHUB_WORKFLOW_REF": "other"},
                             {"GITHUB_REF_PROTECTED": "false"}):
                with patch.object(p, "git", side_effect=[BASE.encode(), b""]):
                    with self.assertRaises(ValueError):
                        p.plan(env | override)

    def test_main_no_change_and_rejects_missing_proof_key_or_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary.md"
            env = {"INDEXNOW_MODE": "submit", "INDEXNOW_SCOPE": "incremental", "INDEXNOW_FALLBACK": "block",
                   "INDEXNOW_KEY": KEY, "RELEASE_SHA": HEAD, "BASE_SHA": BASE, "BASE_DEPLOYMENT_ID": "40",
                   "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true", "GITHUB_EVENT_NAME": "workflow_dispatch",
                   "GITHUB_SHA": HEAD, "GITHUB_REPOSITORY": REPO, "GITHUB_STEP_SUMMARY": str(summary)}
            domain = Mock()
            domain.load_domain_config.return_value = {"canonicalOrigin": p.ORIGIN}
            proof = {"deployment": 42, "head": HEAD}
            snapshot = {"sitemap.xml": sitemap({"/": "2026-12-01"}), "newsletter/feed.xml": "<rss><channel/></rss>",
                        ".github/site-domain.json": json.dumps({"canonicalOrigin": p.ORIGIN}), KEY + ".txt": KEY + "\n"}
            with patch.dict(os.environ, env, clear=True), patch.object(p, "git", side_effect=[HEAD.encode(), b"", b""]), patch.object(p, "load", return_value=domain), patch.object(p, "publication", return_value=proof) as publication, patch.object(p, "read_at", side_effect=lambda sha, path: snapshot[path]), patch.object(p, "notify", wraps=p.notify) as notify:
                p.main()
                self.assertEqual(publication.call_count, 2)
                self.assertEqual(notify.call_args.args[0], [])
                self.assertIn("no-change", summary.read_text())
            for overrides in ({"BASE_SHA": ""}, {"GITHUB_REF_PROTECTED": "false"}):
                with patch.dict(os.environ, env | overrides, clear=True), patch.object(p, "git", side_effect=[HEAD.encode(), b""]), patch.object(p, "notify") as notify:
                    with self.assertRaises(ValueError):
                        p.main()
                    notify.assert_not_called()
            with patch.dict(os.environ, env, clear=True), patch.object(p, "git", side_effect=[HEAD.encode(), b""]), patch.object(p, "load", return_value=domain), patch.object(p, "read_at", return_value="wrong"), patch.object(p, "publication") as publication:
                with self.assertRaisesRegex(ValueError, "ownership"):
                    p.main()
                publication.assert_not_called()


class HttpTests(unittest.TestCase):
    def test_no_change_has_no_http_calls(self):
        http, check = Mock(), Mock()
        self.assertEqual(p.notify([], KEY, check, http), "no-change")
        http.assert_not_called()
        check.assert_not_called()

    def test_success_after_explicit_throttling(self):
        urls = [p.ORIGIN + "/en/"]
        http = Mock(side_effect=[(200, KEY.encode()), (429, b""), (429, b""), (202, b"")])
        check, sleep = Mock(), Mock()
        self.assertEqual(p.notify(urls, KEY, check, http, sleep), "accepted-http-202")
        self.assertEqual(check.call_count, 3)
        posts = http.call_args_list[1:]
        self.assertTrue(all(call.args == posts[0].args for call in posts))
        self.assertEqual(json.loads(posts[0].args[1])["urlList"], urls)
        self.assertEqual(posts[0].args[0], p.ENDPOINT)

    def test_ownership_and_permanent_http_error_fail_without_retries(self):
        http = Mock(return_value=(200, b"wrong"))
        with self.assertRaisesRegex(RuntimeError, "ownership"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(), http, Mock())
        self.assertEqual(http.call_count, 1)
        http = Mock(side_effect=[(200, KEY.encode()), urllib.error.HTTPError(p.ENDPOINT, 403, "forbidden", {}, None)])
        with self.assertRaisesRegex(RuntimeError, "403"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(), http, Mock())
        self.assertEqual(http.call_count, 2)

    def test_retry_exhaustion_and_superseded_publication_are_observable(self):
        http = Mock(side_effect=[(200, KEY.encode()), (429, b""), (429, b""), (429, b"")])
        with self.assertRaisesRegex(RuntimeError, "exhausted"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(), http, Mock())
        self.assertEqual(http.call_count, 4)
        http = Mock(return_value=(200, KEY.encode()))
        with self.assertRaisesRegex(RuntimeError, "superseded"):
            p.notify([p.ORIGIN + "/"], KEY, Mock(side_effect=RuntimeError("superseded")), http, Mock())
        self.assertEqual(http.call_count, 1)

    def test_throttle_respects_provider_delay_or_defers_to_operator(self):
        urls = [p.ORIGIN + "/"]
        for delay in (12, 60):
            with self.subTest(delay=delay):
                throttle = urllib.error.HTTPError(p.ENDPOINT, 429, "limited", {"Retry-After": str(delay)}, None)
                http = Mock(side_effect=[(200, KEY.encode()), throttle, (202, b"")])
                sleep = Mock()
                if delay == 12:
                    self.assertEqual(p.notify(urls, KEY, Mock(), http, sleep), "accepted-http-202")
                    sleep.assert_called_once_with(12)
                else:
                    with self.assertRaises(p.NotSubmitted):
                        p.notify(urls, KEY, Mock(), http, sleep)
                    sleep.assert_not_called()
                    self.assertEqual(http.call_count, 2)


if __name__ == "__main__":
    unittest.main()
