#!/usr/bin/env python3
"""Bounded ZAP DAST runner. Public traffic is driven by this guarded client only."""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import html
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".github/scripts"))
from site_domain import load_domain_config  # noqa: E402

ZAP = "ghcr.io/zaproxy/zaproxy:stable@sha256:5ca82326d46caeb263d64ace43af453219ba1c86375017d079b315680e24e2d7"
FUNCTIONS = "mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated10.0@sha256:9a863713fe005d42d8c15187ccd31f46b570cd53336b2e40e9bb1db3f2a28900"
AZURITE = "mcr.microsoft.com/azure-storage/azurite:3.35.0@sha256:dae2a5f96553962901304b94e72ef87e299d0825e4b679673bcc527a25076fe4"
DOMAIN_ROLES = {"canonical": "canonicalOrigin", "legacy": "legacyOrigin", "destination": "migrationTargetOrigin"}
BACKEND_CONFIG = ROOT / "edge/cloudflare-worker/src/index.ts"
BACKEND_PATHS = {"/api/health", "/api/web-push/config"}
GATEWAY_PATHS = {"/api/web-push/config"}
DENIED_ORIGIN = "https://unauthorized.invalid"
FRONTEND_PAGE_BUDGET = 56
FRONTEND_PWA_PATHS = ("/site.webmanifest", "/sw.js")
PASSIVE_REQUEST_BUDGETS = {
    "frontend": FRONTEND_PAGE_BUDGET + len(FRONTEND_PWA_PATHS),
    "backend": 16,  # gateway (4) + direct origin (8 or 12)
}
ALLOWED_METHODS = {"frontend": {"GET", "HEAD"}, "backend": {"GET", "OPTIONS"}}
SEVERITIES = {"0": "Informational", "1": "Low", "2": "Medium", "3": "High"}
ALLOWLIST = pathlib.Path(__file__).with_name("owasp-zap-accepted-alerts.json")
SAFE_DIAGNOSTIC_TOKENS = frozenset({
    "content-security-policy", "strict-transport-security", "x-frame-options",
    "x-content-type-options", "referrer-policy", "permissions-policy", "cache-control",
    "default-src", "script-src", "style-src", "img-src", "connect-src", "font-src",
    "object-src", "base-uri", "frame-ancestors", "form-action", "manifest-src",
    "worker-src", "upgrade-insecure-requests", "unsafe-inline", "unsafe-eval",
})


class DastError(Exception):
    def __init__(self, message, *, detail=None, metrics=None):
        super().__init__(message)
        self.detail = detail
        self.metrics = metrics


FAILURE_DETAILS = frozenset({
    "HTTP_STATUS_MISMATCH", "CORS_MISSING", "CORS_UNAUTHORIZED",
    "CACHE_CONTROL_MISMATCH", "NOSNIFF_MISMATCH", "REFERRER_POLICY_MISMATCH",
    "PREFLIGHT_METHOD_MISMATCH", "HISTORY_MISSING", "HISTORY_UNEXPECTED",
    "HISTORY_PLACEHOLDERS", "PREFLIGHT_NOT_READY", "PREFLIGHT_HTTP_STATUS",
    "PREFLIGHT_RESPONSE_SCHEMA", "PREFLIGHT_CONFIG_DISABLED",
    "PREFLIGHT_REGISTRATION_MISSING", "PREFLIGHT_EGRESS",
    "PREFLIGHT_TRANSPORT", "PREFLIGHT_UNEXPECTED", "PROBE_TRANSPORT",
})
FAILURE_METRICS = frozenset({"expectedStatus", "observedStatus", "expectedCount",
                             "observedCount", "missingCount", "unexpectedCount",
                             "placeholderCount", "unmatchedCount", "requestIndex",
                             "placeholderLimit", "placeholderTypeCount", "placeholderRoleCount",
                             "placeholderMethodCount", "placeholderPathCount",
                             "placeholderDuplicateCount", "placeholderRootAliasCount"})


def sanitized_diagnostic(detail, metrics=None):
    """Closed metadata only; never serialize exception text, URLs or headers."""
    output = {}
    if isinstance(detail, str) and detail in FAILURE_DETAILS:
        output["failureDetail"] = detail
        if isinstance(metrics, dict):
            safe = {k: v for k, v in metrics.items() if k in FAILURE_METRICS
                    and type(v) is int and 0 <= v <= 20000}
            if safe:
                output["failureMetrics"] = safe
    return output


def frontend_origin(role: str = "canonical") -> str:
    if role not in DOMAIN_ROLES:
        raise DastError("Unreviewed frontend domain role")
    try:
        config = load_domain_config()
    except ValueError as error:
        raise DastError("Versioned site-domain contract invalid") from error
    origin = config.get(DOMAIN_ROLES[role])
    if origin not in {"https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"}:
        raise DastError("Frontend origin outside the DAST host allowlist")
    return origin


FRONTEND_ORIGIN = frontend_origin()


def backend_allowed_origins(second_role: str = "none") -> tuple[str, ...]:
    canonical = frontend_origin()
    if second_role == "none":
        return (canonical,)
    if second_role not in {"legacy", "destination"}:
        raise DastError("Unreviewed backend origin role")
    second = frontend_origin(second_role)
    if second == canonical:
        raise DastError("Duplicate backend origin role")
    return (canonical, second)


def validate_backend_origins(origins: tuple[str, ...]) -> tuple[str, ...]:
    allowed = {frontend_origin(), frontend_origin("legacy"), frontend_origin("destination")}
    if not 1 <= len(origins) <= 2 or len(set(origins)) != len(origins) or any(origin not in allowed for origin in origins):
        raise DastError("Backend origins outside the reviewed phase contract")
    return origins


def run(args: list[str], *, timeout: int = 120, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, text=True, capture_output=True, timeout=timeout, check=False)
    if check and result.returncode:
        raise DastError(f"Command failed: {args[0]} {args[1] if len(args) > 1 else ''} (exit {result.returncode})")
    return result


def exact_url(value: str, origin: str, paths: set[str] | None = None) -> str:
    parsed = urllib.parse.urlsplit(value)
    expected = urllib.parse.urlsplit(origin)
    if (parsed.scheme, parsed.netloc) != (expected.scheme, expected.netloc) or parsed.username or parsed.password or parsed.port or parsed.query or parsed.fragment:
        raise DastError("URL outside the exact origin or containing unsafe components")
    if (not parsed.path.startswith("/") or "//" in parsed.path or "%" in parsed.path
            or "\\" in parsed.path or ";" in parsed.path
            or any(segment in {".", ".."} for segment in parsed.path.split("/"))):
        raise DastError("Unsafe path")
    if paths is not None and parsed.path not in paths:
        raise DastError("Path outside the route allowlist")
    return value


def backend_origin() -> str:
    text = BACKEND_CONFIG.read_text(encoding="utf-8")
    matches = re.findall(r'const UPSTREAM_ORIGIN = "(https://[a-z0-9-]+\.azurewebsites\.net)";', text)
    if len(matches) != 1:
        raise DastError("Backend origin is absent or ambiguous in the fixed Worker upstream")
    url = urllib.parse.urlsplit(matches[0])
    if url.port or url.username or url.password or url.query or url.fragment or url.path:
        raise DastError("Invalid published backend origin")
    return f"{url.scheme}://{url.hostname}"


def frontend_inventory(origin: str | None = None) -> list[dict]:
    origin = origin or frontend_origin()
    if origin not in {frontend_origin(), frontend_origin("legacy"), frontend_origin("destination")}:
        raise DastError("Frontend inventory origin outside reviewed domain roles")
    tree = ET.parse(ROOT / "sitemap.xml")
    root_tag = tree.getroot().tag
    namespace, separator, local_name = root_tag.partition("}")
    if not separator or not namespace.startswith("{") or local_name != "urlset":
        raise DastError("Sitemap root is not a namespaced urlset")
    urls = [item.text or "" for item in tree.findall(f".//{namespace}}}loc")]
    if len(urls) != len(set(urls)) or not urls or len(urls) > FRONTEND_PAGE_BUDGET:
        raise DastError(f"Sitemap inventory is duplicate, empty, or exceeds the {FRONTEND_PAGE_BUDGET}-page budget")
    required = {"/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/"}
    paths = {urllib.parse.urlsplit(exact_url(url, FRONTEND_ORIGIN)).path for url in urls}
    if not required.issubset(paths):
        raise DastError("Required language or resume page is absent from the sitemap")
    for asset in FRONTEND_PWA_PATHS:
        if not (ROOT / asset.lstrip("/")).is_file():
            raise DastError("Required PWA asset is absent")
        urls.append(FRONTEND_ORIGIN + asset)
    request_budget = PASSIVE_REQUEST_BUDGETS["frontend"]
    if len(urls) > request_budget:
        raise DastError(f"Frontend request inventory exceeds the {request_budget}-request budget")
    return [{"method": "GET", "url": origin + urllib.parse.urlsplit(url).path, "headers": {}} for url in urls]


def backend_gateway() -> str:
    """The Worker contract exposes exactly one canonical read-only route."""
    text = BACKEND_CONFIG.read_text(encoding="utf-8")
    matches = re.findall(r'const SITE_ORIGIN = "(https://[a-z0-9.-]+)";', text)
    if matches != [frontend_origin()]:
        raise DastError("Gateway origin differs from the fixed canonical contract")
    return matches[0]


def backend_role(origin: str) -> str:
    if origin == backend_gateway():
        return "gateway"
    if origin == backend_origin():
        return "origin"
    raise DastError("Backend origin outside the versioned endpoint contract")


def backend_inventory(allowed_origins: tuple[str, ...] | None = None) -> list[dict]:
    allowed_origins = validate_backend_origins(allowed_origins or backend_allowed_origins())
    requests = []
    for origin, paths, permitted in (
        (backend_gateway(), GATEWAY_PATHS, (frontend_origin(),)),
        (backend_origin(), BACKEND_PATHS, allowed_origins),
    ):
        for path in sorted(paths):
            for request_origin in (*permitted, DENIED_ORIGIN):
                requests.append({"method": "GET", "url": origin + path, "headers": {"Origin": request_origin}})
                requests.append({"method": "OPTIONS", "url": origin + path,
                                 "headers": {"Origin": request_origin, "Access-Control-Request-Method": "GET"}})
    if len(requests) > PASSIVE_REQUEST_BUDGETS["backend"]:
        raise DastError("Backend request budget exceeded")
    return requests


def validate_request(target: str, request: dict, budget_used: int, origin: str,
                     allowed_origins: tuple[str, ...] | None = None) -> None:
    if target not in ALLOWED_METHODS or request["method"] not in ALLOWED_METHODS[target]:
        raise DastError("Forbidden method")
    if target == "frontend" and origin not in {frontend_origin(), frontend_origin("legacy"), frontend_origin("destination")}:
        raise DastError("Frontend origin outside the DAST host allowlist")
    role = backend_role(origin) if target == "backend" else None
    if budget_used >= PASSIVE_REQUEST_BUDGETS[target]:
        raise DastError("Request budget exceeded")
    exact_url(request["url"], origin, GATEWAY_PATHS if role == "gateway" else BACKEND_PATHS if role else None)
    if target == "frontend" and request["headers"]:
        raise DastError("Frontend custom headers are forbidden")
    if role:
        permitted = (frontend_origin(),) if role == "gateway" else validate_backend_origins(allowed_origins or backend_allowed_origins())
        request_origin = request["headers"].get("Origin")
        expected = {"Origin": request_origin}
        if request["method"] == "OPTIONS":
            expected["Access-Control-Request-Method"] = "GET"
        if request_origin not in {*permitted, DENIED_ORIGIN} or request["headers"] != expected:
            raise DastError("Unreviewed Origin or request headers")


def backend_expected_status(role: str, path: str, method: str, allowed: bool) -> int:
    if role == "gateway":
        return (204 if method == "OPTIONS" else 200) if allowed else 403
    if method == "OPTIONS":
        return 204
    return 200 if path == "/api/health" else 401


def check_backend_response(role: str, path: str, method: str, request_origin: str,
                           permitted: tuple[str, ...], status: int, headers) -> None:
    allowed = request_origin in permitted
    expected_status = backend_expected_status(role, path, method, allowed)
    if status != expected_status:
        raise DastError("Backend coverage contract failed", detail="HTTP_STATUS_MISMATCH",
                        metrics={"expectedStatus": expected_status, "observedStatus": status})
    cors = headers.get("Access-Control-Allow-Origin")
    if allowed and cors != request_origin:
        raise DastError("Expected CORS headers missing", detail="CORS_MISSING")
    if not allowed and cors:
        raise DastError("Unauthorized CORS origin reflected", detail="CORS_UNAUTHORIZED")
    # The gateway's final public headers include the reviewed Cloudflare baseline.
    # The Worker itself sets no-referrer; the direct health handler does too.
    if role == "gateway" or (path == "/api/health" and method == "GET"):
        referrer = "strict-origin-when-cross-origin" if role == "gateway" else "no-referrer"
        for name, expected, detail in (
            ("Cache-Control", "no-store", "CACHE_CONTROL_MISMATCH"),
            ("X-Content-Type-Options", "nosniff", "NOSNIFF_MISMATCH"),
            ("Referrer-Policy", referrer, "REFERRER_POLICY_MISMATCH"),
        ):
            if headers.get(name) != expected:
                raise DastError("Backend security headers differ from reviewed layer contract", detail=detail)
    if role == "gateway" and method == "OPTIONS" and allowed:
        if headers.get("Access-Control-Allow-Methods") != "GET":
            raise DastError("Gateway preflight method contract failed", detail="PREFLIGHT_METHOD_MISMATCH")


def validate_redirect(source_url: str, location: str, destination_origin: str) -> str:
    source = urllib.parse.urlsplit(source_url)
    if (source.scheme != "https" or not source.hostname or source.username or source.password
            or source.port or source.fragment or not source.path.startswith("/")
            or "//" in source.path or "%" in source.path or "\\" in source.path or ";" in source.path
            or any(part in {".", ".."} for part in source.path.split("/"))
            or not re.fullmatch(r"[A-Za-z0-9._~=&-]{0,128}", source.query)):
        raise DastError("Unsafe redirect source")
    if destination_origin not in {frontend_origin(), frontend_origin("destination")}:
        raise DastError("Redirect destination outside reviewed domain roles")
    expected = destination_origin + source.path + ("?" + source.query if source.query else "")
    if not isinstance(location, str) or location != expected or location == source_url:
        raise DastError("Redirect location differs from the exact migration contract")
    return expected


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def verify_http_upgrade() -> dict:
    """Check only the apex HTTP entry point; never follow its Location."""
    canonical = frontend_origin()
    if canonical != "https://rodrioliveira.com":
        raise DastError("HTTP upgrade requires the reviewed canonical origin")
    # Derive the one permitted HTTP entry point from the validated HTTPS host.
    source = urllib.parse.urlunsplit(urllib.parse.urlsplit(canonical)._replace(scheme="http", path="/"))
    opener = urllib.request.build_opener(NoRedirect())
    try:
        response = opener.open(urllib.request.Request(source, method="GET", headers={
            "User-Agent": "Mozilla/5.0 (compatible; PortfolioDAST/1.0)"}), timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.status
        location = response.headers.get("Location", "")
        response.read(1)
    if status not in {301, 308} or location != canonical + "/":
        raise DastError("Canonical HTTP entry does not upgrade to the exact HTTPS origin")
    return {"status": status, "destinationRole": "canonical", "followed": False}


def guarded_fetch(request: dict, origin: str, proxy: str, target: str, used: int,
                  allowed_origins: tuple[str, ...] | None = None) -> dict:
    validate_request(target, request, used, origin, allowed_origins)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}),
        NoRedirect(),
    )
    headers = dict(request["headers"])
    if target == "frontend" or (target == "backend" and origin == backend_gateway()):
        # Both canonical public surfaces use the same fixed, identifiable probe UA.
        headers["User-Agent"] = "Mozilla/5.0 (compatible; PortfolioDAST/1.0)"
    req = urllib.request.Request(request["url"], method=request["method"], headers=headers)
    try:
        response = opener.open(req, timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.status
        headers = response.headers
        body = response.read(524288)
    redirect_target = None
    if 300 <= status < 400:
        if target != "frontend" or origin != frontend_origin("legacy") or origin == frontend_origin():
            raise DastError("Unexpected redirect; request not followed")
        redirect_target = validate_redirect(request["url"], headers.get("Location", ""), frontend_origin())
    path = urllib.parse.urlsplit(request["url"]).path
    if target == "frontend" and status != 200 and redirect_target is None:
        raise DastError(f"Frontend coverage failed at {path}: HTTP {status}")
    role = backend_role(origin) if target == "backend" else None
    permitted = ((frontend_origin(),) if role == "gateway" else
                 validate_backend_origins(allowed_origins or backend_allowed_origins()) if role else ())
    if role:
        check_backend_response(role, path, request["method"], request["headers"]["Origin"], permitted, status, headers)
    media_type = (headers.get("Content-Type") or "").split(";", 1)[0].lower()
    media_type = media_type if re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", media_type) else "unknown"
    return {"method": request["method"], "path": path, "status": status,
            **({"destinationRole": role} if role else {}),
            "originCase": "allowed" if request["headers"].get("Origin") in permitted else ("denied" if request["headers"] else "none"),
            "redirectRole": "canonical" if redirect_target else None,
            "mediaType": media_type, "cspHeader": bool(headers.get("Content-Security-Policy")),
            "cspMeta": bool(re.search(rb'<meta[^>]+http-equiv\s*=\s*["\']Content-Security-Policy', body, re.I)) if media_type == "text/html" else False,
            "noStore": headers.get("Cache-Control") == "no-store"}


def verify_history(records: list[dict], observed: list[dict]) -> None:
    def key(item: dict) -> tuple:
        return (item.get("destinationRole"), item["method"], item["path"], item["status"])
    expected = collections.Counter(key(item) for item in records)
    actual = collections.Counter(key(item) for item in observed if item["status"] > 0)
    if actual != expected:
        missing = sum((expected - actual).values())
        unexpected = sum((actual - expected).values())
        raise DastError("Responded ZAP traffic differs from the bounded inventory",
                        detail="HISTORY_UNEXPECTED" if unexpected else "HISTORY_MISSING",
                        metrics={"expectedCount": sum(expected.values()), "observedCount": sum(actual.values()),
                                 "missingCount": missing, "unexpectedCount": unexpected})
    placeholders = [item for item in observed if item["status"] == 0]
    diagnostics = {}
    if records and all(item.get("destinationRole") is None for item in records):
        # The site tree can contain temporary entries for intermediate directory
        # nodes as well as requested pages. Derive the exact finite node set from
        # the reviewed inventory, not from the number of HTTP requests.
        nodes = set()
        for _, method, path, _ in expected:
            segments = path.strip("/").split("/") if path != "/" else []
            nodes.add((method, "/"))
            for depth in range(1, len(segments) + 1):
                nodes.add((method, "/" + "/".join(segments[:depth])))
        seen = set()
        methods = {method for method, _ in nodes}
        unmatched = []
        diagnostics = collections.Counter({name: 0 for name in (
            "placeholderTypeCount", "placeholderRoleCount", "placeholderMethodCount",
            "placeholderPathCount", "placeholderDuplicateCount", "placeholderRootAliasCount")})
        for item in placeholders:
            path = item["path"]
            method = item["method"]
            # ZAP 2.17.1 SiteMap.createReference constructs the host node
            # from the origin alone, with GET and TYPE_TEMPORARY. The API
            # request line may therefore contain https://host (empty path).
            # Only this typed root alias shares the existing "/" slot.
            if item.get("siteTreePlaceholder") is not True:
                reason = "placeholderTypeCount"
            elif item.get("destinationRole") is not None:
                reason = "placeholderRoleCount"
            elif method not in methods or (path == "" and method != "GET"):
                reason = "placeholderMethodCount"
            else:
                spelling = (method, "/" if path == "" else path)
                node = (method, spelling[1].rstrip("/") or "/")
                if node not in nodes or spelling[1] not in {node[1], node[1].rstrip("/") + "/"}:
                    reason = "placeholderPathCount"
                elif spelling in seen:
                    reason = "placeholderDuplicateCount"
                else:
                    seen.add(spelling)
                    if path == "":
                        diagnostics["placeholderRootAliasCount"] += 1
                    continue
            diagnostics[reason] += 1
            unmatched.append(item)
        limit = sum(1 if path == "/" else 2 for _, path in nodes)
    else:
        # Preserve the validated backend contract; the gateway/origin multiplicity
        # checks above remain unchanged.
        normalized = {(role, method, path.rstrip("/") or "/") for role, method, path, _ in expected}
        def known_or_parent(item: dict) -> bool:
            entry = (item.get("destinationRole"), item["method"], item["path"].rstrip("/") or "/")
            return entry in normalized or any(role == entry[0] and method == entry[1] and
                                                path.startswith(entry[2].rstrip("/") + "/") for role, method, path in normalized)
        unmatched = [item for item in placeholders if not known_or_parent(item)]
        limit = len(records) + 1
    if len(placeholders) > limit or unmatched:
        raise DastError("Unmatched request-only entry in ZAP history", detail="HISTORY_PLACEHOLDERS",
                        metrics={"placeholderCount": len(placeholders), "unmatchedCount": len(unmatched),
                                 "placeholderLimit": limit, **diagnostics})


def verify_active_history(observed: list[dict]) -> None:
    if len(observed) <= 3 or len(observed) > 10000:
        raise DastError(f"Active ZAP traffic missing or exceeds inspection limit: {len(observed)} responded messages")
    if not any(item["method"] == "POST" and item["path"] == "/api/subscriptions" and item["status"] == 201
               for item in observed):
        raise DastError("Active ZAP did not reach a successful synthetic registration")


def plan_text(origin: str, active: bool, *, site_origin: str | None = None, backend: bool = False, function_keys=None) -> str:
    # Paths and contexts are fixed by target. No user-provided URL reaches a plan.
    if active:
        if backend or origin != "http://dast-stack":
            raise DastError("Active ZAP target must be the isolated Functions host")
        if site_origin != frontend_origin():
            raise DastError("Active ZAP Origin differs from the canonical contract")
        from active_probe import AUTH, KEY, identity_headers, function_key_headers, validate_function_keys
        seed = json.dumps({"endpoint": "https://fcm.googleapis.com/fcm/send/dast-zap-seed",
                           "keys": {"p256Dh": KEY, "auth": AUTH}, "locale": "pt-BR",
                           "purposeId": "new-articles-pt-br", "consentVersion": "1.2.0",
                           "privacyNoticeVersion": "1.2.0", "consentGranted": True,
                           "consentMethod": "explicit-button", "internationalTransferConsentGranted": True},
                          separators=(",", ":"))
        paths = "^http://dast-stack(?::80)?/api/(?:health|web-push/config|subscriptions)(?:[/?].*)?$"
        try:
            validate_function_keys(function_keys)
        except RuntimeError as exc:
            raise DastError("Invalid isolated function-key fixture") from exc
        def seed_headers(method, path):
            headers = {**identity_headers(), **function_key_headers(method, path, function_keys)}
            return "\n".join(f"          - '{name}: {value}'" for name, value in headers.items())
        config_headers = seed_headers("GET", "/api/web-push/config")
        register_headers = seed_headers("POST", "/api/subscriptions")
        jobs = f"""  - type: requestor
    requests:
      - url: http://dast-stack/api/health
        method: GET
      - url: http://dast-stack/api/web-push/config
        method: GET
        headers:
          - 'Origin: {site_origin}'
{config_headers}
      - url: http://dast-stack/api/subscriptions
        method: POST
        headers:
          - 'Content-Type: application/json'
          - 'Origin: {site_origin}'
{register_headers}
        data: '{seed}'
  - type: activeScan
    parameters:
      context: dast
      defaultStrength: Low
      defaultThreshold: Low
      maxRuleDurationInMins: 2
      maxScanDurationInMins: 25
      threadPerHost: 1
      delayInMs: 100
  - type: passiveScan-wait
    parameters:
      maxDuration: 3
"""
    else:
        paths = "^" + re.escape(origin) + "/.*$"
        jobs = """  - type: delay
    parameters:
      time: '20:00'
      fileName: /zap/wrk/probe-complete.signal
  - type: passiveScan-wait
    parameters:
      maxDuration: 2
"""
    urls = f"        - {origin}/"
    if backend:
        if origin != backend_gateway():
            raise DastError("Backend plan requires the fixed gateway")
        direct = backend_origin()
        urls += f"\n        - {direct}/"
        paths = "^" + re.escape(origin) + "/api/web-push/config$|^" + re.escape(direct) + "/api/(?:health|web-push/config)$"
    return f"""env:
  contexts:
    - name: dast
      urls:
{urls}
      includePaths:
        - '{paths}'
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: false
    maxDuration: {2400 if active else 600}
jobs:
{jobs}  - type: report
    parameters:
      template: traditional-json
      reportDir: /zap/wrk
      reportFile: raw-report.json
      reportTitle: OWASP ZAP DAST
      displayReport: false
  - type: report
    parameters:
      template: traditional-html
      reportDir: /zap/wrk
      reportFile: raw-report.html
      reportTitle: OWASP ZAP DAST
      displayReport: false
"""


def diagnostic_token(value: object) -> tuple[str | None, str]:
    if value is None or value == "":
        return None, "absent"
    if not isinstance(value, str):
        return None, "withheld"
    token = value.strip().lower()
    return (token, "retained") if token in SAFE_DIAGNOSTIC_TOKENS else (None, "withheld")


def diagnostic_rule_name(value: object) -> tuple[str | None, str]:
    if value is None or value == "":
        return None, "absent"
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 .()/_:+-]{0,90}", value)
            or re.search(r"\b[A-Za-z0-9_-]{24,}\b", value)):
        return None, "withheld"
    return value, "retained"


def report_path(uri: object, target: str, expected_origin: str, allowed_paths: set[str]) -> str:
    if not isinstance(uri, str) or not uri:
        return "/"
    try:
        url = urllib.parse.urlsplit(uri)
        expected = urllib.parse.urlsplit(expected_origin)
        if ((url.scheme, url.hostname, url.port or (443 if url.scheme == "https" else 80)) !=
                (expected.scheme, expected.hostname, expected.port or (443 if expected.scheme == "https" else 80))
                or (target != "active" and url.port is not None)
                or url.username or url.password or url.fragment):
            raise DastError("ZAP alert origin outside the selected target")
    except ValueError as error:
        raise DastError("ZAP alert URI invalid") from error
    path = url.path or "/"
    if target == "active":
        return next((route for route in ("/api/health", "/api/web-push/config", "/api/subscriptions")
                     if path == route or path.startswith(route + "/")), "/api/other")
    if path not in allowed_paths:
        raise DastError("ZAP alert references a path outside the public inventory")
    return path


def parse_alerts(raw: pathlib.Path, target: str, expected_origin: str | None = None) -> list[dict]:
    if not raw.is_file():
        raise DastError("ZAP JSON report missing")
    report = json.loads(raw.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("site"), list) or not report["site"]:
        raise DastError("ZAP JSON report malformed")
    expected_origin = expected_origin or (frontend_origin() if target == "frontend" else backend_gateway() if target == "backend" else "http://dast-stack")
    allowed_paths = ({urllib.parse.urlsplit(item["url"]).path for item in frontend_inventory(expected_origin)} if target == "frontend"
                     else BACKEND_PATHS if target == "backend" else set())
    alerts = []
    for site in report["site"]:
        if not isinstance(site, dict) or not isinstance(site.get("alerts"), list):
            raise DastError("ZAP alert site schema invalid")
        for alert in site["alerts"]:
            if not isinstance(alert, dict):
                raise DastError("ZAP alert schema invalid")
            rule = str(alert.get("pluginid", ""))
            risk = str(alert.get("riskcode", ""))
            if not re.fullmatch(r"\d{4,7}", rule) or risk not in SEVERITIES:
                raise DastError("ZAP alert schema invalid")
            ref = alert.get("alertRef")
            ref_status = "absent" if ref is None or ref == "" else "retained" if isinstance(ref, str) and re.fullmatch(re.escape(rule) + r"(?:-\d{1,3})?", ref) else "withheld"
            safe_ref = ref if ref_status == "retained" else None
            name, name_status = diagnostic_rule_name(alert.get("name") or alert.get("alert"))
            instances = alert.get("instances", [])
            if not isinstance(instances, list):
                raise DastError("ZAP alert instances schema invalid")
            for instance in instances or [{}]:
                if not isinstance(instance, dict):
                    raise DastError("ZAP alert instance schema invalid")
                uri = instance.get("uri")
                role = None
                alert_origin = expected_origin
                alert_paths = allowed_paths
                if target == "backend" and uri:
                    parsed = urllib.parse.urlsplit(uri)
                    alert_origin = f"{parsed.scheme}://{parsed.netloc}"
                    role = backend_role(alert_origin)
                    alert_paths = GATEWAY_PATHS if role == "gateway" else BACKEND_PATHS
                path = report_path(uri, target, alert_origin, alert_paths)
                parameter, parameter_status = diagnostic_token(instance.get("param"))
                evidence, evidence_status = diagnostic_token(instance.get("evidence"))
                alerts.append({"ruleId": rule, "alertRef": safe_ref,
                               "subId": safe_ref.split("-", 1)[1] if safe_ref and "-" in safe_ref else None,
                               "referenceStatus": ref_status,
                               "referenceReason": {"retained": "validated_reference", "absent": "not_reported", "withheld": "unrecognized_or_sensitive"}[ref_status],
                               "subIdReason": "validated_reference_suffix" if safe_ref and "-" in safe_ref else "not_reported",
                               "ruleName": name, "nameStatus": name_status,
                               "nameReason": {"retained": "validated_name", "absent": "not_reported", "withheld": "unrecognized_or_sensitive"}[name_status],
                               "severity": SEVERITIES[risk], "path": path, "target": target,
                               **({"destinationRole": role} if target == "backend" else {}),
                               "parameter": parameter, "parameterStatus": parameter_status,
                               "parameterReason": {"retained": "validated_token", "absent": "not_reported", "withheld": "unrecognized_or_sensitive"}[parameter_status],
                               "evidence": evidence, "evidenceStatus": evidence_status,
                               "evidenceReason": {"retained": "validated_token", "absent": "not_reported", "withheld": "unrecognized_or_sensitive"}[evidence_status],
                               "coverageState": "complete" if instance.get("uri") else "instance_missing"})
    return alerts


def accepted_alerts() -> list[dict]:
    data = json.loads(ALLOWLIST.read_text(encoding="utf-8"))
    if set(data) != {"schemaVersion", "exceptions"} or data["schemaVersion"] != 1 or not isinstance(data["exceptions"], list):
        raise DastError("Alert allowlist schema invalid")
    seen = set()
    for item in data["exceptions"]:
        if set(item) != {"ruleId", "target", "path", "reason", "reference", "owner", "expires"}:
            raise DastError("Alert exception schema invalid")
        if not re.fullmatch(r"\d{4,7}", item["ruleId"]) or item["target"] not in {"frontend", "backend", "active"}:
            raise DastError("Alert exception rule or target invalid")
        valid_paths = ({urllib.parse.urlsplit(request["url"]).path for request in frontend_inventory()}
                       if item["target"] == "frontend" else BACKEND_PATHS if item["target"] == "backend"
                       else {"/api/health", "/api/web-push/config", "/api/subscriptions"})
        if item["path"] not in valid_paths:
            raise DastError("Alert exception path must be exact")
        if any(not isinstance(item[field], str) or not item[field].strip() for field in ("reason", "reference", "owner")):
            raise DastError("Alert exception evidence incomplete")
        try:
            expiry = dt.date.fromisoformat(item["expires"])
        except ValueError as error:
            raise DastError("Alert exception expiry invalid") from error
        if expiry <= dt.datetime.now(dt.timezone.utc).date():
            raise DastError("Alert exception expired")
        identity = (item["ruleId"], item["target"], item["path"])
        if identity in seen:
            raise DastError("Duplicate alert exception")
        seen.add(identity)
    return data["exceptions"]


def evaluate(alerts: list[dict], strict: bool) -> tuple[str, list[dict]]:
    exceptions = accepted_alerts()
    accepted = {(item["ruleId"], item["target"], item["path"]) for item in exceptions}
    for alert in alerts:
        # Existing backend exceptions referred only to the direct origin; do not
        # silently extend an exception to the new gateway surface.
        alert["accepted"] = ((alert["ruleId"], alert["target"], alert["path"]) in accepted
                             and (alert["target"] != "backend" or alert.get("destinationRole") == "origin"))
        alert["rejectionReason"] = ("accepted_exception" if alert["accepted"] else
                                    "unaccepted_high_or_medium" if alert["severity"] in {"High", "Medium"} else
                                    "non_blocking_severity")
    blocking = [item for item in alerts if item["severity"] in {"High", "Medium"} and not item["accepted"]]
    return ("ALERTS" if blocking else "PASS"), alerts


def valid_alert_disposition(alert: object, target: str) -> bool:
    if (not isinstance(alert, dict) or alert.get("target") != target
            or alert.get("severity") not in SEVERITIES.values()
            or not isinstance(alert.get("accepted"), bool)):
        return False
    expected = ("accepted_exception" if alert["accepted"] else
                "unaccepted_high_or_medium" if alert["severity"] in {"High", "Medium"} else
                "non_blocking_severity")
    return alert.get("rejectionReason") == expected


def checked_artifact_dir(path: pathlib.Path) -> pathlib.Path:
    resolved = path.resolve()
    allowed = ((ROOT / "artifacts").resolve(), pathlib.Path(tempfile.gettempdir()).resolve())
    if not any(resolved.is_relative_to(base) for base in allowed):
        raise DastError("Artifact path is outside the workspace artifacts or temporary directory")
    return resolved


def operational_error_code(error: Exception) -> str:
    if isinstance(error, json.JSONDecodeError):
        return "INVALID_REPORT"
    if isinstance(error, ET.ParseError):
        return "COVERAGE_FAILURE"
    message = str(error).lower() if isinstance(error, DastError) else ""
    if ("not internal" in message or "isolation" in message or "egress" in message
            or getattr(error, "detail", None) == "PREFLIGHT_EGRESS"):
        return "ISOLATION_FAILURE"
    if "report" in message or "schema" in message or "alert uri" in message:
        return "INVALID_REPORT"
    if "coverage" in message or "inventory" in message or "history" in message or "queue" in message or "bounded inventory" in message or "cors" in message or "security headers" in message:
        return "COVERAGE_FAILURE"
    if any(word in message for word in ("redirect", "origin", "method", "budget", "allowlist")):
        return "POLICY_REJECTED"
    return "OPERATIONAL_FAILURE"


FAILURE_PHASES = {"inventory", "restore", "publish", "network", "startup", "isolation", "ca",
                  "probe", "preflight", "report", "history", "parse", "cleanup", "runner"}
FAILURE_CODES = {"PHASE_FAILED", "PHASE_TIMEOUT"}


def write_report(out: pathlib.Path, target: str, status: str, records: list[dict], alerts: list[dict], sha: str, mode: str, duration: float, error: str = "", zap_version: str = "unavailable", strict: bool = False, blocked_external_attempts: int = 0, error_code: str = "", site_role: str = "canonical", backend_second_role: str = "none", http_upgrade: dict | None = None, failure_phase: str = "runner", failure_code: str = "PHASE_FAILED", failure_detail=None, failure_metrics=None) -> None:
    out = checked_artifact_dir(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"target": target, "status": status, "sha": sha, "zapImage": ZAP, "zapVersion": zap_version,
                "diagnosticSchemaVersion": 3,
                "mode": mode, "strictAlerts": strict, "durationSeconds": round(duration, 1),
                "requestCount": len(records), "alertCount": len(alerts),
                "requestBudget": PASSIVE_REQUEST_BUDGETS.get(target),
                "historyInspectionLimit": 10000 if target == "active" else None,
                "networkInternal": target == "active" and status != "ERROR"}
    if target == "frontend":
        manifest["sitemapPageBudget"] = FRONTEND_PAGE_BUDGET
        manifest["siteRole"] = site_role
        manifest["httpUpgrade"] = http_upgrade if site_role == "canonical" else None
    if target == "backend":
        manifest["backendSecondRole"] = backend_second_role
    manifest["statusReason"] = (error_code or "OPERATIONAL_FAILURE") if status == "ERROR" else ("UNACCEPTED_SECURITY_ALERTS" if status == "ALERTS" else "NO_BLOCKING_ALERTS")
    manifest["scanPolicy"] = ({"methods": ["GET"], "spider": False, "activeScan": False}
                              if target == "frontend" else
                              {"methods": ["GET", "OPTIONS"], "spider": False, "activeScan": False}
                              if target == "backend" else
                              {"strength": "Low", "threshold": "Low", "maxScanDurationMinutes": 25,
                               "threadsPerHost": 1, "spider": False, "activeScan": True})
    if status == "ERROR":
        manifest["failurePhase"] = failure_phase if failure_phase in FAILURE_PHASES else "runner"
        manifest["failureCode"] = failure_code if failure_code in FAILURE_CODES else "PHASE_FAILED"
        manifest.update(sanitized_diagnostic(failure_detail, failure_metrics))
    if error:
        manifest["error"] = "Scanner operation failed; inspect the status reason and coverage"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "requests.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    (out / "alerts.json").write_text(json.dumps(alerts, indent=2) + "\n", encoding="utf-8")
    coverage = {"target": target, "observedMethods": sorted({record["method"] for record in records}),
                "observedPaths": sorted({record["path"] for record in records}), "complete": status != "ERROR",
                "alertInstances": len(alerts), "instancesWithoutRoute": sum(a.get("coverageState") == "instance_missing" for a in alerts)}
    if target == "frontend":
        coverage["excluded"] = ["off-site links", "forms", "JavaScript", "spiders"]
    elif target == "backend":
        coverage["excluded"] = ["/api/subscriptions", "/api/web-push/test", "queue triggers", "write methods"]
        coverage["destinations"] = {role: sum(r.get("destinationRole") == role for r in records)
                                    for role in ("gateway", "origin")}
    else:
        coverage["excluded"] = ["real Easy Auth", "real Azure dependencies", "Web Push transport", "public backend"]
        coverage["blockedExternalAttempts"] = blocked_external_attempts
        coverage["identityCases"] = sorted({r["identityCase"] for r in records if r.get("identityCase") in {"valid", "invalid", "absent"}})
        coverage["functionKeyCases"] = sorted({r["functionKeyCase"] for r in records
                                               if r.get("functionKeyCase") in {"present", "absent", "not_applicable"}})
        coverage["adminDenied"] = any(r["path"].startswith("/api/web-push/test") and r["status"] == 401 for r in records)
        coverage["businessRegistration"] = any(r["path"] == "/api/subscriptions" and r["method"] == "POST" and r["status"] == 201 for r in records)
        coverage["businessRevocation"] = any(r["path"] == "/api/subscriptions" and r["method"] == "DELETE" and r["status"] == 202 for r in records)
        coverage["scannerRegistration"] = any(r["path"] == "/api/subscriptions" and r["method"] == "POST"
                                              and r["status"] == 201 and r.get("phase") == "zap-active" for r in records)
    (out / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
    lines = ["# OWASP ZAP " + target, "", f"Status: **{status}** ({manifest['statusReason']})",
             f"Requests: {len(records)}; alert instances: {len(alerts)}; mode: {mode}."]
    if status == "ERROR":
        lines.append(f"Operational failure: {manifest['failurePhase']} / {manifest['failureCode']}.")
        if "failureDetail" in manifest:
            lines.append(f"Detail: {manifest['failureDetail']}; counters: {json.dumps(manifest.get('failureMetrics', {}), sort_keys=True)}.")
    if alerts:
        lines.extend(["", "| Rule | Ref | Name | Severity | Destination | Route | Parameter | Evidence | Disposition | Coverage |",
                      "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"])
        for alert in alerts:
            values = (alert.get("ruleId"), alert.get("alertRef"), alert.get("ruleName"), alert.get("severity"), alert.get("destinationRole"), alert.get("path"),
                      alert.get("parameter"), alert.get("evidence"), alert.get("rejectionReason"), alert.get("coverageState"))
            lines.append("| " + " | ".join(str(value).replace("|", "/") if value is not None else "withheld/absent" for value in values) + " |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    columns = ("ruleId", "alertRef", "ruleName", "severity", "destinationRole", "path", "parameter", "evidence", "rejectionReason", "coverageState")
    rows = "".join("<tr>" + "".join("<td>" + html.escape(str(a.get(key) if a.get(key) is not None else "withheld/absent")) + "</td>" for key in columns) + "</tr>" for a in alerts)
    page = "<!doctype html><html lang='en'><meta charset='utf-8'><title>OWASP ZAP DAST</title><h1>" + html.escape(target) + "</h1><p>" + html.escape(status) + "</p><table><tr>" + "".join("<th>" + html.escape(key) + "</th>" for key in columns) + "</tr>" + rows + "</table></html>\n"
    (out / "report.html").write_text(page, encoding="utf-8")


def docker_cleanup(names: list[str], network: str | None = None) -> bool:
    clean = True
    for name in reversed(names):
        try:
            result = run(["docker", "rm", "-f", name], timeout=30, check=False)
            clean = clean and (result.returncode == 0 or "no such container" in result.stderr.lower())
        except (OSError, subprocess.TimeoutExpired):
            clean = False
    if network:
        try:
            result = run(["docker", "network", "rm", network], timeout=30, check=False)
            clean = clean and (result.returncode == 0 or "not found" in result.stderr.lower())
        except (OSError, subprocess.TimeoutExpired):
            clean = False
    return clean


class DockerWork:
    """Stop containers before removing their private bind-mounted work directory."""

    def __init__(self, prefix: str, names: list[str], network: str):
        self.prefix, self.names, self.network = prefix, names, network
        self.temporary: tempfile.TemporaryDirectory[str] | None = None

    def __enter__(self) -> pathlib.Path:
        self.temporary = tempfile.TemporaryDirectory(prefix=self.prefix)
        return pathlib.Path(self.temporary.name)

    def __exit__(self, exc_type, exc, traceback) -> bool:
        clean = docker_cleanup(self.names, self.network)
        try:
            assert self.temporary is not None
            self.temporary.cleanup()
        except OSError as error:
            raise DastError("Ephemeral work directory cleanup failed") from error
        if not clean:
            raise DastError("Ephemeral Docker cleanup failed; preceding operation may also have failed")
        return False


def zap_user_args() -> list[str]:
    # On Linux, the bind mount inherits the runner's 0700 temporary directory.
    # Run ZAP with that same UID/GID so no world-readable chmod is needed.
    if os.name == "posix":
        return ["--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp"]
    return []


def passive(target: str, out: pathlib.Path, sha: str, strict: bool,
            site_role: str = "canonical", backend_second_role: str = "none") -> int:
    start = time.monotonic()
    records: list[dict] = []
    alerts: list[dict] = []
    name = "dast-zap-" + secrets.token_hex(5)
    network = "dast-public-" + secrets.token_hex(5)
    status, error, error_code, version = "ERROR", "", "", "unavailable"
    http_upgrade = None
    phase, failure_code = "inventory", "PHASE_FAILED"
    failure_detail, failure_metrics = None, None
    try:
        if (target == "frontend" and backend_second_role != "none") or (target == "backend" and site_role != "canonical"):
            raise DastError("Domain role option does not apply to the selected target")
        origin = frontend_origin(site_role) if target == "frontend" else backend_gateway()
        allowed_origins = backend_allowed_origins(backend_second_role) if target == "backend" else None
        inventory = frontend_inventory(origin) if target == "frontend" else backend_inventory(allowed_origins)
        if target == "frontend" and site_role == "canonical":
            http_upgrade = verify_http_upgrade()
        with DockerWork("portfolio-zap-", [name], network) as work:
            (work / "plan.yaml").write_text(plan_text(origin, False, backend=target == "backend"), encoding="utf-8")
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_history.py"), work / "zap_history.py")
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_control.py"), work / "zap_control.py")
            phase = "network"
            run(["docker", "network", "create", "--driver", "bridge", network], timeout=30)
            phase = "startup"
            run(["docker", "run", "--rm", "-d", "--name", name, "--network", network, "--network-alias", "dast-zap",
                 *zap_user_args(), "--mount", f"type=bind,source={work},target=/zap/wrk", ZAP,
                 "/zap/zap.sh", "-dir", "/zap/wrk/.zap-home", "-daemon", "-silent", "-host", "0.0.0.0", "-port", "8080",
                 "-config", "api.key=dast-local-only", "-config", "api.addrs.addr.name=.*",
                 "-config", "api.addrs.addr.regex=true", "-autorun", "/zap/wrk/plan.yaml"], timeout=90)
            for _ in range(90):
                try:
                    run(["docker", "exec", name, "python3", "/zap/wrk/zap_control.py", "version"], timeout=12)
                    break
                except Exception:
                    time.sleep(2)
            else:
                raise DastError("ZAP did not become ready")
            phase = "ca"
            run(["docker", "exec", name, "python3", "/zap/wrk/zap_control.py", "rootcert"], timeout=15)
            certificate = work / "zap-root-ca.pem"
            if not certificate.is_file():
                raise DastError("ZAP root certificate was not exported")
            phase = "probe"
            probe = run(["docker", "run", "--rm", "--network", network, *zap_user_args(),
                         "--env", "SSL_CERT_FILE=/zap/rootcert.pem",
                         "--mount", f"type=bind,source={ROOT},target=/work,readonly",
                         "--mount", f"type=bind,source={certificate},target=/zap/rootcert.pem,readonly", ZAP,
                         "python3", "/work/scripts/security/public_probe.py", target,
                         "--site-role", site_role, "--backend-second-role", backend_second_role], timeout=330, check=False)
            try:
                probe_data = json.loads(probe.stdout)
                records = probe_data["records"]
            except (ValueError, KeyError) as exc:
                raise DastError("Public probe did not produce valid coverage metadata") from exc
            if probe.returncode or not probe_data.get("complete") or len(records) != len(inventory):
                raise DastError("Public probe did not complete the bounded inventory",
                                detail=probe_data.get("failureDetail"), metrics=probe_data.get("failureMetrics"))
            if target == "backend":
                expected_records = []
                for request in inventory:
                    parsed = urllib.parse.urlsplit(request["url"])
                    role = backend_role(f"{parsed.scheme}://{parsed.netloc}")
                    permitted = (frontend_origin(),) if role == "gateway" else allowed_origins
                    origin_case = "allowed" if request["headers"]["Origin"] in permitted else "denied"
                    expected_records.append((role, request["method"], parsed.path, origin_case,
                                             backend_expected_status(role, parsed.path, request["method"], origin_case == "allowed")))
                actual_records = [(r.get("destinationRole"), r["method"], r["path"], r.get("originCase"), r["status"]) for r in records]
                if collections.Counter(expected_records) != collections.Counter(actual_records):
                    raise DastError("Backend coverage metadata differs from reviewed role inventory")
            if target == "frontend" and site_role == "canonical" and http_upgrade != {"status": 301, "destinationRole": "canonical", "followed": False} and http_upgrade != {"status": 308, "destinationRole": "canonical", "followed": False}:
                raise DastError("Canonical HTTP upgrade check missing or invalid")
            phase = "report"
            (work / "probe-complete.signal").touch(exist_ok=False)
            for _ in range(120):
                if (work / "raw-report.json").is_file() and (work / "raw-report.html").is_file():
                    break
                time.sleep(2)
            else:
                raise DastError("ZAP Automation Framework reports missing")
            pending = run(["docker", "exec", name, "python3", "/zap/wrk/zap_control.py", "pending"], timeout=15)
            if int(json.loads(pending.stdout)["recordsToScan"]) != 0:
                raise DastError("ZAP passive scan queue did not drain")
            phase = "history"
            history_args = [backend_origin()] if target == "backend" else []
            # A drained passive queue is not necessarily a settled history snapshot.
            # Retry only a missing subset, never extra traffic or a status mismatch,
            # and never send another public request.
            for attempt in range(3):
                history = run(["docker", "exec", name, "python3", "/zap/wrk/zap_history.py", origin, target, *history_args], timeout=45)
                observed_data = json.loads(history.stdout)
                version = observed_data["zapVersion"]
                try:
                    verify_history(records, observed_data["requests"])
                    break
                except DastError as exc:
                    if exc.detail != "HISTORY_MISSING" or attempt == 2:
                        raise
                    time.sleep(2)
            phase = "parse"
            alerts = parse_alerts(work / "raw-report.json", target, origin)
            status, alerts = evaluate(alerts, strict)
            phase = "cleanup"
    except (DastError, OSError, ValueError, KeyError, TypeError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        status = "ERROR"
        if isinstance(exc, DastError) and "cleanup failed" in str(exc):
            phase = "cleanup"
        error, error_code = "Operational scanner failure", operational_error_code(exc)
        failure_detail, failure_metrics = getattr(exc, "detail", None), getattr(exc, "metrics", None)
        failure_code = ("PHASE_TIMEOUT" if isinstance(exc, subprocess.TimeoutExpired) or
                        (isinstance(exc, DastError) and any(token in str(exc) for token in
                         ("timed out", "did not become ready", "reports missing"))) else "PHASE_FAILED")
    write_report(out, target, status, records, alerts, sha, "passive", time.monotonic() - start, error, version, strict,
                 error_code=error_code, site_role=site_role, backend_second_role=backend_second_role, http_upgrade=http_upgrade, failure_phase=phase, failure_code=failure_code, failure_detail=failure_detail, failure_metrics=failure_metrics)
    return 0 if status == "PASS" or (status == "ALERTS" and not strict) else 1


def prepare_fixture_keys(work):
    """Generate function-scoped keys in ephemeral storage, never a master key."""
    from active_probe import FUNCTION_NAMES, validate_function_keys
    try:
        keys = validate_function_keys({name: secrets.token_urlsafe(32) for name in FUNCTION_NAMES.values()})
    except RuntimeError as exc:
        raise DastError("Invalid isolated function-key fixture") from exc
    folder = work / "dast-function-secrets"
    folder.mkdir(mode=0o700)
    for name, value in keys.items():
        path = folder / f"{name}.json"
        path.write_text(json.dumps({"keys": [{"name": "dast-fixture", "value": value, "encrypted": False}]}),
                        encoding="utf-8")
        path.chmod(0o600)
    probe_file = work / "dast-function-keys.json"
    probe_file.write_text(json.dumps(keys), encoding="utf-8")
    probe_file.chmod(0o600)
    return keys, folder, probe_file


def preflight_records(probe):
    """Retain only the fixed fixture's method/route/status/case evidence."""
    from active_probe import FUNCTION_NAMES
    entries = probe.get("requests")
    if not isinstance(entries, list) or len(entries) > 16:
        raise DastError("Isolated preflight coverage metadata invalid")
    routes = {("GET", "/api/health"), ("GET", "/api/web-push/config"),
              ("POST", "/api/subscriptions"), ("DELETE", "/api/subscriptions"),
              ("POST", "/api/web-push/test"), ("GET", "/api/web-push/test/synthetic")}
    result = []
    for record in entries:
        if (not isinstance(record, dict) or (record.get("method"), record.get("path")) not in routes
                or type(record.get("status")) is not int or not 100 <= record["status"] <= 599
                or record.get("phase") != "preflight"
                or record.get("identityCase") not in {None, "valid", "invalid", "absent"}
                or record.get("case") not in {None, "allowed", "denied"}
                or record.get("functionKeyCase") not in {"present", "absent", "not_applicable"}):
            raise DastError("Isolated preflight coverage metadata invalid")
        protected = (record["method"], record["path"]) in FUNCTION_NAMES
        if protected != (record["functionKeyCase"] in {"present", "absent"}):
            raise DastError("Isolated preflight key scope invalid")
        result.append({key: record[key] for key in ("method", "path", "status", "phase", "identityCase", "case", "functionKeyCase")
                       if key in record})
    return result


def active(out: pathlib.Path, sha: str, strict: bool) -> int:
    start = time.monotonic()
    records: list[dict] = []
    alerts: list[dict] = []
    status, error, error_code, version = "ERROR", "", "", "unavailable"
    blocked_external_attempts = 0
    network = "dast-net-" + secrets.token_hex(5)
    suffix = secrets.token_hex(5)
    stack_name, functions_name, zap_name = ("dast-stack-" + suffix, "dast-functions-" + suffix,
                                            "dast-zap-active-" + suffix)
    containers = [stack_name, functions_name, zap_name]
    phase, failure_code = "inventory", "PHASE_FAILED"
    failure_detail, failure_metrics = None, None
    try:
        origin = frontend_origin()
        with DockerWork("portfolio-zap-active-", containers, network) as work:
            publish = work / "publish"
            source = ROOT / "backend/notifications-functions/tests/Notifications.DastHost/Notifications.DastHost.csproj"
            phase = "restore"
            run(["dotnet", "restore", str(source), "--locked-mode", "-v:q"], timeout=180)
            phase = "publish"
            run(["dotnet", "publish", str(source), "-c", "Release", "--no-restore", "-o", str(publish), "-v:q"], timeout=360)
            if not (publish / "Notifications.DastHost.dll").is_file():
                raise DastError("Functions test host publish missing")
            phase = "network"
            run(["docker", "network", "create", "--internal", "--driver", "bridge", network], timeout=30)
            phase = "isolation"
            if run(["docker", "network", "inspect", network, "--format", "{{.Internal}}"], timeout=30).stdout.strip() != "true":
                raise DastError("Docker network is not internal")
            phase = "startup"
            run(["docker", "run", "-d", "--name", stack_name, "--network", network, "--network-alias", "dast-stack",
                 AZURITE, "azurite", "--silent", "--location", "/data", "--blobHost", "0.0.0.0", "--queueHost", "0.0.0.0", "--tableHost", "0.0.0.0"], timeout=60)
            function_keys, key_folder, probe_key_file = prepare_fixture_keys(work)
            envs = {
                "AzureWebJobsStorage": "UseDevelopmentStorage=true",
                "AzureWebJobsSecretStorageType": "files",
                "FUNCTIONS_SECRETS_PATH": "/dast-function-secrets",
                "FUNCTIONS_WORKER_RUNTIME": "dotnet-isolated",
                "AzureWebJobs.ProcessWebPushCampaign.Disabled": "true",
                "AzureWebJobs.RegisterSubscription.Disabled": "false",
                "AzureWebJobs.RevokeSubscription.Disabled": "false",
                "Notifications__DeploymentEnvironment": "dast-local",
                "Notifications__ServiceName": "notifications-dast",
                "Notifications__CosmosEndpoint": "https://localhost:8081",
                "Notifications__CosmosDatabaseName": "dast",
                "Notifications__CosmosContainerName": "subscriptions",
                "Notifications__SubscriptionRecoveryEpoch": "dast-synthetic",
                "Notifications__KeyVaultUri": "https://localhost.invalid/",
                "Notifications__VapidSubject": origin + "/",
                "Notifications__VapidPublicKeySecretName": "dast-public",
                "Notifications__VapidPrivateKeySecretName": "dast-private",
                "Notifications__PublicLaunchEnabled": "true",
                "Notifications__AllowedOriginsJson": json.dumps([origin]),
                "Notifications__MaximumRequestBodyBytes": "8192",
                "Notifications__MaximumConcurrentRequestsPerInstance": "2",
                "Notifications__ManualTestEnabled": "false",
            }
            command = ["docker", "create", "--name", functions_name, "--network", "container:" + stack_name,
                       "--mount", f"type=bind,source={publish},target=/home/site/wwwroot,readonly"]
            for key, value in envs.items():
                command.extend(["--env", f"{key}={value}"])
            command.append(FUNCTIONS)
            run(command, timeout=60)
            # Copy into the stopped disposable container: no secret values in
            # command arguments, no host bind of the runtime's writable vault.
            run(["docker", "cp", str(key_folder), functions_name + ":/dast-function-secrets"], timeout=30)
            shutil.rmtree(key_folder)
            run(["docker", "start", functions_name], timeout=60)
            # No host ports, public interface or Docker socket may be exposed.
            phase = "isolation"
            stack_networks = json.loads(run(["docker", "inspect", stack_name, "--format", "{{json .NetworkSettings.Networks}}"], timeout=30).stdout)
            stack_id = run(["docker", "inspect", stack_name, "--format", "{{.Id}}"], timeout=30).stdout.strip()
            function_mode = run(["docker", "inspect", functions_name, "--format", "{{.HostConfig.NetworkMode}}"], timeout=30).stdout.strip()
            if set(stack_networks) != {network} or function_mode not in {f"container:{stack_name}", f"container:{stack_id}"}:
                raise DastError("Ephemeral containers are not on the isolated network")
            for container in (stack_name, functions_name):
                ports = json.loads(run(["docker", "inspect", container, "--format", "{{json .NetworkSettings.Ports}}"], timeout=30).stdout)
                if any(bindings for bindings in (ports or {}).values()):
                    raise DastError("Ephemeral container publishes a host port")
            phase = "preflight"
            probe_script = ROOT / "scripts/security/active_probe.py"
            probe_mount = f"type=bind,source={probe_script.parent},target=/zap/wrk,readonly"
            for _ in range(60):
                result = run(["docker", "run", "--rm", "--network", network, *zap_user_args(), "--mount", probe_mount,
                              "--mount", f"type=bind,source={probe_key_file},target=/zap/dast-function-keys.json,readonly",
                              "--env", f"DAST_PROBE_ORIGIN={origin}", "--env", f"DAST_ALLOWED_ORIGIN={origin}",
                              ZAP, "python3", "/zap/wrk/active_probe.py"], timeout=35, check=False)
                # Even a failed helper emits bounded metadata. Do not discard
                # the exact failing step or repeat a partly completed write sequence.
                try:
                    probe = json.loads(result.stdout)
                except (ValueError, TypeError) as exc:
                    raise DastError("Isolated preflight metadata invalid") from exc
                records = preflight_records(probe)
                if result.returncode == 0:
                    if not probe.get("egressBlocked") or not probe.get("businessHandlersReached"):
                        raise DastError("Isolation or business-route preflight incomplete")
                    identity_cases = {(r["method"], r["path"], r["status"], r.get("identityCase"), r["functionKeyCase"]) for r in records}
                    required_cases = {("GET", "/api/web-push/config", 401, "valid", "absent"),
                                      ("GET", "/api/web-push/config", 401, "absent", "present"),
                                      ("GET", "/api/web-push/config", 401, "invalid", "present"),
                                      ("GET", "/api/web-push/config", 200, "valid", "present"),
                                      ("POST", "/api/subscriptions", 401, "absent", "present"),
                                      ("POST", "/api/subscriptions", 201, "valid", "present"),
                                      ("DELETE", "/api/subscriptions", 202, "valid", "present")}
                    if len(records) != 16 or not required_cases <= identity_cases:
                        raise DastError("Isolated identity preflight coverage incomplete")
                    break
                detail = probe.get("failureDetail")
                metrics = probe.get("failureMetrics")
                # Only startup transport or explicit health-not-ready can retry.
                # A business/identity/egress failure is terminal and retained.
                if not ((detail == "PREFLIGHT_TRANSPORT" and not records)
                        or (detail == "PREFLIGHT_NOT_READY" and len(records) == 1
                            and records[0]["path"] == "/api/health")):
                    raise DastError("Isolated business-route preflight failed", detail=detail, metrics=metrics)
                time.sleep(2)
            else:
                raise DastError("Ephemeral Functions host did not pass isolated business-route preflight",
                                detail=detail, metrics=metrics)
            phase = "startup"
            probe_key_file.unlink()
            (work / "plan.yaml").write_text(plan_text("http://dast-stack", True, site_origin=origin,
                                                     function_keys=function_keys), encoding="utf-8")
            (work / "plan.yaml").chmod(0o600)
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_history.py"), work / "zap_history.py")
            run(["docker", "run", "-d", "--name", zap_name, "--network", network, *zap_user_args(),
                 "--mount", f"type=bind,source={work},target=/zap/wrk", ZAP,
                 "/zap/zap.sh", "-dir", "/zap/wrk/.zap-home", "-daemon", "-silent", "-host", "0.0.0.0", "-port", "8080",
                 "-config", "api.key=dast-local-only", "-config", "api.addrs.addr.name=.*",
                 "-config", "api.addrs.addr.regex=true", "-autorun", "/zap/wrk/plan.yaml"], timeout=90)
            phase = "report"
            for _ in range(900):
                if (work / "raw-report.json").is_file() and (work / "raw-report.html").is_file():
                    break
                state = run(["docker", "inspect", zap_name, "--format", "{{.State.Running}}"], timeout=15, check=False)
                if state.returncode or state.stdout.strip() != "true":
                    raise DastError("ZAP active container stopped before reports were generated")
                time.sleep(2)
            else:
                raise DastError("ZAP active scan timed out before reports were generated")
            diagnostic = run(["docker", "logs", zap_name], timeout=30, check=False)
            if "Automation plan failures:" in (diagnostic.stdout + diagnostic.stderr):
                raise DastError("ZAP Automation Framework reported an operational failure")
            phase = "history"
            history = run(["docker", "exec", zap_name, "python3", "/zap/wrk/zap_history.py", "http://dast-stack:80", "active"], timeout=60, check=False)
            if history.returncode:
                raise DastError("ZAP active history inspection failed")
            observed_data = json.loads(history.stdout)
            version = observed_data["zapVersion"]
            blocked_external_attempts = observed_data["blockedExternalAttempts"]
            observed = [item for item in observed_data["requests"] if item["status"] > 0]
            verify_active_history(observed)
            records.extend({**item, "phase": "zap-active"} for item in observed)
            phase = "parse"
            alerts = parse_alerts(work / "raw-report.json", "active")
            if not (work / "raw-report.html").is_file():
                raise DastError("ZAP HTML report missing")
            status, alerts = evaluate(alerts, strict)
            phase = "cleanup"
    except (DastError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        status = "ERROR"
        if isinstance(exc, DastError) and "cleanup failed" in str(exc):
            phase = "cleanup"
        error, error_code = "Operational scanner failure", operational_error_code(exc)
        failure_detail, failure_metrics = getattr(exc, "detail", None), getattr(exc, "metrics", None)
        failure_code = ("PHASE_TIMEOUT" if isinstance(exc, subprocess.TimeoutExpired) or
                        (isinstance(exc, DastError) and any(token in str(exc) for token in
                         ("timed out", "did not become ready", "reports missing"))) else "PHASE_FAILED")
    write_report(out, "active", status, records, alerts, sha, "active-isolated", time.monotonic() - start, error, version, strict, blocked_external_attempts,
                 error_code=error_code, failure_phase=phase, failure_code=failure_code, failure_detail=failure_detail, failure_metrics=failure_metrics)
    return 0 if status == "PASS" or (status == "ALERTS" and not strict) else 1


def consolidate(root: pathlib.Path, selected: list[str], sha: str, strict: bool = False) -> int:
    root = checked_artifact_dir(root)
    statuses = {}
    reasons = {}
    failures = {}
    for target in ("frontend", "backend", "active"):
        file = root / f"dast-{target}" / "manifest.json"
        if target not in selected:
            statuses[target] = "SKIPPED"
            reasons[target] = "NOT_SELECTED"
        elif not file.is_file():
            statuses[target] = "ERROR"
            reasons[target] = "ARTIFACT_MISSING"
        else:
            try:
                manifest = json.loads(file.read_text(encoding="utf-8"))
                evidence = file.parent
                required = ("requests.json", "coverage.json", "alerts.json", "report.html", "summary.md")
                coverage = json.loads((evidence / "coverage.json").read_text(encoding="utf-8"))
                alerts = json.loads((evidence / "alerts.json").read_text(encoding="utf-8"))
                requests = json.loads((evidence / "requests.json").read_text(encoding="utf-8"))
                blocking = (isinstance(alerts, list) and any(
                    isinstance(alert, dict) and alert.get("rejectionReason") == "unaccepted_high_or_medium"
                    for alert in alerts))
                alert_contract = isinstance(alerts, list) and all(valid_alert_disposition(alert, target) for alert in alerts)
                expected_reason = ("NO_BLOCKING_ALERTS" if manifest["status"] == "PASS" else
                                   "UNACCEPTED_SECURITY_ALERTS" if manifest["status"] == "ALERTS" else None)
                valid = (manifest["sha"] == sha and manifest["target"] == target
                         and manifest["status"] in {"PASS", "ALERTS", "ERROR"}
                         and manifest.get("statusReason") in {"NO_BLOCKING_ALERTS", "UNACCEPTED_SECURITY_ALERTS",
                                                              "INVALID_REPORT", "COVERAGE_FAILURE", "POLICY_REJECTED",
                                                              "ISOLATION_FAILURE", "OPERATIONAL_FAILURE"}
                         and (expected_reason is None or manifest["statusReason"] == expected_reason)
                         and manifest.get("diagnosticSchemaVersion") == 3
                         and (manifest["status"] != "ERROR" or (manifest.get("failurePhase") in FAILURE_PHASES
                              and manifest.get("failureCode") in FAILURE_CODES))
                         and (target != "backend" or manifest["status"] == "ERROR" or
                              coverage.get("destinations") == {"gateway": 4, "origin": 8 if manifest.get("backendSecondRole") == "none" else 12})
                         and isinstance(requests, list) and manifest["requestCount"] == len(requests)
                         and (target != "backend" or manifest["status"] == "ERROR" or
                              (len(requests) in {12, 16} and all(r.get("destinationRole") in {"gateway", "origin"} for r in requests)
                               and coverage["destinations"] == {role: sum(r.get("destinationRole") == role for r in requests) for role in ("gateway", "origin")}))
                         and alert_contract and manifest["alertCount"] == len(alerts)
                         and (manifest["status"] not in {"PASS", "ALERTS"} or
                              blocking == (manifest["status"] == "ALERTS"))
                         and all((evidence / name).is_file() for name in required)
                         and coverage["target"] == target
                         and coverage["alertInstances"] == len(alerts)
                         and coverage["complete"] == (manifest["status"] != "ERROR"))
                if valid and manifest["status"] == "ERROR":
                    failures[target] = {"phase": manifest["failurePhase"], "code": manifest["failureCode"],
                                        **sanitized_diagnostic(manifest.get("failureDetail"), manifest.get("failureMetrics"))}
                statuses[target] = manifest["status"] if valid else "ERROR"
                reasons[target] = manifest.get("statusReason", "ARTIFACT_INVALID") if valid else "ARTIFACT_INVALID"
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                statuses[target] = "ERROR"
                reasons[target] = "ARTIFACT_INVALID"
    output = {"sha": sha, "targets": statuses, "reasons": reasons, "failures": failures,
              "status": "ERROR" if "ERROR" in statuses.values() else ("ALERTS" if "ALERTS" in statuses.values() else "PASS")}
    root.mkdir(parents=True, exist_ok=True)
    (root / "consolidated.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    summary = "# OWASP ZAP DAST\n\n" + "\n".join(f"- {target}: **{status}** ({reasons[target]})" for target, status in statuses.items()) + "\n"
    (root / "consolidated.md").write_text(summary, encoding="utf-8")
    return 0 if output["status"] == "PASS" or (output["status"] == "ALERTS" and not strict) else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("passive")
    scan.add_argument("--target", choices=["frontend", "backend"], required=True)
    scan.add_argument("--out", type=pathlib.Path, required=True)
    scan.add_argument("--sha", required=True)
    scan.add_argument("--strict", action="store_true")
    scan.add_argument("--site-role", choices=sorted(DOMAIN_ROLES), default="canonical")
    scan.add_argument("--backend-second-role", choices=["none", "legacy", "destination"], default="none")
    active_scan = sub.add_parser("active")
    active_scan.add_argument("--out", type=pathlib.Path, required=True)
    active_scan.add_argument("--sha", required=True)
    active_scan.add_argument("--strict", action="store_true")
    summary = sub.add_parser("consolidate")
    summary.add_argument("--root", type=pathlib.Path, required=True)
    summary.add_argument("--sha", required=True)
    summary.add_argument("--selected", nargs="+", choices=["frontend", "backend", "active"], required=True)
    summary.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.command == "passive":
        return passive(args.target, args.out, args.sha, args.strict, args.site_role, args.backend_second_role)
    if args.command == "active":
        return active(args.out, args.sha, args.strict)
    return consolidate(args.root, args.selected, args.sha, args.strict)


if __name__ == "__main__":
    sys.exit(main())
