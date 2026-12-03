import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("indexnow_mode", Path(__file__).with_name("indexnow-mode.py"))
mode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mode)

SHA = "a" * 40
CONFIG = {"canonicalOrigin": mode.LEGACY, "legacyOrigin": mode.LEGACY,
          "hostingOrigin": mode.LEGACY, "migrationTargetOrigin": mode.TARGET}


class IndexNowModeTests(unittest.TestCase):
    def test_conventional_submission_is_unchanged(self):
        self.assertEqual("submit", mode.authorize("submit", SHA, event="workflow_dispatch",
                         ref="refs/heads/main", head=SHA, config=CONFIG))

    def test_preparatory_suppression_requires_exact_checkpoint(self):
        self.assertEqual("skip-preparatory", mode.authorize("skip-preparatory", SHA,
                         event="workflow_dispatch", ref="refs/heads/main", head=SHA, config=CONFIG))
        for event, ref, head, config in (
            ("push", "refs/heads/main", SHA, CONFIG),
            ("workflow_dispatch", "refs/heads/other", SHA, CONFIG),
            ("workflow_dispatch", "refs/heads/main", "b" * 40, CONFIG),
            ("workflow_dispatch", "refs/heads/main", SHA, {**CONFIG, "canonicalOrigin": mode.TARGET}),
        ):
            with self.subTest(event=event, ref=ref, head=head, config=config), self.assertRaises(ValueError):
                mode.authorize("skip-preparatory", SHA, event=event, ref=ref, head=head, config=config)

    def test_invalid_mode_fails_closed(self):
        with self.assertRaises(ValueError):
            mode.authorize("", SHA, event="workflow_dispatch", ref="refs/heads/main", head=SHA, config=CONFIG)

    def test_skip_has_no_post_path_and_is_independent_from_web_push(self):
        workflows = Path(__file__).parents[1] / "workflows"
        indexnow = (workflows / "indexnow.yml").read_text(encoding="utf-8")
        self.assertIn("if: inputs.mode == 'submit' && steps.payload.outputs.count != '0'", indexnow)
        self.assertEqual(1, indexnow.count("--request POST"))
        self.assertIn("if: inputs.mode == 'submit'\n", indexnow)
        for filename in ("deploy-pages.yml", "deploy-site.yml"):
            content = (workflows / filename).read_text(encoding="utf-8")
            self.assertIn("default: submit", content)
            self.assertIn("options: [submit, skip-preparatory]", content)
            self.assertIn("mode: ${{ needs.preflight.outputs.indexnow_mode }}", content)
            self.assertIn("mode: ${{ inputs.web_push_mode }}", content)
        editorial = (Path(__file__).with_name("editorial-publication.py")).read_text(encoding="utf-8")
        self.assertNotIn("indexnow_mode=skip-preparatory", editorial)


if __name__ == "__main__":
    unittest.main()
