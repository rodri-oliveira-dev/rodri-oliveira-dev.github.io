"""Assert the Editorial Only DAG, trust boundaries and recovery contract."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github/workflows"


def read(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def blocks(workflow):
    entries = re.findall(r"(?ms)^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:\n|\Z)", workflow.split("\njobs:\n", 1)[1])
    if len(dict(entries)) != len(entries):
        raise ValueError("Duplicate workflow job")
    return dict(entries)


class EditorialWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = read("deploy-editorial.yml")
        self.jobs = blocks(self.workflow)

    def test_same_production_lock_no_cancellation_or_automatic_trigger(self):
        expected = "format('production-release-{0}', github.repository)"
        self.assertIn(expected, self.workflow)
        self.assertIn("cancel-in-progress: false", self.workflow)
        self.assertIn(expected, read("deploy-site.yml"))
        self.assertIn(expected, read("deploy-pages.yml"))
        self.assertIn("inputs.validation_only != true", read("deploy-pages.yml"))
        triggers = self.workflow.split("on:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertEqual(re.findall(r"(?m)^  (\w+):$", triggers), ["workflow_dispatch"])
        self.assertIn("expected_sha:\n        description:", triggers)
        self.assertRegex(triggers, r"(?s)expected_sha:.*?required: true")
        self.assertIn("options: [patch]", triggers)

    def test_permissions_and_single_human_gate(self):
        self.assertEqual(self.workflow.count("environment: release-dev"), 1)
        self.assertIn("permissions: {}", self.jobs["release_approval"])
        self.assertIn("name: Authorize editorial release", self.workflow)
        for name, block in self.jobs.items():
            self.assertEqual("pages: write" in block, name == "pages_deploy", name)
            self.assertEqual("contents: write" in block, name in {"tag", "release"}, name)
            self.assertEqual("id-token: write" in block, name in {"pages_deploy", "web_push"}, name)
        self.assertNotIn("azure/login", self.workflow)
        self.assertNotIn("terraform ", self.workflow.lower())
        self.assertNotIn("dotnet ", self.workflow)

    def test_dag_blocks_publication_without_approval_build_and_recheck(self):
        self.assertEqual(set(self.jobs), {"preflight", "release_approval", "build", "pages_deploy",
            "pages_smoke", "tag", "release", "post_guard", "indexnow", "web_push", "release_result"})
        for name, parents in {"release_approval": ["preflight"], "build": ["preflight", "release_approval"],
                "pages_deploy": ["preflight", "release_approval", "build"],
                "pages_smoke": ["preflight", "build", "pages_deploy"], "tag": ["pages_smoke"],
                "release": ["tag"], "post_guard": ["release_approval", "release"],
                "indexnow": ["post_guard"], "web_push": ["post_guard"]}.items():
            needs = re.search(r"(?m)^    needs: (.+)$", self.jobs[name])[1]
            for parent in parents:
                self.assertRegex(needs, rf"\b{parent}\b")
        pages = self.jobs["pages_deploy"]
        self.assertLess(pages.index("release-authorization.py verify"), pages.index("editorial-deploy.py recheck"))
        self.assertLess(pages.index("editorial-deploy.py recheck"), pages.index("actions/deploy-pages@"))
        self.assertIn("needs.build.result == 'success'", pages)
        for name in ("tag", "release", "post_guard"):
            self.assertIn("release-authorization.py verify", self.jobs[name])
        self.assertIn("needs.pages_smoke.result == 'success'", self.jobs["tag"])

    def test_exact_cache_and_full_artifact(self):
        build = self.jobs["build"]
        self.assertIn("cache-only: 'true'", build)
        self.assertIn("assemble-site.py", build)
        for path in ("curriculo/rodrigo-de-oliveira.pdf", "en/resume/rodrigo-de-oliveira.pdf", "es/curriculo/rodrigo-de-oliveira.pdf"):
            self.assertIn(path, build)
        self.assertIn("editorial-deploy.py pdf-hashes", build)
        self.assertIn("include-hidden-files: true", build)
        self.assertIn("needs.build.outputs.pdf_hashes", self.jobs["pages_smoke"])
        action = (ROOT / ".github/actions/resume-pdfs/action.yml").read_text(encoding="utf-8")
        self.assertIn("default: 'false'", action)
        self.assertIn("inputs.cache-only == 'true' && inputs.probe-only != 'true' && steps.restored.outputs.valid != 'true'", action)
        self.assertIn("exit 1", action)
        for step in ("Install pinned Playwright and Chromium", "Generate complete PDF set", "Validate generated PDF content", "Stage only validated PDFs"):
            body = action.split("- name: " + step + "\n", 1)[1].split("\n    - name:", 1)[0]
            self.assertIn("inputs.cache-only != 'true'", body)
        for profile in ("deploy-site.yml", "deploy-pages.yml"):
            self.assertNotIn("cache-only:", read(profile))

    def test_recovery_has_no_build_pages_or_metadata_and_post_is_independent(self):
        for name in ("build", "pages_deploy", "pages_smoke", "tag", "release"):
            self.assertIn("inputs.operation == 'release'", self.jobs[name])
        self.assertIn("inputs.operation == 'recover-post-release'", self.jobs["post_guard"])
        for name in ("indexnow", "web_push"):
            self.assertIn("needs.post_guard.result == 'success'", self.jobs[name])
        self.assertIn("scope: incremental", self.jobs["indexnow"])
        self.assertIn("fallback: block", self.jobs["indexnow"])
        self.assertIn("base_deployment_id:", self.jobs["indexnow"])
        self.assertIn("mode: ${{ needs.preflight.outputs.mode }}", self.jobs["web_push"])
        self.assertIn("editorial-deploy.py result", self.jobs["release_result"])
        self.assertNotIn("continue-on-error:", self.workflow)
        for action in re.findall(r"(?m)^\s*(?:-\s*)?uses: ([^\n]+)", self.workflow):
            self.assertTrue(action.startswith("./") or re.search(r"@[0-9a-f]{40}(?:\s|$)", action), action)


if __name__ == "__main__":
    unittest.main()
