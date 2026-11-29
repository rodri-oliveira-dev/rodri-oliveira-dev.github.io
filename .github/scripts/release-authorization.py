#!/usr/bin/env python3
"""Create sanitized release summaries and verify the centralized Environment gate."""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path


ENVIRONMENT = "release-dev"
SHA = re.compile(r"[0-9a-f]{40}")
RUN_ID = re.compile(r"[1-9][0-9]*")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing required configuration: {name}")
    return value


def api(path: str) -> object:
    token = required("GH_TOKEN")
    request = urllib.request.Request(
        f"https://api.github.com/{path.lstrip('/')}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "portfolio-release-authorization",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def safe_text(value: str, label: str, limit: int = 500) -> str:
    if not value or len(value) > limit or any(ord(char) < 32 and char not in "\t" for char in value):
        raise ValueError(f"Invalid {label}")
    return value.replace("|", "\\|").replace("`", "'")


def append_summary(lines: list[str]) -> None:
    summary = Path(required("GITHUB_STEP_SUMMARY"))
    with summary.open("a", encoding="utf-8") as output:
        output.write("\n".join(lines) + "\n")


def summarize(revision: str) -> None:
    if not SHA.fullmatch(revision):
        raise ValueError("Invalid release revision")
    scope = safe_text(required("AUTHORIZATION_SCOPE"), "authorization scope", 120)
    operations = [safe_text(item.strip(), "operation", 160) for item in required("AUTHORIZATION_OPERATIONS").split(";") if item.strip()]
    risks = [safe_text(item.strip(), "risk", 240) for item in required("AUTHORIZATION_RISKS").split(";") if item.strip()]
    if not operations or not risks:
        raise ValueError("Authorization summary requires operations and risks")
    append_summary([
        "## Resumo para autorização humana",
        "",
        f"- **Revisão imutável:** `{revision}`",
        f"- **Execução / tentativa:** `{required('GITHUB_RUN_ID')}` / `{required('GITHUB_RUN_ATTEMPT')}`",
        f"- **Escopo:** {scope}",
        "- **Operações pretendidas:** " + "; ".join(operations),
        "- **Riscos e controles:** " + "; ".join(risks),
        f"- **Gate humano:** Environment `{ENVIRONMENT}`; rejeição, cancelamento ou falha bloqueiam dependentes.",
        "- **Credenciais no gate:** nenhuma credencial Azure, secret de workload ou permissão OIDC.",
    ])


def verify(revision: str) -> int:
    repository = required("GITHUB_REPOSITORY")
    run_id = required("GITHUB_RUN_ID")
    workflow_revision = required("GITHUB_SHA")
    if not REPOSITORY.fullmatch(repository) or not SHA.fullmatch(revision) or not SHA.fullmatch(workflow_revision) or not RUN_ID.fullmatch(run_id):
        raise ValueError("Invalid authorization context")
    query = urllib.parse.urlencode({"environment": ENVIRONMENT, "sha": workflow_revision, "per_page": "100"})
    deployments = api(f"repos/{repository}/deployments?{query}")
    if not isinstance(deployments, list):
        raise RuntimeError("Invalid deployment response")
    expected_log = f"https://github.com/{repository}/actions/runs/{run_id}/job/"
    matching = []
    for deployment in deployments:
        app = deployment.get("performed_via_github_app") or {}
        if not (
            deployment.get("environment") == ENVIRONMENT
            and deployment.get("sha") == workflow_revision
            and deployment.get("ref") == "main"
            and deployment.get("task") == "deploy"
            and app.get("slug") == "github-actions"
            and isinstance(deployment.get("id"), int)
        ):
            continue
        statuses = api(f"repos/{repository}/deployments/{deployment['id']}/statuses?per_page=100")
        if not isinstance(statuses, list):
            continue
        if any(status.get("state") == "success" and str(status.get("log_url", "")).startswith(expected_log) for status in statuses):
            matching.append(deployment["id"])
    if len(matching) != 1:
        raise RuntimeError("Centralized release authorization is missing or ambiguous")
    append_summary([
        "### Autorização centralizada verificada",
        "",
        f"- Environment: `{ENVIRONMENT}`",
        f"- Revisão da execução: `{workflow_revision}`",
        f"- Revisão operacional autorizada: `{revision}`",
        f"- Execução: `{run_id}`",
        "- Evidência: deployment do GitHub Actions concluído com sucesso para esta execução e revisão.",
    ])
    return matching[0]


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("summarize", "verify"):
        child = subparsers.add_parser(command)
        child.add_argument("--revision", required=True)
    args = parser.parse_args()
    if args.command == "summarize":
        summarize(args.revision)
    else:
        verify(args.revision)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
