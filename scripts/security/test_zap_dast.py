import http.server
import io
import json
import pathlib
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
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
        self.assertIn("site_role:", trigger)
        self.assertIn("backend_second_role:", trigger)
        self.assertIn("github.event_name == 'schedule' && 'canonical'", workflow)
        self.assertIn("github.event_name == 'schedule' && 'none'", workflow)

    def test_frontend_inventory_covers_sitemap_and_pwa(self):
        sitemap = ET.parse(dast.ROOT / "sitemap.xml")
        namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        expected = [entry.text for entry in sitemap.findall("sm:url/sm:loc", namespace)]
        expected.extend(dast.FRONTEND_ORIGIN + path for path in ("/site.webmanifest", "/sw.js"))
        requests = dast.frontend_inventory()
        self.assertEqual([{"method": "GET", "url": url, "headers": {}} for url in expected], requests)
        watched_routes = {
            "/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/",
            "/artigos/", "/en/articles/", "/es/articulos/",
            "/case-studies/engenharia-dotnet/", "/en/case-studies/engenharia-dotnet/",
            "/es/case-studies/engenharia-dotnet/", "/case-studies/portfolio/",
            "/en/case-studies/portfolio/", "/es/case-studies/portfolio/",
            "/site.webmanifest", "/sw.js",
        }
        self.assertLessEqual(watched_routes, {dast.urllib.parse.urlsplit(item["url"]).path for item in requests})

    def test_frontend_budget_reserves_two_pwa_requests(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            sitemap = root / "sitemap.xml"
            paths = ["/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/"]
            paths.extend(f"/page-{number}/" for number in range(dast.FRONTEND_PAGE_BUDGET - len(paths)))
            for asset in ("site.webmanifest", "sw.js"):
                (root / asset).touch()

            def write_sitemap(routes):
                content = "<urlset xmlns='urn:test'>" + "".join(
                    f"<url><loc>{dast.FRONTEND_ORIGIN}{path}</loc></url>" for path in routes)
                sitemap.write_text(content + "</urlset>", encoding="utf-8")

            with mock.patch.object(dast, "ROOT", root):
                write_sitemap(paths)
                requests = dast.frontend_inventory()
                self.assertEqual(58, len(requests))
                self.assertEqual([dast.FRONTEND_ORIGIN + path for path in ("/site.webmanifest", "/sw.js")],
                                 [request["url"] for request in requests[-2:]])
                for routes in (paths + ["/over-budget/"], paths[:-1] + [paths[0]], []):
                    with self.subTest(size=len(routes)):
                        write_sitemap(routes)
                        with self.assertRaisesRegex(dast.DastError, "56-page budget"):
                            dast.frontend_inventory()

    def test_backend_inventory_is_bounded_and_read_only(self):
        requests = dast.backend_inventory()
        self.assertLessEqual(len(requests), 12)
        self.assertEqual({"GET", "OPTIONS"}, {item["method"] for item in requests})
        self.assertEqual(dast.BACKEND_PATHS, {dast.urllib.parse.urlsplit(item["url"]).path for item in requests})

    def test_explicit_domain_roles_keep_the_request_budgets(self):
        self.assertNotEqual(dast.FRONTEND_ORIGIN, dast.frontend_origin("legacy"))
        destination = dast.frontend_origin("destination")
        self.assertEqual(dast.FRONTEND_ORIGIN, destination)
        inventory = dast.frontend_inventory(destination)
        self.assertEqual(dast.frontend_inventory(), inventory)
        self.assertTrue(all(item["url"].startswith(destination + "/") for item in inventory))
        allowed = dast.backend_allowed_origins("legacy")
        self.assertEqual(16, len(dast.backend_inventory(allowed)))
        with self.assertRaises(dast.DastError):
            dast.backend_allowed_origins("destination")
        with self.assertRaises(dast.DastError):
            dast.backend_inventory((dast.FRONTEND_ORIGIN, "https://rodrioliveira.com.evil.test"))
        with self.assertRaises(dast.DastError):
            dast.frontend_inventory("https://rodrioliveira.com.evil.test")

    def test_redirect_contract_preserves_path_and_query_without_following(self):
        source = dast.frontend_origin("legacy") + "/en/resume/?ref=public"
        destination = dast.frontend_origin("destination")
        self.assertEqual(destination + "/en/resume/?ref=public",
                         dast.validate_redirect(source, destination + "/en/resume/?ref=public", destination))
        for location in (destination + "/en/resume/", destination + "/en/resume/?ref=other",
                         "https://rodrioliveira.com.evil.test/en/resume/?ref=public",
                         "http://rodrioliveira.com/en/resume/?ref=public",
                         "https://user@rodrioliveira.com/en/resume/?ref=public",
                         "https://rodrioliveira.com:8443/en/resume/?ref=public",
                         destination + "/en/resume/?ref=public#fragment"):
            with self.subTest(location=location), self.assertRaises(dast.DastError):
                dast.validate_redirect(source, location, destination)
        with self.assertRaises(dast.DastError):
            dast.validate_redirect(source.replace("/en/resume/", "/en/../resume/"), destination + "/en/resume/?ref=public", destination)

    def test_http_upgrade_is_one_exact_request_without_redirect_following(self):
        source = "http://rodrioliveira.com/"
        def redirect(status, location):
            return dast.urllib.error.HTTPError(source, status, "Moved", {"Location": location}, io.BytesIO(b""))
        opener = mock.MagicMock()
        opener.open.side_effect = [redirect(301, dast.FRONTEND_ORIGIN + "/"),
                                   redirect(301, "http://rodrioliveira.com/"),
                                   redirect(302, dast.FRONTEND_ORIGIN + "/"),
                                   redirect(301, "https://other.example/")]
        with mock.patch.object(dast.urllib.request, "build_opener", return_value=opener):
            self.assertEqual({"status": 301, "destinationRole": "canonical", "followed": False},
                             dast.verify_http_upgrade())
            for _ in range(3):
                with self.assertRaises(dast.DastError):
                    dast.verify_http_upgrade()
        self.assertEqual(4, opener.open.call_count)
        self.assertTrue(all(call.args[0].full_url == source for call in opener.open.call_args_list))

    def test_legacy_redirect_is_recorded_without_a_second_request(self):
        legacy = "https://rodri-oliveira-dev.github.io"
        canonical = "https://rodrioliveira.com"
        request = {"method": "GET", "url": legacy + "/en/", "headers": {}}
        def redirect(location):
            return dast.urllib.error.HTTPError(request["url"], 301, "Moved", {"Location": location}, io.BytesIO(b""))
        opener = mock.MagicMock()
        opener.open.side_effect = [redirect(canonical + "/en/"), redirect("https://attacker.example/en/")]
        def origin(role="canonical"):
            return legacy if role == "legacy" else canonical
        with mock.patch.object(dast, "frontend_origin", side_effect=origin), \
             mock.patch.object(dast.urllib.request, "build_opener", return_value=opener):
            result = dast.guarded_fetch(request, legacy, "http://dast-zap:8080", "frontend", 0)
            self.assertEqual(301, result["status"])
            self.assertEqual("canonical", result["redirectRole"])
            with self.assertRaises(dast.DastError):
                dast.guarded_fetch(request, legacy, "http://dast-zap:8080", "frontend", 0)
        self.assertEqual(2, opener.open.call_count)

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
            dast.validate_request("backend", good, 16, origin)

    def test_role_matrix_does_not_treat_direct_200_as_success(self):
        origin = dast.frontend_origin()
        headers = {"Access-Control-Allow-Origin": origin}
        dast.check_backend_response("origin", "/api/web-push/config", "GET", origin, (origin,), 401, headers)
        with self.assertRaises(dast.DastError):
            dast.check_backend_response("origin", "/api/web-push/config", "GET", origin, (origin,), 200, headers)
        gateway_headers = {**headers, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                           "Referrer-Policy": "strict-origin-when-cross-origin", "Access-Control-Allow-Methods": "GET"}
        dast.check_backend_response("gateway", "/api/web-push/config", "OPTIONS", origin, (origin,), 204, gateway_headers)
        denied = {k: v for k, v in gateway_headers.items() if k != "Access-Control-Allow-Origin"}
        dast.check_backend_response("gateway", "/api/web-push/config", "GET", dast.DENIED_ORIGIN, (origin,), 403, denied)
        with self.assertRaises(dast.DastError):
            dast.check_backend_response("gateway", "/api/web-push/config", "OPTIONS", dast.DENIED_ORIGIN, (origin,), 403, gateway_headers)
        for path, request_headers in (("/api/health", {"Origin": origin}),
                                      ("/api/web-push/config", {"Origin": origin, "Cookie": "synthetic"}),
                                      ("/api/web-push/config", {"Origin": origin, "Authorization": "synthetic"})):
            with self.assertRaises(dast.DastError):
                dast.validate_request("backend", {"method": "GET", "url": dast.backend_gateway() + path,
                                      "headers": request_headers}, 0, dast.backend_gateway())

    def test_history_matches_role_and_status(self):
        record = {"method": "GET", "path": "/api/web-push/config", "status": 401, "destinationRole": "origin"}
        dast.verify_history([record], [record])
        for changed in ({**record, "destinationRole": "gateway"}, {**record, "status": 200}):
            with self.assertRaises(dast.DastError):
                dast.verify_history([record], [changed])

    def test_history_diagnostic_distinguishes_missing_from_unexpected_status(self):
        expected = [{"method": "GET", "path": "/", "status": 200}]
        for observed, detail, unexpected in (
            ([], "HISTORY_MISSING", 0),
            ([{**expected[0], "status": 304}], "HISTORY_UNEXPECTED", 1),
        ):
            with self.subTest(detail=detail), self.assertRaises(dast.DastError) as failure:
                dast.verify_history(expected, observed)
            self.assertEqual(detail, failure.exception.detail)
            self.assertEqual(1, failure.exception.metrics["missingCount"])
            self.assertEqual(unexpected, failure.exception.metrics["unexpectedCount"])

    def test_backend_reports_status_before_cors_and_never_exposes_header_values(self):
        origin = dast.frontend_origin()
        with self.assertRaises(dast.DastError) as failure:
            dast.check_backend_response("gateway", "/api/web-push/config", "GET", origin, (origin,), 503, {})
        self.assertEqual("HTTP_STATUS_MISMATCH", failure.exception.detail)
        self.assertEqual({"expectedStatus": 200, "observedStatus": 503}, failure.exception.metrics)
        with self.assertRaises(dast.DastError) as failure:
            dast.check_backend_response("gateway", "/api/web-push/config", "GET", origin, (origin,), 200,
                                        {"Access-Control-Allow-Origin": origin, "Cache-Control": "private-canary"})
        self.assertEqual("CACHE_CONTROL_MISMATCH", failure.exception.detail)
        self.assertNotIn("private-canary", str(failure.exception))

    def test_frontend_request_budget_covers_full_inventory(self):
        origin = dast.frontend_origin()
        request = {"method": "GET", "url": origin + "/case-studies/portfolio/", "headers": {}}
        dast.validate_request("frontend", request, 57, origin)
        with self.assertRaises(dast.DastError):
            dast.validate_request("frontend", request, 58, origin)

        with tempfile.TemporaryDirectory() as temporary:
            output = pathlib.Path(temporary) / "dast-frontend"
            dast.write_report(output, "frontend", "PASS", [], [], "sha", "passive", 1)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(58, manifest["requestBudget"])
            self.assertEqual(56, manifest["sitemapPageBudget"])

    def test_history_ignores_only_matching_request_only_site_entries(self):
        expected = [{"method": "GET", "path": "/en/", "status": 200}]
        dast.verify_history(expected, expected + [{"method": "GET", "path": "/en", "status": 0, "siteTreePlaceholder": True}])
        nested = [{"method": "GET", "path": "/case-studies/example/", "status": 200}]
        dast.verify_history(nested, nested + [{"method": "GET", "path": "/case-studies", "status": 0, "siteTreePlaceholder": True}])
        with self.assertRaises(dast.DastError):
            dast.verify_history(expected, expected + [{"method": "GET", "path": "/api/subscriptions", "status": 0, "siteTreePlaceholder": True}])
        with self.assertRaises(dast.DastError):
            dast.verify_history(expected, [{"method": "GET", "path": "/en/", "status": 0}])

    def test_frontend_tree_uses_ancestor_nodes_not_http_request_count(self):
        # 55 actual responses, 59 legitimate typed tree nodes (the failed run shape).
        # Use synthetic paths so future sitemap changes do not change this regression.
        paths = [f"/section{i % 6}/page{i}/" for i in range(55)]
        expected = [{"method": "GET", "path": path, "status": 200} for path in paths]
        placeholders = [{"method": "GET", "path": path.rstrip("/"), "status": 0,
                         "siteTreePlaceholder": True} for path in paths]
        placeholders.extend({"method": "GET", "path": f"/section{i}", "status": 0,
                             "siteTreePlaceholder": True} for i in range(3))
        placeholders.append({"method": "GET", "path": "", "status": 0, "siteTreePlaceholder": True})
        self.assertEqual(59, len(placeholders))
        dast.verify_history(expected, expected + placeholders)
        for rogue in ({**placeholders[0], "siteTreePlaceholder": False},
                      {**placeholders[0], "path": "/section0/unreviewed"},
                      {**placeholders[0], "method": "HEAD"},
                      placeholders[0]):
            with self.subTest(rogue=rogue), self.assertRaises(dast.DastError):
                dast.verify_history(expected, expected + placeholders + [rogue])
        # A temporary record must never replace a real response.
        with self.assertRaises(dast.DastError):
            dast.verify_history(expected, expected[:-1] + placeholders)

    def test_temporary_root_alias_is_one_slot_and_never_replaces_traffic(self):
        expected = [{"method": "GET", "path": "/", "status": 200}]
        alias = {"method": "GET", "path": "", "status": 0, "siteTreePlaceholder": True}
        dast.verify_history(expected, expected + [alias])
        cases = (
            ({**alias, "siteTreePlaceholder": False}, "placeholderTypeCount"),
            ({**alias, "destinationRole": "origin"}, "placeholderRoleCount"),
            ({**alias, "method": "HEAD"}, "placeholderMethodCount"),
            ({**alias, "path": "//"}, "placeholderPathCount"),
            ({**alias, "path": "/unexpected"}, "placeholderPathCount"),
            ({**alias, "path": "/"}, "placeholderDuplicateCount"),
            (alias, "placeholderDuplicateCount"),
        )
        for rogue, reason in cases:
            with self.subTest(reason=reason, rogue=rogue), self.assertRaises(dast.DastError) as failure:
                dast.verify_history(expected, expected + [alias, rogue])
            metrics = failure.exception.metrics
            self.assertEqual(1, metrics["unmatchedCount"])
            self.assertEqual(1, metrics[reason])
            self.assertEqual(1, metrics["placeholderRootAliasCount"])
            self.assertEqual(1, metrics["placeholderLimit"])
            self.assertEqual(metrics, dast.sanitized_diagnostic("HISTORY_PLACEHOLDERS", metrics)["failureMetrics"])
        for observed in ([alias], [{**alias, "status": 200}]):
            with self.assertRaises(dast.DastError):
                dast.verify_history(expected, observed)

    def test_passive_plan_waits_for_probe_signal_before_reports(self):
        plan = dast.plan_text(dast.FRONTEND_ORIGIN, False)
        self.assertIn("fileName: /zap/wrk/probe-complete.signal", plan)
        self.assertLess(plan.index("fileName:"), plan.index("type: passiveScan-wait"))
        self.assertLess(plan.index("type: passiveScan-wait"), plan.index("type: report"))

    def test_backend_config_get_requires_cors_header(self):
        origin = dast.backend_gateway()
        request = {"method": "GET", "url": origin + "/api/web-push/config",
                   "headers": {"Origin": dast.FRONTEND_ORIGIN}}
        def response(cors):
            value = io.BytesIO(b"{}")
            value.status = 200
            value.headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Referrer-Policy": "strict-origin-when-cross-origin"}
            if cors:
                value.headers["Access-Control-Allow-Origin"] = dast.FRONTEND_ORIGIN
            return value
        opener = mock.MagicMock()
        opener.open.side_effect = [response(False), response(True)]
        with mock.patch.object(dast.urllib.request, "build_opener", return_value=opener):
            with self.assertRaises(dast.DastError):
                dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0)
            self.assertEqual(200, dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0)["status"])

    def test_dual_origin_backend_checks_only_the_explicit_phase_origins(self):
        origin = dast.backend_origin()
        allowed = dast.backend_allowed_origins("legacy")
        request = {"method": "GET", "url": origin + "/api/web-push/config", "headers": {"Origin": allowed[1]}}
        def response(cors):
            value = io.BytesIO(b"{}")
            value.status = 401
            value.headers = {"Access-Control-Allow-Origin": cors}
            return value
        opener = mock.MagicMock()
        opener.open.side_effect = [response(allowed[0]), response(allowed[1])]
        with mock.patch.object(dast.urllib.request, "build_opener", return_value=opener):
            with self.assertRaises(dast.DastError):
                dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0, allowed)
            record = dast.guarded_fetch(request, origin, "http://dast-zap:8080", "backend", 0, allowed)
        self.assertEqual("allowed", record["originCase"])
        denied = {**request, "headers": {"Origin": "https://rodrioliveira.com.evil.test"}}
        with self.assertRaises(dast.DastError):
            dast.validate_request("backend", denied, 0, origin, allowed)

    def test_public_active_origin_is_impossible(self):
        with self.assertRaises(dast.DastError):
            dast.validate_request("backend", {"method": "POST", "url": dast.backend_origin() + "/api/subscriptions", "headers": {}}, 0, dast.backend_origin())
        with self.assertRaises(dast.DastError):
            dast.plan_text(dast.backend_origin(), True)
        with self.assertRaises(dast.DastError):
            dast.plan_text("http://dast-stack", True)
        with self.assertRaises(dast.DastError):
            dast.plan_text("http://dast-stack", True, site_origin="https://unauthorized.invalid")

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
    def test_alert_instances_preserve_safe_diagnostics_without_leaking_canaries(self):
        canary = "SyntheticPrivateToken123456789"
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            raw = root / "raw.json"
            raw.write_text(json.dumps({"site": [{"alerts": [{"pluginid": "10055", "alertRef": "10055-1",
                "name": "Content Security Policy Header Not Set", "riskcode": "2", "instances": [
                    {"uri": dast.FRONTEND_ORIGIN + "/?opaque=" + canary, "param": "script-src",
                     "evidence": "script-src", "attack": canary},
                    {"uri": dast.FRONTEND_ORIGIN + "/en/?opaque=" + canary, "param": canary,
                     "evidence": canary},
                ]}]}]}), encoding="utf-8")
            alerts = dast.parse_alerts(raw, "frontend")
            self.assertEqual(2, len(alerts))
            self.assertEqual("1", alerts[0]["subId"])
            self.assertEqual("script-src", alerts[0]["evidence"])
            self.assertEqual("withheld", alerts[1]["evidenceStatus"])
            self.assertEqual("unrecognized_or_sensitive", alerts[1]["parameterReason"])
            status, alerts = dast.evaluate(alerts, True)
            self.assertEqual("ALERTS", status)
            self.assertTrue(all(a["rejectionReason"] == "unaccepted_high_or_medium" for a in alerts))
            out = root / "dast-frontend"
            dast.write_report(out, "frontend", status, [], alerts, "sha", "passive", 1, strict=True)
            published = "".join(path.read_text(encoding="utf-8") for path in out.iterdir())
            self.assertNotIn(canary, published)
            self.assertNotIn("opaque=", published)
            self.assertIn("script-src", published)
            self.assertEqual(2, json.loads((out / "manifest.json").read_text())["alertCount"])
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha", strict=True))
            self.assertEqual("UNACCEPTED_SECURITY_ALERTS", json.loads((root / "consolidated.json").read_text())["reasons"]["frontend"])

    def test_report_rejects_wrong_origin_even_on_an_allowed_route(self):
        with tempfile.TemporaryDirectory() as temporary:
            raw = pathlib.Path(temporary) / "raw.json"
            for uri in ("https://rodri-oliveira-dev.github.io.evil.test/en/",
                        "https://rodri-oliveira-dev.github.io:443/en/",
                        "https://user@rodri-oliveira-dev.github.io/en/"):
                raw.write_text(json.dumps({"site": [{"alerts": [{"pluginid": "10055", "riskcode": "2",
                    "instances": [{"uri": uri}]}]}]}), encoding="utf-8")
                with self.subTest(uri=uri), self.assertRaises(dast.DastError):
                    dast.parse_alerts(raw, "frontend")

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
            with self.assertRaises(dast.urllib.error.HTTPError) as caught:
                opener.open(f"http://127.0.0.1:{server.server_port}/", timeout=2)
            self.assertEqual(302, caught.exception.code)
            caught.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_alerts_and_expiring_exact_allowlist(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            report = root / "raw.json"
            report.write_text(json.dumps({"site": [{"alerts": [
                {"pluginid": "10020", "riskcode": "2", "instances": [{"uri": dast.backend_origin() + "/api/health?opaque=secret"}]},
                {"pluginid": "10021", "riskcode": "1", "instances": [{"uri": dast.backend_origin() + "/api/health"}]},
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
            alert = {"ruleId": "10055", "severity": "Medium", "path": "/", "target": "frontend",
                     "accepted": False, "rejectionReason": "unaccepted_high_or_medium"}
            dast.write_report(root / "dast-frontend", "frontend", "ALERTS", [], [alert], "sha", "passive", 1)
            self.assertEqual(0, dast.consolidate(root, ["frontend"], "sha", strict=False))
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha", strict=True))
            report = json.loads((root / "consolidated.json").read_text(encoding="utf-8"))
            self.assertEqual({"frontend": "ALERTS", "backend": "SKIPPED", "active": "SKIPPED"}, report["targets"])
            (root / "dast-frontend" / "alerts.json").write_text("[]", encoding="utf-8")
            self.assertEqual(1, dast.consolidate(root, ["frontend"], "sha", strict=False))
            self.assertEqual("ARTIFACT_INVALID", json.loads((root / "consolidated.json").read_text())["reasons"]["frontend"])

    def test_artifacts_cannot_escape_reviewed_directories(self):
        with self.assertRaises(dast.DastError):
            dast.checked_artifact_dir(dast.ROOT / "docs" / "unexpected-report")
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(pathlib.Path(temporary).resolve(), dast.checked_artifact_dir(pathlib.Path(temporary)))


if __name__ == "__main__":
    unittest.main()
