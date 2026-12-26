import importlib.util
import json
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
import urllib.response
import xml.etree.ElementTree as ET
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
    def __init__(self, body, content_type, status=200, robots=(), url="https://example.test/llms.txt"):
        self.body = body
        self.status = status
        self.url = url
        self.headers = Message()
        if content_type is not None:
            self.headers["Content-Type"] = content_type
        for header in robots:
            self.headers["X-Robots-Tag"] = header

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit):
        return self.body[:limit]

    def geturl(self):
        return self.url


class SiteOnlySmokeTests(unittest.TestCase):
    origin = smoke.load_domain_config()["canonicalOrigin"]

    def html_response(self, path, *, canonical=None, language=None, extra="", headers=()):
        expected_language, marker = smoke.HTML_CONTRACTS[path]
        html = (f"<html lang='{language or expected_language}'><head>"
                f"<link href='{canonical or self.origin + path}' rel='canonical'>"
                f"{extra}</head>{marker}</html>")
        return Response(html.encode(), "text/html", robots=headers)

    def response_for(self, request, timeout):
        path = "/" + request.full_url.split("/", 3)[-1] if request.full_url.count("/") >= 3 else "/"
        if path in smoke.HTML_CONTRACTS:
            return self.html_response(path)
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
        if path in {"/robots.txt", "/sitemap.xml"}:
            mime = "text/plain" if path == "/robots.txt" else "application/xml"
            return Response((smoke.ROOT / path[1:]).read_bytes(), mime)
        return Response(smoke.TEXT_CONTRACTS[path].encode(), "text/plain")

    def test_validates_all_public_contracts_with_read_only_requests(self):
        with patch.object(urllib.request, "urlopen", side_effect=self.response_for) as urlopen, patch.object(
            urllib.request, "build_opener"
        ) as build_opener:
            direct_open = build_opener.return_value.open
            direct_open.side_effect = self.response_for
            smoke.validate("https://example.test/")
        expected = len(smoke.HTML_CONTRACTS) + len(smoke.PDF_PATHS) + len(smoke.JSON_CONTRACTS) + len(smoke.TEXT_CONTRACTS)
        self.assertEqual(expected, smoke.MAX_PROBE_PATHS)
        self.assertEqual(urlopen.call_count, expected - 1)
        direct_open.assert_called_once()
        self.assertTrue(direct_open.call_args.args[0].full_url.endswith("/llms.txt"))
        calls = urlopen.call_args_list + direct_open.call_args_list
        self.assertTrue(all(call.args[0].get_method() == "GET" for call in calls))
        self.assertTrue(all(call.args[0].get_header("User-agent") ==
                            "RodriOliveira-ReleaseVerifier/1.0" for call in calls))

    def test_rejects_inconsistent_indexable_pages(self):
        path = "/es/curriculo/"
        examples = [
            (self.html_response(path, canonical=self.origin + "/curriculo/"), "Canonical or language"),
            (self.html_response(path, language="es"), "Canonical or language"),
            (self.html_response(path, extra="<link rel=canonical href='/'>"), "Canonical or language"),
            (self.html_response(path, extra="<meta name='Robots' content='follow, NoIndex'>"), "Indexability"),
            (self.html_response(path, extra="<meta name='googlebot' content='none'>"), "Indexability"),
            (self.html_response(path, headers=("nofollow", "NoIndex")), "Indexability"),
            (self.html_response(path, headers=("bingbot: nofollow, noindex",)), "Indexability"),
        ]
        for response, error in examples:
            with self.subTest(error=error, body=response.body, headers=list(response.headers)):
                with self.assertRaisesRegex(RuntimeError, error):
                    smoke.validate_html(path, self.origin, *smoke.HTML_CONTRACTS[path], "text/html",
                                        response.body, response.headers.get_all("X-Robots-Tag", []))

    def test_ignores_unrelated_bot_and_preview_directives(self):
        path = "/en/"
        response = self.html_response(path, extra="<meta name='googlebot-news' content='noindex'>")
        smoke.validate_html(path, self.origin, *smoke.HTML_CONTRACTS[path], "text/html", response.body,
                            ["otherbot: none, noindex", "googlebot: max-image-preview:large, follow"])

    def test_robots_checks_policy_with_comments_and_whitespace(self):
        reference = (smoke.ROOT / "robots.txt").read_bytes()
        expected = smoke.robots_directives(reference.decode())
        smoke.check_robots("text/plain", b"# Public policy\n" + reference, [], expected=expected)
        with self.assertRaisesRegex(RuntimeError, "Robots policy contract failed"):
            smoke.check_robots("text/plain", reference.replace(b"ai-train=no", b"ai-train=yes"), [], expected=expected)
        with self.assertRaisesRegex(RuntimeError, "Robots policy contract failed"):
            smoke.check_robots("text/plain", reference.replace(b"Allow: /", b"Disallow: /"), [], expected=expected)

    def test_sitemap_rejects_invalid_xml_missing_locations_duplicates_and_dates(self):
        reference = (smoke.ROOT / "sitemap.xml").read_bytes()
        root = ET.fromstring(reference)
        root.remove(root[0])
        missing = ET.tostring(root, encoding="utf-8")
        root = ET.fromstring(reference)
        root.append(root[0])
        duplicate = ET.tostring(root, encoding="utf-8")
        root = ET.fromstring(reference)
        root[0].find(smoke.SITEMAP_NS + "lastmod").text = "2026-02-30"
        invalid_date = ET.tostring(root, encoding="utf-8")
        for response in (b"<urlset>", missing, duplicate, invalid_date):
            with self.assertRaisesRegex(RuntimeError, "Sitemap contract failed"):
                smoke.check_sitemap("application/xml", response, [], expected=smoke.sitemap_locations(reference))

    def test_reloads_stale_successful_seo_responses_within_the_same_budget(self):
        stale = {
            "/en/": self.html_response("/en/", canonical=self.origin + "/"),
            "/robots.txt": Response(b"User-agent: *\nDisallow: /", "text/plain"),
            "/sitemap.xml": Response(b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>', "application/xml"),
        }

        def response(request, timeout):
            path = urllib.parse.urlsplit(request.full_url).path
            return stale.pop(path) if path in stale else self.response_for(request, timeout)

        with patch.object(urllib.request, "urlopen", side_effect=response) as urlopen, patch.object(
            urllib.request, "build_opener"
        ) as opener, patch.object(release_http.time, "sleep"):
            opener.return_value.open.side_effect = self.response_for
            smoke.validate("https://example.test/")
        self.assertEqual(urlopen.call_count + opener.return_value.open.call_count, smoke.MAX_PROBE_PATHS + 3)
        self.assertFalse(stale)

    def test_compares_published_resources_with_the_candidate_in_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            published = Path(directory)
            config = published / ".github"
            config.mkdir()
            for source in (smoke.CONFIG_PATH, smoke.SCHEMA_PATH):
                (config / source.name).write_bytes(source.read_bytes())
            robots = (smoke.ROOT / "robots.txt").read_bytes().replace(b"ai-input=yes", b"ai-input=no")
            (published / "robots.txt").write_bytes(robots)
            sitemap = ET.parse(smoke.ROOT / "sitemap.xml").getroot()
            sitemap.remove(sitemap[-1])
            xml = ET.tostring(sitemap, encoding="utf-8")
            (published / "sitemap.xml").write_bytes(xml)

            def response(request, timeout):
                path = urllib.parse.urlsplit(request.full_url).path
                if path == "/robots.txt":
                    return Response(robots, "text/plain")
                if path == "/sitemap.xml":
                    return Response(xml, "application/xml")
                return self.response_for(request, timeout)

            with patch.object(urllib.request, "urlopen", side_effect=response), patch.object(
                urllib.request, "build_opener"
            ) as opener, patch.object(release_http.time, "sleep"):
                opener.return_value.open.side_effect = self.response_for
                smoke.validate("https://example.test/", reference_root=published)
                with self.assertRaisesRegex(RuntimeError, "Robots policy contract failed"):
                    smoke.validate("https://example.test/")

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
        ) as urlopen, patch.object(release_http.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "contract failed"):
                smoke.validate("https://example.test")
            self.assertEqual(urlopen.call_count, smoke.MAX_ATTEMPTS)


if __name__ == "__main__":
    unittest.main()
