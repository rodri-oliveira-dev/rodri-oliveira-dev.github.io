"""Run read-only HTTP Web Push release checks against the deployed Functions Host."""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import re
import time
import urllib.error
import urllib.request
from contextlib import suppress
from email.message import Message

from web_push_origins import expected_origins


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url: str, method: str = "GET", headers: dict[str, str] | None = None,
            *, read_body: bool = True) -> tuple[int, bytes, Message]:
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "portfolio-release-smoke/1", **(headers or {})})
    try:
        response = opener.open(req, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    if not read_body:
        # A status already received must not be lost to a body timeout or close
        # error: in particular an observed anonymous 2xx must never be retried.
        try:
            return response.getcode(), b"", response.headers
        finally:
            with suppress(OSError, http.client.HTTPException):
                response.close()
    with response:
        return response.getcode(), response.read(16_384), response.headers


def header(response: Message, name: str) -> str | None:
    values = response.get_all(name, [])
    if len(values) > 1:
        raise ValueError(f"Duplicate {name} header")
    return values[0] if values else None


def check_cors(response: Message, origin: str, method: str | None = None) -> None:
    allowed_origin = header(response, "Access-Control-Allow-Origin")
    if allowed_origin != origin or "*" in allowed_origin:
        raise ValueError("Origin was not allowed exactly")
    if header(response, "Access-Control-Allow-Credentials") is not None:
        raise ValueError("Credential permission must be absent")
    if method is not None:
        methods = header(response, "Access-Control-Allow-Methods")
        allowed_headers = header(response, "Access-Control-Allow-Headers")
        method_tokens = [item.strip().lower() for item in methods.split(",")] if methods else []
        header_tokens = [item.strip().lower() for item in allowed_headers.split(",")] if allowed_headers else []
        if method.lower() not in method_tokens or len(method_tokens) != len(set(method_tokens)):
            raise ValueError("Requested method was not allowed")
        if "content-type" not in header_tokens or len(header_tokens) != len(set(header_tokens)):
            raise ValueError("Content-Type was not allowed")
        if "*" in methods or "*" in allowed_headers:
            raise ValueError("Wildcard CORS permission")


# Retry only bounded readiness/transport failures, never anonymous acceptance.
PROTECTED_ATTEMPTS = 5
PROTECTED_RETRY_SECONDS = 5
TRANSIENT_PROTECTED_STATUSES = frozenset((404, 408, 429, 500, 502, 503, 504))


def check_protected_origin(base: str, path: str, method: str) -> None:
    for attempt in range(1, PROTECTED_ATTEMPTS + 1):
        try:
            status, _, _ = request(base + path, method, read_body=False)
        except (OSError, ValueError, http.client.HTTPException):
            # Do not expose exception text, URLs, headers or response bodies.
            print(f"Protected origin {method} {path}: transport/protocol error "
                  f"(attempt {attempt}/{PROTECTED_ATTEMPTS})", flush=True)
            retry = True
        else:
            print(f"Protected origin {method} {path}: HTTP {status} "
                  f"(attempt {attempt}/{PROTECTED_ATTEMPTS})", flush=True)
            if status in (401, 403):
                return
            retry = status in TRANSIENT_PROTECTED_STATUSES
        if not retry or attempt == PROTECTED_ATTEMPTS:
            raise SystemExit("Protected origin smoke check failed; response withheld.")
        time.sleep(PROTECTED_RETRY_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--public-enabled", choices=("true", "false"), required=True)
    parser.add_argument("--gateway-protected", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+\.azurewebsites\.net", base):
        raise SystemExit("Invalid Function App URL")
    try:
        origins = expected_origins()
    except ValueError:
        raise SystemExit("Invalid terraform-dev origin configuration.") from None
    public_enabled = args.public_enabled == "true"

    for attempt in range(9):
        try:
            status, body, _ = request(base + "/api/health")
            health = json.loads(body)
            if status == 200 and isinstance(health, dict) and health.get("status") == "healthy":
                break
        except (OSError, ValueError, http.client.HTTPException):
            pass
        if attempt == 8:
            raise SystemExit("Public health smoke check failed; response withheld.")
        time.sleep(5)

    if args.gateway_protected:
        for path, method in (("/api/web-push/config", "GET"),
                             ("/api/subscriptions", "POST"),
                             ("/api/subscriptions", "DELETE"),
                             ("/api/web-push/test", "POST")):
            check_protected_origin(base, path, method)
        print("Read-only protected origin checks passed; gateway functionality requires later real Route validation.")
        return

    try:
        for origin in origins:
            status, body, response = request(base + "/api/web-push/config", headers={"Origin": origin})
            check_cors(response, origin)
            configuration = json.loads(body)
            if not isinstance(configuration, dict) or status != 200 or configuration.get("enabled") is not public_enabled:
                raise ValueError("Public configuration did not match the release input")
            key = configuration.get("vapidPublicKey")
            if public_enabled:
                if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{87}", key):
                    raise ValueError("VAPID public key unavailable or invalid")
                decoded_key = base64.urlsafe_b64decode(key + "=")
                if len(decoded_key) != 65 or decoded_key[0] != 4 or decoded_key[1:] == bytes(64):
                    raise ValueError("VAPID public key is not an uncompressed P-256 point")
            elif key is not None:
                raise ValueError("Disabled public configuration exposed a VAPID key")
            for method in ("POST", "DELETE"):
                status, _, response = request(base + "/api/subscriptions", "OPTIONS", {
                    "Origin": origin,
                    "Access-Control-Request-Method": method,
                    "Access-Control-Request-Headers": "content-type",
                })
                if status < 200 or status >= 300:
                    raise ValueError("Authorized preflight failed")
                check_cors(response, origin, method)

        denied_origin = "https://cors-denied.invalid"
        _, _, response = request(base + "/api/web-push/config", headers={"Origin": denied_origin})
        if header(response, "Access-Control-Allow-Origin") is not None:
            raise ValueError("Unauthorized GET origin received CORS permission")
        for method in ("POST", "DELETE"):
            _, _, response = request(base + "/api/subscriptions", "OPTIONS", {
                "Origin": denied_origin,
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "content-type",
            })
            if header(response, "Access-Control-Allow-Origin") is not None:
                raise ValueError("Unauthorized preflight received CORS permission")
            if header(response, "Access-Control-Allow-Credentials") is not None:
                raise ValueError("Unauthorized preflight received credential permission")

        admin_status, _, _ = request(base + "/api/web-push/test", "POST")
        if admin_status not in (401, 403):
            raise ValueError("Administrative endpoint accepted unauthenticated request")
    except (OSError, ValueError, http.client.HTTPException):
        raise SystemExit("Web Push HTTP/CORS smoke check failed; response withheld.") from None

    print("Read-only release HTTP/CORS smoke checks passed; no subscription or notification was created.")


if __name__ == "__main__":
    main()
