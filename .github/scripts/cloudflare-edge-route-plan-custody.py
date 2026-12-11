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
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path("infra/terraform/cloudflare-edge")
PLAN_CONTAINER = "tfplans-cloudflare-edge"
PLAN_LIFETIME = timedelta(hours=2)
MIN_APPLY_WINDOW = timedelta(minutes=5)
DIGEST = re.compile(r"[0-9a-f]{64}")
VERSION = re.compile(r"[0-9T:Z.+-]{15,60}")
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
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise RuntimeError("Versioned private plan storage is unavailable")
    return version


def download(account: str, name: str, version: str, path: Path) -> None:
    if not VERSION.fullmatch(version):
        raise RuntimeError("Invalid private blob version")
    run_private("az", "storage", "blob", "download", "--account-name", account,
                "--container-name", PLAN_CONTAINER, "--name", name, "--auth-mode", "login",
                "--version-id", version, "--file", str(path), "--overwrite", "false", "--no-progress")


def blob_prefix(ctx: dict) -> str:
    return f"{ctx['GITHUB_RUN_ID']}/{ctx['GITHUB_RUN_ATTEMPT']}/cloudflare-edge"


def github_api(path: str) -> object:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{required('GITHUB_REPOSITORY')}/{path}",
        headers={"Accept": "application/vnd.github+json",
                 "Authorization": f"Bearer {required('GH_TOKEN')}",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "portfolio-cloudflare-edge-route-custody"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def verify_approval(ctx: dict) -> None:
    run = github_api(f"actions/runs/{ctx['GITHUB_RUN_ID']}")
    if (not isinstance(run, dict) or run.get("head_sha") != ctx["GITHUB_SHA"]
            or run.get("head_branch") != "main" or run.get("event") != "workflow_dispatch"
            or run.get("path") != ".github/workflows/cloudflare-edge-route-plan.yml"
            or run.get("run_attempt") != 1
            or run.get("repository", {}).get("full_name") != ctx["GITHUB_REPOSITORY"]):
        raise RuntimeError("Protected Route workflow context changed")
    approvals = github_api(f"actions/runs/{ctx['GITHUB_RUN_ID']}/approvals")
    if (not isinstance(approvals, list) or not any(
            isinstance(item, dict) and item.get("state") == "approved"
            and item.get("user", {}).get("login") == "rodri-oliveira-dev"
            and item.get("user", {}).get("type") == "User"
            and any(isinstance(env, dict) and env.get("name") == "cloudflare-edge-route-production"
                    for env in item.get("environments", []))
            for item in approvals)):
        raise RuntimeError("Human Route Environment approval is absent")
    jobs = github_api(f"actions/runs/{ctx['GITHUB_RUN_ID']}/jobs?filter=all&per_page=100")
    if (not isinstance(jobs, dict) or jobs.get("total_count") != len(jobs.get("jobs", []))
            or len([job for job in jobs["jobs"] if isinstance(job, dict)
                    and job.get("name") == "Seal one-Route Terraform plan in private storage"
                    and job.get("conclusion") == "success" and job.get("run_attempt") == 1]) != 1):
        raise RuntimeError("Completed Plan job evidence is absent or ambiguous")


def verify_manifest(manifest: object, ctx: dict, expected: dict) -> None:
    if not isinstance(manifest, dict):
        raise RuntimeError("Private plan manifest is invalid")
    if any(manifest.get(key) != value for key, value in ctx.items()):
        raise RuntimeError("Private plan run identity changed")
    if (manifest.get("plan_sha256") != expected["plan_digest"]
            or manifest.get("plan_version") != expected["plan_version"]
            or manifest.get("state") != state_identity()
            or manifest.get("configuration_sha256") != configuration_digest()
            or manifest.get("terraform_version") != "1.17.2"):
        raise RuntimeError("Private plan, State or configuration changed")
    try:
        created = datetime.fromisoformat(manifest["created_at"])
        expires = datetime.fromisoformat(manifest["expires_at"])
    except (KeyError, ValueError, TypeError):
        raise RuntimeError("Private plan time bounds are invalid") from None
    now = datetime.now(timezone.utc)
    if (created.tzinfo is None or expires.tzinfo is None or now < created
            or expires - created != PLAN_LIFETIME or now + MIN_APPLY_WINDOW >= expires):
        raise RuntimeError("Private Route plan expired or lacks Apply window")


def route_inventory_is_empty(zone_id: str) -> bool:
    token = required("CLOUDFLARE_API_TOKEN")
    if not re.fullmatch(r"[0-9a-f]{32}", zone_id):
        raise RuntimeError("Invalid private Route zone")
    request = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/zones/{zone_id}/workers/routes",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json",
                 "User-Agent": "portfolio-cloudflare-edge-route-custody"})
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.load(response)
    return isinstance(payload, dict) and payload.get("success") is True and payload.get("result") == []


def verify_main(ctx: dict) -> None:
    local_head = run_private("git", "rev-parse", "HEAD").strip()
    remote = github_api("git/ref/heads/main")
    if (local_head != ctx["GITHUB_SHA"] or not isinstance(remote, dict)
            or remote.get("object", {}).get("sha") != ctx["GITHUB_SHA"]):
        raise RuntimeError("Main revision changed before Route Apply")


def apply_exact(destination: Path, log_path: Path) -> int:
    ctx = context()
    if ctx["GITHUB_RUN_ATTEMPT"] != "1":
        raise RuntimeError("Route Apply requires the original workflow attempt")
    expected = {name: required("APPROVED_" + name.upper()) for name in
                ("plan_digest", "plan_version", "manifest_digest", "manifest_version")}
    if (not DIGEST.fullmatch(expected["plan_digest"])
            or not DIGEST.fullmatch(expected["manifest_digest"])
            or not VERSION.fullmatch(expected["plan_version"])
            or not VERSION.fullmatch(expected["manifest_version"])):
        raise RuntimeError("Approved plan identity is invalid")
    account = storage_account()
    prefix = blob_prefix(ctx)
    with tempfile.TemporaryDirectory() as temporary:
        manifest_path = Path(temporary) / "manifest.json"
        download(account, f"{prefix}/manifest.json", expected["manifest_version"], manifest_path)
        encoded = manifest_path.read_bytes()
    if digest(encoded) != expected["manifest_digest"]:
        raise RuntimeError("Approved Route manifest digest changed")
    manifest = json.loads(encoded)
    verify_manifest(manifest, ctx, expected)
    download(account, f"{prefix}/route.tfplan", expected["plan_version"], destination)
    if digest(destination.read_bytes()) != expected["plan_digest"]:
        raise RuntimeError("Approved Route binary digest changed")
    plan = json.loads(run_private("terraform", f"-chdir={ROOT}", "show", "-json", str(destination)))
    if not GATE.route_plan_is_safe(plan, required("TF_VAR_zone_id")):
        raise RuntimeError("Restored Route plan failed allowlist")
    verify_approval(ctx)
    verify_main(ctx)
    verify_manifest(manifest, ctx, expected)
    if not route_inventory_is_empty(required("TF_VAR_zone_id")):
        raise RuntimeError("Cloudflare Route inventory changed before Apply")
    if digest(destination.read_bytes()) != expected["plan_digest"]:
        raise RuntimeError("Approved Route binary changed immediately before Apply")
    with log_path.open("wb") as stream:
        result = subprocess.run(("terraform", f"-chdir={ROOT}", "apply", "-auto-approve",
                                 "-input=false", "-lock-timeout=0s", "-no-color", str(destination)),
                                stdout=stream, stderr=subprocess.STDOUT, check=False)
    return result.returncode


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
    prefix = blob_prefix(ctx)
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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path)
    mode.add_argument("--restore", type=Path)
    mode.add_argument("--verify-storage", action="store_true")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--apply-log", type=Path)
    args = parser.parse_args()
    try:
        if args.verify_storage and not args.json and not args.apply_log:
            context()
            storage_account()
            print("Private Route plan container verified before Terraform Plan.")
        elif args.plan and args.json and not args.apply_log:
            seal(args.plan, args.json)
        elif args.restore and args.apply_log and not args.json:
            if apply_exact(args.restore, args.apply_log) != 0:
                raise RuntimeError("Terraform Route Apply failed; raw output withheld")
            print("Exact approved Cloudflare Route binary applied; raw output withheld.")
        else:
            raise ValueError("Invalid Route plan custody command")
    except (OSError, UnicodeError, ValueError, RuntimeError, KeyError, json.JSONDecodeError):
        print("Route plan custody rejected operation; private details withheld.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
