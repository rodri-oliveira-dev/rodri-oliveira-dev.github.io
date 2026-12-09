"""Regression coverage for effective SDK selection and legacy publication recovery."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github/scripts/dotnet-sdk.sh"
WORKFLOWS = ROOT / ".github/workflows"


class DotnetSdkTests(unittest.TestCase):
    def test_policy_limits_roll_forward_to_stable_dotnet_10(self):
        sdk = json.loads((ROOT / "global.json").read_text())["sdk"]
        self.assertRegex(sdk["version"], r"^10\.0\.[0-9]+$")
        self.assertEqual(sdk["rollForward"], "latestFeature")
        self.assertIs(sdk["allowPrerelease"], False)

    def test_effective_version_fails_closed_before_compilation(self):
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory)
            executable = bin_dir / "dotnet"
            executable.write_text('#!/bin/sh\nprintf "%s\\n" "$FAKE_DOTNET_VERSION"\n')
            executable.chmod(0o755)
            for version in ("10.0.404", "10.0.405", "11.0.100", "9.0.100",
                            "10.1.100", "10.0.500-preview.1", "10.0.x", ""):
                with self.subTest(version=version):
                    env = os.environ | {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
                                        "FAKE_DOTNET_VERSION": version}
                    result = subprocess.run(["bash", str(SCRIPT), "version"], env=env,
                                            text=True, capture_output=True)
                    if version in ("10.0.404", "10.0.405"):
                        self.assertEqual(result.returncode, 0)
                        self.assertEqual(result.stdout.strip(), version)
                        self.assertIn(version, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("Expected stable .NET 10.0 SDK", result.stderr)

    def test_legacy_policy_is_copied_without_overwriting_existing_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "global.json"
            command = ["bash", str(SCRIPT), "prepare-legacy", str(ROOT / "global.json")]
            subprocess.run(command, cwd=directory, check=True)
            self.assertEqual(target.read_bytes(), (ROOT / "global.json").read_bytes())
            target.write_text('{"sdk": {"version": "10.0.405"}}')
            before = target.read_bytes()
            subprocess.run(command, cwd=directory, check=True)
            self.assertEqual(target.read_bytes(), before)

    def test_workflows_validate_before_build_and_bind_seal_to_build_sdk(self):
        release = (WORKFLOWS / "deploy-pages.yml").read_text()
        self.assertEqual(release.count("run: bash .github/scripts/dotnet-sdk.sh version"), 2)
        for job_name in ("backend_ci", "backend_package"):
            block = release.split("  " + job_name + ":\n", 1)[1]
            self.assertLess(block.index("dotnet-sdk.sh version"), block.index("dotnet restore "))
        dast = (WORKFLOWS / "owasp-zap.yml").read_text()
        self.assertLess(dast.index("dotnet-sdk.sh version"), dast.index("zap_dast.py active"))
        workflow = (WORKFLOWS / "web-push-post-release.yml").read_text()
        block = workflow.split("  build_orchestrator:\n", 1)[1].split("\n  prepare:\n", 1)[0]
        self.assertLess(block.index("prepare-legacy"), block.index("uses: actions/setup-dotnet"))
        self.assertLess(block.index("dotnet-sdk.sh version"), block.index("dotnet restore "))
        self.assertIn("EXPECTED_SDK: ${{ steps.build.outputs.sdk }}", block)
        self.assertIn('test "$sdk" = "$EXPECTED_SDK"', block)
        self.assertIn('web-push-build.py seal "$RUNNER_TEMP/web-push-build" "$EXPECTED_SDK"', block)
        self.assertNotIn("azure/login", block)


if __name__ == "__main__":
    unittest.main()
