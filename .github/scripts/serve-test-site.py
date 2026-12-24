"""Serve static test fixtures with deterministic JavaScript MIME types."""

from __future__ import annotations

import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class TestSiteHandler(SimpleHTTPRequestHandler):
    institutional_routes = set()
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
    }

    def end_headers(self):
        # Offline institutional tests must prove Cache Storage, not HTTP cache.
        # Editorial responses remain cacheable for runtime/saved scenarios.
        if getattr(self, "path", "").split("?", 1)[0] in self.institutional_routes:
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/__pwa_test_503__/"):
            self.send_error(503, "Synthetic temporary failure")
            return
        super().do_GET()

    def send_error(self, code, message=None, explain=None):
        # Pages serves the root error document at the requested URL.
        fallback = Path(self.directory) / "404.html"
        if code != 404 or not fallback.is_file():
            super().send_error(code, message, explain)
            return
        body = fallback.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--directory", type=Path, default=Path.cwd())
    args = parser.parse_args()
    policy_path = args.directory / ".github/pwa-shell-policy.json"
    if policy_path.is_file():
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        TestSiteHandler.institutional_routes = {
            route for routes in policy["institutional"].values() for route in routes
        }
    handler = partial(TestSiteHandler, directory=str(args.directory.resolve()))
    with ThreadingHTTPServer((args.bind, args.port), handler) as server:
        print(f"Serving {args.directory.resolve()} on http://{args.bind}:{args.port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
