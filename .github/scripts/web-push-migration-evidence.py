#!/usr/bin/env python3
"""Read-only, fail-closed evidence for a Function Key migration in a Full release.

Provider responses are parsed in memory and never written to logs or artifacts.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.request
from pathlib import Path


REPOSITORY = "rodri-oliveira-dev/rodri-oliveira-dev.github.io"
WORKER = "portfolio-web-push-gateway-production"
KEY_NAME = "cloudflare-gateway"
FUNCTIONS = ("RegisterSubscription", "RevokeSubscription")
WORKER_SECRETS = frozenset((
    "ENTRA_CLIENT_SECRET", "FUNCTION_KEY_CONFIG", "FUNCTION_KEY_REGISTER",
    "FUNCTION_KEY_REVOKE", "TURNSTILE_SECRET", "RATE_LIMIT_KEY_SECRET",
))
UUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\Z")


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError("Required migration evidence context is missing")
    return value


def context() -> dict[str, str]:
    result = {
        "sha": required("GITHUB_SHA"),
        "run": required("GITHUB_RUN_ID"),
        "attempt": required("GITHUB_RUN_ATTEMPT"),
    }
    if (required("GITHUB_REPOSITORY") != REPOSITORY or
            required("GITHUB_REF") != "refs/heads/main" or
            required("GITHUB_REF_PROTECTED") != "true" or
            not re.fullmatch(r"[0-9a-f]{40}", result["sha"]) or
            not re.fullmatch(r"[1-9][0-9]*", result["run"]) or
            not re.fullmatch(r"[1-9][0-9]*", result["attempt"])):
        raise ValueError("Migration evidence requires an exact protected Full attempt")
    return result


def timestamp(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Evidence timestamp lacks timezone")
    return parsed.astimezone(dt.timezone.utc)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path: str, value: dict) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def azure_json(*args: str) -> dict:
    result = subprocess.run(
        ["az", *args, "--output", "json", "--only-show-errors"],
        check=False, capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0 or len(result.stdout) > 512_000:
        raise ValueError("Azure read-only migration query failed")
    return json.loads(result.stdout)


def validate_azure(functions: dict[str, tuple[dict, dict]]) -> list[dict[str, str]]:
    rows = []
    for name in FUNCTIONS:
        metadata, keys = functions[name]
        if not isinstance(metadata, dict) or metadata.get("name", "").split("/")[-1] != name:
            raise ValueError("A required Azure Function is absent")
        if not isinstance(keys, dict) or not isinstance(keys.get(KEY_NAME), str) or not keys[KEY_NAME]:
            raise ValueError("A named per-function key is absent")
        rows.append({"function": name, "keyName": KEY_NAME, "status": "present"})
    return rows


def azure_evidence() -> None:
    identity = context()
    deployed_at = required("BACKEND_DEPLOYED_AT")
    if timestamp(deployed_at) >= dt.datetime.now(dt.timezone.utc):
        raise ValueError("Backend deployment time is invalid")
    app = required("FUNCTION_APP_NAME")
    group = required("FUNCTION_APP_RESOURCE_GROUP")
    if not re.fullmatch(r"[a-zA-Z0-9-]{2,60}", app) or not re.fullmatch(r"[a-zA-Z0-9_.()-]{2,90}", group):
        raise ValueError("Function coordinates are invalid")
    functions = {}
    for name in FUNCTIONS:
        base = ("functionapp", "function")
        selectors = ("--name", app, "--resource-group", group, "--function-name", name)
        functions[name] = (
            azure_json(*base, "show", *selectors),
            azure_json(*base, "keys", "list", *selectors),
        )
    evidence = {**identity, "kind": "azure-function-keys", "checkedAt": now(),
                "backendDeployedAt": deployed_at,
                "functions": validate_azure(functions)}
    write_json(required("MIGRATION_EVIDENCE_PATH"), evidence)


def provider_json(url: str, token: str) -> dict:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        body = response.read(512_001)
    if len(body) > 512_000:
        raise ValueError("Provider response exceeded evidence limit")
    return json.loads(body)


def newest_version_id(deployment_response: dict) -> str:
    if deployment_response.get("success") is not True:
        raise ValueError("Worker deployment inventory is unavailable")
    deployments = deployment_response.get("result", {}).get("deployments", [])
    if not isinstance(deployments, list) or not deployments:
        raise ValueError("Worker deployment is missing")
    latest = max(deployments, key=lambda item: timestamp(item["created_on"]))
    versions = latest.get("versions", [])
    if not isinstance(versions, list) or len(versions) != 1 or not UUID.fullmatch(str(versions[0].get("version_id", ""))):
        raise ValueError("Worker version identifier is invalid")
    return versions[0]["version_id"]


def validate_worker(secret_response: dict, deployment_response: dict, version_response: dict,
                    deployed_at: str) -> dict:
    if secret_response.get("success") is not True or not isinstance(secret_response.get("result"), list):
        raise ValueError("Worker secret inventory is unavailable")
    names = {item.get("name") for item in secret_response["result"] if isinstance(item, dict)}
    if not WORKER_SECRETS.issubset(names):
        raise ValueError("Required Worker secrets are missing")
    if deployment_response.get("success") is not True:
        raise ValueError("Worker deployment inventory is unavailable")
    deployments = deployment_response.get("result", {}).get("deployments", [])
    latest = max(deployments, key=lambda item: timestamp(item["created_on"]))
    versions = latest.get("versions", [])
    if (not UUID.fullmatch(str(latest.get("id", ""))) or
            not isinstance(versions, list) or len(versions) != 1 or
            versions[0].get("percentage") != 100 or
            not UUID.fullmatch(str(versions[0].get("version_id", "")))):
        raise ValueError("Worker is not on one verified 100 percent deployment")
    if timestamp(latest["created_on"]) <= timestamp(deployed_at):
        raise ValueError("Worker deployment predates the backend release")
    version = version_response.get("result", {}) if version_response.get("success") is True else {}
    bindings = version.get("bindings", []) if isinstance(version, dict) else []
    bound_names = {item.get("name") for item in bindings
                   if isinstance(item, dict) and item.get("type") == "secret_text"}
    if (not isinstance(version, dict) or version.get("id") != versions[0]["version_id"] or
            not WORKER_SECRETS.issubset(bound_names) or
            timestamp(version["created_on"]) <= timestamp(deployed_at) or
            timestamp(version["created_on"]) > timestamp(latest["created_on"])):
        raise ValueError("Deployed Worker version lacks required post-backend secret bindings")
    return {
        "requiredSecretsPresent": sorted(WORKER_SECRETS),
        "deploymentDigest": hashlib.sha256(latest["id"].encode()).hexdigest(),
        "versionDigest": hashlib.sha256(versions[0]["version_id"].encode()).hexdigest(),
        "trafficPercent": 100,
        "deploymentCreatedAt": latest["created_on"],
        "versionCreatedAt": version["created_on"],
    }


def worker_evidence() -> None:
    identity = context()
    account = required("CLOUDFLARE_ACCOUNT_ID")
    token = required("CLOUDFLARE_API_TOKEN")
    deployed_at = required("BACKEND_DEPLOYED_AT")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
        raise ValueError("Worker account context is invalid")
    base = f"https://api.cloudflare.com/client/v4/accounts/{account}/workers/scripts/{WORKER}"
    secret_response = provider_json(base + "/secrets", token)
    deployment_response = provider_json(base + "/deployments?per_page=100", token)
    version_id = newest_version_id(deployment_response)
    version_response = provider_json(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/workers/workers/{WORKER}/versions/{version_id}", token)
    verified = validate_worker(secret_response, deployment_response, version_response, deployed_at)
    challenge = secrets.token_hex(16)
    evidence = {**identity, "kind": "worker-migration", "checkedAt": now(),
                "worker": WORKER, "backendDeployedAt": deployed_at,
                "approvalChallenge": challenge, **verified}
    write_json(required("MIGRATION_EVIDENCE_PATH"), evidence)
    with Path(required("GITHUB_STEP_SUMMARY")).open("a", encoding="utf-8") as summary:
        summary.write(f"\n## Function Key migration technical evidence\n\n"
                      f"- Full: {identity['sha']} / {identity['run']} / {identity['attempt']}\n"
                      f"- Azure named keys: consult the separate sanitized artifact\n"
                      f"- Worker: required secret names present; latest version receives 100% after backend deploy\n"
                      f"- After owner-controlled registration and cancellation with real Turnstile, approve the next Environment with this exact comment:\n\n"
                      f"`{approval_comment(identity, challenge)}`\n")


def approval_comment(identity: dict[str, str], challenge: str) -> str:
    return (f"MIGRATION-VERIFIED sha={identity['sha']} run={identity['run']} "
            f"attempt={identity['attempt']} challenge={challenge} "
            "register=PASS revoke=PASS turnstile=PASS config=PASS secrets=UPDATED owner=YES")


def validate_final(azure: dict, worker: dict, reviews: list[dict], identity: dict[str, str]) -> dict:
    for evidence, kind in ((azure, "azure-function-keys"), (worker, "worker-migration")):
        if any(evidence.get(key) != value for key, value in identity.items()) or evidence.get("kind") != kind:
            raise ValueError("Migration evidence belongs to another Full attempt")
        if timestamp(evidence["checkedAt"]) > dt.datetime.now(dt.timezone.utc):
            raise ValueError("Migration evidence timestamp is invalid")
    if (azure.get("backendDeployedAt") != worker.get("backendDeployedAt") or
            timestamp(azure["checkedAt"]) <= timestamp(azure["backendDeployedAt"]) or
            timestamp(worker["versionCreatedAt"]) <= timestamp(worker["backendDeployedAt"]) or
            timestamp(worker["versionCreatedAt"]) > timestamp(worker["deploymentCreatedAt"]) or
            timestamp(worker["deploymentCreatedAt"]) <= timestamp(worker["backendDeployedAt"]) or
            timestamp(worker["checkedAt"]) < timestamp(worker["deploymentCreatedAt"])):
        raise ValueError("Migration evidence chronology is invalid")
    if azure.get("functions") != [{"function": name, "keyName": KEY_NAME, "status": "present"} for name in FUNCTIONS]:
        raise ValueError("Azure key evidence is incomplete")
    if (worker.get("worker") != WORKER or worker.get("trafficPercent") != 100 or
            not worker.get("deploymentCreatedAt") or
            worker.get("requiredSecretsPresent") != sorted(WORKER_SECRETS) or
            not re.fullmatch(r"[0-9a-f]{64}", worker.get("deploymentDigest", "")) or
            not re.fullmatch(r"[0-9a-f]{64}", worker.get("versionDigest", "")) or
            not re.fullmatch(r"[0-9a-f]{32}", worker.get("approvalChallenge", ""))):
        raise ValueError("Worker evidence is incomplete")
    expected = approval_comment(identity, worker["approvalChallenge"])
    approved = any(
        review.get("state") == "approved" and review.get("comment") == expected and
        review.get("user", {}).get("login") == "rodri-oliveira-dev" and
        any(env.get("name") == "edge-worker-production" for env in review.get("environments", []))
        for review in reviews if isinstance(review, dict)
    )
    if not approved:
        raise ValueError("A matching post-validation human approval is absent")
    return {**identity, "kind": "function-key-migration-approved", "checkedAt": now(),
            "azureFunctions": [name for name in FUNCTIONS],
            "workerDeploymentDigest": worker["deploymentDigest"],
            "workerVersionDigest": worker["versionDigest"],
            "functionalAttestation": "owner-controlled registration and cancellation with Turnstile",
            "approval": "approved"}


def final_evidence() -> None:
    identity = context()
    root = Path(required("MIGRATION_EVIDENCE_DIR"))
    azure = json.loads((root / "azure" / "evidence.json").read_text(encoding="utf-8"))
    worker = json.loads((root / "worker" / "evidence.json").read_text(encoding="utf-8"))
    reviews = provider_json(f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{identity['run']}/approvals",
                            required("GH_TOKEN"))
    if not isinstance(reviews, list):
        raise ValueError("GitHub approval history is invalid")
    write_json(required("MIGRATION_EVIDENCE_PATH"), validate_final(azure, worker, reviews, identity))


def main() -> int:
    operations = {"azure": azure_evidence, "worker": worker_evidence, "final": final_evidence}
    try:
        operations[sys.argv[1]]()
        return 0
    except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.SubprocessError, json.JSONDecodeError):
        print("Function Key migration evidence rejected; provider details withheld.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
