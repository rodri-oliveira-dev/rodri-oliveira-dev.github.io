"""Cross-component, no-network release fixtures. No workflow is dispatched."""
import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


assembly = load('assemble-site')
smoke = load('editorial-smoke')
index = load('indexnow-payload')
routing = load('editorial-routing')
auth = load('release-authorization')
push = load('web-push-build')
REPO = 'owner/fixture'
KEY = 'fixture-key'


class IntegratedReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        for relative in assembly.PUBLIC_PATHS:
            path = self.source / relative
            if relative == '.well-known' or '.' not in path.name:
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.write_text('fixture', encoding='utf-8')
        for relative in assembly.PUBLIC_DOCS:
            self.write('docs/' + relative, b'public documentation')
        for relative in smoke.EDITORIAL | smoke.ESSENTIAL:
            self.write(relative, b'baseline')
        for relative in smoke.PDFS:
            # Synthetic bytes intentionally exercise custody, not PDF rendering.
            self.write(relative, b'%PDF-1.7\n' + b'fixture' * 2000)
        self.write('backend/internal.txt', b'not public')
        self.write('.github/private.txt', b'not public')
        self.write('newsletter/feed.xml', b'<rss version="2.0"><channel/></rss>')
        self.write('sitemap.xml', self.sitemap(set()))
        for path, language in index.CATALOGS.items():
            self.write(path, self.catalog(language, False))
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'core.hooksPath', os.devnull)
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture baseline')
        self.base = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.source, text=True).strip()

    def write(self, path, data):
        target = self.source / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def sitemap(self, changed):
        routes = [route for pair in index.PAGES.values() for route in pair] + ['/servicos/']
        return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(
            f'<url><loc>{index.ORIGIN}{route}</loc><lastmod>{"2026-12-09" if route in changed else "2026-12-08"}</lastmod></url>'
            for route in routes) + '</urlset>').encode()

    def catalog(self, language, changed):
        rows = [{'url': f'https://example.invalid/{language}/old', 'language': language, 'title': 'old'}]
        if changed:
            rows.append({'url': f'https://example.invalid/{language}/new', 'language': language, 'title': 'new'})
        return json.dumps(rows).encode()

    def candidate(self, languages):
        routes = set()
        for path, language in index.CATALOGS.items():
            if language in languages:
                self.write(path, self.catalog(language, True))
                for route in index.PAGES[language]:
                    routes.add(route)
                    self.write(route.lstrip('/') + 'index.html', ('rendered ' + language).encode())
        if 'pt-BR' in languages:
            self.write('newsletter/feed.xml', b'<rss version="2.0"><channel><item/></channel></rss>')
        self.write('sitemap.xml', self.sitemap(routes))
        self.write('sw.js', b'generated revision fixture')
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture editorial change')
        head = self.git('rev-parse', 'HEAD')
        paths = set(self.git('diff', '--name-only', self.base, head).splitlines())
        return head, paths, routes

    def authorize(self, head, allowed=True):
        env = dict(GITHUB_REPOSITORY=REPO, GITHUB_RUN_ID='42', GITHUB_RUN_ATTEMPT='1', GITHUB_SHA=head,
                   GITHUB_REF='refs/heads/main', GITHUB_REF_PROTECTED='true',
                   GITHUB_WORKFLOW='Release and Deploy (Editorial Only)', GITHUB_STEP_SUMMARY=str(self.root / 'summary'))
        run = dict(head_sha=head, event='workflow_dispatch', head_branch='main', repository={'full_name': REPO},
                   run_attempt=1, path='.github/workflows/deploy-editorial.yml')
        jobs = {'total_count': 1, 'jobs': [{'id': 99, 'name': 'Authorize editorial release', 'conclusion': 'success', 'run_attempt': 1}]}
        approvals = [{'state': 'approved', 'user': {'type': 'User'}, 'environments': [{'name': 'release-dev'}]}] if allowed else []
        deployment = dict(id=7, environment='release-dev', sha=head, ref='main', task='deploy', performed_via_github_app={'slug': 'github-actions'})
        status = [{'state': 'success', 'log_url': f'https://github.com/{REPO}/actions/runs/42/job/99'}]
        with patch.dict(os.environ, env, clear=True), patch.object(auth, 'api', side_effect=[run, jobs, approvals, [deployment], status, {'object': {'sha': head}}]):
            return auth.verify(head)

    def assemble_and_smoke(self, head, paths, corrupt=False):
        artifact = self.root / 'artifact'
        assembly.assemble(self.source, artifact)
        self.assertFalse((artifact / 'backend').exists())
        self.assertFalse((artifact / '.github').exists())
        for relative in (*assembly.PUBLIC_PATHS, *('docs/' + doc for doc in assembly.PUBLIC_DOCS)):
            self.assertTrue((artifact / relative).exists(), relative)
        hashes = {name: hashlib.sha256((self.source / name).read_bytes()).hexdigest() for name in smoke.PDFS}
        if corrupt:
            (artifact / 'sw.js').write_bytes(b'stale')
        def http(url, limit):
            self.assertTrue(url.startswith(smoke.ORIGIN + '/'))
            route = url.split('?revision=')[0].removeprefix(smoke.ORIGIN + '/')
            path = artifact / (route + 'index.html' if not route or route.endswith('/') else route)
            body = path.read_bytes()
            self.assertLessEqual(len(body), limit)
            return ('application/pdf' if path.suffix == '.pdf' else 'text/html' if path.suffix == '.html' else 'text/plain', body)
        smoke.verify(self.source, {'operation': 'release', 'proof': {'head': head, 'paths': sorted(paths)}}, hashes, http=http, sleep=lambda _: None)
        return artifact

    def select(self, head, paths):
        return index.select(self.base, head, paths, lambda sha, path: self.git('show', f'{sha}:{path}'), lambda: True)

    def test_profile_matrix_uses_same_complete_assembly(self):
        head, paths, _ = self.candidate({'en', 'es-419'})
        mode = routing.mode_for(paths)
        self.assertEqual(mode, 'dry-run')
        for classification, hit, expected in (('editorial', True, 'deploy-editorial.yml'), ('editorial', False, 'deploy-site.yml'), ('site', True, 'deploy-site.yml')):
            self.assertEqual(routing.decision(classification, paths, hit)[0], expected)
            execute = Mock(return_value='{"workflow_run_id":42}')
            self.assertEqual(routing.dispatch(REPO, expected, head, mode, execute=execute), 42)
            execute.assert_called_once()
            self.assertEqual(json.loads(execute.call_args.kwargs['input'])['inputs']['expected_sha'], head)
        self.assertIsNone(routing.decision('full', paths, True)[0])
        self.assertEqual(self.authorize(head), 7)
        artifact = self.assemble_and_smoke(head, paths)
        for profile in ('full', 'site'):
            target = self.root / profile
            assembly.assemble(self.source, target)
            self.assertEqual({p.relative_to(target): p.read_bytes() for p in target.rglob('*') if p.is_file()},
                             {p.relative_to(artifact): p.read_bytes() for p in artifact.rglob('*') if p.is_file()})
        kind, urls = self.select(head, paths)
        self.assertEqual(kind, 'incremental')
        self.assertEqual(set(urls), {index.ORIGIN + p for lang in ('en', 'es-419') for p in index.PAGES[lang]})

    def test_portuguese_and_rss_batch_tag_then_notify_and_rollback(self):
        head, paths, routes = self.candidate({'pt-BR', 'en', 'es-419'})
        self.assertEqual(routing.mode_for(paths), 'enqueue')
        self.authorize(head)
        self.assemble_and_smoke(head, paths)
        self.git('tag', '1.0.1', head)
        api = Mock()
        deployment = lambda i, sha: dict(id=i, sha=sha, ref='main', task='deploy', environment='github-pages')
        api.resolve_publication.return_value = (deployment(11, head), {'id': 111, 'state': 'success', 'created_at': '2026-12-09T01:00:00Z'}, {'id': 21, 'tag_name': '1.0.1'})
        api.api.side_effect = lambda repo, endpoint: [deployment(11, head), deployment(10, self.base)] if endpoint.startswith('deployments?') else [{'id': 100, 'state': 'success', 'created_at': '2026-12-08T01:00:00Z'}]
        api.published_release_for.return_value = {'id': 20, 'tag_name': '1.0.0'}
        previous = Path.cwd()
        try:
            os.chdir(self.source)
            proof = index.publication(REPO, head, '1.0.1', self.base, '10', api)
        finally:
            os.chdir(previous)
        self.assertEqual(proof['head'], head)
        kind, urls = self.select(head, paths)
        self.assertEqual(kind, 'incremental')
        self.assertEqual(set(urls), {index.ORIGIN + p for p in routes} | {index.FEED})
        fake = Mock(side_effect=[(200, KEY.encode()), (202, b'')])
        recheck = Mock()
        self.assertEqual(index.notify(urls, KEY, recheck, http=fake), 'accepted-http-202')
        recheck.assert_called_once()
        self.assertEqual(set(json.loads(fake.call_args.args[1])['urlList']), set(urls))
        self.git('revert', '--no-edit', head)
        self.assertEqual(self.git('rev-parse', 'HEAD^{tree}'), self.git('rev-parse', self.base + '^{tree}'))
        self.assertEqual(self.git('rev-list', '-n', '1', '1.0.1'), head)
        self.assertNotEqual(self.git('rev-parse', 'HEAD'), self.base)

    def test_approval_and_stale_smoke_prevent_metadata_and_post_effects(self):
        head, paths, _ = self.candidate({'en'})
        with self.assertRaisesRegex(RuntimeError, 'No human approval'):
            self.authorize(head, False)
        self.assertEqual(self.git('tag', '--list'), '')
        self.authorize(head)
        with self.assertRaisesRegex(RuntimeError, 'differs from exact candidate'):
            self.assemble_and_smoke(head, paths, corrupt=True)
        self.assertEqual(self.git('tag', '--list'), '')

    def test_post_release_failure_never_recreates_tag_and_retains_pending_work(self):
        head, paths, _ = self.candidate({'pt-BR'})
        self.authorize(head)
        self.assemble_and_smoke(head, paths)
        self.git('tag', '1.0.1', head)
        _, urls = self.select(head, paths)
        http = Mock(side_effect=[(200, KEY.encode()), (503, b'')])
        with self.assertRaisesRegex(RuntimeError, 'Ambiguous IndexNow submission'):
            index.notify(urls, KEY, Mock(), http=http, sleep=lambda _: None)
        self.assertEqual(http.call_count, 2)
        self.assertEqual(self.git('rev-list', '-n', '1', '1.0.1'), head)
        build = self.root / 'orchestrator'
        (build / 'payload').mkdir(parents=True)
        for name in push.REQUIRED:
            (build / 'payload' / name).write_bytes(b'fixture payload')
        env = dict(GITHUB_REPOSITORY=REPO, GITHUB_SHA=head, REVISION=head, GITHUB_RUN_ID='42', GITHUB_RUN_ATTEMPT='1', RUNNER_OS='Linux', RUNNER_ARCH='X64')
        digest = push.seal(build, env, '10.0.100')
        for _ in range(3):
            push.verify(build, env, digest)
        with self.assertRaises(ValueError):
            push.verify(build, env | {'GITHUB_RUN_ATTEMPT': '2'}, digest)
        summary = dict(manifest=[], eligibleCampaigns=0, pendingCampaigns=1, claimedCampaigns=0, processingLimitReached=False, noWork=False)
        self.assertFalse(push.no_work(summary, []))
        with self.assertRaisesRegex(ValueError, 'Contradictory'):
            push.no_work(summary | {'noWork': True}, [])
        self.assertTrue(push.no_work(summary | {'pendingCampaigns': 0, 'noWork': True}, []))

    def test_no_change_and_unknown_url_do_not_notify(self):
        mode, urls = self.select(self.base, set())
        self.assertEqual((mode, urls), ('no-change', []))
        http = Mock()
        self.assertEqual(index.notify(urls, KEY, Mock(), http=http), 'no-change')
        with self.assertRaises(ValueError):
            index.notify(['https://example.invalid/'], KEY, Mock(), http=http)
        http.assert_not_called()


if __name__ == '__main__':
    unittest.main()
