"""Offline checks for the programs copied into the isolated scan containers."""

import contextlib
import io
import json
import pathlib
import unittest
import urllib.error
from unittest import mock

import active_probe
import public_probe
import zap_control
import zap_history


FIXTURE_KEYS = {name: chr(65 + index) * 43 for index, name in enumerate(active_probe.FUNCTION_NAMES.values())}


class HelperTests(unittest.TestCase):
    def test_public_probe_accounts_for_every_request_and_fails_closed(self):
        inventory = [{"method": "GET", "url": public_probe.frontend_origin() + "/", "headers": {}}]
        with mock.patch.object(public_probe, "frontend_inventory", return_value=inventory), \
             mock.patch.object(public_probe, "guarded_fetch", return_value={"method": "GET", "path": "/", "status": 200}) as fetch, \
             mock.patch("sys.argv", ["public_probe.py", "frontend"]), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(0, public_probe.main())
        self.assertTrue(json.loads(output.getvalue())["complete"])
        fetch.assert_called_once_with(inventory[0], public_probe.frontend_origin(), "http://dast-zap:8080", "frontend", 0, None)
        with mock.patch.object(public_probe, "backend_inventory", return_value=inventory), \
             mock.patch.object(public_probe, "backend_gateway", return_value="https://backend.example"), \
             mock.patch.object(public_probe, "guarded_fetch", side_effect=RuntimeError("synthetic failure")), \
             mock.patch("sys.argv", ["public_probe.py", "backend"]), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(1, public_probe.main())
        self.assertEqual({"records": [], "complete": False, "reason": "OPERATIONAL_FAILURE"}, json.loads(output.getvalue()))

    def test_public_probe_keeps_closed_failure_code_without_raw_headers(self):
        from zap_dast import DastError
        inventory = public_probe.backend_inventory()
        failure = DastError("private-header-value", detail="HTTP_STATUS_MISMATCH",
                            metrics={"expectedStatus": 200, "observedStatus": 403, "secret": 42})
        with mock.patch.object(public_probe, "backend_inventory", return_value=inventory), \
             mock.patch.object(public_probe, "guarded_fetch", side_effect=failure), \
             mock.patch("sys.argv", ["public_probe.py", "backend"]), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(1, public_probe.main())
        self.assertNotIn("private-header-value", output.getvalue())
        self.assertEqual({"expectedStatus": 200, "observedStatus": 403, "requestIndex": 0},
                         json.loads(output.getvalue())["failureMetrics"])

    def test_zap_control_requires_api_success_and_valid_certificate(self):
        response = mock.MagicMock()
        response.__enter__.return_value = io.BytesIO(b'{"version":"2.17.0"}')
        opener = mock.MagicMock()
        opener.open.return_value = response
        with mock.patch.object(zap_control.urllib.request, "build_opener", return_value=opener), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            zap_control.main("version")
        self.assertEqual("2.17.0", json.loads(output.getvalue())["version"])
        response.__enter__.return_value = io.BytesIO(b'{"code":"bad","message":"bad"}')
        with mock.patch.object(zap_control.urllib.request, "build_opener", return_value=opener):
            with self.assertRaisesRegex(RuntimeError, "control failed"):
                zap_control.main("pending")
        response.__enter__.return_value = io.BytesIO(b"wrong certificate")
        with mock.patch.object(zap_control.urllib.request, "build_opener", return_value=opener):
            with self.assertRaisesRegex(RuntimeError, "certificate is missing"):
                zap_control.main("rootcert")
        response.__enter__.return_value = io.BytesIO(b"-----BEGIN CERTIFICATE-----\nsynthetic\n")
        with mock.patch.object(zap_control.urllib.request, "build_opener", return_value=opener), \
             mock.patch.object(pathlib.Path, "write_bytes") as write:
            zap_control.main("rootcert")
        write.assert_called_once()
        self.assertEqual(b"-----BEGIN CERTIFICATE-----\nsynthetic\n", write.call_args.args[0])

    def test_history_extracts_only_safe_metadata_and_counts_blocked_attempts(self):
        def message(method, url, status, host=None):
            target = url if host is None else url.split(host, 1)[-1]
            header = f"{method} {target} HTTP/1.1\r\n"
            if host:
                header += f"Host: {host}\r\n"
            return {"requestHeader": header, "responseHeader": f"HTTP/1.1 {status} synthetic\r\n" if status else ""}
        origin = "http://dast-stack:80"
        messages = [message("POST", origin + "/api/subscriptions?secret=synthetic", 201),
                    message("GET", "http://external.invalid/", 0)]
        def api(path):
            return {"messages": messages} if "messages" in path else {"version": "2.17.0"}
        with mock.patch.object(zap_history, "api", side_effect=api), contextlib.redirect_stdout(io.StringIO()) as output:
            zap_history.main(origin, "active")
        result = json.loads(output.getvalue())
        self.assertEqual(1, result["blockedExternalAttempts"])
        self.assertEqual([{"method": "POST", "path": "/api/subscriptions", "status": 201}], result["requests"])
        forbidden = (
            ([message("POST", "https://site.example/", 200)], "frontend"),
            ([message("GET", "https://site.example/api/subscriptions", 200)], "backend"),
            ([message("GET", origin + "/api/web-push/test", 401)], "active"),
            ([message("GET", "http://external.invalid/", 200)], "active"),
            ([{"requestHeader": "broken", "responseHeader": ""}], "active"),
        )
        for entries, mode in forbidden:
            with self.subTest(mode=mode, entries=entries), \
                 mock.patch.object(zap_history, "api", return_value={"messages": entries}), \
                 self.assertRaises(RuntimeError):
                zap_history.main(origin if mode == "active" else "https://site.example", mode)
        with mock.patch.object(zap_history, "api", return_value={"messages": []}), self.assertRaisesRegex(RuntimeError, "empty"):
            zap_history.main(origin, "active")

    def test_active_probe_rejects_public_egress_and_checks_business_outcomes(self):
        for origin in ("https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"):
            with self.subTest(origin=origin), mock.patch.dict(active_probe.os.environ, {
                "DAST_PROBE_ORIGIN": origin, "DAST_ALLOWED_ORIGIN": origin,
            }):
                with mock.patch.object(active_probe.socket, "create_connection", return_value=mock.MagicMock()), \
                     self.assertRaisesRegex(RuntimeError, "public egress"):
                    active_probe.main()
                calls = []
                def fake_call(method, path, status, body=None, *, origin, allowed_origin, identity="valid", function_keys=None, include_function_key=True):
                    calls.append((method, path, status, origin, allowed_origin))
                    if path == "/api/web-push/config":
                        return {"enabled": True, "vapidPublicKey": "synthetic"}
                    if method == "POST" and path == "/api/subscriptions" and status == 201:
                        return {"subscriptionId": "synthetic", "cancellationCapability": "synthetic"}
                    return {}
                with mock.patch.object(active_probe.socket, "create_connection", side_effect=OSError("blocked")), \
                     mock.patch.object(active_probe, "FIXTURE_KEYS_PATH", mock.Mock(read_text=mock.Mock(return_value=json.dumps(FIXTURE_KEYS)))), \
                     mock.patch.object(active_probe, "call", side_effect=fake_call), contextlib.redirect_stdout(io.StringIO()) as output:
                    active_probe.main()
                self.assertEqual(16, len(calls))
                self.assertTrue(json.loads(output.getvalue())["egressBlocked"])
                self.assertIn(("DELETE", "/api/subscriptions", 202, origin, origin), calls)
                self.assertIn(("POST", "/api/subscriptions", 403, "https://unauthorized.invalid", origin), calls)
                with mock.patch.object(active_probe.socket, "create_connection", side_effect=OSError("blocked")), \
                     mock.patch.object(active_probe, "FIXTURE_KEYS_PATH", mock.Mock(read_text=mock.Mock(return_value=json.dumps(FIXTURE_KEYS)))), \
                     mock.patch.object(active_probe, "call", return_value={}), self.assertRaisesRegex(RuntimeError, "enabled path"):
                    active_probe.main()

    def test_active_probe_rejects_missing_invalid_or_incompatible_origin_before_network(self):
        valid = "https://rodrioliveira.com"
        cases = ({}, {"DAST_PROBE_ORIGIN": valid}, {"DAST_ALLOWED_ORIGIN": valid},
                 {"DAST_PROBE_ORIGIN": "http://rodrioliveira.com", "DAST_ALLOWED_ORIGIN": "http://rodrioliveira.com"},
                 {"DAST_PROBE_ORIGIN": "https://user@rodrioliveira.com", "DAST_ALLOWED_ORIGIN": "https://user@rodrioliveira.com"},
                 {"DAST_PROBE_ORIGIN": "https://rodrioliveira.com:443", "DAST_ALLOWED_ORIGIN": "https://rodrioliveira.com:443"},
                 {"DAST_PROBE_ORIGIN": "https://rodrioliveira.com/", "DAST_ALLOWED_ORIGIN": "https://rodrioliveira.com/"},
                 {"DAST_PROBE_ORIGIN": "https://unauthorized.invalid", "DAST_ALLOWED_ORIGIN": valid},
                 {"DAST_PROBE_ORIGIN": "https://rodri-oliveira-dev.github.io", "DAST_ALLOWED_ORIGIN": valid})
        for environment in cases:
            with self.subTest(environment=environment), mock.patch.dict(active_probe.os.environ, environment, clear=True), \
                 mock.patch.object(active_probe.socket, "create_connection") as network, \
                 self.assertRaisesRegex(ValueError, "Invalid isolated probe origin contract"):
                active_probe.main()
            network.assert_not_called()

    def test_active_probe_accepts_non_json_denial_but_requires_business_object(self):
        origin = "https://rodrioliveira.com"
        active_probe.RECORDS.clear()
        error = urllib.error.HTTPError(active_probe.BASE, 401, "denied", {},
                                       io.BytesIO(b"synthetic non JSON denial"))
        with mock.patch.object(active_probe.OPENER, "open", side_effect=error):
            self.assertEqual({}, active_probe.call("GET", "/api/web-push/config", 401,
                             origin=origin, allowed_origin=origin, identity="absent", function_keys=FIXTURE_KEYS))
        self.assertEqual(401, active_probe.RECORDS[-1]["status"])
        response = mock.MagicMock()
        response.status = 200
        response.read.return_value = b"not json"
        response.__enter__.return_value = response
        with mock.patch.object(active_probe.OPENER, "open", return_value=response), \
             self.assertRaises(active_probe.PreflightError) as failure:
            active_probe.call("GET", "/api/web-push/config", 200, origin=origin, allowed_origin=origin, function_keys=FIXTURE_KEYS)
        self.assertEqual("PREFLIGHT_RESPONSE_SCHEMA", failure.exception.detail)
        active_probe.RECORDS.clear()

    def test_function_keys_are_separate_from_identity_and_not_used_for_admin(self):
        self.assertEqual({"x-functions-key": FIXTURE_KEYS["get-web-push-configuration"]},
                         active_probe.function_key_headers("GET", "/api/web-push/config", FIXTURE_KEYS))
        self.assertEqual({}, active_probe.function_key_headers("GET", "/api/web-push/config", FIXTURE_KEYS, include=False))
        self.assertEqual({}, active_probe.function_key_headers("POST", "/api/web-push/test", FIXTURE_KEYS))
        self.assertEqual({}, active_probe.function_key_headers("GET", "/api/health", FIXTURE_KEYS))
        for invalid in ({}, {**FIXTURE_KEYS, "master": "X" * 43},
                        dict.fromkeys(FIXTURE_KEYS, "A" * 43)):
            with self.assertRaises(active_probe.PreflightError):
                active_probe.validate_function_keys(invalid)

    def test_history_marks_only_temporary_frontend_records(self):
        def message(kind, path):
            return {"requestHeader": f"GET https://site.example{path} HTTP/1.1\r\n",
                    "responseHeader": "", "type": kind}
        messages = [message("0", "/parent"), message(1, "/parent/"), message("0", "")]
        with mock.patch.object(zap_history, "api", side_effect=lambda p: {"messages": messages}
                              if "messages" in p else {"version": "2.17.1"}), contextlib.redirect_stdout(io.StringIO()) as output:
            zap_history.main("https://site.example", "frontend")
        requests = json.loads(output.getvalue())["requests"]
        self.assertEqual([True, False, True], [r["siteTreePlaceholder"] for r in requests])
        self.assertEqual({"method": "GET", "path": "", "status": 0, "siteTreePlaceholder": True}, requests[-1])

    def test_active_probe_call_keeps_response_data_out_of_records(self):
        active_probe.RECORDS.clear()
        response = mock.MagicMock()
        response.status = 201
        response.read.return_value = b'{"subscriptionId":"secret"}'
        response.__enter__.return_value = response
        with mock.patch.object(active_probe.OPENER, "open", return_value=response):
            self.assertEqual({"subscriptionId": "secret"}, active_probe.call("POST", "/api/subscriptions", 201,
                {"synthetic": True}, origin="https://rodrioliveira.com", allowed_origin="https://rodrioliveira.com",
                function_keys=FIXTURE_KEYS))
        self.assertEqual([{"method": "POST", "path": "/api/subscriptions", "status": 201,
                           "phase": "preflight", "case": "allowed", "identityCase": "valid", "functionKeyCase": "present"}], active_probe.RECORDS)
        error = urllib.error.HTTPError(active_probe.BASE, 403, "denied", {}, io.BytesIO(b"{}"))
        with mock.patch.object(active_probe.OPENER, "open", side_effect=error):
            active_probe.call("POST", "/api/subscriptions", 403, b"{}",
                origin="https://unauthorized.invalid", allowed_origin="https://rodrioliveira.com", function_keys=FIXTURE_KEYS)
        self.assertEqual("denied", active_probe.RECORDS[-1]["case"])
        with mock.patch.object(active_probe.OPENER, "open", return_value=response), self.assertRaisesRegex(RuntimeError, "Unexpected status"):
            active_probe.call("GET", "/api/health", 200,
                origin="https://rodrioliveira.com", allowed_origin="https://rodrioliveira.com")
        active_probe.RECORDS.clear()


if __name__ == "__main__":
    unittest.main()
