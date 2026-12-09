"""Read-only, canonical publication smoke for Editorial Only."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ORIGIN = "https://rodrioliveira.com"
SHA = re.compile(r"[0-9a-f]{40}")
HEX = re.compile(r"[0-9a-f]{64}")
PAGES = {"index.html", "en/index.html", "es/index.html", "publicacoes/index.html",
         "en/publications/index.html", "es/publicaciones/index.html"}
CATALOGS = {"assets/data/newsletter-articles.json", "assets/data/devto-articles.json", "assets/data/hashnode-articles.json"}
EDITORIAL = PAGES | CATALOGS | {"newsletter/feed.xml", "sitemap.xml", "sw.js"}
ESSENTIAL = {"sw.js", "sitemap.xml", "site.webmanifest", "robots.txt", "offline.html",
             "notificacoes/index.html", "privacidade-web-push/index.html", ".well-known/ard.json",
             ".well-known/agent-skills/index.json", ".well-known/ai-catalog.json", ".well-known/poppy.json"}
PDFS = {"curriculo/rodrigo-de-oliveira.pdf", "en/resume/rodrigo-de-oliveira.pdf", "es/curriculo/rodrigo-de-oliveira.pdf"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, limit):
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "Accept-Encoding": "identity",
                                              "User-Agent": "portfolio-editorial-smoke/1"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("Unexpected public response identity")
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("Public response too large")
        return response.headers.get_content_type(), body


def verify(root, plan, pdfs, http=request, sleep=time.sleep):
    head = plan["proof"]["head"]
    paths = set(plan["proof"]["paths"])
    if (plan["operation"] != "release" or not SHA.fullmatch(head) or not paths or not paths <= EDITORIAL
            or set(pdfs) != PDFS or not all(isinstance(value, str) and HEX.fullmatch(value) for value in pdfs.values())):
        raise ValueError("Invalid smoke plan")
    # Check the affected public files plus essential PWA and discovery contracts.
    # Catalog changes also check the language home/library even on a metadata-only edit.
    for catalog, pages in zip(sorted(CATALOGS), (("en/index.html", "en/publications/index.html"),
                                                 ("es/index.html", "es/publicaciones/index.html"),
                                                 ("index.html", "publicacoes/index.html"))):
        if catalog in paths:
            paths.update(pages)
    for path in sorted(paths | ESSENTIAL | PDFS):
        route = "/" + (path.removesuffix("index.html") if path.endswith("index.html") else path)
        url = ORIGIN + route + "?revision=" + head
        expected = pdfs[path] if path in PDFS else hashlib.sha256((root / path).read_bytes()).hexdigest()
        limit = 20_000_000 if path in PDFS else 2_097_152
        for attempt in range(4):
            try:
                content_type, body = http(url, limit)
                valid_type = (content_type == "application/pdf" and body.startswith(b"%PDF-") if path in PDFS
                              else content_type == "text/html" if path.endswith(".html") else True)
                if valid_type and hashlib.sha256(body).hexdigest() == expected:
                    break
            except (OSError, urllib.error.URLError, ValueError):
                pass
            if attempt == 3:
                raise RuntimeError(f"Published content differs from exact candidate: {path}")
            sleep(attempt + 1)
    print(f"Editorial publication verified: {head}; exact public content and three PDF hashes match")


def main():
    # Use the versioned domain contract rather than the deploy action's URL.
    from site_domain import load_domain_config
    if load_domain_config()["canonicalOrigin"] != ORIGIN:
        raise ValueError("Canonical domain mismatch")
    verify(Path.cwd(), json.loads(os.environ["RELEASE_PLAN"]), json.loads(os.environ["PDF_HASHES"]))


if __name__ == "__main__":
    main()
