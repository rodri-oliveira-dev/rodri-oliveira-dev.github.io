"""Bind a release to immutable artifacts and summarize its recoverable progress."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

from release_http import github_json


def read(repo, endpoint):
    return github_json(f"repos/{repo}/{endpoint}")


def artifact(repo, run_id, sha, name):
    query = urlencode({"name": name, "per_page": 100})
    response = read(repo, f"actions/runs/{run_id}/artifacts?{query}")
    rows = response.get("artifacts", [])
    if response.get("total_count") != 1 or len(rows) != 1:
        raise RuntimeError(f"RELEASE_ARTIFACT: expected one immutable artifact named {name}")
    item = rows[0]
    source = item.get("workflow_run") or {}
    if (item.get("name") != name or item.get("expired") is not False
            or type(item.get("id")) is not int or not re.fullmatch(r"sha256:[0-9a-f]{64}", item.get("digest") or "")
            or str(source.get("id")) != str(run_id) or source.get("head_sha") != sha
            or source.get("head_branch") != "main" or source.get("repository_id") is None
            or source.get("repository_id") != source.get("head_repository_id")):
        raise RuntimeError(f"RELEASE_ARTIFACT: missing, expired or untrusted artifact {name}")
    return item


def check_artifact(repo, run_id, sha, name, expected_id, expected_digest=None):
    item = artifact(repo, run_id, sha, name)
    if str(item["id"]) != str(expected_id) or (expected_digest and item["digest"] != expected_digest):
        raise RuntimeError(f"RELEASE_INTEGRITY: artifact ID or SHA-256 changed for {name}")
    return item["digest"]


def append(path, content):
    with Path(os.environ[path]).open("a", encoding="utf-8") as stream:
        stream.write(content)


def scope(repo):
    keys = ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "RELEASE_TAG", "RELEASE_PROFILE",
            "PAGES_ARTIFACT", "PAGES_DIGEST", "WEB_PUSH_MODE", "INDEXNOW_MODE", "WORKLOAD_DIGEST",
            "WORKLOAD_MANIFEST", "WORKLOAD_PLAN_VERSION", "WORKLOAD_MANIFEST_VERSION",
            "DIAGNOSTICS_DIGEST", "DIAGNOSTICS_MANIFEST", "DIAGNOSTICS_PLAN_VERSION", "DIAGNOSTICS_MANIFEST_VERSION", "BACKEND_DIGEST",
            "BACKEND_ARTIFACT", "ACTIVE_BACKEND", "ACTIVE_BACKEND_DIGEST", "ROLLBACK_SHA", "ROLLBACK_DIGEST",
            "MIGRATION_REQUIRED", "EDITORIAL_PLAN", "RECOVERY_GUARD")
    values = {key: os.environ[key] for key in keys if os.environ.get(key)}
    if read(repo, "git/ref/heads/main").get("object", {}).get("sha") != values.get("GITHUB_SHA"):
        raise RuntimeError("RELEASE_STALE: main advanced during planning; dispatch the current protected revision")
    deployed = read(repo, "deployments?environment=github-pages&per_page=1")
    if deployed:
        item = deployed[0]
        statuses = read(repo, f"deployments/{item['id']}/statuses?per_page=1")
        revision = item.get("sha", "")
        state = statuses[0].get("state", "") if statuses else "unknown"
        if not re.fullmatch(r"[0-9a-f]{40}", revision) or not re.fullmatch(r"[a-z]+", state):
            raise RuntimeError("RELEASE_STATE: unexpected Pages deployment metadata")
        values["OBSERVED_PAGES"] = f"{revision} / {state}"
        if revision == values.get("GITHUB_SHA") and state == "success" and values.get("PAGES_ARTIFACT"):
            raise RuntimeError("RELEASE_ALREADY_DEPLOYED: use Recover release metadata for an incomplete release; "
                               "use the isolated Web Push or IndexNow workflow for post-release failures")
    records = read(repo, "releases?per_page=100")
    latest_release = next((row.get("tag_name", "") for row in records if not row.get("draft") and not row.get("prerelease")), "")
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", latest_release):
        values["LAST_FORMAL_RELEASE"] = latest_release
    for key in ("EDITORIAL_PLAN", "RECOVERY_GUARD"):
        if key in values:
            values[key] = hashlib.sha256(values[key].encode()).hexdigest()
    digest = hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()
    rows = ["## AwaitingApproval", "", f"- Escopo SHA-256: `{digest}`"]
    rows.extend(f"- {key.replace('_', ' ')}: `{value}`" for key, value in values.items())
    rows += ["", "Consulte os resumos dos planos para ações previstas e as cópias privadas para valores.",
             "Falha após Pages: verifique a publicação ativa e use o fluxo de recuperação de metadados.",
             "Falha após GitHub Release: use a recuperação isolada do componente pendente.", ""]
    append("GITHUB_STEP_SUMMARY", "\n".join(rows))
    append("GITHUB_OUTPUT", f"digest={digest}\n")


def lifecycle(results):
    if results.get("RELEASE") == "success":
        if all(results.get(key) == "success" for key in ("INDEXNOW", "WEB_PUSH")):
            return "Completed", "Release e pós-processamento verificados."
        return "PostReleasePending", "Use a recuperação isolada do componente pendente."
    if results.get("PAGES_SMOKE") == "success":
        return "PublicVerified", "Use Recover release metadata com o run de origem, o SHA e a mesma versão."
    if results.get("PAGES_DEPLOY") == "success":
        return "PublicVerificationPending", "Verifique a propagação e use Recover release metadata após a convergência."
    if results.get("BACKEND") == "success":
        return "BackendDeployed", "Confirme o último deployment Pages. Despache de novo com o mesmo SHA se Pages não publicou."
    if any(results.get(key) in {"success", "failure", "cancelled"} for key in ("TERRAFORM", "DIAGNOSTICS", "PAGES_DEPLOY")):
        return "RecoveryRequired", "Confirme a fase alcançada, State e os registros de deployment antes de um novo despacho."
    if results.get("APPROVAL") == "success":
        return "Authorized", "Verifique os pré-requisitos do primeiro efeito. Use um despacho novo para reaprovar o plano."
    if results.get("SCOPE") == "success":
        return "AwaitingApproval", "Rejeição ou cancelamento preservam produção. Um novo despacho requer nova aprovação."
    return "RecoverableFailure", "Corrija a validação ou a preparação e despache novamente."


def record_result():
    keys = ("PREFLIGHT", "SCOPE", "APPROVAL", "TERRAFORM_PLAN", "DIAGNOSTICS_PLAN", "TERRAFORM", "DIAGNOSTICS",
            "BACKEND", "BUILD", "PAGES_DEPLOY", "PAGES_SMOKE", "TAG", "RELEASE", "INDEXNOW", "WEB_PUSH")
    results = {key: os.environ[f"{key}_RESULT"] for key in keys if f"{key}_RESULT" in os.environ}
    state, action = lifecycle(results)
    rows = [f"## {state}", "", f"- SHA: `{os.environ['GITHUB_SHA']}`",
            f"- Versão: `{os.environ.get('RELEASE_TAG') or 'indefinida'}`", "", action, ""]
    rows.extend(f"- {key}: {result}" for key, result in results.items())
    append("GITHUB_STEP_SUMMARY", "\n".join(rows) + "\n")
    if state != "Completed" or any(result != "success" for result in results.values()):
        raise RuntimeError(f"RELEASE_INCOMPLETE [{state}]: {action}")


def main():
    if sys.argv[1:] == ["scope"]:
        scope(os.environ["GITHUB_REPOSITORY"])
        return
    if sys.argv[1:] == ["result"]:
        record_result()
        return
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("describe", "verify"))
    parser.add_argument("name")
    parser.add_argument("artifact_id")
    parser.add_argument("--digest")
    args = parser.parse_args()
    if args.operation == "verify" and not re.fullmatch(r"sha256:[0-9a-f]{64}", args.digest or ""):
        raise RuntimeError("RELEASE_INTEGRITY: approved artifact SHA-256 is required")
    digest = check_artifact(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"],
                            os.environ["GITHUB_SHA"], args.name, args.artifact_id, args.digest)
    if args.operation == "describe":
        append("GITHUB_OUTPUT", f"digest={digest}\n")
    append("GITHUB_STEP_SUMMARY", f"- Artefato `{args.name}` · ID `{args.artifact_id}` · `{digest}`\n")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as error:
        sys.exit(str(error))
