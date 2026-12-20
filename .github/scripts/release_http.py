"""Read-only HTTP probes with bounded retries and sanitized diagnostics."""

import errno
import http.client
import json
import random
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from contextlib import suppress
from concurrent.futures import Future

USER_AGENT = "RodriOliveira-ReleaseVerifier/1.0"
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}
TRANSIENT_ERRNO = {errno.ECONNRESET, errno.ECONNREFUSED, errno.ECONNABORTED,
                   errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EPIPE}
CF_RAY = r"[0-9a-fA-F]{16,32}-[A-Z]{3}"
GIT_SHA = re.compile(r"[0-9a-f]{40}")


def tag_commit(target, fetch_tag):
    """Resolve an immutable Git object chain with a fixed request budget."""
    for _ in range(8):
        sha = target.get("sha", "")
        if not GIT_SHA.fullmatch(sha):
            return None
        if target.get("type") == "commit":
            return sha
        if target.get("type") != "tag":
            return None
        target = fetch_tag(sha).get("object", {})
    sha = target.get("sha", "")
    return sha if target.get("type") == "commit" and GIT_SHA.fullmatch(sha) else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ProbeError(RuntimeError):
    def __init__(self, reason, *, status=None, headers=None, cf_code=None, transient=False):
        self.transient = transient
        super().__init__(f"{reason}; {response_details(status, headers, cf_code)}" if status is not None else reason)


def single_matching_header(headers, name, pattern):
    values = headers.get_all(name, []) if headers is not None else []
    return values[0] if len(values) == 1 and re.fullmatch(pattern, values[0]) else None


def response_details(status, headers, cf_code=None):
    details = [f"HTTP {status:d}"]
    ray = single_matching_header(headers, "CF-Ray", CF_RAY)
    if cf_code:
        details.append(f"Cloudflare error {cf_code}")
    if ray:
        details.append(f"CF-Ray={ray}")
    return "; ".join(details)


def cloudflare_error(response):
    headers = response.headers
    code = single_matching_header(headers, "CF-Error-Type", r"(?:1[0-9]{3}|[45][0-9]{2})")
    if code or not single_matching_header(headers, "CF-Ray", CF_RAY):
        return code
    # Older edge errors can identify themselves in a short JSON, HTML or plain-text response.
    with suppress(OSError, http.client.HTTPException, ValueError):
        body = response.read(4096)
        if headers.get_content_type() in {"application/json", "application/problem+json"}:
            data = json.loads(body)
            if isinstance(data, dict) and data.get("cloudflare_error") is True:
                value = data.get("error_code")
                if type(value) is int and (1000 <= value <= 1999 or 400 <= value <= 599):
                    return str(value)
        else:
            match = re.search(rb"(?:\berror(?: code)?\s*:?|\bclass=[\"']cf-error-code[\"']>)\s*(1[0-9]{3})\b",
                              body, re.IGNORECASE)
            if match:
                return match[1].decode("ascii")
    return None


def http_failure(response, status):
    redirected = 300 <= status < 400
    return ProbeError("Redirecionamento inesperado" if redirected else "Resposta HTTP inesperada",
                      status=status, headers=response.headers,
                      cf_code=None if redirected or status < 400 else cloudflare_error(response),
                      transient=status in TRANSIENT_STATUS)


def transport_failure(error, status, headers):
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(reason, TimeoutError):
        category, transient = "Timeout", True
    elif isinstance(reason, socket.gaierror):
        category, transient = "Falha de DNS", reason.errno == socket.EAI_AGAIN
    elif isinstance(reason, ssl.SSLError):
        category, transient = "Falha de TLS", False
    else:
        category = "Falha de transporte ou protocolo HTTP"
        transient = (isinstance(reason, (http.client.RemoteDisconnected, http.client.IncompleteRead))
                     or getattr(reason, "errno", None) in TRANSIENT_ERRNO)
    return ProbeError(category, status=status, headers=headers, transient=transient)


def probe(url, inspect, *, headers=None, timeout=8, attempts=3, follow_redirects=False,
          total_timeout=None, artifact=None, jitter=0):
    if total_timeout is None:
        return _probe(url, inspect, headers, timeout, attempts, follow_redirects, None, artifact, jitter)
    deadline = time.monotonic() + total_timeout
    result = Future()

    def read():
        try:
            result.set_result(_probe(url, inspect, headers, timeout, attempts, follow_redirects, deadline, artifact, jitter))
        except Exception as error:
            result.set_exception(error)

    # The socket timeout alone does not bound DNS or a slow stream of bytes.
    # Limit the caller's wait even if a read is still in progress.
    threading.Thread(target=read, daemon=True).start()
    try:
        return result.result(timeout=max(0, deadline - time.monotonic()))
    except TimeoutError:
        raise ProbeError("Orçamento de tempo da leitura pública esgotado") from None


def _probe(url, inspect, headers, timeout, attempts, follow_redirects, deadline, artifact, jitter):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    opener = urllib.request.urlopen if follow_redirects else urllib.request.build_opener(NoRedirect()).open
    for attempt in range(1, attempts + 1):
        remaining = timeout if deadline is None else min(timeout, deadline - time.monotonic())
        if remaining <= 0:
            raise ProbeError("Orçamento de tempo da leitura pública esgotado")
        status = response_headers = None
        try:
            with opener(request, timeout=remaining) as response:
                status, response_headers = response.status, response.headers
                if status != 200:
                    raise http_failure(response, status)
                if not follow_redirects and response.geturl() != url:
                    raise ProbeError("Redirecionamento inesperado", status=status, headers=response_headers)
                return inspect(response)
        except urllib.error.HTTPError as error:
            try:
                failure = http_failure(error, error.code)
            finally:
                with suppress(OSError, http.client.HTTPException):
                    error.close()
        except ProbeError as error:
            failure = error
        except (OSError, http.client.HTTPException) as error:
            failure = transport_failure(error, status, response_headers)
        delay = 2 ** (attempt - 1) + (random.uniform(0, jitter) if jitter else 0)
        if not failure.transient or attempt == attempts or (
                deadline is not None and time.monotonic() + delay >= deadline):
            raise failure from None
        label = f"Artefato público {artifact}" if artifact else "Probe HTTP"
        print(f"{label}, leitura elegível a retry, tentativa {attempt}/{attempts}: {failure}", flush=True)
        time.sleep(delay)


def github_json(path):
    """GitHub evidence reads only, without forwarding credentials across redirects."""
    import os

    return probe(f"https://api.github.com/{path.lstrip('/')}", json.load, timeout=10,
                 headers={"Accept": "application/vnd.github+json",
                          "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                          "X-GitHub-Api-Version": "2022-11-28"})
