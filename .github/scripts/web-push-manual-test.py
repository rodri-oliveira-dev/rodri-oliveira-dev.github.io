#!/usr/bin/env python3
"""Fail-closed client for the protected manual Web Push diagnostic endpoint."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from site_domain import load_domain_config


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing required configuration: {name}")
    return value


def validate_public_inputs() -> None:
    if required("GITHUB_REF") != "refs/heads/main":
        raise ValueError("Manual Web Push tests are restricted to main.")
    if required("CONFIRMATION") != "SEND-TEST-PUSH":
        raise ValueError("Confirmation must be exactly SEND-TEST-PUSH.")
    title, body, target = required("TITLE"), required("BODY"), required("TARGET_URL")
    if not 1 <= len(title) <= 80 or not 1 <= len(body) <= 160:
        raise ValueError("Title or body exceeds the contract limit.")
    parsed = urllib.parse.urlsplit(target)
    domain = load_domain_config()
    allowed_origins = {domain["canonicalOrigin"], domain["legacyOrigin"]}
    allowed_path = parsed.path == "/" or re.fullmatch(r"/case-studies/[a-z0-9]+(?:-[a-z0-9]+)*/", parsed.path)
    if (len(target) > 512 or parsed.scheme != "https" or
            f"{parsed.scheme}://{parsed.netloc}" not in allowed_origins or
            parsed.query or parsed.fragment or not allowed_path):
        raise ValueError("URL is outside the published-site allowlist.")


def validate() -> None:
    validate_public_inputs()
    for switch in ("WEB_PUSH_REAL_PROCESSING_ENABLED", "WEB_PUSH_SENDER_ENABLED", "WEB_PUSH_MANUAL_TEST_ENABLED"):
        if required(switch).lower() != "true":
            raise ValueError(f"Protected switch {switch} is not enabled.")
    subscription_id = required("WEB_PUSH_TEST_SUBSCRIPTION_ID")
    if len(subscription_id) != 47 or not subscription_id.startswith("sub_") or not all(c.isalnum() or c in "-_" for c in subscription_id[4:]):
        raise ValueError("The protected test subscription ID is invalid.")
    endpoint = urllib.parse.urlparse(required("WEB_PUSH_MANUAL_TEST_API_URL"))
    if endpoint.scheme != "https" or not endpoint.hostname or not endpoint.hostname.endswith(".azurewebsites.net") or endpoint.path not in ("", "/"):
        raise ValueError("The administrative API URL is invalid.")
    audience = required("WEB_PUSH_MANUAL_TEST_AUDIENCE")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", audience):
        raise ValueError("The administrative token audience is invalid.")
    resource = required("WEB_PUSH_MANUAL_TEST_RESOURCE")
    if not re.fullmatch(r"api://[0-9a-fA-F-]{36}/portfolio-web-push-manual-test-dev", resource):
        raise ValueError("The administrative token resource is invalid.")


def token() -> str:
    completed = subprocess.run(
        ["az", "account", "get-access-token", "--resource", required("WEB_PUSH_MANUAL_TEST_RESOURCE"), "--output", "json"],
        check=True, capture_output=True, text=True,
    )
    return json.loads(completed.stdout)["accessToken"]


def request_json(method: str, url: str, bearer: str, payload: dict[str, str] | None = None) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = {"Authorization": f"Bearer {bearer}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
        headers["X-Idempotency-Key"] = f"gh-{required('GITHUB_RUN_ID')}-{required('GITHUB_RUN_ATTEMPT')}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def append_summary(lines: list[str]) -> None:
    with open(required("GITHUB_STEP_SUMMARY"), "a", encoding="utf-8") as summary:
        summary.write("\n".join(lines) + "\n")


def record_evidence(correlation_id: str | None, observed_status: str) -> None:
    """Persist only the opaque correlation and bounded status for run-scoped audit."""
    allowed = {"Accepted", "Enqueued", "Processing", "TransportStarted", "ProviderAccepted",
               "PermanentFailure", "OutcomeUnknown", "ObservationUnavailable", "ObservationIncomplete",
               "WindowUnavailable", "RequestRejected", "RequestUncertain"}
    if observed_status not in allowed or (correlation_id is not None and
            not re.fullmatch(r"corr_[A-Za-z0-9_-]{1,64}", correlation_id)):
        raise ValueError("Administrative evidence has an invalid status or correlation")
    sha = required("GITHUB_SHA")
    run, attempt = required("GITHUB_RUN_ID"), required("GITHUB_RUN_ATTEMPT")
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or not re.fullmatch(r"[1-9][0-9]*", run) or not re.fullmatch(r"[1-9][0-9]*", attempt):
        raise ValueError("Administrative evidence context is invalid")
    evidence = {"schemaVersion": 1, "sha": sha, "run": run, "attempt": attempt,
                "correlationId": correlation_id, "observedStatus": observed_status,
                "observedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "visualDelivery": "not-verified-by-automation"}
    destination = Path(required("WEB_PUSH_EVIDENCE_PATH"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(evidence, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def send() -> None:
    validate()
    required("WEB_PUSH_EVIDENCE_PATH")
    started = time.monotonic()
    bearer = token()
    base = required("WEB_PUSH_MANUAL_TEST_API_URL").rstrip("/")
    window_status, window = request_json("GET", f"{base}/api/web-push/test/window/status", bearer)
    if window_status == 200 and window.get("enabled") is False:
        record_evidence(None, "WindowUnavailable")
        raise RuntimeError("Administrative diagnostic window is closed. Request an approved open operation before sending.")
    if window_status != 200 or window.get("enabled") is not True:
        record_evidence(None, "WindowUnavailable")
        raise RuntimeError(f"Unable to verify administrative diagnostic window (HTTP {window_status}); check API authorization and deployment.")
    status, response = request_json("POST", f"{base}/api/web-push/test", bearer, {
        "title": required("TITLE"), "body": required("BODY"), "url": required("TARGET_URL"),
        "subscriptionId": required("WEB_PUSH_TEST_SUBSCRIPTION_ID"),
    })
    correlation_id = response.get("correlationId", "")
    if status != 202 or not re.fullmatch(r"corr_[A-Za-z0-9_-]{1,64}", correlation_id):
        uncertain = status == 202 or 500 <= status <= 599
        record_evidence(None, "RequestUncertain" if uncertain else "RequestRejected")
        append_summary([
            "## Web Push - Manual Test",
            "- Autenticação OIDC: concluída; autorização da API: solicitação rejeitada",
            f"- Aceitação: {'resultado incerto; não repetir sem verificar o dispositivo' if uncertain else 'rejeitada'}",
            f"- HTTP: `{status}`",
            "- Entrega visual no dispositivo: **não comprovada pela automação**",
        ])
        category = "uncertain" if uncertain else "rejected"
        raise RuntimeError(f"Administrative request {category} (HTTP {status}).")

    final_status = response.get("status", "Accepted")
    record_evidence(correlation_id, "Accepted")
    append_summary([
        "## Web Push - Manual Test",
        f"- Correlação: `{correlation_id}`",
        "- Autenticação/autorização: aprovada",
        "- Contrato e destinatário: validados pelo backend",
        "- Aceitação: solicitação aceita",
    ])
    for delay in (2, 3, 5, 8, 13, 21):
        time.sleep(delay)
        try:
            poll_status, snapshot = request_json("GET", f"{base}/api/web-push/test/{urllib.parse.quote(correlation_id)}", bearer)
        except (TimeoutError, urllib.error.URLError):
            record_evidence(correlation_id, "ObservationUnavailable")
            duration = round(time.monotonic() - started, 1)
            append_summary([
                "### Observação do processamento",
                "- Estado observado: **resultado incerto; polling indisponível**",
                f"- Duração: `{duration}s`",
                "- Não repita o POST; use a correlação acima e verifique o dispositivo.",
                "- Entrega visual no dispositivo: **não comprovada pela automação**",
            ])
            raise RuntimeError("Manual test was accepted, but status observation failed.") from None
        if poll_status == 200:
            final_status = snapshot.get("status", final_status)
            if final_status in {"ProviderAccepted", "PermanentFailure", "OutcomeUnknown"}:
                break
        else:
            record_evidence(correlation_id, "ObservationUnavailable")
            append_summary([
                "### Observação do processamento",
                f"- Estado observado: **resultado incerto; consulta retornou HTTP {poll_status}**",
                "- Não repita o POST; use a correlação acima e verifique o dispositivo.",
                "- Entrega visual no dispositivo: **não comprovada pela automação**",
            ])
            raise RuntimeError("Manual test was accepted, but status observation was rejected.")
    duration = round(time.monotonic() - started, 1)
    labels = {
        "Accepted": "solicitação aceita", "Enqueued": "mensagem enfileirada", "Processing": "processamento iniciado", "TransportStarted": "processamento iniciado",
        "ProviderAccepted": "notificação aceita pelo provedor", "PermanentFailure": "falha permanente", "OutcomeUnknown": "resultado incerto",
    }
    append_summary([
        "### Observação do processamento", f"- Estado observado: **{labels.get(final_status, 'estado desconhecido')}**",
        f"- Duração: `{duration}s`", "- Entrega visual no dispositivo: **não comprovada pela automação**",
    ])
    if final_status not in {"ProviderAccepted", "PermanentFailure", "OutcomeUnknown"}:
        record_evidence(correlation_id, "ObservationIncomplete")
        raise RuntimeError("Manual test did not reach a terminal observed status.")
    record_evidence(correlation_id, final_status)
    if final_status in {"PermanentFailure", "OutcomeUnknown"}:
        raise RuntimeError(f"Manual test ended as {final_status}.")


if __name__ == "__main__":
    try:
        {"preflight": validate_public_inputs, "validate": validate, "send": send}[sys.argv[1]]()
    except (KeyError, IndexError):
        raise SystemExit("Usage: web-push-manual-test.py preflight|validate|send")
