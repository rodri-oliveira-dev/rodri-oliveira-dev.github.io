import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("indexnow_mode", Path(__file__).with_name("indexnow-mode.py"))
mode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mode)

SHA = "a" * 40
CONFIG = {"canonicalOrigin": "https://rodrioliveira.com"}


class IndexNowModeTests(unittest.TestCase):
    def test_conventional_submission_is_unchanged(self):
        self.assertEqual("submit", mode.authorize("submit", SHA, event="workflow_dispatch",
                         ref="refs/heads/main", head=SHA, config=CONFIG))

    def test_preparatory_suppression_is_retired(self):
        for selected_mode, head, config in (
            ("skip-preparatory", SHA, CONFIG),
            ("submit", "b" * 40, CONFIG),
            ("submit", SHA, {"canonicalOrigin": "https://rodri-oliveira-dev.github.io"}),
        ):
            with self.subTest(selected_mode=selected_mode), self.assertRaises(ValueError):
                mode.authorize(selected_mode, SHA, event="workflow_dispatch",
                               ref="refs/heads/main", head=head, config=config)

    def test_invalid_mode_fails_closed(self):
        with self.assertRaises(ValueError):
            mode.authorize("", SHA, event="workflow_dispatch", ref="refs/heads/main", head=SHA, config=CONFIG)

    def test_non_main_or_non_dispatch_is_rejected(self):
        for event, ref in (("pull_request", "refs/heads/main"), ("workflow_dispatch", "refs/heads/feature")):
            with self.subTest(event=event, ref=ref), self.assertRaises(ValueError):
                mode.authorize("submit", SHA, event=event, ref=ref, head=SHA, config=CONFIG)

    def test_skip_has_no_post_path_and_is_independent_from_web_push(self):
        workflows = Path(__file__).parents[1] / "workflows"
        indexnow = (workflows / "indexnow.yml").read_text(encoding="utf-8")
        self.assertIn("if: inputs.mode == 'submit'\n", indexnow)
        self.assertIn("default: full", indexnow)
        self.assertIn("default: block", indexnow)
        self.assertIn(".github/scripts/release-authorization.py", indexnow)
        self.assertIn('"$guard" verify --revision "$RELEASE_SHA"', indexnow)
        self.assertIn("deployments: read", indexnow)
        self.assertIn("fetch-depth: 0", indexnow)
        self.assertNotIn("id-token: write", indexnow)
        self.assertEqual(1, indexnow.count("indexnow-payload.py"))
        self.assertNotIn("continue-on-error", indexnow)
        for filename in ("deploy-pages.yml", "deploy-site.yml"):
            content = (workflows / filename).read_text(encoding="utf-8")
            self.assertIn("default: submit", content)
            self.assertIn("options: [submit]", content)
            self.assertIn("mode: ${{ needs.preflight.outputs.indexnow_mode }}", content)
            self.assertIn("mode: ${{ inputs.web_push_mode }}", content)
            job = content.split("\n  indexnow:", 1)[1].split("\n  web_push:", 1)[0]
            self.assertIn("actions: read", job)
            self.assertIn("deployments: read", job)
            self.assertIn("release_tag: ${{ needs.preflight.outputs.tag }}", job)
            self.assertNotIn("scope: incremental", job)
        editorial = (Path(__file__).with_name("editorial-publication.py")).read_text(encoding="utf-8")
        self.assertNotIn("indexnow_mode=skip-preparatory", editorial)


if __name__ == "__main__":
    unittest.main()
