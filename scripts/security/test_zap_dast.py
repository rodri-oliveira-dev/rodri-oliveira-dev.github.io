import http.server
import io
import json
import pathlib
import tempfile
import threading
import unittest
from unittest import mock

import zap_dast as dast


class InventoryTests(unittest.TestCase):
    def test_sonar_imports_python_coverage_without_excluding_dast_scripts(self):
        properties = (dast.ROOT / "sonar-project.properties").read_text(encoding="utf-8")
        self.assertIn("sonar.python.coverage.reportPaths=coverage/python-coverage.xml", properties)
        exclusions = next(line.split("=", 1)[1].split(",") for line in properties.splitlines()
                          if line.startswith("sonar.exclusions="))
        self.assertEqual(["scripts/security/test_zap_*.py"],
                         [pattern for pattern in exclusions if pattern.startswith("scripts/security/")])

    def test_workflow_has_only_manual_and_weekly_triggers_and_main_guard(self):
        workflow = (dast.ROOT / ".github/workflows/owasp-zap.yml").read_text(encoding="utf-8")
        trigger = workflow.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertIn("cron: '0 5 * * 0'", trigger)
        self.assertIn("workflow_dispatch:", trigger)
        for forbidden in ("push:", "pull_request:", "workflow_run:", "release:"):
            self.assertNotIn(forbidden, trigger)
        self.assertIn("test \"$GITHUB_REF\" = 'refs/heads/main'", workflow)
        self.assertIn("if [[ \"$FRONTEND\" != 'true' && \"$BACKEND\" != 'true' && \"$ACTIVE\" != 'true' ]]", workflow)
        self.assertIn("default: true", trigger)
        self.assertIn("default: false", trigger)

    def test_frontend_inventory_covers_sitemap_and_pwa(self):
        requests = dast.frontend_inventory()
        self.assertEqual(28, len(requests))
        self.assertTrue({"/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/", "/site.webmanifest", "/sw.js"}.issubset(
            {dast.urllib.parse.urlsplit(item["url"]).path for item in requests}))
        self.assertTrue(all(item["method"] == "GET" for item in requests))

    def test_frontend_budget_reserves_two_pwa_requests(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            paths = ["/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/"]
            paths.extend(f"/page-{number}/" for number in range(29))
            sitemap = "<urlset xmlns='urn:test'>" + "".join(
                f"<url><loc>{dast.FRONTEND_ORIGIN}{path}</loc></url>" for path in paths) + "</urlset>"
            (root / "sitemap.xml").write_text(sitemap, encoding="utf-8")
            with mock.patch.object(dast, "ROOT", root), self.assertRaises(dast.DastError):
                dast.frontend_inventory()

    def test_backend_inventory_is_bounded_and_read_only(self):
        requests = dast.backend_inventory()
        self.assertLessEqual(len(requests), 12)
        self.assertEqual({"GET", "OPTIONS"}, {item["method"] for item in requests})
        self.assertEqual(dast.BACKEND_PATHS, {dast.urllib.parse.urlsplit(item["url"]).path for item in requests})

    def test_negative_method_path_host_and_budget(self):
        origin = dast.backend_origin()
        good = {"method": "GET", "url": origin + "/api/health", "headers": {"Origin": dast.FRONTEND_ORIGIN}}
        dast.validate_request("backend", good, 11, origin)
        for changed in (
            {**good, "method": "POST"},
            {**good, "url": origin + "/api/subscriptions"},
            {**good, "url": "https://attacker.example/api/health"},
            {**good, "url": origin + "/api/health?token=synthetic"},
            {**good, "url": origin + "/api/health/.."},
        ):
            with self.subTest(changed=changed), self.assertRaises(dast.DastError):
                dast.validate_request("backend", changed, 0, origin)
        with self.assertRaises(dast.DastError):
            dast.validate_request("backend", good, 12, origin)

    def test_history_ignores_only_matching_request_only_site_entries(self):
        expected = [{"method": "GET", "path": "/en/", "status": 200}]
        dast.verify_history(expected, expected + [{"method": "GET", "path": "/en", "status": 0}])
        nested = [{"method": "GET", "path": "/case-studies/example/", "status": 200}]
        dast.verify_history(nested, nested + [{"method": "GET", "path": "/case-studies", "status": 0}])
        with self.assertRaises(dast.DastError):
            dast.verify_history(expected, expected + [{"method": "GET", "path": "/api/subscriptions", "status": 0}])
        with self.assertRaises(dast.DastError):
            dast.verify_history(expected, [{"method": "GET", "path": "/en/", "status": 0}])

    def test_passive_plan_waits_for_probe_signal_before_reports(self):
        plan = dast.plan_text(dast.FRONTEND_ORIGIN, False)
        self.assertIn("fileName: /zap/wrk/probe-complete.signal", plan)
        self.assertLess(plan.index("fileName:"), plan.index("type: passiveScan-wait"))
        self.assertLess(plan.index("type: passiveScan-wait"), plan.index("type: report"))

    def test_backend_config_get_requires_cors_header(self):
        origin = dast.backend_origin()
        request = {"method": "GET", "url": origin + "/api/web-push/config",
                   "headers": {"Origin": dast.FRONTEND_ORIGIN}}
        def response(cors):
            value = io.BytesIO(b"{}")
            value.status = 200
            value.headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Referrer-Policy": "no-referrer"}
            if cors:
                value.headers["Access-Control-Allow-Origin"] = dast.FRONTEND_ORIGIN
            return value
        opener = mock.MagicMock()
        opener.open.side_effect = [response(False), response(True)]
        with mock.patch.object(dast.urllib.request, "build_opener", return_value=opener):
            with self.assertRaises(dast.DastError):
                dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0)
            self.assertEqual(200, dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0)["status"])

    def test_public_active_origin_is_impossible(self):
        with self.assertRaises(dast.DastError):
            dast.validate_request("backend", {"method": "POST", "url": dast.backend_origin() + "/api/subscriptions", "headers": {}}, 0, dast.backend_origin())
        with self.assertRaises(dast.DastError):
            dast.plan_text(dast.backend_origin(), True)

    def test_active_history_requires_business_success(self):
        observed = [{"method": "GET", "path": "/api/health", "status": 200}] * 4
        with self.assertRaises(dast.DastError):
            dast.verify_active_history(observed)
        dast.verify_active_history(observed + [{"method": "POST", "path": "/api/subscriptions", "status": 201}])


class RedirectHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", "https://attacker.example/")
        self.end_headers()

    def log_message(self, format, *args):
        pass


class ReportTests(unittest.TestCase):
    def test_docker_stops_before_private_work_directory_is_removed(self):
        observed = []
        def cleanup(names, network):
            observed.append(work.is_dir())
            return True
        with mock.patch.object(dast, "docker_cleanup", side_effect=cleanup):
            with dast.DockerWork("dast-order-", ["synthetic"], "synthetic-network") as work:
                self.assertTrue(work.is_dir())
        self.assertEqual([True], observed)
        self.assertFalse(work.exists())

    def test_docker_cleanup_failure_is_not_silent(self):
        with mock.patch.object(dast, "docker_cleanup", return_value=False):
            with self.assertRaises(dast.DastError):
                with dast.DockerWork("dast-cleanup-error-", ["synthetic"], "synthetic-network") as work:
                    self.assertTrue(work.is_dir())
        self.assertFalse(work.exists())

    def test_active_cleanup_runs_on_operational_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            with mock.patch.object(dast, "run", side_effect=dast.DastError("synthetic restore failure")), \
                 mock.patch.object(dast, "docker_cleanup") as cleanup:
                self.assertEqual(1, dast.active(pathlib.Path(temporary), "sha", False))
            cleanup.assert_called_once()
            manifest = json.loads((pathlib.Path(temporary) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual("ERROR", manifest["status"])

    def test_redirect_is_never_followed(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            opener = dast.urllib.request.build_opener(dast.NoRedirect())
            with self.assertRaises(dast.DastError):
                opener.open(f"http://127.0.0.1:{server.server_port}/", timeout=2)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_alerts_and_expiring_exact_allowlist(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            report = root / "raw.json"
            report.write_text(json.dumps({"site": [{"alerts": [
                {"pluginid": "10020", "riskcode": "2", "instances": [{"uri": "https://example.test/api/health?opaque=secret"}]},
                {"pluginid": "10021", "riskcode": "1", "instances": [{"uri": "https://example.test/api/health"}]},
            ]}]}), encoding="utf-8")
            alerts = dast.parse_alerts(report, "backend")
            self.assertEqual(["Medium", "Low"], [item["severity"] for item in alerts])
            self.assertEqual("/api/health", alerts[0]["path"])
            allowlist = root / "allowlist.json"
            item = {"ruleId": "10020", "target": "backend", "path": "/api/health", "reason": "Reviewed finding", "reference": "issue-1", "owner": "maintainer", "expires": "2099-01-01"}
            allowlist.write_text(json.dumps({"schemaVersion": 1, "exceptions": [item]}), encoding="utf-8")
            with mock.patch.object(dast, "ALLOWLIST", allowlist):
                self.assertEqual("PASS", dast.evaluate(alerts, True)[0])
                item["expires"] = "2000-01-01"
                allowlist.write_text(json.dumps({"schemaVersion": 1, "exceptions": [item]}), encoding="utf-8")
                with self.assertRaises(dast.DastError):
                    dast.evaluate(alerts, False)
                item["expires"] = "2099-01-01"
                item["path"] = "/api/subscriptions"
                allowlist.write_text(json.dumps({"schemaVersion": 1, "exceptions": [item]}), encoding="utf-8")
                with self.assertRaises(dast.DastError):
                    dast.evaluate(alerts, False)

    def test_strict_high_medium_but_not_low(self):
        alerts = [{"ruleId": "10020", "severity": severity, "path": "/", "target": "frontend"} for severity in ("High", "Medium", "Low")]
        self.assertEqual("ALERTS", dast.evaluate(alerts, False)[0])
        self.assertEqual("ALERTS", dast.evaluate(alerts, True)[0])
        self.assertEqual("PASS", dast.evaluate(alerts[-1:], True)[0])

    def test_missing_corrupt_report_and_missing_coverage_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            with self.assertRaises(dast.DastError):
                dast.parse_alerts(root / "missing.json", "frontend")
            (root / "bad.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(dast.DastError):
                dast.parse_alerts(root / "bad.json", "frontend")
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha"))
            result = json.loads((root / "consolidated.json").read_text(encoding="utf-8"))
            self.assertEqual("ERROR", result["targets"]["frontend"])
            evidence = root / "dast-frontend"
            dast.write_report(evidence, "frontend", "PASS", [], [], "sha", "passive", 1)
            (evidence / "coverage.json").unlink()
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha"))
            (evidence / "coverage.json").write_text("{broken", encoding="utf-8")
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha"))

    def test_sanitized_report_never_contains_response_body(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            dast.write_report(root, "active", "PASS", [{"method": "POST", "path": "/api/subscriptions", "status": 201}],
                              [{"ruleId": "10020", "severity": "Low", "path": "/api/subscriptions", "target": "active", "accepted": False}],
                              "sha", "active-isolated", 1.2)
            contents = "".join(path.read_text(encoding="utf-8") for path in root.iterdir())
            self.assertNotIn("cancellationCapability", contents)
            self.assertNotIn("fcm.googleapis.com", contents)
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(25, manifest["scanPolicy"]["maxScanDurationMinutes"])

    def test_consolidated_manual_alerts_are_informative_but_strict_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            dast.write_report(root / "dast-frontend", "frontend", "ALERTS", [], [], "sha", "passive", 1)
            self.assertEqual(0, dast.consolidate(root, ["frontend"], "sha", strict=False))
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha", strict=True))
            report = json.loads((root / "consolidated.json").read_text(encoding="utf-8"))
            self.assertEqual({"frontend": "ALERTS", "backend": "SKIPPED", "active": "SKIPPED"}, report["targets"])

    def test_artifacts_cannot_escape_reviewed_directories(self):
        with self.assertRaises(dast.DastError):
            dast.checked_artifact_dir(dast.ROOT / "docs" / "unexpected-report")
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(pathlib.Path(temporary).resolve(), dast.checked_artifact_dir(pathlib.Path(temporary)))


if __name__ == "__main__":
    unittest.main()
