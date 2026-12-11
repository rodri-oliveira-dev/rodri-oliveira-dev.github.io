#!/usr/bin/env python3
"""Seal an allowlisted Cloudflare Route plan in private, versioned Blob storage."""

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path("infra/terraform/cloudflare-edge")
PLAN_CONTAINER = "tfplans-cloudflare-edge"
PLAN_LIFETIME = timedelta(hours=2)
SCRIPT = Path(__file__).with_name("check-cloudflare-edge-route-plan.py")
SPEC = importlib.util.spec_from_file_location("route_plan_gate", SCRIPT)
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing private plan setting: {name}")
    return value


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_private(*args: str) -> str:
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise RuntimeError("Private plan operation failed; raw output withheld")
    return result.stdout


def context() -> dict:
    result = {name: required(name) for name in (
        "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")}
    if (result["GITHUB_REPOSITORY"] != "rodri-oliveira-dev/rodri-oliveira-dev.github.io"
            or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or not re.fullmatch(r"[0-9a-f]{40}", result["GITHUB_SHA"])
            or any(not re.fullmatch(r"[1-9][0-9]*", result[key])
                   for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))):
        raise RuntimeError("Invalid protected plan run context")
    return result


def configuration_digest() -> str:
    paths = sorted(ROOT.glob("*.tf")) + [ROOT / ".terraform.lock.hcl"]
    if not all(path.is_file() for path in paths):
        raise RuntimeError("Terraform configuration or lockfile is incomplete")
    files = [(path.name, digest(path.read_bytes())) for path in paths]
    variables = {key: value for key, value in os.environ.items() if key.startswith("TF_VAR_")}
    backend = {key: required(key) for key in (
        "STATE_RESOURCE_GROUP", "STATE_STORAGE_ACCOUNT", "STATE_CONTAINER", "STATE_BLOB_KEY")}
    return digest(json.dumps({"files": files, "variables": variables, "backend": backend},
                             sort_keys=True, separators=(",", ":")).encode())


def state_identity() -> dict:
    raw = run_private("terraform", f"-chdir={ROOT}", "state", "pull")
    state = json.loads(raw)
    if not isinstance(state, dict) or not isinstance(state.get("lineage"), str) or not isinstance(state.get("serial"), int):
        raise RuntimeError("Terraform State identity is unavailable")
    return {"lineage": state["lineage"], "serial": state["serial"]}


def storage_account() -> str:
    account = required("STATE_STORAGE_ACCOUNT")
    if not re.fullmatch(r"[a-z0-9]{3,24}", account):
        raise RuntimeError("Invalid private plan storage account")
    details = json.loads(run_private("az", "storage", "container", "show", "--account-name", account,
                                     "--name", PLAN_CONTAINER, "--auth-mode", "login", "-o", "json"))
    properties = details.get("properties")
    if not isinstance(properties, dict) or properties.get("publicAccess") not in (None, ""):
        raise RuntimeError("Plan container privacy prerequisite is absent")
    return account


def upload(account: str, name: str, path: Path) -> str:
    args = ("--account-name", account, "--container-name", PLAN_CONTAINER, "--name", name,
            "--auth-mode", "login", "-o", "json")
    run_private("az", "storage", "blob", "upload", *args, "--file", str(path),
                "--overwrite", "false", "--no-progress")
    details = json.loads(run_private("az", "storage", "blob", "show", *args))
    version = details.get("versionId")
    if not isinstance(version, str) or not re.fullmatch(r"[0-9T:Z.+-]{15,60}", version):
        raise RuntimeError("Versioned private plan storage is unavailable")
    return version


def output(values: dict) -> None:
    with Path(required("GITHUB_OUTPUT")).open("a", encoding="utf-8") as stream:
        for key, value in values.items():
            stream.write(f"{key}={value}\n")


def summary(ctx: dict, values: dict, expires: str) -> None:
    with Path(required("GITHUB_STEP_SUMMARY")).open("a", encoding="utf-8") as stream:
        stream.write("## Revisão privada do plano da Route Cloudflare\n\n")
        stream.write(f"- SHA: `{ctx['GITHUB_SHA']}`; run/tentativa: `{ctx['GITHUB_RUN_ID']}` / `{ctx['GITHUB_RUN_ATTEMPT']}`\n")
        for key, value in values.items():
            stream.write(f"- {key}: `{value}`\n")
        stream.write(f"- Validade UTC: `{expires}`\n")
        stream.write("- Inspecione o binário no contêiner privado antes de aprovar o Apply. Nenhum plano foi publicado em artifact ou log.\n")


def seal(plan_path: Path, json_path: Path) -> None:
    ctx = context()
    plan = json.loads(json_path.read_text(encoding="utf-8"))
    if not GATE.route_plan_is_safe(plan, required("TF_VAR_zone_id")):
        raise RuntimeError("Route plan rejected; private details withheld")
    binary = plan_path.read_bytes()
    if not binary:
        raise RuntimeError("Empty Terraform plan")
    account = storage_account()
    prefix = f"{ctx['GITHUB_RUN_ID']}/{ctx['GITHUB_RUN_ATTEMPT']}/cloudflare-edge"
    plan_version = upload(account, f"{prefix}/route.tfplan", plan_path)
    now = datetime.now(timezone.utc)
    expires = (now + PLAN_LIFETIME).isoformat()
    manifest = {**ctx, "plan_sha256": digest(binary), "plan_version": plan_version,
                "state": state_identity(), "configuration_sha256": configuration_digest(),
                "terraform_version": "1.17.2", "created_at": now.isoformat(), "expires_at": expires}
    encoded = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with tempfile.TemporaryDirectory() as directory:
        manifest_path = Path(directory) / "manifest.json"
        manifest_path.write_bytes(encoded)
        manifest_version = upload(account, f"{prefix}/manifest.json", manifest_path)
    values = {"plan_digest": digest(binary), "plan_version": plan_version,
              "manifest_digest": digest(encoded), "manifest_version": manifest_version}
    output(values)
    summary(ctx, values, expires)
    print("Allowlisted Cloudflare Route plan sealed in private versioned storage; contents withheld.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    try:
        seal(args.plan, args.json)
    except (OSError, UnicodeError, ValueError, RuntimeError, KeyError, json.JSONDecodeError):
        print("Route plan custody rejected operation; private details withheld.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
