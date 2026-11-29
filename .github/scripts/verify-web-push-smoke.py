"""Run read-only Web Push release smoke checks without creating subscriptions."""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url: str, method: str = "GET") -> tuple[int, bytes]:
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "portfolio-release-smoke/1"})
    try:
        with opener.open(req, timeout=15) as response:
            return response.status, response.read(16_384)
    except urllib.error.HTTPError as error:
        return error.code, error.read(16_384)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--public-enabled", choices=("true", "false"), required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+\.azurewebsites\.net", base):
        raise SystemExit("Invalid Function App URL")
    public_enabled = args.public_enabled == "true"

    for attempt in range(9):
        try:
            status, body = request(base + "/api/health")
            health = json.loads(body)
            if status == 200 and isinstance(health, dict) and health.get("status") == "healthy":
                break
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        if attempt == 8:
            raise SystemExit("Public health smoke check failed; response withheld.")
        time.sleep(5)

    try:
        status, body = request(base + "/api/web-push/config")
        configuration = json.loads(body)
        if not isinstance(configuration, dict):
            raise ValueError("unexpected configuration response type")
    except (OSError, ValueError, json.JSONDecodeError):
        raise SystemExit("Public Web Push configuration smoke check failed; response withheld.") from None
    key = configuration.get("vapidPublicKey")
    if status != 200 or configuration.get("enabled") is not public_enabled:
        raise SystemExit("Public Web Push switch does not match the release input; response withheld.")
    if public_enabled:
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{87}", key):
            raise SystemExit("VAPID public key is unavailable or invalid; value withheld.")
    elif key is not None:
        raise SystemExit("Disabled public configuration exposed a VAPID key; value withheld.")

    admin_status, _ = request(base + "/api/web-push/test", "POST")
    if admin_status not in (401, 403):
        raise SystemExit("Administrative endpoint did not reject an unauthenticated request; response withheld.")
    if not public_enabled:
        registration_status, _ = request(base + "/api/subscriptions", "OPTIONS")
        if registration_status != 404:
            raise SystemExit("Public subscription route is not disabled; response withheld.")

    print("Read-only release smoke checks passed; no subscription or notification was created.")


if __name__ == "__main__":
    main()
