#!/usr/bin/env python3
"""Create sanitized release summaries and verify the centralized Environment gate."""

from __future__ import annotations

import argparse
import os
import re
import urllib.parse
from pathlib import Path

from release_http import github_json

ENVIRONMENT = "release-dev"
SHA = re.compile(r"[0-9a-f]{40}")
RUN_ID = re.compile(r"[1-9][0-9]*")
JOB_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
APPROVAL_JOBS = {
    "deploy-pages.yml": "Authorize release",
    "deploy-site.yml": "Authorize site-only release",
    "deploy-editorial.yml": "Authorize editorial release",
    "recover-indexnow.yml": "Authorize IndexNow recovery",
    "recover-release.yml": "Authorize release metadata recovery",
    "reconcile-web-push.yml": "Authorize Web Push recovery",
    "terraform-diagnostics.yml": "Authorize diagnostic settings Apply",
    "web-push-diagnostic-window.yml": "Authorize diagnostic window operation",
    "web-push-manual-test.yml": "Authorize manual Web Push test",
}
RECOVERY_WORKFLOWS = {"recover-indexnow.yml", "recover-release.yml", "reconcile-web-push.yml"}
PUBLICATION_WORKFLOWS = {"deploy-pages.yml", "deploy-site.yml", "deploy-editorial.yml"}


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing required configuration: {name}")
    return value


def api(path: str) -> object:
    return github_json(path)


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
        f"- **Repositório / workflow:** `{required('GITHUB_REPOSITORY')}` / `{required('GITHUB_WORKFLOW')}`",
        f"- **Modo Web Push:** `{os.environ.get('WEB_PUSH_MODE', 'não aplicável')}`",
        f"- **Modo IndexNow:** `{os.environ.get('INDEXNOW_MODE', 'submit')}`",
        f"- **Inscrições públicas desejadas:** `{os.environ.get('WEB_PUSH_PUBLIC_ENABLED', 'não aplicável')}`",
        f"- **Edições do livro habilitadas na Function:** `{os.environ.get('WEB_PUSH_BOOK_APP_ENABLED', 'não aplicável')}`",
        f"- **Destinos autorais desejados na Function:** `{os.environ.get('WEB_PUSH_AUTHORIAL_APP_ENABLED', 'não aplicável')}`",
        f"- **Rollback do backend:** run `{os.environ.get('ROLLBACK_RUN_ID', 'não aplicável')}`, SHA `{os.environ.get('ROLLBACK_SHA', 'não aplicável')}`",
        f"- **Falhas protegidas reconciliadas:** digest `{os.environ.get('ROLLBACK_RECOVERY_DIGEST', 'não aplicável')}`",
        f"- **Escopo:** {scope}",
        "- **Operações pretendidas:** " + "; ".join(operations),
        "- **Riscos e controles:** " + "; ".join(risks),
        f"- **Gate humano:** Environment `{ENVIRONMENT}`; rejeição, cancelamento ou falha bloqueiam dependentes.",
        "- **Credenciais no gate:** nenhuma credencial Azure, secret de workload ou permissão OIDC.",
    ])


def verify(revision: str) -> int:
    repository = required("GITHUB_REPOSITORY")
    run_id = required("GITHUB_RUN_ID")
    attempt = required("GITHUB_RUN_ATTEMPT")
    workflow_revision = required("GITHUB_SHA")
    if not REPOSITORY.fullmatch(repository) or not SHA.fullmatch(revision) or not SHA.fullmatch(workflow_revision) or not RUN_ID.fullmatch(run_id) or not RUN_ID.fullmatch(attempt):
        raise ValueError("Invalid authorization context")
    run = api(f"repos/{repository}/actions/runs/{run_id}")
    if (run.get("head_sha") != workflow_revision or run.get("event") != "workflow_dispatch"
            or run.get("head_branch") != "main"
            or run.get("repository", {}).get("full_name") != repository
            or str(run.get("run_attempt")) != attempt):
        raise RuntimeError("Current workflow run does not match authorization context")
    path = str(run.get("path", "")).split("@", 1)[0]
    workflow = path.removeprefix(".github/workflows/")
    if workflow == "editorial-publication.yml":
        raise RuntimeError("Editorial reconciliation is a request, not release authorization")
    if path != f".github/workflows/{workflow}" or workflow not in APPROVAL_JOBS:
        raise RuntimeError("Release workflow identity is missing or inconsistent")
    if workflow in PUBLICATION_WORKFLOWS | RECOVERY_WORKFLOWS and attempt != "1":
        raise RuntimeError("Authorization requires a fresh dispatch: review history is scoped to the run")
    if workflow in RECOVERY_WORKFLOWS and (
            os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_REF_PROTECTED") != "true"):
        raise RuntimeError("Recovery requires a fresh dispatch and human approval on protected main")
    # Editorial Only has an exact-SHA contract even when retrying post-processing.
    editorial = workflow == "deploy-editorial.yml"
    if os.environ.get("GITHUB_WORKFLOW") == "Release and Deploy (Editorial Only)" and not editorial:
        raise RuntimeError("Editorial workflow identity is missing or inconsistent")
    if editorial and (revision != workflow_revision or os.environ.get("GITHUB_REF") != "refs/heads/main"
                      or os.environ.get("GITHUB_REF_PROTECTED") != "true"):
        raise RuntimeError("Editorial release authorization requires the exact protected main revision")
    if workflow in {"deploy-pages.yml", "deploy-site.yml"} and (
            revision != workflow_revision or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_REF_PROTECTED") != "true"):
        raise RuntimeError("RELEASE_AUTHORIZATION: the exact protected main revision is required")
    jobs = api(f"repos/{repository}/actions/runs/{run_id}/jobs?filter=all&per_page=100")
    if jobs.get("total_count") != len(jobs.get("jobs", [])):
        raise RuntimeError("Incomplete authorization job evidence")
    approvals = api(f"repos/{repository}/actions/runs/{run_id}/approvals")
    if not isinstance(approvals, list) or not any(
        review.get("state") == "approved"
        and review.get("user", {}).get("type") == "User"
        and any(environment.get("name") == ENVIRONMENT for environment in review.get("environments", []))
        for review in approvals
    ):
        raise RuntimeError("No human approval recorded for release-dev")
    query = urllib.parse.urlencode({"environment": ENVIRONMENT, "sha": workflow_revision, "per_page": "100"})
    deployments = api(f"repos/{repository}/deployments?{query}")
    if not isinstance(deployments, list):
        raise RuntimeError("Invalid deployment response")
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
        def approved_in_current_attempt(status):
            match = JOB_URL.fullmatch(str(status.get("log_url", "")))
            if status.get("state") != "success" or not match or match.group(1) != repository or match.group(2) != run_id:
                return False
            matches = [job for job in jobs["jobs"] if str(job.get("id")) == match.group(3)]
            return (len(matches) == 1 and matches[0].get("conclusion") == "success"
                    and str(matches[0].get("run_attempt")) == attempt
                    and matches[0].get("name") == APPROVAL_JOBS[workflow])
        if any(approved_in_current_attempt(status) for status in statuses):
            matching.append(deployment["id"])
    if len(matching) != 1:
        raise RuntimeError("Centralized release authorization is missing or ambiguous")
    if editorial and api(f"repos/{repository}/git/ref/heads/main").get("object", {}).get("sha") != revision:
        raise RuntimeError("main advanced before editorial mutation")
    append_summary([
        "### Autorização centralizada verificada",
        "",
        f"- Environment: `{ENVIRONMENT}`",
        f"- Revisão da execução: `{workflow_revision}`",
        f"- Revisão operacional autorizada: `{revision}`",
        f"- Execução: `{run_id}`",
        f"- Tentativa: `{attempt}`",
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
