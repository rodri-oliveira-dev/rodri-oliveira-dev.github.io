import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("web_push_build", Path(__file__).with_name("web-push-build.py"))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

ENV = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": "a" * 40, "REVISION": "b" * 40,
       "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64"}


class BuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.payload = self.root / "payload"
        self.payload.mkdir()
        for name in build.REQUIRED:
            (self.payload / name).write_bytes(name.encode())
        (self.payload / "nested").mkdir()
        (self.payload / "nested/.dependency").write_bytes(b"fixture")

    def test_exact_payload_and_context_verify(self):
        sha = build.seal(self.root, ENV, "10.0.101")
        build.verify(self.root, ENV, sha)
        self.assertEqual(len(sha), 64)
        with self.assertRaises(FileExistsError):
            build.seal(self.root, ENV, "10.0.101")

    def test_stale_run_attempt_revision_workflow_or_architecture_rejected(self):
        sha = build.seal(self.root, ENV, "10.0.101")
        for key, value in (("REVISION", "c" * 40), ("GITHUB_SHA", "d" * 40), ("GITHUB_RUN_ID", "43"),
                           ("GITHUB_RUN_ATTEMPT", "2"), ("RUNNER_ARCH", "ARM64"), ("GITHUB_REPOSITORY", "other/repo")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                build.verify(self.root, ENV | {key: value}, sha)

    def test_changed_extra_missing_files_and_manifest_rejected(self):
        sha = build.seal(self.root, ENV, "10.0.101")
        path = self.payload / "nested/.dependency"
        path.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            build.verify(self.root, ENV, sha)
        path.write_bytes(b"fixture")
        extra = self.payload / "extra.dll"
        extra.write_bytes(b"extra")
        with self.assertRaises(ValueError):
            build.verify(self.root, ENV, sha)
        extra.unlink()
        path.unlink()
        with self.assertRaises(ValueError):
            build.verify(self.root, ENV, sha)
        path.write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            build.verify(self.root, ENV, "0" * 64)
        (self.root / "manifest.json").write_text("{}")
        with self.assertRaises(ValueError):
            build.verify(self.root, ENV, sha)

    def test_missing_dll_symlink_and_wrong_sdk_rejected(self):
        for sdk in ("9.0.100", "11.0.100", "10.1.100", "10.0.x", ""):
            with self.subTest(sdk=sdk), self.assertRaises(ValueError):
                build.seal(self.root, ENV, sdk)
        path = self.payload / "Notifications.Orchestration.dll"
        path.unlink()
        with self.assertRaises(ValueError):
            build.seal(self.root, ENV, "10.0.101")
        path.symlink_to(self.payload / "Notifications.Functions.dll")
        with self.assertRaises(ValueError):
            build.seal(self.root, ENV, "10.0.101")

    def test_no_work_requires_explicit_durable_proof(self):
        empty = dict(manifest=[], eligibleCampaigns=0, pendingCampaigns=0, claimedCampaigns=0,
                     processingLimitReached=False, noWork=True)
        self.assertTrue(build.no_work(empty, []))
        self.assertFalse(build.no_work({key: value for key, value in empty.items() if key != "noWork"}, []))
        self.assertFalse(build.no_work(empty | {"noWork": False}, []))
        for change in ({"eligibleCampaigns": 1}, {"pendingCampaigns": 1}, {"processingLimitReached": True},
                       {"noWork": "true"}, {"claimedCampaigns": 1}, {"eligibleCampaigns": False}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                build.no_work(empty | change, [])
        manifest = [{"campaignId": "fixture"}]
        self.assertFalse(build.no_work(empty | {"noWork": False, "manifest": manifest,
                                                "claimedCampaigns": 1, "pendingCampaigns": 1}, manifest))
        with self.assertRaises(ValueError):
            build.no_work(empty, manifest)


if __name__ == "__main__":
    unittest.main()
