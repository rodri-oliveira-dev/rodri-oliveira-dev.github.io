#!/usr/bin/env python3
"""Business-route preflight inside the internal Docker network. Emits metadata only."""

import base64
import json
import os
import pathlib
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
FIXTURE_KEYS_PATH = pathlib.Path("/zap/dast-function-keys.json")
FUNCTION_NAMES = {
    ("GET", "/api/web-push/config"): "get-web-push-configuration",
    ("POST", "/api/subscriptions"): "registersubscription",
    ("DELETE", "/api/subscriptions"): "revokesubscription",
}


class PreflightError(RuntimeError):
    def __init__(self, message, detail, metrics=None):
        super().__init__(message)
        self.detail = detail
        self.metrics = metrics or {}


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


def validate_function_keys(keys):
    if (not isinstance(keys, dict) or set(keys) != set(FUNCTION_NAMES.values())
            or any(not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value)
                   for value in keys.values()) or len(set(keys.values())) != len(keys)):
        raise PreflightError("Invalid isolated function-key fixture", "PREFLIGHT_UNEXPECTED")
    return keys


def function_key_headers(method, path, keys, *, include=True):
    name = FUNCTION_NAMES.get((method, path))
    if not name or not include:
        return {}
    return {"x-functions-key": validate_function_keys(keys)[name]}


def probe_origin():
    origin = os.environ.get("DAST_PROBE_ORIGIN", "")
    allowed = os.environ.get("DAST_ALLOWED_ORIGIN", "")
    if not EXACT_ORIGIN.fullmatch(origin) or origin != allowed:
        raise ValueError("Invalid isolated probe origin contract")
    return origin


def call(method, path, expected, body=None, *, origin, allowed_origin, identity="valid", function_keys=None, include_function_key=True):
    headers = {"Origin": origin}
    if identity in {"valid", "invalid"}:
        headers.update(identity_headers(identity == "valid"))
    elif identity != "absent":
        raise ValueError("Invalid synthetic identity case")
    headers.update(function_key_headers(method, path, function_keys, include=include_function_key))
    key_case = ("present" if include_function_key else "absent") if (method, path) in FUNCTION_NAMES else "not_applicable"
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(BASE + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if isinstance(body, dict) else body)
    try:
        response = OPENER.open(request, timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    except OSError as error:
        raise PreflightError("Isolated probe transport failed", "PREFLIGHT_TRANSPORT") from error
    with response:
        status = response.status
        data = response.read(8192)
    RECORDS.append({"method": method, "path": path, "status": status, "phase": "preflight",
                    "case": "allowed" if origin == allowed_origin else "denied", "identityCase": identity,
                    "functionKeyCase": key_case})
    if status != expected:
        detail = ("PREFLIGHT_NOT_READY" if path == "/api/health" and status in {404, 502, 503, 504}
                  else "PREFLIGHT_HTTP_STATUS")
        raise PreflightError("Unexpected status in isolated probe", detail,
                             {"expectedStatus": expected, "observedStatus": status})
    # Denials and no-content responses are status-only contracts. In particular,
    # host-level 401/403 can have a non-JSON body. Only successful business
    # responses consumed below must supply JSON objects.
    if (method, path, expected) not in {("GET", "/api/web-push/config", 200),
                                        ("POST", "/api/subscriptions", 201)}:
        return {}
    try:
        result = json.loads(data)
    except (ValueError, UnicodeError) as error:
        raise PreflightError("Invalid business response schema", "PREFLIGHT_RESPONSE_SCHEMA") from error
    if not isinstance(result, dict):
        raise PreflightError("Invalid business response schema", "PREFLIGHT_RESPONSE_SCHEMA")
    return result


def main():
    RECORDS.clear()
    origin = probe_origin()
    def request(method, path, expected, body=None, request_origin=origin, identity="valid", include_function_key=True):
        return call(method, path, expected, body, origin=request_origin, allowed_origin=origin, identity=identity,
                    function_keys=function_keys, include_function_key=include_function_key)

    # IP literal proves the network has no direct public egress regardless of DNS.
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=2).close()
    except OSError:
        pass
    else:
        raise PreflightError("Internal network has public egress", "PREFLIGHT_EGRESS")
    function_keys = validate_function_keys(json.loads(FIXTURE_KEYS_PATH.read_text(encoding="utf-8")))
    request("GET", "/api/health", 200)
    request("GET", "/api/web-push/config", 401, include_function_key=False)
    request("GET", "/api/web-push/config", 401, identity="absent")
    request("GET", "/api/web-push/config", 401, identity="invalid")
    config = request("GET", "/api/web-push/config", 200)
    if config.get("enabled") is not True or not config.get("vapidPublicKey"):
        raise PreflightError("Configuration handler did not exercise the enabled path", "PREFLIGHT_CONFIG_DISABLED")
    payload = {"endpoint": "https://fcm.googleapis.com/fcm/send/dast-" + uuid.uuid4().hex,
               "keys": {"p256Dh": KEY, "auth": AUTH}, "locale": "pt-BR", "purposeId": "new-articles-pt-br",
               "consentVersion": "1.2.0", "privacyNoticeVersion": "1.2.0", "consentGranted": True,
               "consentMethod": "explicit-button", "internationalTransferConsentGranted": True}
    request("POST", "/api/subscriptions", 401, payload, identity="absent")
    created = request("POST", "/api/subscriptions", 201, payload)
    if not created.get("subscriptionId") or not created.get("cancellationCapability"):
        raise PreflightError("Registration did not reach persistence", "PREFLIGHT_REGISTRATION_MISSING")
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
    except Exception as error:
        detail = error.detail if isinstance(error, PreflightError) else "PREFLIGHT_UNEXPECTED"
        metrics = dict(error.metrics) if isinstance(error, PreflightError) else {}
        if detail == "PREFLIGHT_TRANSPORT":
            metrics["requestIndex"] = len(RECORDS)
        elif RECORDS:
            metrics["requestIndex"] = len(RECORDS) - 1
        print(json.dumps({"error": "PREFLIGHT_FAILED", "requests": RECORDS,
                          "failureDetail": detail, "failureMetrics": metrics}))
        sys.exit(1)
