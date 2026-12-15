import importlib.util
import json
import unittest
import urllib.error
import urllib.request
import urllib.response
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import release_http


SPEC = importlib.util.spec_from_file_location(
    "site_only_smoke", Path(__file__).with_name("site-only-smoke.py")
)
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


class Response:
    def __init__(self, body, content_type, status=200):
        self.body = body
        self.status = status
        self.headers = Message()
        if content_type is not None:
            self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit):
        return self.body[:limit]

    def geturl(self):
        return "https://example.test/llms.txt"


class SiteOnlySmokeTests(unittest.TestCase):
    def response_for(self, request, timeout):
        path = "/" + request.full_url.split("/", 3)[-1] if request.full_url.count("/") >= 3 else "/"
        if path in smoke.HTML_CONTRACTS:
            return Response(smoke.HTML_CONTRACTS[path].encode(), "text/html")
        if path in smoke.PDF_PATHS:
            return Response(b"%PDF-1.7", "application/pdf")
        if path in smoke.JSON_CONTRACTS:
            samples = {
                "/site.webmanifest": {"start_url": "/", "icons": [{}]},
                "/.well-known/ard.json": {"entries": [{}]},
                "/.well-known/ai-catalog.json": {"specVersion": "1.0", "entries": [{}]},
                "/.well-known/poppy.json": {"protocol_version": "1.0", "organization": {"name": "Test"}},
                "/.well-known/agent-skills/index.json": {"skills": [{}]},
            }
            return Response(json.dumps(samples[path]).encode(), "application/json")
        return Response(smoke.TEXT_CONTRACTS[path].encode(), "text/plain")

    def test_validates_all_public_contracts_with_read_only_requests(self):
        with patch.object(urllib.request, "urlopen", side_effect=self.response_for) as urlopen, patch.object(
            urllib.request, "build_opener"
        ) as build_opener:
            direct_open = build_opener.return_value.open
            direct_open.side_effect = self.response_for
            smoke.validate("https://example.test/")
        expected = len(smoke.HTML_CONTRACTS) + len(smoke.PDF_PATHS) + len(smoke.JSON_CONTRACTS) + len(smoke.TEXT_CONTRACTS)
        self.assertEqual(urlopen.call_count, expected - 1)
        direct_open.assert_called_once()
        self.assertTrue(direct_open.call_args.args[0].full_url.endswith("/llms.txt"))
        calls = urlopen.call_args_list + direct_open.call_args_list
        self.assertTrue(all(call.args[0].get_method() == "GET" for call in calls))
        self.assertTrue(all(call.args[0].get_header("User-agent") ==
                            "RodriOliveira-ReleaseVerifier/1.0" for call in calls))

    def test_llms_rejects_invalid_status_mime_and_body(self):
        marker = smoke.TEXT_CONTRACTS["/llms.txt"].encode()
        cases = (
            (Response(marker, "text/plain", 201), "HTTP 201"),
            (Response(marker, None), "missing Content-Type"),
            (Response(marker, "text/html"), "Text media type contract failed"),
            (Response(b"wrong body", "text/plain"), "Text contract failed"),
        )
        for response, error in cases:
            with self.subTest(error=error), patch.object(
                urllib.request, "urlopen", side_effect=self.response_for
            ), patch.object(urllib.request, "build_opener") as build_opener:
                build_opener.return_value.open.return_value = response
                with self.assertRaisesRegex(RuntimeError, error):
                    smoke.validate("https://example.test/")

    def test_llms_accepts_explicit_markdown_with_charset(self):
        marker = smoke.TEXT_CONTRACTS["/llms.txt"].encode()
        with patch.object(urllib.request, "urlopen", side_effect=self.response_for), patch.object(
            urllib.request, "build_opener"
        ) as build_opener:
            build_opener.return_value.open.return_value = Response(marker, "text/markdown; charset=utf-8")
            smoke.validate("https://example.test/")

    def test_llms_redirect_is_not_followed(self):
        def http_open(request):
            headers = Message()
            headers["Content-Type"] = "text/plain"
            code = 200
            if request.full_url.endswith("/llms.txt"):
                headers["Location"] = "http://example.test/valid.txt"
                code = 302
            response = urllib.response.addinfourl(
                BytesIO(smoke.TEXT_CONTRACTS["/llms.txt"].encode()), headers, request.full_url, code
            )
            response.msg = "Found" if code == 302 else "OK"
            return response

        with patch.object(urllib.request.HTTPHandler, "http_open", side_effect=http_open) as mocked, patch.dict(
            "os.environ", {"no_proxy": "*"}
        ):
            with self.assertRaisesRegex(RuntimeError, "Redirecionamento inesperado.*HTTP 302") as error:
                smoke.request("http://example.test", "/llms.txt")
        self.assertIsNone(error.exception.__cause__)
        mocked.assert_called_once()
        self.assertTrue(all(call.args[0].full_url.endswith("/llms.txt") for call in mocked.call_args_list))

    def test_retries_are_bounded_and_failure_is_fail_closed(self):
        with patch.object(urllib.request, "urlopen", side_effect=TimeoutError("offline")) as urlopen, patch.object(
            release_http.time, "sleep"
        ):
            with self.assertRaisesRegex(RuntimeError, "Timeout"):
                smoke.request("https://example.test", "/")
        self.assertEqual(urlopen.call_count, smoke.MAX_ATTEMPTS)

    def test_rejects_invalid_minimum_contract(self):
        with patch.object(
            urllib.request, "urlopen", return_value=Response(b"{}", "application/json")
        ):
            with self.assertRaisesRegex(RuntimeError, "contract failed"):
                smoke.validate("https://example.test")


if __name__ == "__main__":
    unittest.main()
