import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("required-impact.py")
SPEC = importlib.util.spec_from_file_location("required_impact", SCRIPT)
impact = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(impact)
SHA = "a" * 40


def raw(path, operation="M", old="100644", new="100644"):
    return f":{old} {new} aa bb {operation}\0{path}\0".encode()


def complete_jobs(required):
    jobs = [{"name": name, "head_sha": SHA, "run_id": 7, "run_attempt": 2,
             "status": "completed", "conclusion": "success",
             "steps": [{"name": step, "conclusion": "success"} for step in steps]}
            for name, steps in required.items()]
    return {"total_count": len(jobs), "jobs": jobs}


class RequiredImpactTests(unittest.TestCase):
    def test_only_regular_internal_prose_can_skip(self):
        docs = b"".join(raw(f"docs/specs/{i}.md") for i in range(350))
        self.assertTrue(impact.docs_only(docs))
        self.assertTrue(impact.docs_only(raw("README.md", "D", new="000000")))
        self.assertTrue(impact.docs_only(b""))
        for path in ("sw.js", "site.webmanifest", "es/index.html", "artigos/source.md", "assets/icon.png",
                     ".github/scripts/shared.py", ".github/workflows/pwa.yml", "docs/security/headers.md",
                     "package-lock.json", "unknown", "docs/pwa.md", "edge/cloudflare-worker/package-lock.json",
                     "edge/cloudflare-worker/wrangler.jsonc", "infra/terraform/cloudflare-edge/main.tf",
                     "backend/notifications-functions/Notifications.Functions.slnx"):
            with self.subTest(path=path):
                self.assertFalse(impact.docs_only(docs + raw(path)))
        self.assertFalse(impact.docs_only(raw("docs/specs/symlink.md", "A", "000000", "120000")))
        with self.assertRaises(ValueError):
            impact.docs_only(docs[:-1])

    def test_merge_push_manual_and_uncertain_comparisons(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                return subprocess.check_output(["git", "-c", "commit.gpgsign=false", "-c", "user.name=Fixture",
                                                "-c", "user.email=fixture@example.invalid", *args],
                                               cwd=folder, stderr=subprocess.PIPE)

            def commit():
                git("add", ".")
                git("commit", "-qm", "fixture")
                return git("rev-parse", "HEAD").decode().strip()

            git("init", "-qb", "main")
            root = Path(folder)
            (root / "index.html").write_text("baseline", encoding="utf-8")
            base = commit()
            git("checkout", "-qb", "candidate")
            (root / "README.md").write_text("docs", encoding="utf-8")
            head = commit()
            git("checkout", "-q", "main")
            git("merge", "--no-ff", "-qm", "merge fixture", head)
            merged = git("rev-parse", "HEAD").decode().strip()
            pr = {"pull_request": {"base": {"sha": base}, "head": {"sha": head}}}
            push = {"before": base, "after": merged, "forced": False}
            with patch.object(impact, "git", git):
                self.assertEqual(impact.select("pull_request", merged, pr)[0], "noop")
                self.assertEqual(impact.select("push", merged, push)[0], "noop")
                self.assertEqual(impact.select("workflow_dispatch", merged, {})[0], "full")
                self.assertEqual(impact.select("push", merged, push | {"before": "c" * 40})[0], "full")
                self.assertEqual(impact.select("push", merged, push | {"forced": True})[0], "full")
                self.assertEqual(impact.select("pull_request", merged, {})[0], "full")
                git("mv", "index.html", "README.en.md")
                renamed = commit()
                self.assertEqual(impact.select("push", renamed, {"before": merged, "after": renamed})[0], "full")
        with patch.object(impact, "comparison", return_value=SHA), patch.object(impact, "git", return_value=b"bad diff"):
            self.assertEqual(impact.select("push", SHA, {})[0], "full")

    def test_failed_selection_or_unexpected_skip_cannot_pass(self):
        for mode, result in (("noop", "skipped"), ("full", "success")):
            impact.consolidate(mode, "success", result, SHA, "2", SHA, "2")
        cases = (("noop", "success", "success", SHA, "2"), ("full", "success", "skipped", SHA, "2"),
                 ("full", "success", "cancelled", SHA, "2"), ("noop", "failure", "skipped", SHA, "2"),
                 ("noop", "success", "skipped", "b" * 40, "2"), ("full", "success", "success", SHA, "1"))
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                impact.consolidate(*case, SHA, "2")

    def test_requires_all_browsers_and_chromium_contracts_in_exact_attempt(self):
        payload = complete_jobs(impact.PWA_JOBS)
        impact.verify_jobs(payload, impact.PWA_JOBS, SHA, 7, 2)
        chromium, *others = payload["jobs"]
        for result in ("skipped", "failure", "cancelled"):
            changed = payload | {"jobs": others + [chromium | {"conclusion": result}]}
            with self.subTest(result=result), self.assertRaises(ValueError):
                impact.verify_jobs(changed, impact.PWA_JOBS, SHA, 7, 2)
        for partial in (
            payload | {"jobs": others}, {"total_count": 2, "jobs": others},
            payload | {"jobs": others + [chromium | {"steps": []}]},
            payload | {"jobs": others + [chromium | {"run_attempt": 1}]},
        ):
            with self.assertRaises(ValueError):
                impact.verify_jobs(partial, impact.PWA_JOBS, SHA, 7, 2)

    def test_edge_requires_worker_audit_origin_and_terraform_steps(self):
        payload = complete_jobs(impact.EDGE_JOBS)
        impact.verify_jobs(payload, impact.EDGE_JOBS, SHA, 7, 2)
        job = payload["jobs"][0]
        for skipped in job["steps"]:
            altered = [step | {"conclusion": "skipped"} if step is skipped else step for step in job["steps"]]
            with self.subTest(step=skipped["name"]), self.assertRaises(ValueError):
                impact.verify_jobs(payload | {"jobs": [job | {"steps": altered}]}, impact.EDGE_JOBS, SHA, 7, 2)


if __name__ == "__main__":
    unittest.main()
