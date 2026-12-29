#!/usr/bin/env python3
"""Inspect ZAP history in memory and emit only method, path and status."""

import json
import re
import sys
import urllib.parse
import urllib.request

KEY = "dast-local-only"


def api(path):
    url = f"http://127.0.0.1:8080/JSON/{path}"
    if "?" not in path:
        url += "/"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(url, headers={"X-ZAP-API-Key": KEY}), timeout=10) as response:
        return json.load(response)


def main(origin, mode, direct_origin=None):
    expected = urllib.parse.urlsplit(origin)
    direct = urllib.parse.urlsplit(direct_origin) if direct_origin else None
    if direct and (mode != "backend" or direct.scheme != "https" or direct_origin == origin):
        raise RuntimeError("Invalid history destination roles")
    def origin_key(parsed):
        return (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    output = []
    blocked_external_attempts = 0
    for start in range(0, 20000, 500):
        messages = api(f"core/view/messages/?start={start}&count=500")["messages"]
        for message in messages:
            header = message.get("requestHeader", "")
            line = header.splitlines()[0] if header else ""
            match = re.match(r"^([A-Z]+)\s+(\S+)\s+HTTP/", line)
            if not match:
                raise RuntimeError("Unparseable ZAP request history")
            method, target = match.groups()
            url = urllib.parse.urlsplit(target)
            if not url.netloc:
                host = re.search(r"(?im)^Host:\s*([^\s]+)", header)
                if not host:
                    raise RuntimeError("ZAP request host missing")
                url = urllib.parse.urlsplit(f"{expected.scheme}://{host.group(1)}{target}")
            status_line = message.get("responseHeader", "").splitlines()
            status = int(status_line[0].split()[1]) if status_line and len(status_line[0].split()) > 1 else 0
            role = ("gateway" if direct and origin_key(url) == origin_key(expected) else
                    "origin" if direct and origin_key(url) == origin_key(direct) else None)
            if origin_key(url) != origin_key(expected) and role != "origin":
                if mode == "active" and status == 0:
                    # ZAP records unresponded off-target probes while its internal
                    # network prevents their packets from reaching public services.
                    blocked_external_attempts += 1
                    continue
                raise RuntimeError(f"Out-of-scope origin in ZAP history (response status {status})")
            if mode == "frontend" and (method not in {"GET", "HEAD"} or url.query or url.fragment):
                raise RuntimeError("Forbidden frontend method or URL in ZAP history")
            backend_paths = {"/api/web-push/config"} if role == "gateway" else {"/api/health", "/api/web-push/config"}
            if mode == "backend" and (method not in {"GET", "OPTIONS"} or url.query or url.fragment or
                                      (status > 0 and url.path not in backend_paths)):
                raise RuntimeError("Forbidden backend method or path in ZAP history")
            path = url.path
            if mode == "active":
                if status > 0 and path.startswith("/api/web-push/test"):
                    raise RuntimeError("Active scanner touched the administrative test route")
                path = next((route for route in ("/api/health", "/api/web-push/config", "/api/subscriptions")
                             if path == route or path.startswith(route + "/")), "/scanner-probe")
            entry = {"method": method, "path": path, "status": status,
                     **({"destinationRole": role} if role else {})}
            if mode == "frontend" and status == 0:
                # Core API exposes the HistoryReference type. Only TYPE_TEMPORARY
                # (0) is a synthetic site-tree placeholder, not a proxied failure.
                entry["siteTreePlaceholder"] = str(message.get("type")) == "0"
            output.append(entry)
        if len(messages) < 500:
            break
    else:
        raise RuntimeError("ZAP history exceeds inspection limit")
    if not output:
        raise RuntimeError("ZAP history empty")
    print(json.dumps({"zapVersion": api("core/view/version")["version"], "requests": output,
                      "blockedExternalAttempts": blocked_external_attempts}))


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    except Exception:
        print("ZAP history inspection failed", file=sys.stderr)
        sys.exit(1)
