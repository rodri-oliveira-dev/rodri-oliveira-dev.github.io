"""Regression tests for the release's real HTTP CORS probes."""

import http.client
import importlib.util
import io
import json
from contextlib import redirect_stdout
import os
from email.message import Message
from pathlib import Path
import sys
import unittest
import urllib.error
from unittest.mock import MagicMock, Mock, patch

SPEC = importlib.util.spec_from_file_location("verify_web_push_smoke", Path(__file__).with_name("verify-web-push-smoke.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
ORIGIN = "https://rodrioliveira.com"
LEGACY_ORIGIN = "https://rodri-oliveira-dev.github.io"
PUBLIC_KEY = "BNh4j9xq8HTjPVyUY7uwFZEE0J6LIVtTQRBfF1GdckdR2u8DLbE4RyP_tHEeN7YwY7r9ZVJd0B1N6lQv4Dq7Y8M"


def response(status, body=b"", headers=()):
    message = Message()
    for name, value in headers:
        message.add_header(name, value)
    return status, body, message


def allowed(origin=ORIGIN, method=None):
    fields = [("Access-Control-Allow-Origin", origin)]
    if method:
        fields += [("Access-Control-Allow-Methods", f"{method}, OPTIONS"),
                   ("Access-Control-Allow-Headers", "content-type")]
    return fields


def fixtures(enabled, origin=ORIGIN):
    health = response(200, b'{"status":"healthy"}')
    configuration = response(200, json.dumps({"enabled": enabled, **({"vapidPublicKey": PUBLIC_KEY} if enabled else {})}).encode(), allowed(origin))
    preflights = [response(204, headers=allowed(origin, method)) for method in ("POST", "DELETE")]
    denied = [response(403), response(204), response(204)]
    return [health, configuration, *preflights, *denied, response(401)]


class WebPushSmokeTests(unittest.TestCase):
    def run_main(self, enabled, responses, additional="[]", protected=False):
        arguments = ["verify-web-push-smoke.py", "--base-url", "https://function.azurewebsites.net",
                     "--public-enabled", str(enabled).lower()]
        if protected:
            arguments.append("--gateway-protected")
        with (patch.object(sys, "argv", arguments),
              patch.dict(os.environ, {"SITE_PUBLIC_ORIGIN": ORIGIN, "SITE_ADDITIONAL_ORIGINS": additional}),
              patch.object(MODULE, "request", side_effect=responses) as mocked,
              patch.object(MODULE.time, "sleep")):
            MODULE.main()
        return mocked

    def test_enabled_release_checks_both_preflights_and_admin_without_writes(self):
        mocked = self.run_main(True, fixtures(True))
        options = [call for call in mocked.call_args_list if len(call.args) > 1 and call.args[1] == "OPTIONS"]
        self.assertEqual(4, len(options))
        self.assertEqual("POST", options[0].args[2]["Access-Control-Request-Method"])
        self.assertEqual("DELETE", options[1].args[2]["Access-Control-Request-Method"])

    def test_disabled_release_checks_both_preflights_and_admin(self):
        mocked = self.run_main(False, fixtures(False))
        options = [call for call in mocked.call_args_list if len(call.args) > 1 and call.args[1] == "OPTIONS"]
        self.assertEqual(4, len(options))
        self.assertEqual("POST", options[0].args[2]["Access-Control-Request-Method"])
        self.assertEqual("DELETE", options[1].args[2]["Access-Control-Request-Method"])

    def test_legacy_origin_is_checked_when_explicitly_configured(self):
        second = LEGACY_ORIGIN
        samples = [fixtures(True)[0], *fixtures(True)[1:4],
                   response(200, json.dumps({"enabled": True, "vapidPublicKey": PUBLIC_KEY}).encode(), allowed(second)),
                   response(204, headers=allowed(second, "POST")),
                   response(204, headers=allowed(second, "DELETE")),
                   *fixtures(True)[4:]]
        self.run_main(True, samples, json.dumps([second, ORIGIN, second]))

    def test_missing_preflight_headers_block_release(self):
        samples = fixtures(True)
        samples[2] = response(204, headers=[("Access-Control-Allow-Origin", ORIGIN)])
        with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
            self.run_main(True, samples)

    def test_disabled_release_rejects_missing_preflight_headers(self):
        samples = fixtures(False)
        samples[2] = response(204, headers=[("Access-Control-Allow-Origin", ORIGIN)])
        with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
            self.run_main(False, samples)

    def test_invalid_vapid_point_blocks_release(self):
        samples = fixtures(True)
        samples[1] = response(200, json.dumps({"enabled": True, "vapidPublicKey": "A" * 87}).encode(), allowed())
        with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
            self.run_main(True, samples)

    def test_duplicate_or_wildcard_headers_block_release(self):
        for headers in (allowed() + [("Access-Control-Allow-Origin", ORIGIN)],
                        [("Access-Control-Allow-Origin", "*")]):
            samples = fixtures(True)
            samples[1] = response(200, json.dumps({"enabled": True, "vapidPublicKey": PUBLIC_KEY}).encode(), headers)
            with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
                self.run_main(True, samples)

    def test_unauthorized_origin_cannot_receive_permission(self):
        samples = fixtures(True)
        samples[5] = response(204, headers=allowed("https://cors-denied.invalid", "POST"))
        with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
            self.run_main(True, samples)

    def test_admin_must_reject_unauthenticated_request(self):
        samples = fixtures(False)
        samples[-1] = response(200)
        with self.assertRaisesRegex(SystemExit, "HTTP/CORS smoke check failed"):
            self.run_main(False, samples)

    def test_invalid_origin_environment_blocks_release(self):
        with self.assertRaisesRegex(SystemExit, "Invalid terraform-dev origin"):
            self.run_main(False, [], '["http://evil.example"]')

    def test_protected_origin_rejects_all_direct_operations_without_creating_subscription(self):
        samples = [response(200, b'{"status":"healthy"}'),
                   response(401), response(403), response(401), response(401)]
        mocked = self.run_main(True, samples, protected=True)
        self.assertEqual(["GET", "GET", "POST", "DELETE", "POST"],
                         [call.args[1] if len(call.args) > 1 else "GET" for call in mocked.call_args_list])
        self.assertNotIn("read_body", mocked.call_args_list[0].kwargs)
        self.assertTrue(all(call.kwargs == {"read_body": False}
                            for call in mocked.call_args_list[1:]))

    def test_protected_origin_refuses_anonymous_success_or_redirect(self):
        for status in (200, 202, 302, 400, 405):
            samples = [response(200, b'{"status":"healthy"}'), response(status)]
            with self.subTest(status=status), self.assertRaisesRegex(SystemExit, "Protected origin smoke check failed"):
                self.run_main(True, samples, protected=True)


    def test_transient_protected_statuses_retry_and_require_denial(self):
        for status in (404, 408, 429, 500, 502, 503, 504):
            with self.subTest(status=status):
                samples = [response(200, b'{"status":"healthy"}'),
                           response(status), response(401), response(403),
                           response(401), response(401)]
                mocked = self.run_main(True, samples, protected=True)
                self.assertEqual(mocked.call_args_list[1], mocked.call_args_list[2])
                self.assertEqual(6, mocked.call_count)

    def test_protected_retry_exhaustion_never_passes(self):
        for status in (404, 503):
            samples = [response(200, b'{"status":"healthy"}')] + [
                response(status)] * MODULE.PROTECTED_ATTEMPTS
            with self.subTest(status=status), self.assertRaisesRegex(
                    SystemExit, "Protected origin smoke check failed"):
                self.run_main(True, samples, protected=True)

    def test_anonymous_success_after_transient_failure_stops_immediately(self):
        base = "https://function.azurewebsites.net"
        with (patch.object(MODULE, "request", side_effect=[
                response(503), response(200), response(401)]) as mocked,
              patch.object(MODULE.time, "sleep") as sleep,
              self.assertRaises(SystemExit)):
            MODULE.check_protected_origin(base, "/api/web-push/config", "GET")
        self.assertEqual(2, mocked.call_count)
        sleep.assert_called_once()

    def test_transport_retry_and_sanitized_diagnostics(self):
        base = "https://function.azurewebsites.net"
        output = io.StringIO()
        with (patch.object(MODULE, "request", side_effect=[
                OSError("secret-exception"), response(503, b"secret-body",
                    [("Authorization", "secret-header")]), response(401)]) as mocked,
              patch.object(MODULE.time, "sleep") as sleep,
              redirect_stdout(output)):
            MODULE.check_protected_origin(base, "/api/subscriptions", "DELETE")
        self.assertEqual(3, mocked.call_count)
        self.assertEqual(2, sleep.call_count)
        self.assertIn("DELETE /api/subscriptions: HTTP 503", output.getvalue())
        self.assertIn("DELETE /api/subscriptions: HTTP 401", output.getvalue())
        self.assertNotIn("secret-", output.getvalue())

    def test_unauthenticated_success_or_redirect_never_retried_on_any_route(self):
        for method, path in (("GET", "/api/web-push/config"),
                             ("POST", "/api/subscriptions"),
                             ("DELETE", "/api/subscriptions"),
                             ("POST", "/api/web-push/test")):
            for status in (200, 201, 202, 204, 302, 400):
                with (self.subTest(method=method, status=status),
                      patch.object(MODULE, "request", return_value=response(status)) as mocked,
                      patch.object(MODULE.time, "sleep") as sleep,
                      self.assertRaises(SystemExit)):
                    MODULE.check_protected_origin("https://function.azurewebsites.net", path, method)
                mocked.assert_called_once()
                sleep.assert_not_called()


    def test_observed_anonymous_200_cannot_be_masked_by_body_or_close_error(self):
        opened = Mock()
        opened.getcode.return_value = 200
        opened.headers = Message()
        opened.read.side_effect = TimeoutError("secret body timeout")
        opened.close.side_effect = OSError("secret close failure")
        opener = Mock()
        opener.open.return_value = opened
        output = io.StringIO()
        with (patch.object(MODULE.urllib.request, "build_opener", return_value=opener),
              patch.object(MODULE.time, "sleep") as sleep,
              redirect_stdout(output),
              self.assertRaisesRegex(SystemExit, "Protected origin smoke check failed")):
            MODULE.check_protected_origin("https://function.azurewebsites.net",
                                          "/api/web-push/config", "GET")
        opener.open.assert_called_once()
        opened.read.assert_not_called()
        opened.close.assert_called_once()
        sleep.assert_not_called()
        self.assertIn("HTTP 200", output.getvalue())
        self.assertNotIn("secret", output.getvalue())

    def test_protected_http_error_status_is_preserved_without_reading_body(self):
        for status in (302, 401, 503):
            error = urllib.error.HTTPError("https://function.azurewebsites.net",
                                          status, "reason", Message(), None)
            opener = Mock()
            opener.open.side_effect = error
            with (patch.object(MODULE.urllib.request, "build_opener", return_value=opener),
                  patch.object(error, "read", side_effect=TimeoutError("secret")) as read,
                  patch.object(error, "close") as close):
                actual, body, _ = MODULE.request("https://function.azurewebsites.net",
                                                 read_body=False)
            self.assertEqual((status, b""), (actual, body))
            read.assert_not_called()
            close.assert_called_once()

    def test_default_request_still_reads_health_and_cors_body(self):
        opened = MagicMock()
        opened.getcode.return_value = 200
        opened.read.return_value = b'{"status":"healthy"}'
        opened.headers = Message()
        opener = Mock()
        opener.open.return_value = opened
        with patch.object(MODULE.urllib.request, "build_opener", return_value=opener):
            status, body, headers = MODULE.request("https://function.azurewebsites.net/api/health")
        self.assertEqual((200, b'{"status":"healthy"}', opened.headers), (status, body, headers))
        opened.read.assert_called_once_with(16_384)
        opened.__exit__.assert_called_once()

    def test_protocol_errors_are_sanitized_and_retry_is_bounded(self):
        base = "https://function.azurewebsites.net"
        for statuses, succeeds in (([http.client.BadStatusLine("secret-status"), response(401)], True),
                                   ([http.client.BadStatusLine("secret-status")] * MODULE.PROTECTED_ATTEMPTS, False)):
            output = io.StringIO()
            with (self.subTest(succeeds=succeeds),
                  patch.object(MODULE, "request", side_effect=statuses) as mocked,
                  patch.object(MODULE.time, "sleep") as sleep,
                  redirect_stdout(output)):
                if succeeds:
                    MODULE.check_protected_origin(base, "/api/subscriptions", "POST")
                else:
                    with self.assertRaisesRegex(SystemExit, "Protected origin smoke check failed"):
                        MODULE.check_protected_origin(base, "/api/subscriptions", "POST")
            self.assertEqual(len(statuses), mocked.call_count)
            self.assertEqual(len(statuses) - 1, sleep.call_count)
            self.assertIn("transport/protocol error", output.getvalue())
            self.assertNotIn("secret-status", output.getvalue())


if __name__ == "__main__":
    unittest.main()
