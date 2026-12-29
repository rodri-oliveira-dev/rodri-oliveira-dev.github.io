import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "terraform_validation_scope", Path(__file__).with_name("terraform-validation-scope.py")
)
selector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(selector)


class TerraformValidationScopeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q", "-b", "main")
        self.write("index.html", "Home")
        self.write("assets/css/site.css", "html {}")
        self.write("docs/specs/decision.md", "Original")
        self.write("infra/terraform/function-switches.json", "{}")
        self.write("infra/terraform/runtime-iam/.terraform.lock.hcl", "provider fixture")
        self.write(".github/workflows/terraform-validation.yml", "name: fixture")
        self.write("backend/notifications-functions/global.json", "{}")
        self.commit("initial")
        self.git("checkout", "-q", "-b", "change")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Terraform scope fixture", "-c", "user.email=scope@example.test", *args],
            cwd=self.root, stderr=subprocess.PIPE, text=True,
        ).strip()

    def write(self, path, content):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-q", "--no-gpg-sign", "-m", message)
        return self.git("rev-parse", "HEAD")

    def merge(self, source=None):
        source = source or self.commit("change")
        self.git("checkout", "-q", "main")
        base = self.git("rev-parse", "HEAD")
        self.git("merge", "-q", "--no-ff", "--no-gpg-sign", "-m", "merge", source)
        return {
            "GITHUB_EVENT_NAME": "pull_request", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": self.git("rev-parse", "HEAD"), "BASE_SHA": base, "HEAD_SHA": source,
        }

    def test_existing_site_and_maintenance_inputs_can_share_downloads(self):
        self.write("index.html", "Changed home")
        self.write("assets/css/site.css", "html {color: black}")
        self.write("docs/specs/decision.md", "Changed")
        mode, _, changes = selector.scope(self.merge(), self.root)
        self.assertEqual(mode, "isolated-cache")
        self.assertEqual(changes, 3)

    def test_direct_and_indirect_inputs_keep_the_full_path(self):
        for path in (
            "infra/terraform/function-switches.json",
            "infra/terraform/runtime-iam/.terraform.lock.hcl",
            ".github/workflows/terraform-validation.yml",
            "backend/notifications-functions/global.json",
        ):
            with self.subTest(path=path):
                self.git("checkout", "-q", "change")
                self.write(path, "New input")
                context = self.merge()
                self.assertEqual(selector.scope(context, self.root)[0], "full")
                self.git("branch", "-f", "change", context["BASE_SHA"])

    def test_unknown_or_added_input_keeps_the_full_path(self):
        self.write("index.html", "Changed home")
        self.write("unknown.txt", "Present in mixed diff")
        self.write("assets/css/new.css", "html {}")
        self.assertEqual(selector.scope(self.merge(), self.root)[0], "full")

    def test_added_known_asset_alone_keeps_the_full_path(self):
        self.write("assets/css/new.css", "html {}")
        self.assertEqual(selector.scope(self.merge(), self.root)[0], "full")

    def test_file_with_changed_mode_is_not_evidence_of_site_only_change(self):
        (self.root / "index.html").chmod(0o755)
        self.git("update-index", "--chmod=+x", "index.html")
        self.git("commit", "-q", "--no-gpg-sign", "-m", "Changed file mode")
        source = self.git("rev-parse", "HEAD")
        context = self.merge(source)
        self.assertEqual(selector.scope(context, self.root), (
            "full", "Terraform, indirect or unclassified inputs may have changed", 1,
        ))

    def test_dirty_checkout_wrong_parents_and_git_failure_keep_full(self):
        self.write("index.html", "Changed home")
        context = self.merge()
        self.assertEqual(selector.scope({**context, "BASE_SHA": context["HEAD_SHA"]}, self.root)[0], "full")
        with patch.object(selector, "git", side_effect=subprocess.CalledProcessError(1, "git")):
            self.assertEqual(selector.scope(context, self.root)[0], "full")
        self.write("local.txt", "Unexpected checkout file")
        self.assertEqual(selector.scope(context, self.root)[0], "full")

    def test_manual_push_and_rerun_keep_ordinary_initialization(self):
        self.write("index.html", "Changed home")
        context = self.merge()
        for settings in (
            {"GITHUB_EVENT_NAME": "workflow_dispatch"},
            {"GITHUB_EVENT_NAME": "push"},
            {"GITHUB_RUN_ATTEMPT": "2"},
        ):
            self.assertEqual(selector.scope({**context, **settings}, self.root)[0], "full")


if __name__ == "__main__":
    unittest.main()
