"""Offline orchestration checks: no Docker command is executed by these tests."""

import contextlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import zap_dast as dast


def completed(args, stdout="", returncode=0):
    return subprocess.CompletedProcess(args, returncode, stdout, "")


class RunnerTests(unittest.TestCase):
    def test_docker_cleanup_checks_containers_and_network(self):
        commands = []
        def success(args, **kwargs):
            commands.append(args)
            return completed(args)
        with mock.patch.object(dast, "run", side_effect=success):
            self.assertTrue(dast.docker_cleanup(["first", "second"], "synthetic-network"))
        self.assertEqual([["docker", "rm", "-f", "second"], ["docker", "rm", "-f", "first"],
                          ["docker", "network", "rm", "synthetic-network"]], commands)
        def failure(args, **kwargs):
            return subprocess.CompletedProcess(args, 1, "", "access denied")
        with mock.patch.object(dast, "run", side_effect=failure):
            self.assertFalse(dast.docker_cleanup(["first"], "synthetic-network"))

    def test_cli_dispatch_preserves_selected_target_and_strict_mode(self):
        cases = [
            (["passive", "--target", "backend", "--out", "artifacts/dast-backend", "--sha", "sha", "--strict"],
             "passive", ("backend", pathlib.Path("artifacts/dast-backend"), "sha", True, "canonical", "none")),
            (["passive", "--target", "frontend", "--site-role", "destination", "--out", "artifacts/dast-frontend", "--sha", "sha"],
             "passive", ("frontend", pathlib.Path("artifacts/dast-frontend"), "sha", False, "destination", "none")),
            (["passive", "--target", "backend", "--backend-second-role", "destination", "--out", "artifacts/dast-backend", "--sha", "sha"],
             "passive", ("backend", pathlib.Path("artifacts/dast-backend"), "sha", False, "canonical", "destination")),
            (["active", "--out", "artifacts/dast-active", "--sha", "sha"],
             "active", (pathlib.Path("artifacts/dast-active"), "sha", False)),
            (["consolidate", "--root", "artifacts", "--sha", "sha", "--selected", "frontend", "backend", "--strict"],
             "consolidate", (pathlib.Path("artifacts"), ["frontend", "backend"], "sha", True)),
        ]
        for argv, operation, expected in cases:
            with self.subTest(operation=operation), mock.patch.object(sys, "argv", ["zap_dast.py", *argv]), \
                 mock.patch.object(dast, operation, return_value=7) as invoked:
                self.assertEqual(7, dast.main())
                invoked.assert_called_once_with(*expected)

    def test_passive_requires_complete_probe_and_drained_zap_queue(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            work, out = root / "work", root / "dast-backend"
            work.mkdir()
            (work / "zap-root-ca.pem").write_text("synthetic", encoding="utf-8")
            (work / "raw-report.json").write_text('{"site":[{"alerts":[]}]}', encoding="utf-8")
            (work / "raw-report.html").write_text("synthetic", encoding="utf-8")
            origin = dast.backend_origin()
            inventory = dast.backend_inventory()
            records = []
            for item in inventory:
                parsed = dast.urllib.parse.urlsplit(item["url"])
                role = dast.backend_role(f"{parsed.scheme}://{parsed.netloc}")
                allowed = item["headers"]["Origin"] == dast.frontend_origin()
                records.append({"method": item["method"], "path": parsed.path, "destinationRole": role,
                                "originCase": "allowed" if allowed else "denied",
                                "status": dast.backend_expected_status(role, parsed.path, item["method"], allowed)})
            observed = [{k: item[k] for k in ("method", "path", "status", "destinationRole")} for item in records]
            calls = []
            pending_count = 0
            history_reads = []
            history_snapshots = []
            def fake_run(args, **kwargs):
                calls.append(args)
                if "/work/scripts/security/public_probe.py" in args:
                    return completed(args, json.dumps({"records": records, "complete": True}))
                if "/zap/wrk/zap_history.py" in args:
                    history_reads.append(args)
                    snapshot = history_snapshots.pop(0) if history_snapshots else observed
                    return completed(args, json.dumps({"zapVersion": "2.17.0", "requests": snapshot}))
                if "pending" in args:
                    return completed(args, json.dumps({"recordsToScan": pending_count}))
                return completed(args)
            with mock.patch.object(dast, "DockerWork", return_value=contextlib.nullcontext(work)), \
                 mock.patch.object(dast, "run", side_effect=fake_run):
                self.assertEqual(0, dast.passive("backend", out, "synthetic-sha", False))
                self.assertTrue((work / "probe-complete.signal").is_file())
                self.assertEqual("PASS", json.loads((out / "manifest.json").read_text())["status"])
                self.assertEqual(12, len(json.loads((out / "requests.json").read_text())))
                self.assertFalse(any("-p" in command or "--publish" in command for command in calls))
                # Missing entries can settle without any new public traffic.
                history_snapshots.extend([observed[:-1], observed])
                history_reads.clear()
                (work / "probe-complete.signal").unlink()
                with mock.patch.object(dast.time, "sleep"):
                    self.assertEqual(0, dast.passive("backend", out, "synthetic-sha", False))
                self.assertEqual(2, len(history_reads))
                # Wrong status is never retried or accepted.
                history_snapshots.append([{**observed[0], "status": 418}, *observed[1:]])
                history_reads.clear()
                (work / "probe-complete.signal").unlink()
                self.assertEqual(1, dast.passive("backend", out, "synthetic-sha", False))
                self.assertEqual(1, len(history_reads))
                manifest = json.loads((out / "manifest.json").read_text())
                self.assertEqual("HISTORY_UNEXPECTED", manifest["failureDetail"])
                pending_count = 1
                (work / "probe-complete.signal").unlink()
                self.assertEqual(1, dast.passive("backend", out, "synthetic-sha", False))
                self.assertEqual("ERROR", json.loads((out / "manifest.json").read_text())["status"])
                self.assertEqual("COVERAGE_FAILURE", json.loads((out / "manifest.json").read_text())["statusReason"])
                self.assertEqual("report", json.loads((out / "manifest.json").read_text())["failurePhase"])

    def test_active_enforces_internal_network_and_records_scanner_registration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            work, out = root / "work", root / "dast-active"
            work.mkdir()
            (work / "raw-report.json").write_text('{"site":[{"alerts":[]}]}', encoding="utf-8")
            (work / "raw-report.html").write_text("synthetic", encoding="utf-8")
            preflight = [
                {"method": method, "path": path, "status": status, "phase": "preflight",
                 "identityCase": identity, "functionKeyCase": key}
                for method, path, status, identity, key in (
                    ("GET", "/api/health", 200, "valid", "not_applicable"),
                    ("GET", "/api/web-push/config", 401, "valid", "absent"),
                    ("GET", "/api/web-push/config", 401, "absent", "present"),
                    ("GET", "/api/web-push/config", 401, "invalid", "present"),
                    ("GET", "/api/web-push/config", 200, "valid", "present"),
                    ("POST", "/api/subscriptions", 401, "absent", "present"),
                    ("POST", "/api/subscriptions", 201, "valid", "present"),
                    ("POST", "/api/subscriptions", 202, "valid", "present"),
                    ("POST", "/api/subscriptions", 403, "valid", "present"),
                    ("POST", "/api/subscriptions", 400, "valid", "present"),
                    ("DELETE", "/api/subscriptions", 400, "valid", "present"),
                    ("DELETE", "/api/subscriptions", 202, "valid", "present"),
                    ("DELETE", "/api/subscriptions", 202, "valid", "present"),
                    ("POST", "/api/subscriptions", 201, "valid", "present"),
                    ("POST", "/api/web-push/test", 401, "valid", "not_applicable"),
                    ("GET", "/api/web-push/test/synthetic", 401, "valid", "not_applicable"),
                )
            ]
            scanned = [
                {"method": "GET", "path": "/api/health", "status": 200},
                {"method": "GET", "path": "/api/web-push/config", "status": 200},
                {"method": "POST", "path": "/api/subscriptions", "status": 201},
                {"method": "GET", "path": "/scanner-probe", "status": 404},
            ]
            network_internal = "true"
            preflight_failure = False
            calls = []
            def fake_run(args, **kwargs):
                calls.append(args)
                if args[:2] == ["dotnet", "publish"]:
                    publish = pathlib.Path(args[args.index("-o") + 1])
                    publish.mkdir(parents=True, exist_ok=True)
                    (publish / "Notifications.DastHost.dll").touch()
                if args[:3] == ["docker", "network", "inspect"]:
                    return completed(args, network_internal)
                if args[:3] == ["docker", "inspect", args[2]]:
                    format_value = args[-1]
                    if format_value == "{{json .NetworkSettings.Networks}}":
                        return completed(args, json.dumps({args[2].replace("dast-stack", "dast-net"): {}}))
                    if format_value == "{{.Id}}":
                        return completed(args, "synthetic-container-id")
                    if format_value == "{{.HostConfig.NetworkMode}}":
                        return completed(args, "container:dast-stack-synthetic")
                    if format_value == "{{json .NetworkSettings.Ports}}":
                        return completed(args, "{}")
                    if format_value == "{{.State.Running}}":
                        return completed(args, "true")
                if "/zap/wrk/active_probe.py" in args:
                    if preflight_failure:
                        return completed(args, json.dumps({"requests": preflight[:2], "error": "PREFLIGHT_FAILED",
                            "failureDetail": "PREFLIGHT_HTTP_STATUS",
                            "failureMetrics": {"expectedStatus": 200, "observedStatus": 401, "requestIndex": 2,
                                               "private": "canary"}}), 1)
                    return completed(args, json.dumps({"egressBlocked": True, "businessHandlersReached": True, "requests": preflight}))
                if "/zap/wrk/zap_history.py" in args:
                    return completed(args, json.dumps({"zapVersion": "2.17.0", "blockedExternalAttempts": 2, "requests": scanned}))
                return completed(args)
            # Network names are random, so pin them only inside this offline test.
            with mock.patch.object(dast.secrets, "token_hex", return_value="synthetic"), \
                 mock.patch.object(dast, "DockerWork", return_value=contextlib.nullcontext(work)), \
                 mock.patch.object(dast, "run", side_effect=fake_run):
                self.assertEqual(0, dast.active(out, "synthetic-sha", False))
                manifest = json.loads((out / "manifest.json").read_text())
                self.assertEqual("PASS", manifest["status"])
                coverage = json.loads((out / "coverage.json").read_text())
                self.assertTrue(coverage["scannerRegistration"])
                self.assertTrue(coverage["businessRevocation"])
                self.assertEqual(["absent", "not_applicable", "present"], coverage["functionKeyCases"])
                self.assertEqual(2, coverage["blockedExternalAttempts"])
                self.assertIn(["docker", "network", "create", "--internal", "--driver", "bridge", "dast-net-synthetic"], calls)
                self.assertFalse(any("--publish" in command or "-p" in command for command in calls))
                function_run = next(command for command in calls if command[:2] == ["docker", "create"] and
                                    any(item.startswith("Notifications__AllowedOriginsJson=") for item in command))
                probe_run = next(command for command in calls if "/zap/wrk/active_probe.py" in command)
                canonical = dast.frontend_origin()
                self.assertIn(f"Notifications__AllowedOriginsJson={json.dumps([canonical])}", function_run)
                self.assertIn("AzureWebJobsSecretStorageType=files", function_run)
                self.assertIn("FUNCTIONS_SECRETS_PATH=/dast-function-secrets", function_run)
                self.assertTrue(any(command[:2] == ["docker", "cp"] for command in calls))
                self.assertTrue(any(command[:2] == ["docker", "start"] for command in calls))
                self.assertTrue(any("target=/zap/dast-function-keys.json,readonly" in arg for arg in probe_run))
                self.assertFalse((work / "dast-function-keys.json").exists())
                self.assertFalse((work / "dast-function-secrets").exists())
                self.assertEqual(2, (work / "plan.yaml").read_text().count("x-functions-key:"))
                self.assertNotIn("x-functions-key", json.dumps(manifest))
                self.assertIn(f"DAST_PROBE_ORIGIN={canonical}", probe_run)
                self.assertIn(f"DAST_ALLOWED_ORIGIN={canonical}", probe_run)
                self.assertIn("--network", probe_run)
                self.assertNotIn("--publish", probe_run)
                self.assertNotIn("-p", probe_run)
                self.assertIn(f"Origin: {canonical}", (work / "plan.yaml").read_text(encoding="utf-8"))

                legacy = "https://rodri-oliveira-dev.github.io"
                calls.clear()
                with mock.patch.object(dast, "load_domain_config", return_value={"canonicalOrigin": legacy}):
                    self.assertEqual(0, dast.active(out, "synthetic-sha", False))
                function_run = next(command for command in calls if command[:2] == ["docker", "create"] and
                                    any(item.startswith("Notifications__AllowedOriginsJson=") for item in command))
                probe_run = next(command for command in calls if "/zap/wrk/active_probe.py" in command)
                self.assertIn(f"Notifications__AllowedOriginsJson={json.dumps([legacy])}", function_run)
                self.assertIn(f"DAST_PROBE_ORIGIN={legacy}", probe_run)
                self.assertIn(f"DAST_ALLOWED_ORIGIN={legacy}", probe_run)
                self.assertIn(f"Origin: {legacy}", (work / "plan.yaml").read_text(encoding="utf-8"))

                calls.clear()
                preflight_failure = True
                self.assertEqual(1, dast.active(out, "synthetic-sha", False))
                self.assertEqual(1, sum("/zap/wrk/active_probe.py" in command for command in calls))
                manifest = json.loads((out / "manifest.json").read_text())
                self.assertEqual("PREFLIGHT_HTTP_STATUS", manifest["failureDetail"])
                self.assertEqual(2, manifest["requestCount"])
                self.assertEqual(preflight[:2], json.loads((out / "requests.json").read_text()))
                self.assertNotIn("private", json.dumps(manifest))
                self.assertEqual(1, dast.consolidate(root, ["active"], "synthetic-sha"))
                self.assertEqual("PREFLIGHT_HTTP_STATUS",
                    json.loads((root / "consolidated.json").read_text())["failures"]["active"]["failureDetail"])
                network_internal = "false"
                self.assertEqual(1, dast.active(out, "synthetic-sha", False))
                self.assertEqual("ISOLATION_FAILURE", json.loads((out / "manifest.json").read_text())["statusReason"])

    def test_fixture_keys_are_ephemeral_function_scoped_and_not_in_artifacts(self):
        from active_probe import FUNCTION_NAMES
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            keys, folder, probe_file = dast.prepare_fixture_keys(work)
            self.assertEqual(set(FUNCTION_NAMES.values()), set(keys))
            self.assertEqual(3, len(set(keys.values())))
            self.assertEqual({f"{name}.json" for name in keys}, {p.name for p in folder.iterdir()})
            for name, value in keys.items():
                data = json.loads((folder / f"{name}.json").read_text())
                self.assertEqual([{"name": "dast-fixture", "value": value, "encrypted": False}], data["keys"])
                self.assertEqual(0o600, (folder / f"{name}.json").stat().st_mode & 0o777)
            self.assertEqual(keys, json.loads(probe_file.read_text()))
            self.assertEqual(0o600, probe_file.stat().st_mode & 0o777)
            plan = dast.plan_text("http://dast-stack", True, site_origin=dast.frontend_origin(), function_keys=keys)
            self.assertIn(keys["get-web-push-configuration"], plan)
            self.assertIn(keys["registersubscription"], plan)
            self.assertNotIn(keys["revokesubscription"], plan)
            self.assertEqual(2, plan.count("x-functions-key:"))
            out = work / "dast-active"
            dast.write_report(out, "active", "ERROR", [], [], "sha", "active-isolated", 0)
            for artifact in out.iterdir():
                for value in keys.values():
                    self.assertNotIn(value, artifact.read_text())

    def test_restore_timeout_is_sanitized_and_consolidated(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            out = root / "dast-active"
            work = root / "work"
            work.mkdir()
            with mock.patch.object(dast, "DockerWork", return_value=contextlib.nullcontext(work)), \
                 mock.patch.object(dast, "run", side_effect=subprocess.TimeoutExpired(["synthetic-secret"], 1)):
                self.assertEqual(1, dast.active(out, "sha", False))
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual("restore", manifest["failurePhase"])
            self.assertEqual("PHASE_TIMEOUT", manifest["failureCode"])
            self.assertEqual(1, dast.consolidate(root, ["active"], "sha"))
            consolidated = json.loads((root / "consolidated.json").read_text())
            self.assertEqual({"phase": "restore", "code": "PHASE_TIMEOUT"}, consolidated["failures"]["active"])
            for file in out.iterdir():
                self.assertNotIn("synthetic-secret", file.read_text())

    def test_active_rejects_missing_or_unreviewed_canonical_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            for canonical in (None, "https://unauthorized.invalid", "http://rodrioliveira.com"):
                with self.subTest(canonical=canonical), mock.patch.object(dast, "load_domain_config",
                    return_value={"canonicalOrigin": canonical}), mock.patch.object(dast, "DockerWork") as docker:
                    out = pathlib.Path(temporary) / "dast-active"
                    self.assertEqual(1, dast.active(out, "synthetic-sha", False))
                    self.assertEqual("ERROR", json.loads((out / "manifest.json").read_text())["status"])
                    docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
