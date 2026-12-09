"""Read-only smoke tests for the published site-only release artifact."""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request


REQUEST_TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 4
MAX_BODY_BYTES = 1_048_576

HTML_CONTRACTS = {
    "/": "<title>Rodrigo de Oliveira",
    "/en/": "<title>Rodrigo de Oliveira",
    "/es/": "<title>Rodrigo de Oliveira",
    "/curriculo/": "<h1>Rodrigo de Oliveira</h1>",
    "/en/resume/": "<h1>Rodrigo de Oliveira</h1>",
    "/es/curriculo/": "<h1>Rodrigo de Oliveira</h1>",
    "/notificacoes/": "data-web-push",
    "/privacidade-web-push/": "web-push-privacy-title",
}
PDF_PATHS = (
    "/curriculo/rodrigo-de-oliveira.pdf",
    "/en/resume/rodrigo-de-oliveira.pdf",
    "/es/curriculo/rodrigo-de-oliveira.pdf",
)
JSON_CONTRACTS = {
    "/site.webmanifest": lambda data: data.get("start_url") == "/" and bool(data.get("icons")),
    "/.well-known/ard.json": lambda data: bool(data.get("entries")),
    "/.well-known/ai-catalog.json": lambda data: data.get("specVersion") == "1.0" and bool(data.get("entries")),
    "/.well-known/poppy.json": lambda data: data.get("protocol_version") == "1.0" and bool(data.get("organization")),
    "/.well-known/agent-skills/index.json": lambda data: bool(data.get("skills")),
}
TEXT_CONTRACTS = {
    "/sw.js": '"use strict"',
    "/offline.html": "<title>",
    "/robots.txt": "Sitemap:",
    "/llms.txt": "# Rodrigo de Oliveira",
    "/sitemap.xml": "<urlset",
    "/.well-known/agent-skills/discover-portfolio/SKILL.md": "name: discover-portfolio",
    "/.well-known/agent-skills/discover-projects/SKILL.md": "name: discover-projects",
    "/.well-known/agent-skills/discover-services/SKILL.md": "name: discover-services",
    "/.well-known/agent-skills/discover-articles/SKILL.md": "name: discover-articles",
    "/.well-known/agent-skills/discover-resume/SKILL.md": "name: discover-resume",
}


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(base_url: str, path: str) -> tuple[str, bytes]:
    url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    strict = path == "/llms.txt"
    open_url = urllib.request.build_opener(NoRedirectHandler()).open if strict else urllib.request.urlopen
    last_error = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "portfolio-site-only-smoke/1"})
            with open_url(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                if strict and response.status != 200:
                    raise RuntimeError(f"HTTP status contract failed: {path} (HTTP {response.status})")
                if strict and "Content-Type" not in response.headers:
                    raise RuntimeError(f"Text media type contract failed: {path} (missing Content-Type)")
                content_type = response.headers.get_content_type()
                body = response.read(MAX_BODY_BYTES + 1)
                if len(body) > MAX_BODY_BYTES:
                    raise RuntimeError(f"Response too large: {path}")
                return content_type, body
        except (OSError, urllib.error.HTTPError, urllib.error.URLError) as error:
            last_error = error
            if attempt + 1 < MAX_ATTEMPTS:
                time.sleep(1 + attempt)
    raise RuntimeError(f"Public endpoint unavailable after bounded retries: {path}") from last_error


def validate(base_url: str) -> None:
    for path, marker in HTML_CONTRACTS.items():
        content_type, body = request(base_url, path)
        if content_type != "text/html" or marker not in body.decode("utf-8", errors="strict"):
            raise RuntimeError(f"HTML contract failed: {path}")

    for path in PDF_PATHS:
        content_type, body = request(base_url, path)
        if content_type != "application/pdf" or not body.startswith(b"%PDF-"):
            raise RuntimeError(f"PDF contract failed: {path}")

    for path, contract in JSON_CONTRACTS.items():
        content_type, body = request(base_url, path)
        try:
            data = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError(f"JSON contract failed: {path}") from error
        if content_type not in {"application/json", "application/manifest+json"} or not contract(data):
            raise RuntimeError(f"JSON contract failed: {path}")

    for path, marker in TEXT_CONTRACTS.items():
        content_type, body = request(base_url, path)
        if path == "/llms.txt" and content_type not in {"text/plain", "text/markdown"}:
            raise RuntimeError(f"Text media type contract failed: {path}")
        if marker not in body.decode("utf-8", errors="strict"):
            raise RuntimeError(f"Text contract failed: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    validate(args.base_url)
    print("Site-only smoke contracts passed; requests were bounded and read-only.")


if __name__ == "__main__":
    main()
