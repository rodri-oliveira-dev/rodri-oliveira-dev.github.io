#!/usr/bin/env python3
"""Business-route preflight inside the internal Docker network. Emits metadata only."""

import base64
import json
import os
import re
import socket
import sys
import uuid
import urllib.error
import urllib.request

BASE = "http://dast-stack:80"
EXACT_ORIGIN = re.compile(r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\Z")
X = bytes.fromhex("6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296")
Y = bytes.fromhex("4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5")
KEY = base64.urlsafe_b64encode(b"\x04" + X + Y).decode().rstrip("=")
AUTH = base64.urlsafe_b64encode(b"0123456789abcdef").decode().rstrip("=")
RECORDS = []
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def identity_headers(valid=True):
    # Matches the fabricated options in Notifications.DastHost only.
    claims = {"aud": "dast-local-audience",
              "iss": "https://login.microsoftonline.com/00000000-0000-0000-0000-000000000001/v2.0",
              "oid": "00000000-0000-0000-0000-000000000002",
              "azp": "00000000-0000-0000-0000-000000000003",
              "roles": "WebPush.Gateway.Invoke" if valid else "denied"}
    principal = {"claims": [{"typ": name, "val": value} for name, value in claims.items()]}
    return {"X-MS-CLIENT-PRINCIPAL-IDP": "aad",
            "Authorization": "Bearer " + "dast-synthetic-identity-" * 3,
            "X-MS-CLIENT-PRINCIPAL": base64.b64encode(json.dumps(principal).encode()).decode()}


def probe_origin():
    origin = os.environ.get("DAST_PROBE_ORIGIN", "")
    allowed = os.environ.get("DAST_ALLOWED_ORIGIN", "")
    if not EXACT_ORIGIN.fullmatch(origin) or origin != allowed:
        raise ValueError("Invalid isolated probe origin contract")
    return origin


def call(method, path, expected, body=None, *, origin, allowed_origin, identity="valid"):
    headers = {"Origin": origin}
    if identity in {"valid", "invalid"}:
        headers.update(identity_headers(identity == "valid"))
    elif identity != "absent":
        raise ValueError("Invalid synthetic identity case")
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(BASE + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if isinstance(body, dict) else body)
    try:
        response = OPENER.open(request, timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.status
        data = response.read(8192)
    RECORDS.append({"method": method, "path": path, "status": status, "phase": "preflight",
                    "case": "allowed" if origin == allowed_origin else "denied", "identityCase": identity})
    if status != expected:
        raise RuntimeError(f"Unexpected status for {method} {path}: {status}, expected {expected}")
    return json.loads(data) if data else {}


def main():
    RECORDS.clear()
    origin = probe_origin()
    def request(method, path, expected, body=None, request_origin=origin, identity="valid"):
        return call(method, path, expected, body, origin=request_origin, allowed_origin=origin, identity=identity)

    # IP literal proves the network has no direct public egress regardless of DNS.
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=2).close()
    except OSError:
        pass
    else:
        raise RuntimeError("Internal network has public egress")
    request("GET", "/api/health", 200)
    request("GET", "/api/web-push/config", 401, identity="absent")
    request("GET", "/api/web-push/config", 401, identity="invalid")
    config = request("GET", "/api/web-push/config", 200)
    if config.get("enabled") is not True or not config.get("vapidPublicKey"):
        raise RuntimeError("Configuration handler did not exercise the enabled path")
    payload = {"endpoint": "https://fcm.googleapis.com/fcm/send/dast-" + uuid.uuid4().hex,
               "keys": {"p256Dh": KEY, "auth": AUTH}, "locale": "pt-BR", "purposeId": "new-articles-pt-br",
               "consentVersion": "1.2.0", "privacyNoticeVersion": "1.2.0", "consentGranted": True,
               "consentMethod": "explicit-button", "internationalTransferConsentGranted": True}
    request("POST", "/api/subscriptions", 401, payload, identity="absent")
    created = request("POST", "/api/subscriptions", 201, payload)
    if not created.get("subscriptionId") or not created.get("cancellationCapability"):
        raise RuntimeError("Registration did not reach persistence")
    request("POST", "/api/subscriptions", 202, payload)
    request("POST", "/api/subscriptions", 403, payload, "https://unauthorized.invalid")
    request("POST", "/api/subscriptions", 400, {"unexpected": True})
    request("DELETE", "/api/subscriptions", 400, {"unexpected": True})
    request("DELETE", "/api/subscriptions", 202,
         {"subscriptionId": created["subscriptionId"], "capability": created["cancellationCapability"]})
    request("DELETE", "/api/subscriptions", 202,
         {"subscriptionId": created["subscriptionId"], "capability": created["cancellationCapability"]})
    request("POST", "/api/subscriptions", 201, payload)
    request("POST", "/api/web-push/test", 401, {})
    request("GET", "/api/web-push/test/synthetic", 401)
    print(json.dumps({"egressBlocked": True, "businessHandlersReached": True, "requests": RECORDS}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"error": "PREFLIGHT_FAILED", "requests": RECORDS}))
        sys.exit(1)
