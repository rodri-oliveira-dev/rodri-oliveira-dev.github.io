import importlib.util
import json
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "site_only_smoke", Path(__file__).with_name("site-only-smoke.py")
)
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


class Response:
    def __init__(self, body, content_type):
        self.body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit):
        return self.body[:limit]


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
        with patch.object(smoke.urllib.request, "urlopen", side_effect=self.response_for) as urlopen:
            smoke.validate("https://example.test/")
        expected = len(smoke.HTML_CONTRACTS) + len(smoke.PDF_PATHS) + len(smoke.JSON_CONTRACTS) + len(smoke.TEXT_CONTRACTS)
        self.assertEqual(urlopen.call_count, expected)
        self.assertTrue(all(call.args[0].get_method() == "GET" for call in urlopen.call_args_list))

    def test_retries_are_bounded_and_failure_is_fail_closed(self):
        with patch.object(smoke.urllib.request, "urlopen", side_effect=OSError("offline")) as urlopen, patch.object(
            smoke.time, "sleep"
        ):
            with self.assertRaisesRegex(RuntimeError, "bounded retries"):
                smoke.request("https://example.test", "/")
        self.assertEqual(urlopen.call_count, smoke.MAX_ATTEMPTS)

    def test_rejects_invalid_minimum_contract(self):
        with patch.object(
            smoke.urllib.request, "urlopen", return_value=Response(b"{}", "application/json")
        ):
            with self.assertRaisesRegex(RuntimeError, "contract failed"):
                smoke.validate("https://example.test")


if __name__ == "__main__":
    unittest.main()
