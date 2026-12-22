"""Offline orchestration, approval boundaries and exact public artifact tests."""
import contextlib
import hashlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


deploy = load('editorial-deploy')
smoke = load('editorial-smoke')
HEAD, BASE, FULL = (c * 40 for c in 'abc')
REPO = 'owner/repository'
BASELINE = dict(published_sha=BASE, deployment_id=10, status_id=100, release_id=20, tag='1.2.3',
                full_sha=FULL, full_run_id=9, full_run_attempt=1)
PROOF = BASELINE | dict(classification='editorial', head=HEAD, paths=['assets/data/devto-articles.json'])
PLAN = dict(operation='release', proof=PROOF, target_tag='1.2.4', web_push_mode='dry-run')
CONTEXT = {'GITHUB_RUN_ID': '42', 'GITHUB_RUN_ATTEMPT': '1'}


def deployment(identifier, sha):
    return dict(id=identifier, sha=sha, ref='main', task='deploy', environment='github-pages',
                performed_via_github_app={'slug': 'github-actions'})


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.editorial, self.site, self.scope = Mock(), Mock(), Mock()
        self.editorial.classify.return_value = PROOF.copy()
        self.editorial.baseline.return_value = BASELINE.copy()
        self.site.release.tags_at.return_value = []
        self.site.release.command.return_value = '1.2.3'
        self.site.release.next_version.return_value = '1.2.4'

    def test_language_modes(self):
        for paths, mode in ((['assets/data/devto-articles.json'], 'dry-run'),
                            (['assets/data/hashnode-articles.json'], 'dry-run'),
                            (['assets/data/devto-articles.json', 'assets/data/hashnode-articles.json'], 'dry-run'),
                            (['assets/data/newsletter-articles.json'], 'enqueue')):
            self.assertEqual(deploy.mode_for(paths), mode)

    def test_candidate_requires_exact_eligibility_and_nine_checks(self):
        with patch.object(deploy, 'check_gates') as gates:
            self.assertEqual(deploy.candidate(REPO, HEAD, 'auto', self.editorial, self.site, self.scope), PLAN)
            gates.assert_called_once_with(REPO, HEAD, self.site)
            self.site.release.next_version.assert_called_once_with(['1.2.3'], 'patch')
            for mode in ('site', 'full', 'blocked'):
                self.editorial.classify.return_value = PROOF | {'classification': mode}
                with self.assertRaisesRegex(RuntimeError, 'ineligible'):
                    deploy.candidate(REPO, HEAD, 'auto', self.editorial, self.site, self.scope)
            self.editorial.classify.return_value = PROOF | {'head': BASE}
            with self.assertRaisesRegex(RuntimeError, 'ineligible'):
                deploy.candidate(REPO, HEAD, 'auto', self.editorial, self.site, self.scope)

    def test_mode_tag_and_baseline_mismatch_block(self):
        with patch.object(deploy, 'check_gates'):
            with self.assertRaisesRegex(RuntimeError, 'mode differs'):
                deploy.candidate(REPO, HEAD, 'enqueue', self.editorial, self.site, self.scope)
            self.site.release.tags_at.return_value = ['1.2.4']
            with self.assertRaisesRegex(RuntimeError, 'already tagged'):
                deploy.candidate(REPO, HEAD, 'auto', self.editorial, self.site, self.scope)
            self.site.release.tags_at.return_value = []
            self.editorial.baseline.return_value = BASELINE | {'deployment_id': 11}
            with self.assertRaisesRegex(RuntimeError, 'baseline changed'):
                deploy.candidate(REPO, HEAD, 'auto', self.editorial, self.site, self.scope)

    def test_nine_checks_are_required_not_optional(self):
        self.site.publication.api.return_value = {'total_count': 1, 'check_runs': [{}]}
        monitor = Mock()
        monitor.evaluate_checks.return_value = ('pending', 'missing')
        with patch.object(deploy, 'load', return_value=monitor):
            with self.assertRaisesRegex(RuntimeError, 'nine editorial checks'):
                deploy.check_gates(REPO, HEAD, self.site)
            monitor.evaluate_checks.return_value = ('success', '')
            deploy.check_gates(REPO, HEAD, self.site)
            self.site.publication.api.return_value['total_count'] = 2
            with self.assertRaisesRegex(RuntimeError, 'Incomplete check inventory'):
                deploy.check_gates(REPO, HEAD, self.site)
        self.site.release.check_runs.side_effect = RuntimeError('failed push')
        with self.assertRaisesRegex(RuntimeError, 'failed push'):
            deploy.check_gates(REPO, HEAD, self.site)

    def test_own_pending_environment_requires_exact_run_job_attempt(self):
        rows = [deployment(11, HEAD), deployment(10, BASE)]
        status = {'state': 'in_progress', 'log_url': f'https://github.com/{REPO}/actions/runs/42/job/5'}
        job = dict(id=5, name='Deploy editorial GitHub Pages', head_sha=HEAD, status='in_progress', run_attempt=1, run_id=42)
        api = self.site.publication.api
        api.side_effect = [[rows[1]]]
        self.assertIsNone(deploy.own_pending_pages(REPO, HEAD, 10, self.site.publication, CONTEXT))
        api.side_effect = [rows, [status], {'total_count': 1, 'jobs': [job]}]
        self.assertEqual(deploy.own_pending_pages(REPO, HEAD, 10, self.site.publication, CONTEXT), 11)
        for wrong in (job | {'run_attempt': 2}, job | {'run_id': 43}, job | {'head_sha': BASE}):
            api.side_effect = [rows, [status], {'total_count': 1, 'jobs': [wrong]}]
            with self.assertRaisesRegex(RuntimeError, 'exact job'):
                deploy.own_pending_pages(REPO, HEAD, 10, self.site.publication, CONTEXT)
        api.side_effect = [rows, [status | {'state': 'success'}]]
        with self.assertRaisesRegex(RuntimeError, 'unexecuted'):
            deploy.own_pending_pages(REPO, HEAD, 10, self.site.publication, CONTEXT)
        api.side_effect = [[deployment(12, HEAD), *rows], [{"state": "pending"}]]
        with self.assertRaisesRegex(RuntimeError, 'More than one'):
            deploy.own_pending_pages(REPO, HEAD, 10, self.site.publication, CONTEXT)

    def test_current_pages_requires_adjacent_success_and_old_release(self):
        p = self.site.publication
        rows = [deployment(11, HEAD), deployment(10, BASE)]
        current = [{'id': 110, 'state': 'success'}]
        old = [{'id': 120, 'state': 'inactive'}, {'id': 100, 'state': 'success'}]
        p.published_release_for.return_value = {'id': 20}
        p.api.side_effect = [rows, current, old]
        self.assertEqual(deploy.current_pages(REPO, HEAD, PROOF, p), 11)
        for items, statuses, history in (([deployment(12, BASE), *rows], current, old),
                (rows, [{'state': 'failure'}], old), (rows, current, [{'id': 999, 'state': 'success'}])):
            p.api.side_effect = [items, statuses, history]
            with self.assertRaises(RuntimeError):
                deploy.current_pages(REPO, HEAD, PROOF, p)
        p.api.side_effect = [rows, current, old]
        p.published_release_for.return_value = {'id': 999}
        with self.assertRaisesRegex(RuntimeError, 'release identity changed'):
            deploy.current_pages(REPO, HEAD, PROOF, p)

    def test_post_guard_rejects_full_drift_and_rechecks_current_main(self):
        self.site.latest_full_release.return_value = dict(id=9, run_attempt=1, head_sha=FULL)
        with patch.object(deploy, 'current_pages') as pages, patch.object(deploy, 'check_gates') as gates:
            deploy.post_guard(REPO, HEAD, PLAN, self.editorial, self.site, published=True)
            self.assertEqual(self.editorial.require_main.call_count, 2)
            gates.assert_called_once()
            pages.assert_called_once()
            self.site.publication.resolve_publication.assert_called_once_with(REPO, HEAD, '1.2.4')
            self.site.latest_full_release.return_value['run_attempt'] = 2
            with self.assertRaisesRegex(RuntimeError, 'Full baseline changed'):
                deploy.post_guard(REPO, HEAD, PLAN, self.editorial, self.site)

    def test_recovery_rejects_source_without_successful_publication_jobs(self):
        api = self.site.publication.api
        run = dict(id=41, head_sha=HEAD, head_branch='main', path=deploy.WORKFLOW, event='workflow_dispatch',
                   status='completed', conclusion='failure', repository={'full_name': REPO}, run_attempt=1)
        api.side_effect = [run, {'total_count': 0, 'jobs': []}]
        with self.assertRaisesRegex(RuntimeError, 'requires completed Pages'):
            deploy.recovery(REPO, HEAD, 'auto', '41', self.editorial, self.site, self.scope)
        api.side_effect = [run | {'path': '.github/workflows/deploy-site.yml'}]
        with self.assertRaisesRegex(RuntimeError, 'not a failed editorial release'):
            deploy.recovery(REPO, HEAD, 'auto', '41', self.editorial, self.site, self.scope)

    def test_recovery_rebuilds_baseline_and_never_tags_or_deploys(self):
        api = self.site.publication.api
        run = dict(id=41, head_sha=HEAD, head_branch='main', path=deploy.WORKFLOW, event='workflow_dispatch',
                   status='completed', conclusion='failure', repository={'full_name': REPO}, run_attempt=1)
        names = ('Deploy editorial GitHub Pages', 'Verify editorial publication', 'Create editorial immutable tag', 'Create editorial GitHub Release')
        jobs = [dict(name=name, head_sha=HEAD, run_id=41, run_attempt=1, conclusion='success') for name in names]
        jobs.append(dict(name=deploy.routing.INDEXNOW_CALLER, head_sha=HEAD, run_id=41, run_attempt=1, conclusion='skipped'))
        api.side_effect = [run, {'total_count': 5, 'jobs': jobs}, {'total_count': 1, 'workflow_runs': [run]},
                           [deployment(11, HEAD), deployment(10, BASE)], [{"state": "inactive"}]]
        self.site.publication.resolve_publication.return_value = (
            deployment(11, HEAD), {'state': 'success', 'id': 111}, {'tag_name': '1.2.4', 'id': 21})
        self.editorial.require_sha.return_value = BASE
        self.editorial.ancestor.return_value = True
        self.editorial.classify_site.return_value = ('site', [], '')
        self.editorial.policy.return_value = ({'schema_version': 1}, 'digest')
        self.editorial.editorial_history.return_value = [{'number': 42}]
        self.site.changed_paths.return_value = PROOF['paths']
        self.site.latest_full_release.return_value = dict(id=9, run_attempt=1, head_sha=FULL)
        index = Mock()
        index.publication.return_value = dict(previous_status=100, previous_release=20, previous_tag='1.2.3')
        with patch.object(deploy, 'load', return_value=index), patch.object(deploy, 'check_gates'), patch.object(
                deploy, 'post_guard'), patch.object(deploy.routing, 'recovery_pages_ids', return_value=(11, 111)), patch.object(
                deploy.routing, 'recovery_release_id', return_value=21):
            plan = deploy.recovery(REPO, HEAD, 'auto', '41', self.editorial, self.site, self.scope)
            self.assertEqual(plan['operation'], 'recover-post-release')
            self.assertEqual(plan['target_tag'], '1.2.4')
            self.assertEqual(plan['proof']['published_sha'], BASE)
            self.assertEqual(plan['notifications'], {'indexnow': True, 'web_push': True})
            self.site.release.create_tag.assert_not_called()
            self.site.release.publish_release.assert_not_called()

    def test_combined_editorial_recovery_blocks_prior_indexnow_submission_or_uncertainty(self):
        run = {"id": 41, "head_sha": HEAD}
        for result in ("success", "failure", "cancelled"):
            job = {"conclusion": result, "status": "completed", "steps": []}
            with self.assertRaisesRegex(RuntimeError, "proven IndexNow receipt"):
                deploy.check_recovery_notifications(Mock(), REPO, run, {deploy.routing.INDEXNOW_JOB: job})
        previous = {"id": 42, "head_sha": HEAD, "status": "completed", "run_attempt": 1}
        with patch.object(deploy.routing, "run_rows", return_value=[previous]), patch.object(
                deploy.routing, "jobs_for", return_value={deploy.routing.INDEXNOW_JOB: {"conclusion": "success"}}):
            with self.assertRaisesRegex(RuntimeError, "subsequent Editorial"):
                deploy.check_recovery_notifications(Mock(), REPO, run,
                                                    {deploy.routing.INDEXNOW_CALLER: {"conclusion": "skipped"}})

    def test_partial_editorial_recovery_reuses_only_proven_components(self):
        routing = deploy.routing
        profile = routing.PROFILES[0]
        run = {"id": 41, "head_sha": HEAD}
        previous = {"id": 42, "head_sha": HEAD, "status": "completed", "run_attempt": 1}
        origin = {routing.INDEXNOW_CALLER: {"conclusion": "skipped"}}
        index_job = {"conclusion": "success", "steps": [
            {"name": routing.INDEXNOW_SUBMIT, "status": "completed", "conclusion": "success"}]}
        guard = routing.editorial_recovery_guard(41)
        prior = {name: {"conclusion": "skipped"} for name in (
            "Restore PDFs and assemble editorial Pages artifact", *routing.PUBLICATION_JOBS[profile])}
        prior.update({guard: {"conclusion": "success"}, "Authorize editorial release": {"conclusion": "success"},
                      routing.INDEXNOW_JOB: index_job})
        with patch.object(routing, "run_rows", return_value=[previous]), patch.object(
                routing, "jobs_for", return_value=prior):
            self.assertEqual(deploy.check_recovery_notifications(Mock(), REPO, run, origin),
                             {"indexnow": False, "web_push": True})
            prior.pop(routing.INDEXNOW_JOB)
            prior.update(origin)
            prefix = routing.WEB_PUSH_PREFIX[profile]
            prior.update({prefix + name: {"conclusion": "success"} for name in routing.WEB_PUSH_STAGES})
            last = prior[prefix + routing.WEB_PUSH_STAGES[-1]]
            self.assertEqual(deploy.check_recovery_notifications(Mock(), REPO, run, origin),
                             {"indexnow": True, "web_push": True})
            last["steps"] = [{"name": "Verify recovery drained all enqueue work", "status": "completed",
                              "conclusion": "success"}]
            self.assertEqual(deploy.check_recovery_notifications(Mock(), REPO, run, origin),
                             {"indexnow": True, "web_push": False})
            prior[routing.INDEXNOW_JOB] = index_job
            with self.assertRaisesRegex(RuntimeError, "ambiguous IndexNow"):
                deploy.check_recovery_notifications(Mock(), REPO, run, origin)

    def test_result_distinguishes_publication_post_failure_and_recovery(self):
        env = dict(OPERATION='release', RUN_INDEXNOW='true', RUN_WEB_PUSH='true', **{name: 'success' for name in ('PREFLIGHT_RESULT', 'APPROVAL_RESULT',
            'BUILD_RESULT', 'PAGES_RESULT', 'SMOKE_RESULT', 'TAG_RESULT', 'RELEASE_RESULT', 'POST_GUARD_RESULT',
            'INDEXNOW_RESULT', 'WEB_PUSH_RESULT')})
        with contextlib.redirect_stdout(io.StringIO()) as out:
            deploy.result(env)
            with self.assertRaises(RuntimeError):
                deploy.result(env | {'WEB_PUSH_RESULT': 'failure'})
            with self.assertRaises(RuntimeError):
                deploy.result(env | {'SMOKE_RESULT': 'failure', 'TAG_RESULT': 'skipped', 'RELEASE_RESULT': 'skipped'})
            self.assertIn('published; post-processing incomplete', out.getvalue())
            self.assertIn('Pages deployed; smoke or release metadata incomplete', out.getvalue())
        recover = env | {'OPERATION': 'recover-post-release'} | {name: 'skipped' for name in ('BUILD_RESULT', 'PAGES_RESULT', 'SMOKE_RESULT', 'TAG_RESULT', 'RELEASE_RESULT')}
        deploy.result(recover)
        deploy.result(recover | {'RUN_INDEXNOW': 'false', 'INDEXNOW_RESULT': 'skipped'})
        with self.assertRaisesRegex(RuntimeError, 'INDEXNOW_RESULT'):
            deploy.result(recover | {'RUN_INDEXNOW': 'false'})
        with self.assertRaisesRegex(RuntimeError, 'must not deploy'):
            deploy.result(recover | {'PAGES_RESULT': 'success'})


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.contents = {}
        for path in smoke.EDITORIAL | smoke.ESSENTIAL | smoke.PDFS:
            body = b'%PDF-1.7\n' + b'x' * 12000 if path in smoke.PDFS else path.encode()
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(body)
            route = '/' + (path.removesuffix('index.html') if path.endswith('index.html') else path)
            self.contents[smoke.ORIGIN + route + '?revision=' + HEAD] = (
                'application/pdf' if path in smoke.PDFS else 'text/html' if path.endswith('.html') else 'text/plain', body)
        self.pdfs = deploy.pdf_hashes(self.root)

    def test_pdf_set_required_and_hashes_bind_bytes(self):
        self.assertEqual(set(self.pdfs), smoke.PDFS)
        for path, digest in self.pdfs.items():
            self.assertEqual(digest, hashlib.sha256((self.root / path).read_bytes()).hexdigest())
        (self.root / next(iter(smoke.PDFS))).unlink()
        with self.assertRaisesRegex(RuntimeError, 'Missing'):
            deploy.pdf_hashes(self.root)

    def test_smoke_scope_and_three_pdfs_match_exactly(self):
        http = Mock(side_effect=lambda url, _: self.contents[url])
        smoke.verify(self.root, PLAN, self.pdfs, http=http, sleep=Mock())
        urls = {call.args[0] for call in http.call_args_list}
        self.assertIn(smoke.ORIGIN + '/en/?revision=' + HEAD, urls)
        self.assertNotIn(smoke.ORIGIN + '/en/publications/?revision=' + HEAD, urls)
        self.assertNotIn(smoke.ORIGIN + '/es/?revision=' + HEAD, urls)
        self.assertTrue(all(smoke.ORIGIN + '/' + path + '?revision=' + HEAD in urls for path in smoke.PDFS))

    def test_stale_worker_and_tampered_pdf_fail_after_bounded_retries(self):
        for path in ('sw.js', sorted(smoke.PDFS)[0]):
            url = smoke.ORIGIN + '/' + path + '?revision=' + HEAD
            original = self.contents[url]
            self.contents[url] = (original[0], original[1] + b'tamper')
            http = Mock(side_effect=lambda target, _: self.contents[target])
            with self.assertRaisesRegex(RuntimeError, 'differs from exact candidate'):
                smoke.verify(self.root, PLAN, self.pdfs, http=http, sleep=Mock())
            self.assertEqual(sum(call.args[0] == url for call in http.call_args_list), 4)
            self.contents[url] = original

    def test_unknown_scope_and_missing_pdf_fail_before_http(self):
        http = Mock()
        with self.assertRaises(ValueError):
            smoke.verify(self.root, PLAN | {'proof': PROOF | {'paths': ['https://external.invalid/']}}, self.pdfs, http=http)
        with self.assertRaises(ValueError):
            smoke.verify(self.root, PLAN, {}, http=http)
        http.assert_not_called()


if __name__ == '__main__':
    unittest.main()
