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
ZAP = "ghcr.io/zaproxy/zaproxy:stable@sha256:5ca82326d46caeb263d64ace43af453219ba1c86375017d079b315680e24e2d7"
FUNCTIONS = "mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated10.0@sha256:9a863713fe005d42d8c15187ccd31f46b570cd53336b2e40e9bb1db3f2a28900"
AZURITE = "mcr.microsoft.com/azure-storage/azurite:3.35.0@sha256:dae2a5f96553962901304b94e72ef87e299d0825e4b679673bcc527a25076fe4"
FRONTEND_ORIGIN = "https://rodri-oliveira-dev.github.io"
BACKEND_CONFIG = ROOT / "assets/js/web-push-config.mjs"
BACKEND_PATHS = {"/api/health", "/api/web-push/config"}
ALLOWED_METHODS = {"frontend": {"GET", "HEAD"}, "backend": {"GET", "OPTIONS"}}
SEVERITIES = {"0": "Informational", "1": "Low", "2": "Medium", "3": "High"}
ALLOWLIST = pathlib.Path(__file__).with_name("owasp-zap-accepted-alerts.json")


class DastError(Exception):
    pass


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
    matches = re.findall(r'apiBaseUrl:\s*"(https://[a-z0-9-]+\.azurewebsites\.net/api/)"', text)
    if len(matches) != 1:
        raise DastError("Published backend origin is absent or ambiguous in versioned public configuration")
    url = urllib.parse.urlsplit(matches[0])
    if url.port or url.username or url.password or url.query or url.fragment:
        raise DastError("Invalid published backend origin")
    return f"{url.scheme}://{url.hostname}"


def frontend_inventory() -> list[dict]:
    tree = ET.parse(ROOT / "sitemap.xml")
    root_tag = tree.getroot().tag
    namespace, separator, local_name = root_tag.partition("}")
    if not separator or not namespace.startswith("{") or local_name != "urlset":
        raise DastError("Sitemap root is not a namespaced urlset")
    urls = [item.text or "" for item in tree.findall(f".//{namespace}}}loc")]
    if len(urls) != len(set(urls)) or not urls or len(urls) > 34:
        raise DastError("Sitemap inventory is duplicate, empty, or exceeds the 34-page budget")
    required = {"/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/"}
    paths = {urllib.parse.urlsplit(exact_url(url, FRONTEND_ORIGIN)).path for url in urls}
    if not required.issubset(paths):
        raise DastError("Required language or resume page is absent from the sitemap")
    for asset in ("/site.webmanifest", "/sw.js"):
        if not (ROOT / asset.lstrip("/")).is_file():
            raise DastError("Required PWA asset is absent")
        urls.append(FRONTEND_ORIGIN + asset)
    if len(urls) > 36:
        raise DastError("Frontend request inventory exceeds the 36-request budget")
    return [{"method": "GET", "url": url, "headers": {}} for url in urls]


def backend_inventory() -> list[dict]:
    origin = backend_origin()
    legitimate = FRONTEND_ORIGIN
    denied = "https://unauthorized.invalid"
    requests = []
    for path in sorted(BACKEND_PATHS):
        for request_origin in (legitimate, denied):
            requests.append({"method": "GET", "url": origin + path, "headers": {"Origin": request_origin}})
            requests.append({"method": "OPTIONS", "url": origin + path,
                             "headers": {"Origin": request_origin, "Access-Control-Request-Method": "GET"}})
    if len(requests) > 12:
        raise DastError("Backend request budget exceeded")
    return requests


def validate_request(target: str, request: dict, budget_used: int, origin: str) -> None:
    if target not in ALLOWED_METHODS or request["method"] not in ALLOWED_METHODS[target]:
        raise DastError("Forbidden method")
    if budget_used >= (36 if target == "frontend" else 12):
        raise DastError("Request budget exceeded")
    exact_url(request["url"], origin, None if target == "frontend" else BACKEND_PATHS)
    if target == "frontend" and request["headers"]:
        raise DastError("Frontend custom headers are forbidden")
    if target == "backend" and request["headers"].get("Origin") not in {FRONTEND_ORIGIN, "https://unauthorized.invalid"}:
        raise DastError("Unreviewed Origin header")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise DastError("Unexpected redirect; request not followed")


def guarded_fetch(request: dict, origin: str, proxy: str, target: str, used: int) -> dict:
    validate_request(target, request, used, origin)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}),
        NoRedirect(),
    )
    req = urllib.request.Request(request["url"], method=request["method"], headers=request["headers"])
    try:
        response = opener.open(req, timeout=8)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.status
        headers = response.headers
        body = response.read(524288)
    if 300 <= status < 400:
        raise DastError("Unexpected redirect; request not followed")
    path = urllib.parse.urlsplit(request["url"]).path
    if target == "frontend" and status != 200:
        raise DastError(f"Frontend coverage failed at {path}: HTTP {status}")
    if target == "backend":
        allowed_origin = request["headers"]["Origin"] == FRONTEND_ORIGIN
        cors = headers.get("Access-Control-Allow-Origin")
        if allowed_origin and (request["method"] == "OPTIONS" or path == "/api/web-push/config") and cors != FRONTEND_ORIGIN:
            raise DastError(f"Expected CORS headers missing at {path}")
        if not allowed_origin and cors:
            raise DastError(f"Unauthorized CORS origin reflected at {path}")
        if request["method"] == "GET" and (status != (200 if allowed_origin or path == "/api/health" else 403)):
            raise DastError(f"Backend contract failed at {path}: HTTP {status}")
        if path == "/api/web-push/config" and request["method"] == "GET" and status == 200:
            if headers.get("Cache-Control") != "no-store" or headers.get("X-Content-Type-Options") != "nosniff" or headers.get("Referrer-Policy") != "no-referrer":
                raise DastError("Public configuration security headers differ from the versioned contract")
    media_type = (headers.get("Content-Type") or "").split(";", 1)[0].lower()
    media_type = media_type if re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", media_type) else "unknown"
    return {"method": request["method"], "path": path, "status": status,
            "originCase": "allowed" if request["headers"].get("Origin") == FRONTEND_ORIGIN else ("denied" if request["headers"] else "none"),
            "mediaType": media_type, "cspHeader": bool(headers.get("Content-Security-Policy")),
            "cspMeta": bool(re.search(rb'<meta[^>]+http-equiv\s*=\s*["\']Content-Security-Policy', body, re.I)) if media_type == "text/html" else False,
            "noStore": headers.get("Cache-Control") == "no-store"}


def verify_history(records: list[dict], observed: list[dict]) -> None:
    expected = collections.Counter((item["method"], item["path"]) for item in records)
    actual = collections.Counter((item["method"], item["path"]) for item in observed if item["status"] > 0)
    if actual != expected:
        raise DastError(f"Responded ZAP traffic differs from the bounded inventory: expected={sum(expected.values())} observed={sum(actual.values())}")
    # ZAP's site tree includes request-only entries with no HTTP response. They
    # are accepted only when their normalized path matches a requested URL.
    placeholders = [item for item in observed if item["status"] == 0]
    normalized = {(method, path.rstrip("/") or "/") for method, path in expected}
    def known_or_parent(item: dict) -> bool:
        key = (item["method"], item["path"].rstrip("/") or "/")
        return key in normalized or any(method == key[0] and path.startswith(key[1].rstrip("/") + "/") for method, path in normalized)
    unmatched = [item for item in placeholders if not known_or_parent(item)]
    if len(placeholders) > len(records) + 1 or unmatched:
        raise DastError(f"Unmatched request-only entry in ZAP history: count={len(placeholders)} unmatchedCount={len(unmatched)}")


def verify_active_history(observed: list[dict]) -> None:
    if len(observed) <= 3 or len(observed) > 10000:
        raise DastError(f"Active ZAP traffic missing or exceeds inspection limit: {len(observed)} responded messages")
    if not any(item["method"] == "POST" and item["path"] == "/api/subscriptions" and item["status"] == 201
               for item in observed):
        raise DastError("Active ZAP did not reach a successful synthetic registration")


def plan_text(origin: str, active: bool) -> str:
    # Paths and contexts are fixed by target. No user-provided URL reaches a plan.
    if active:
        if origin != "http://dast-stack":
            raise DastError("Active ZAP target must be the isolated Functions host")
        from active_probe import AUTH, KEY
        seed = json.dumps({"endpoint": "https://fcm.googleapis.com/fcm/send/dast-zap-seed",
                           "keys": {"p256Dh": KEY, "auth": AUTH}, "locale": "pt-BR",
                           "purposeId": "new-articles-pt-br", "consentVersion": "1.2.0",
                           "privacyNoticeVersion": "1.2.0", "consentGranted": True,
                           "consentMethod": "explicit-button", "internationalTransferConsentGranted": True},
                          separators=(",", ":"))
        paths = "^http://dast-stack(?::80)?/api/(?:health|web-push/config|subscriptions)(?:[/?].*)?$"
        jobs = f"""  - type: requestor
    requests:
      - url: http://dast-stack/api/health
        method: GET
      - url: http://dast-stack/api/web-push/config
        method: GET
      - url: http://dast-stack/api/subscriptions
        method: POST
        headers:
          - 'Content-Type: application/json'
          - 'Origin: {FRONTEND_ORIGIN}'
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
    return f"""env:
  contexts:
    - name: dast
      urls:
        - {origin}/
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


def parse_alerts(raw: pathlib.Path, target: str) -> list[dict]:
    if not raw.is_file():
        raise DastError("ZAP JSON report missing")
    report = json.loads(raw.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("site"), list) or not report["site"]:
        raise DastError("ZAP JSON report malformed")
    allowed_paths = ({urllib.parse.urlsplit(item["url"]).path for item in frontend_inventory()} if target == "frontend"
                     else BACKEND_PATHS if target == "backend" else set())
    alerts = []
    for site in report["site"]:
        for alert in site.get("alerts", []):
            rule = str(alert.get("pluginid", ""))
            risk = str(alert.get("riskcode", ""))
            if not rule.isdigit() or risk not in SEVERITIES:
                raise DastError("ZAP alert schema invalid")
            paths = set()
            for instance in alert.get("instances", []):
                url = urllib.parse.urlsplit(instance.get("uri", ""))
                if url.path:
                    path = url.path
                    if target == "active":
                        path = next((route for route in ("/api/health", "/api/web-push/config", "/api/subscriptions")
                                     if path == route or path.startswith(route + "/")), "/api/other")
                    elif path not in allowed_paths:
                        raise DastError("ZAP alert references a path outside the public inventory")
                    paths.add(path)
            if not paths:
                paths.add("/")
            for path in sorted(paths):
                alerts.append({"ruleId": rule, "severity": SEVERITIES[risk], "path": path, "target": target})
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
        alert["accepted"] = (alert["ruleId"], alert["target"], alert["path"]) in accepted
    blocking = [item for item in alerts if item["severity"] in {"High", "Medium"} and not item["accepted"]]
    return ("ALERTS" if blocking else "PASS"), alerts


def checked_artifact_dir(path: pathlib.Path) -> pathlib.Path:
    resolved = path.resolve()
    allowed = ((ROOT / "artifacts").resolve(), pathlib.Path(tempfile.gettempdir()).resolve())
    if not any(resolved.is_relative_to(base) for base in allowed):
        raise DastError("Artifact path is outside the workspace artifacts or temporary directory")
    return resolved


def write_report(out: pathlib.Path, target: str, status: str, records: list[dict], alerts: list[dict], sha: str, mode: str, duration: float, error: str = "", zap_version: str = "unavailable", strict: bool = False, blocked_external_attempts: int = 0) -> None:
    out = checked_artifact_dir(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"target": target, "status": status, "sha": sha, "zapImage": ZAP, "zapVersion": zap_version,
                "mode": mode, "strictAlerts": strict, "durationSeconds": round(duration, 1),
                "requestCount": len(records), "alertCount": len(alerts),
                "requestBudget": 36 if target == "frontend" else (12 if target == "backend" else None),
                "historyInspectionLimit": 10000 if target == "active" else None,
                "networkInternal": target == "active" and status != "ERROR"}
    manifest["scanPolicy"] = ({"methods": ["GET"], "spider": False, "activeScan": False}
                              if target == "frontend" else
                              {"methods": ["GET", "OPTIONS"], "spider": False, "activeScan": False}
                              if target == "backend" else
                              {"strength": "Low", "threshold": "Low", "maxScanDurationMinutes": 25,
                               "threadsPerHost": 1, "spider": False, "activeScan": True})
    if error:
        manifest["error"] = error
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "requests.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    (out / "alerts.json").write_text(json.dumps(alerts, indent=2) + "\n", encoding="utf-8")
    coverage = {"target": target, "observedMethods": sorted({record["method"] for record in records}),
                "observedPaths": sorted({record["path"] for record in records}), "complete": status != "ERROR"}
    if target == "frontend":
        coverage["excluded"] = ["off-site links", "forms", "JavaScript", "spiders"]
    elif target == "backend":
        coverage["excluded"] = ["/api/subscriptions", "/api/web-push/test", "queue triggers", "write methods"]
    else:
        coverage["excluded"] = ["real Easy Auth", "real Azure dependencies", "Web Push transport", "public backend"]
        coverage["blockedExternalAttempts"] = blocked_external_attempts
        coverage["adminDenied"] = any(r["path"].startswith("/api/web-push/test") and r["status"] == 401 for r in records)
        coverage["businessRegistration"] = any(r["path"] == "/api/subscriptions" and r["method"] == "POST" and r["status"] == 201 for r in records)
        coverage["businessRevocation"] = any(r["path"] == "/api/subscriptions" and r["method"] == "DELETE" and r["status"] == 202 for r in records)
        coverage["scannerRegistration"] = any(r["path"] == "/api/subscriptions" and r["method"] == "POST"
                                              and r["status"] == 201 and r.get("phase") == "zap-active" for r in records)
    (out / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
    lines = ["# OWASP ZAP " + target, "", f"Status: **{status}**", f"Requests: {len(records)}; alerts: {len(alerts)}; mode: {mode}."]
    if error:
        lines.append(f"Error: {error}.")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(a['ruleId'])}</td><td>{html.escape(a['severity'])}</td><td>{html.escape(a['path'])}</td><td>{'yes' if a['accepted'] else 'no'}</td></tr>" for a in alerts)
    page = "<!doctype html><html lang='en'><meta charset='utf-8'><title>OWASP ZAP DAST</title><h1>" + html.escape(target) + "</h1><p>" + html.escape(status) + "</p><table><tr><th>Rule</th><th>Severity</th><th>Path</th><th>Accepted</th></tr>" + rows + "</table></html>\n"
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


def passive(target: str, out: pathlib.Path, sha: str, strict: bool) -> int:
    start = time.monotonic()
    records: list[dict] = []
    alerts: list[dict] = []
    name = "dast-zap-" + secrets.token_hex(5)
    network = "dast-public-" + secrets.token_hex(5)
    status, error, version = "ERROR", "", "unavailable"
    try:
        origin = FRONTEND_ORIGIN if target == "frontend" else backend_origin()
        inventory = frontend_inventory() if target == "frontend" else backend_inventory()
        with DockerWork("portfolio-zap-", [name], network) as work:
            (work / "plan.yaml").write_text(plan_text(origin, False), encoding="utf-8")
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_history.py"), work / "zap_history.py")
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_control.py"), work / "zap_control.py")
            run(["docker", "network", "create", "--driver", "bridge", network], timeout=30)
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
            run(["docker", "exec", name, "python3", "/zap/wrk/zap_control.py", "rootcert"], timeout=15)
            certificate = work / "zap-root-ca.pem"
            if not certificate.is_file():
                raise DastError("ZAP root certificate was not exported")
            probe = run(["docker", "run", "--rm", "--network", network, *zap_user_args(),
                         "--env", "SSL_CERT_FILE=/zap/rootcert.pem",
                         "--mount", f"type=bind,source={ROOT},target=/work,readonly",
                         "--mount", f"type=bind,source={certificate},target=/zap/rootcert.pem,readonly", ZAP,
                         "python3", "/work/scripts/security/public_probe.py", target], timeout=330, check=False)
            try:
                probe_data = json.loads(probe.stdout)
                records = probe_data["records"]
            except (ValueError, KeyError) as exc:
                raise DastError("Public probe did not produce valid coverage metadata") from exc
            if probe.returncode or not probe_data.get("complete") or len(records) != len(inventory):
                raise DastError("Public probe did not complete the bounded inventory")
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
            history = run(["docker", "exec", name, "python3", "/zap/wrk/zap_history.py", origin, target], timeout=45)
            observed_data = json.loads(history.stdout)
            version = observed_data["zapVersion"]
            observed = observed_data["requests"]
            verify_history(records, observed)
            alerts = parse_alerts(work / "raw-report.json", target)
            status, alerts = evaluate(alerts, strict)
    except (DastError, OSError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        error = str(exc)
    write_report(out, target, status, records, alerts, sha, "passive", time.monotonic() - start, error, version, strict)
    return 0 if status == "PASS" or (status == "ALERTS" and not strict) else 1


def active(out: pathlib.Path, sha: str, strict: bool) -> int:
    start = time.monotonic()
    records: list[dict] = []
    alerts: list[dict] = []
    status, error, version = "ERROR", "", "unavailable"
    blocked_external_attempts = 0
    network = "dast-net-" + secrets.token_hex(5)
    suffix = secrets.token_hex(5)
    stack_name, functions_name, zap_name = ("dast-stack-" + suffix, "dast-functions-" + suffix,
                                            "dast-zap-active-" + suffix)
    containers = [stack_name, functions_name, zap_name]
    try:
        with DockerWork("portfolio-zap-active-", containers, network) as work:
            publish = work / "publish"
            source = ROOT / "backend/notifications-functions/tests/Notifications.DastHost/Notifications.DastHost.csproj"
            run(["dotnet", "restore", str(source), "--locked-mode", "-v:q"], timeout=180)
            run(["dotnet", "publish", str(source), "-c", "Release", "--no-restore", "-o", str(publish), "-v:q"], timeout=360)
            if not (publish / "Notifications.DastHost.dll").is_file():
                raise DastError("Functions test host publish missing")
            run(["docker", "network", "create", "--internal", "--driver", "bridge", network], timeout=30)
            if run(["docker", "network", "inspect", network, "--format", "{{.Internal}}"], timeout=30).stdout.strip() != "true":
                raise DastError("Docker network is not internal")
            run(["docker", "run", "-d", "--name", stack_name, "--network", network, "--network-alias", "dast-stack",
                 AZURITE, "azurite", "--silent", "--location", "/data", "--blobHost", "0.0.0.0", "--queueHost", "0.0.0.0", "--tableHost", "0.0.0.0"], timeout=60)
            envs = {
                "AzureWebJobsStorage": "UseDevelopmentStorage=true",
                "FUNCTIONS_WORKER_RUNTIME": "dotnet-isolated",
                "AzureWebJobs.ProcessWebPushCampaign.Disabled": "true",
                "AzureWebJobs.register-subscription.Disabled": "false",
                "AzureWebJobs.revoke-subscription.Disabled": "false",
                "Notifications__DeploymentEnvironment": "dast-local",
                "Notifications__ServiceName": "notifications-dast",
                "Notifications__CosmosEndpoint": "https://localhost:8081",
                "Notifications__CosmosDatabaseName": "dast",
                "Notifications__CosmosContainerName": "subscriptions",
                "Notifications__SubscriptionRecoveryEpoch": "dast-synthetic",
                "Notifications__KeyVaultUri": "https://localhost.invalid/",
                "Notifications__VapidSubject": FRONTEND_ORIGIN + "/",
                "Notifications__VapidPublicKeySecretName": "dast-public",
                "Notifications__VapidPrivateKeySecretName": "dast-private",
                "Notifications__PublicLaunchEnabled": "true",
                "Notifications__AllowedOriginsJson": json.dumps([FRONTEND_ORIGIN]),
                "Notifications__MaximumRequestBodyBytes": "8192",
                "Notifications__MaximumConcurrentRequestsPerInstance": "2",
                "Notifications__ManualTestEnabled": "false",
            }
            command = ["docker", "run", "-d", "--name", functions_name, "--network", "container:" + stack_name,
                       "--mount", f"type=bind,source={publish},target=/home/site/wwwroot,readonly"]
            for key, value in envs.items():
                command.extend(["--env", f"{key}={value}"])
            command.append(FUNCTIONS)
            run(command, timeout=60)
            # No host ports, public interface or Docker socket may be exposed.
            stack_networks = json.loads(run(["docker", "inspect", stack_name, "--format", "{{json .NetworkSettings.Networks}}"], timeout=30).stdout)
            stack_id = run(["docker", "inspect", stack_name, "--format", "{{.Id}}"], timeout=30).stdout.strip()
            function_mode = run(["docker", "inspect", functions_name, "--format", "{{.HostConfig.NetworkMode}}"], timeout=30).stdout.strip()
            if set(stack_networks) != {network} or function_mode not in {f"container:{stack_name}", f"container:{stack_id}"}:
                raise DastError("Ephemeral containers are not on the isolated network")
            for container in (stack_name, functions_name):
                ports = json.loads(run(["docker", "inspect", container, "--format", "{{json .NetworkSettings.Ports}}"], timeout=30).stdout)
                if any(bindings for bindings in (ports or {}).values()):
                    raise DastError("Ephemeral container publishes a host port")
            probe_script = ROOT / "scripts/security/active_probe.py"
            probe_mount = f"type=bind,source={probe_script.parent},target=/zap/wrk,readonly"
            for _ in range(60):
                result = run(["docker", "run", "--rm", "--network", network, *zap_user_args(), "--mount", probe_mount,
                              ZAP, "python3", "/zap/wrk/active_probe.py"], timeout=35, check=False)
                if result.returncode == 0:
                    probe = json.loads(result.stdout)
                    if not probe.get("egressBlocked") or not probe.get("businessHandlersReached"):
                        raise DastError("Isolation or business-route preflight incomplete")
                    records = probe["requests"]
                    break
                time.sleep(2)
            else:
                raise DastError("Ephemeral Functions host did not pass isolated business-route preflight")
            (work / "plan.yaml").write_text(plan_text("http://dast-stack", True), encoding="utf-8")
            shutil.copyfile(pathlib.Path(__file__).with_name("zap_history.py"), work / "zap_history.py")
            run(["docker", "run", "-d", "--name", zap_name, "--network", network, *zap_user_args(),
                 "--mount", f"type=bind,source={work},target=/zap/wrk", ZAP,
                 "/zap/zap.sh", "-dir", "/zap/wrk/.zap-home", "-daemon", "-silent", "-host", "0.0.0.0", "-port", "8080",
                 "-config", "api.key=dast-local-only", "-config", "api.addrs.addr.name=.*",
                 "-config", "api.addrs.addr.regex=true", "-autorun", "/zap/wrk/plan.yaml"], timeout=90)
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
            history = run(["docker", "exec", zap_name, "python3", "/zap/wrk/zap_history.py", "http://dast-stack:80", "active"], timeout=60, check=False)
            if history.returncode:
                reason = history.stderr.strip().splitlines()[-1][:160] if history.stderr.strip() else "unknown"
                raise DastError("ZAP active history inspection failed: " + reason)
            observed_data = json.loads(history.stdout)
            version = observed_data["zapVersion"]
            blocked_external_attempts = observed_data["blockedExternalAttempts"]
            observed = [item for item in observed_data["requests"] if item["status"] > 0]
            verify_active_history(observed)
            records.extend({**item, "phase": "zap-active"} for item in observed)
            alerts = parse_alerts(work / "raw-report.json", "active")
            if not (work / "raw-report.html").is_file():
                raise DastError("ZAP HTML report missing")
            status, alerts = evaluate(alerts, strict)
    except (DastError, OSError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        error = str(exc)
    write_report(out, "active", status, records, alerts, sha, "active-isolated", time.monotonic() - start, error, version, strict, blocked_external_attempts)
    return 0 if status == "PASS" or (status == "ALERTS" and not strict) else 1


def consolidate(root: pathlib.Path, selected: list[str], sha: str, strict: bool = False) -> int:
    root = checked_artifact_dir(root)
    statuses = {}
    for target in ("frontend", "backend", "active"):
        file = root / f"dast-{target}" / "manifest.json"
        if target not in selected:
            statuses[target] = "SKIPPED"
        elif not file.is_file():
            statuses[target] = "ERROR"
        else:
            try:
                manifest = json.loads(file.read_text(encoding="utf-8"))
                evidence = file.parent
                required = ("requests.json", "coverage.json", "alerts.json", "report.html", "summary.md")
                coverage = json.loads((evidence / "coverage.json").read_text(encoding="utf-8"))
                valid = (manifest["sha"] == sha and manifest["target"] == target
                         and manifest["status"] in {"PASS", "ALERTS", "ERROR"}
                         and all((evidence / name).is_file() for name in required)
                         and coverage["target"] == target
                         and coverage["complete"] == (manifest["status"] != "ERROR"))
                statuses[target] = manifest["status"] if valid else "ERROR"
            except (OSError, ValueError, KeyError):
                statuses[target] = "ERROR"
    output = {"sha": sha, "targets": statuses, "status": "ERROR" if "ERROR" in statuses.values() else ("ALERTS" if "ALERTS" in statuses.values() else "PASS")}
    root.mkdir(parents=True, exist_ok=True)
    (root / "consolidated.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    summary = "# OWASP ZAP DAST\n\n" + "\n".join(f"- {target}: **{status}**" for target, status in statuses.items()) + "\n"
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
        return passive(args.target, args.out, args.sha, args.strict)
    if args.command == "active":
        return active(args.out, args.sha, args.strict)
    return consolidate(args.root, args.selected, args.sha, args.strict)


if __name__ == "__main__":
    sys.exit(main())
