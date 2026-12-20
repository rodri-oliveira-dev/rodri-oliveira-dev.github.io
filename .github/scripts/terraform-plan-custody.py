#!/usr/bin/env python3
"""Keep reviewed Terraform binary plans private and bind Apply to exact bytes."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zipfile import BadZipFile, ZipFile

SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
VERSION = re.compile(r"[0-9TZ:.+-]{15,50}")
SCOPE = {"workload", "diagnostics"}
TERRAFORM_VERSION = "1.17.2"
MANIFEST_SCHEMA = 2
MAX_AGE = timedelta(hours=2)
MIN_APPLY_START_WINDOW = timedelta(minutes=5)


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing plan custody setting: {name}")
    return value


def context(scope: str) -> dict:
    if scope not in SCOPE:
        raise ValueError("Invalid Terraform root")
    result = {key: required(key) for key in (
        "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")}
    if not SHA.fullmatch(result["GITHUB_SHA"]):
        raise ValueError("Invalid release SHA")
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        if not re.fullmatch(r"[1-9][0-9]*", result[key]):
            raise ValueError("Invalid run identity")
    result["scope"] = scope
    return result


def blob_name(ctx: dict, suffix: str) -> str:
    return f"{ctx['GITHUB_RUN_ID']}/{ctx['GITHUB_RUN_ATTEMPT']}/{ctx['scope']}/{suffix}"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> str:
    # Preserve Terraform's number precision and distinguish numbers from strings.
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(key) + ":" + canonical_json(value[key]) for key in sorted(value)) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(canonical_json, value)) + "]"
    return json.dumps(value, allow_nan=False, separators=(",", ":"))


def json_digest(value: object) -> str:
    return sha256(canonical_json(value).encode())


def run_private(*args: str) -> dict:
    process = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             check=False, text=True, encoding="utf-8")
    if process.returncode != 0:
        raise RuntimeError("Private plan storage operation failed; raw output withheld")
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("Private plan storage response is invalid") from None
    if not isinstance(result, dict):
        raise RuntimeError("Private plan storage response is invalid")
    return result


def backend_storage_account() -> str:
    backend = Path("backend.hcl.example").read_text(encoding="utf-8")
    state_accounts = re.findall(r'^\s*storage_account_name\s*=\s*"([a-z0-9]{3,24})"\s*$', backend, re.MULTILINE)
    if len(state_accounts) != 1:
        raise RuntimeError("Terraform State account is ambiguous")
    return state_accounts[0]


def storage() -> tuple[str, str]:
    account, container = required("TF_PLAN_STORAGE_ACCOUNT"), required("TF_PLAN_STORAGE_CONTAINER")
    if not re.fullmatch(r"[a-z0-9]{3,24}", account) or not re.fullmatch(r"[a-z0-9-]{3,63}", container):
        raise ValueError("Invalid private plan storage coordinates")
    if container != "terraform-release-plans":
        raise RuntimeError("Plan custody requires the dedicated private container")
    if account != backend_storage_account():
        raise RuntimeError("Plan custody must use the isolated existing State account")
    account_details = run_private("az", "storage", "account", "show", "--name", account, "-o", "json")
    if (account_details.get("kind") != "StorageV2" or account_details.get("allowBlobPublicAccess") is not False
            or account_details.get("allowSharedKeyAccess") is not False):
        raise RuntimeError("Plan storage account privacy prerequisites are absent")
    blob_details = run_private("az", "storage", "account", "blob-service-properties", "show",
                               "--account-name", account, "-o", "json")
    if blob_details.get("isVersioningEnabled") is not True:
        raise RuntimeError("Plan storage account versioning is absent")
    resource_group = account_details.get("resourceGroup")
    if not isinstance(resource_group, str) or not resource_group:
        raise RuntimeError("Plan storage account resource group is unavailable")
    policy = run_private("az", "storage", "account", "management-policy", "show",
                         "--account-name", account, "--resource-group", resource_group, "-o", "json")
    rules = policy.get("policy", {}).get("rules", [])
    def expires_in_seven_days(rule: dict) -> bool:
        if (rule.get("enabled") is not True or rule.get("type") != "Lifecycle"
                or rule.get("definition", {}).get("filters", {}).get("prefixMatch") != ["terraform-release-plans/"]):
            return False
        actions = rule["definition"].get("actions", {})
        return (actions.get("baseBlob", {}).get("delete", {}).get("daysAfterModificationGreaterThan") == 7
                and actions.get("version", {}).get("delete", {}).get("daysAfterCreationGreaterThan") == 7)
    if not isinstance(rules, list) or not any(isinstance(rule, dict) and expires_in_seven_days(rule) for rule in rules):
        raise RuntimeError("Plan storage lifecycle retention rule is absent")
    details = run_private("az", "storage", "container", "show", "--account-name", account,
                          "--name", container, "--auth-mode", "login", "-o", "json")
    properties = details.get("properties")
    if not isinstance(properties, dict) or "publicAccess" not in properties or properties["publicAccess"] not in (None, ""):
        raise RuntimeError("Plan container must be private")
    return account, container


def blob_args(account: str, container: str, name: str) -> list[str]:
    return ["--account-name", account, "--container-name", container,
            "--name", name, "--auth-mode", "login", "-o", "json"]


def upload(account: str, container: str, name: str, path: Path) -> str:
    run_private("az", "storage", "blob", "upload", *blob_args(account, container, name),
                "--file", str(path), "--overwrite", "false", "--no-progress")
    details = run_private("az", "storage", "blob", "show", *blob_args(account, container, name))
    version = details.get("versionId")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise RuntimeError("Plan storage must return a blob version; enable versioning before use")
    return version


def download(account: str, container: str, name: str, version: str, path: Path) -> None:
    if not VERSION.fullmatch(version):
        raise ValueError("Invalid approved blob version")
    run_private("az", "storage", "blob", "download", *blob_args(account, container, name),
                "--version-id", version, "--file", str(path), "--overwrite", "false", "--no-progress")


def private_json(data: bytes, label: str) -> dict:
    try:
        value = json.loads(data, parse_float=Decimal)
    except (ValueError, RecursionError):
        raise RuntimeError(f"INFRA_INTEGRITY: invalid {label}; raw output withheld") from None
    if not isinstance(value, dict):
        raise RuntimeError(f"INFRA_INTEGRITY: invalid {label}; raw output withheld")
    return value


def snapshot_identity(state: dict) -> dict:
    if (state.get("version") != 4 or not isinstance(state.get("lineage"), str)
            or not state["lineage"] or type(state.get("serial")) is not int or state["serial"] < 0):
        raise RuntimeError("INFRA_INTEGRITY: Terraform State identity is unavailable")
    return {"lineage": state["lineage"], "serial": state["serial"]}


def normalize_check_results(state: dict) -> dict:
    # Terraform 1.17.2 serializes check addresses and their instance addresses
    # from Go maps, so repeated state pulls may list them in another order.
    checks = state.get("check_results")
    if checks is None:
        return state
    if not isinstance(checks, list):
        raise RuntimeError("INFRA_INTEGRITY: invalid State check results")
    ordered = []
    for check in checks:
        if not isinstance(check, dict):
            raise RuntimeError("INFRA_INTEGRITY: invalid State check record")
        objects = check.get("objects")
        if objects is not None:
            if not isinstance(objects, list):
                raise RuntimeError("INFRA_INTEGRITY: invalid State check objects")
            check = {**check, "objects": sorted(objects, key=canonical_json)}
        ordered.append(check)
    return {**state, "check_results": sorted(ordered, key=canonical_json)}


def state_identity() -> dict:
    process = subprocess.run(["terraform", "state", "pull"], capture_output=True, check=False)
    if process.returncode != 0:
        raise RuntimeError("INFRA_PREFLIGHT: Terraform State read failed; raw output withheld")
    state = private_json(process.stdout, "Terraform State")
    return {**snapshot_identity(state), "sha256": json_digest(normalize_check_results(state))}


def inspect_plan(plan_path: Path) -> dict:
    result = subprocess.run(["terraform", "show", "-json", str(plan_path)], capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError("INFRA_INTEGRITY: could not inspect saved plan; raw output withheld")
    plan = private_json(result.stdout, "saved plan JSON")
    if (plan.get("format_version") != "1.2" or plan.get("terraform_version") != TERRAFORM_VERSION
            or plan.get("complete") is not True or plan.get("errored") is not False
            or type(plan.get("applyable")) is not bool):
        raise RuntimeError("INFRA_INTEGRITY: saved plan is incomplete, errored or incompatible")
    return plan


def plan_snapshots(plan_path: Path) -> tuple[dict, dict]:
    # Pinned Terraform 1.17.2 local backend. Use the raw snapshots because
    # terraform show -json omits State metadata and provider-private fields.
    try:
        with ZipFile(plan_path) as archive:
            if any(archive.namelist().count(name) != 1 for name in ("tfstate-prev", "tfstate")):
                raise RuntimeError("INFRA_INTEGRITY: saved plan State snapshots are missing or ambiguous")
            previous = private_json(archive.read("tfstate-prev"), "previous State snapshot")
            observed = private_json(archive.read("tfstate"), "observed State snapshot")
    except (BadZipFile, NotImplementedError):
        raise RuntimeError("INFRA_INTEGRITY: saved plan archive is invalid") from None
    for snapshot in (previous, observed):
        if (snapshot.get("version") != 4 or snapshot.get("terraform_version") != TERRAFORM_VERSION
                or not isinstance(snapshot.get("outputs"), dict) or not isinstance(snapshot.get("resources"), list)):
            raise RuntimeError("INFRA_INTEGRITY: saved plan State snapshot is incompatible")
    return normalize_check_results(previous), normalize_check_results(observed)


def observation(snapshot: dict, persisted: dict) -> dict:
    if snapshot_identity(snapshot) != {key: persisted[key] for key in ("lineage", "serial")}:
        raise RuntimeError("INFRA_STATE_CHANGED: saved plan snapshot has a different lineage or serial")
    resources = {"managed": [], "data": []}
    for resource in snapshot["resources"]:
        if (not isinstance(resource, dict) or resource.get("mode") not in ("managed", "data")
                or not isinstance(resource.get("instances"), list)):
            raise RuntimeError("INFRA_INTEGRITY: saved plan resource snapshot is invalid")
        instances = []
        for instance in resource["instances"]:
            if not isinstance(instance, dict):
                raise RuntimeError("INFRA_INTEGRITY: saved plan instance snapshot is invalid")
            # Normal planning can update Terraform graph metadata even when
            # the provider returns the same values as a refresh-only walk.
            payload = {key: value for key, value in instance.items()
                       if key not in ("dependencies", "create_before_destroy", "sensitive_attributes")}
            instances.append(payload)
        resources[resource["mode"]].append({**resource, "instances": sorted(instances, key=canonical_json)})
    return {mode: json_digest(sorted(items, key=canonical_json)) for mode, items in resources.items()}


def approved_plan_evidence(plan_path: Path, plan: dict, persisted: dict) -> dict:
    previous, observed = plan_snapshots(plan_path)
    # A saved normal plan with no resource actions can still persist a refresh.
    # Exclude just snapshot headers when deciding whether there is State work.
    metadata = {"version", "terraform_version", "lineage", "serial"}
    state_changed = any(previous.get(key) != observed.get(key) for key in (previous.keys() | observed.keys()) - metadata)
    return {**observation(observed, persisted), "skip_apply": not plan["applyable"] and not state_changed}


def configuration_digest() -> str:
    root = Path.cwd()
    paths = sorted(path for path in root.iterdir() if path.is_file() and
                   (path.suffix in (".tf", ".tfvars") or path.name.endswith((".tf.json", ".tfvars.json")) or
                    path.name in (".terraform.lock.hcl", "backend.hcl.example")))
    if not paths or not (root / ".terraform.lock.hcl").exists():
        raise RuntimeError("Terraform configuration or provider lockfile is missing")
    content = [(path.name, sha256(path.read_bytes())) for path in paths]
    variables = {key: value for key, value in os.environ.items() if key.startswith("TF_VAR_")}
    return sha256(json.dumps({"files": content, "variables": variables},
                             sort_keys=True, separators=(",", ":")).encode())


def planning_inputs() -> dict:
    return {"state": state_identity(), "configuration_sha256": configuration_digest()}


def output(values: dict) -> None:
    target = Path(required("GITHUB_OUTPUT"))
    with target.open("a", encoding="utf-8") as stream:
        for key, value in values.items():
            stream.write(f"{key}={value}\n")


def summary(ctx: dict, plan_digest: str, plan_version: str,
            manifest_digest: str, manifest_version: str, expires: str) -> None:
    path = Path(required("GITHUB_STEP_SUMMARY"))
    with path.open("a", encoding="utf-8") as stream:
        stream.write("## Revisão privada do plano Terraform\n\n")
        stream.write(f"- Root: `{ctx['scope']}`; SHA: `{ctx['GITHUB_SHA']}`\n")
        stream.write(f"- Run/tentativa: `{ctx['GITHUB_RUN_ID']}` / `{ctx['GITHUB_RUN_ATTEMPT']}`\n")
        stream.write(f"- SHA-256 do binário: `{plan_digest}`\n")
        stream.write(f"- Versão do binário: `{plan_version}`\n")
        stream.write(f"- SHA-256 do manifesto privado: `{manifest_digest}`\n")
        stream.write(f"- Versão do manifesto: `{manifest_version}`\n")
        stream.write(f"- Validade UTC: `{expires}`\n")
        stream.write("- Plano integral: somente no contêiner privado; usar o procedimento PowerShell do runbook.\n")
        stream.write("- Aprovação do Environment vincula estes digests e esta tentativa; divergência bloqueia Apply.\n")


def seal(scope: str, plan_path: Path, inputs_path: Path) -> None:
    ctx = context(scope)
    if os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch" or os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise RuntimeError("Plan custody is limited to manual main releases")
    binary = plan_path.read_bytes()
    if not binary:
        raise RuntimeError("Empty Terraform plan")
    before = private_json(inputs_path.read_bytes(), "pre-plan inputs")
    inputs = planning_inputs()
    if inputs["state"] != before.get("state"):
        raise RuntimeError("INFRA_STATE_CHANGED: persisted State changed during planning; discard this plan")
    if inputs["configuration_sha256"] != before.get("configuration_sha256"):
        raise RuntimeError("INFRA_INTEGRITY: Terraform configuration changed during planning")
    reviewed = inspect_plan(plan_path)
    evidence = approved_plan_evidence(plan_path, reviewed, inputs["state"])
    created = plan_timestamp(reviewed)
    bounds = {"created_at": created.isoformat(), "expires_at": (created + MAX_AGE).isoformat()}
    require_fresh_window(bounds, datetime.now(timezone.utc))
    account, container = storage()
    plan_digest = sha256(binary)
    version = upload(account, container, blob_name(ctx, "plan.tfplan"), plan_path)
    manifest = {**ctx, **inputs, **bounds, "schema": MANIFEST_SCHEMA, "plan_sha256": plan_digest,
                "plan_version": version, "observation": evidence, "terraform_version": TERRAFORM_VERSION}
    encoded = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "manifest.json"
        path.write_bytes(encoded)
        manifest_version = upload(account, container, blob_name(ctx, "manifest.json"), path)
    digest = sha256(encoded)
    output({"plan_digest": plan_digest, "plan_version": version,
            "manifest_digest": digest, "manifest_version": manifest_version})
    summary(ctx, plan_digest, version, digest, manifest_version, manifest["expires_at"])


def validate_manifest(manifest: dict, ctx: dict, expected: dict, current_state: dict,
                      current_config: str, now: datetime) -> None:
    if not isinstance(manifest, dict):
        raise RuntimeError("Approved plan manifest is invalid")
    for key in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "scope"):
        if manifest.get(key) != ctx[key]:
            raise RuntimeError("Approved plan context changed")
    if manifest.get("plan_sha256") != expected["plan_digest"] or manifest.get("plan_version") != expected["plan_version"]:
        raise RuntimeError("Approved plan identity changed")
    if manifest.get("state") != current_state:
        raise RuntimeError("INFRA_STATE_CHANGED: persisted State changed after planning")
    if manifest.get("configuration_sha256") != current_config:
        raise RuntimeError("INFRA_INTEGRITY: Terraform configuration changed after planning")
    evidence = manifest.get("observation")
    if (manifest.get("schema") != MANIFEST_SCHEMA or manifest.get("terraform_version") != TERRAFORM_VERSION
            or not isinstance(evidence, dict) or type(evidence.get("skip_apply")) is not bool
            or not all(isinstance(evidence.get(mode), str) and DIGEST.fullmatch(evidence[mode])
                       for mode in ("managed", "data"))):
        raise RuntimeError("INFRA_INTEGRITY: approved plan observation is missing or incompatible")
    require_fresh_window(manifest, now)


def require_fresh_window(manifest: dict, now: datetime) -> None:
    try:
        created = datetime.fromisoformat(manifest["created_at"])
        expires = datetime.fromisoformat(manifest["expires_at"])
    except (KeyError, ValueError, TypeError):
        raise RuntimeError("INFRA_INTEGRITY: approved plan time bounds are missing or invalid") from None
    if (created.tzinfo is None or expires.tzinfo is None or now < created
            or now + MIN_APPLY_START_WINDOW >= expires or expires - created != MAX_AGE):
        raise RuntimeError("Approved plan expired or has invalid time bounds")


def plan_timestamp(plan: dict) -> datetime:
    try:
        created = datetime.fromisoformat(plan["timestamp"])
    except (KeyError, ValueError, TypeError):
        raise RuntimeError("INFRA_INTEGRITY: saved plan timestamp is missing or invalid") from None
    return created


def restore(scope: str, destination: Path) -> None:
    ctx = context(scope)
    expected = {name: required("APPROVED_" + name.upper()) for name in
                ("plan_digest", "plan_version", "manifest_digest", "manifest_version")}
    if not DIGEST.fullmatch(expected["plan_digest"]) or not DIGEST.fullmatch(expected["manifest_digest"]):
        raise ValueError("Invalid approved digest")
    account, container = storage()
    with tempfile.TemporaryDirectory() as temporary:
        manifest_path = Path(temporary) / "manifest.json"
        download(account, container, blob_name(ctx, "manifest.json"), expected["manifest_version"], manifest_path)
        encoded = manifest_path.read_bytes()
        if sha256(encoded) != expected["manifest_digest"]:
            raise RuntimeError("Approved manifest digest changed")
        manifest = private_json(encoded, "approved manifest")
        validate_manifest(manifest, ctx, expected, state_identity(), configuration_digest(),
                          datetime.now(timezone.utc))
        download(account, container, blob_name(ctx, "plan.tfplan"), expected["plan_version"], destination)
    if sha256(destination.read_bytes()) != expected["plan_digest"]:
        destination.unlink(missing_ok=True)
        raise RuntimeError("Approved Terraform binary plan digest changed")
    print("Approved private Terraform plan restored and verified for this run attempt.")


def start_apply(scope: str, plan_path: Path, log_path: Path) -> int:
    """Recheck the approved bytes and deadline immediately before spawning Terraform."""
    ctx = context(scope)
    expected = {name: required("APPROVED_" + name.upper()) for name in
                ("plan_digest", "plan_version", "manifest_digest", "manifest_version")}
    if not DIGEST.fullmatch(expected["plan_digest"]) or not DIGEST.fullmatch(expected["manifest_digest"]):
        raise ValueError("Invalid approved digest")
    if sha256(plan_path.read_bytes()) != expected["plan_digest"]:
        raise RuntimeError("Approved Terraform binary plan digest changed")
    account, container = storage()
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "manifest.json"
        download(account, container, blob_name(ctx, "manifest.json"), expected["manifest_version"], path)
        encoded = path.read_bytes()
        if sha256(encoded) != expected["manifest_digest"]:
            raise RuntimeError("Approved manifest digest changed")
        manifest = private_json(encoded, "approved manifest")
    verify_approval(scope, expected["plan_digest"])
    validate_manifest(manifest, ctx, expected, state_identity(), configuration_digest(), datetime.now(timezone.utc))
    require_unchanged_observation(manifest["observation"], manifest["state"])
    if state_identity() != manifest["state"]:
        raise RuntimeError("INFRA_STATE_CHANGED: persisted State changed during live verification")
    if configuration_digest() != manifest["configuration_sha256"]:
        raise RuntimeError("INFRA_INTEGRITY: Terraform configuration changed during live verification")
    local_head = subprocess.run(["git", "rev-parse", "HEAD"], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, check=False)
    remote_head = github_api(f"repos/{ctx['GITHUB_REPOSITORY']}/git/ref/heads/main")
    if (local_head.returncode != 0 or local_head.stdout.strip() != ctx["GITHUB_SHA"]
            or remote_head.get("object", {}).get("sha") != ctx["GITHUB_SHA"]):
        raise RuntimeError("Main revision changed before Terraform Apply")
    if sha256(plan_path.read_bytes()) != expected["plan_digest"]:
        raise RuntimeError("Approved Terraform binary plan digest changed during live verification")
    require_fresh_window(manifest, datetime.now(timezone.utc))
    if manifest["observation"]["skip_apply"]:
        print(f"INFRA_VERIFIED: {scope} has no pending actions; Apply skipped.")
        return 0
    with log_path.open("wb") as stream:
        result = subprocess.run(["terraform", "apply", "-json", "-auto-approve", "-input=false",
                                 "-lock-timeout=0s", "-no-color", str(plan_path)],
                                stdout=stream, stderr=subprocess.STDOUT, check=False)
    return result.returncode


def require_unchanged_observation(approved: dict, persisted: dict) -> None:
    # A refresh-only exit code describes the diff against persisted State.
    # The comparison below is against what the approved binary actually saw.
    with tempfile.TemporaryDirectory(prefix="terraform-release-observation-") as temporary:
        probe = Path(temporary) / "observation.tfplan"
        result = subprocess.run(["terraform", "plan", "-refresh-only", "-json", "-detailed-exitcode",
                                 "-input=false", "-lock-timeout=0s", "-no-color", f"-out={probe}"],
                                capture_output=True, check=False)
        if result.returncode not in (0, 2):
            diagnostics = importlib.import_module("terraform-plan-diagnostics")
            categories = sorted({item["category"] for item in diagnostics.analyze(
                result.stdout.decode("utf-8", errors="replace").splitlines(), set())})
            detail = ", ".join(categories) or "unclassified"
            raise RuntimeError(f"INFRA_PREFLIGHT: live observation failed ({detail}); raw output withheld")
        check = inspect_plan(probe)
        if check["applyable"] != (result.returncode == 2):
            raise RuntimeError("INFRA_INTEGRITY: live observation disagrees with Terraform exit status")
        previous, refreshed = plan_snapshots(probe)
        current = observation(refreshed, persisted)
        result_summary = (f"refresh-only exit {result.returncode}, "
                          f"resource drift reported: {bool(check.get('resource_drift'))}, "
                          f"root outputs changed: {previous['outputs'] != refreshed['outputs']}")
    different = [mode for mode in ("managed", "data") if current[mode] != approved[mode]]
    if different:
        modes = ", ".join(different)
        raise RuntimeError(f"INFRA_DRIFT: provider observation differs from the approved plan ({modes}; {result_summary})")
    print(f"INFRA_OBSERVATION: matches approved plan ({result_summary}).")


def github_api(path: str) -> object:
    token = required("GH_TOKEN")
    request = urllib.request.Request(f"https://api.github.com/{path.lstrip('/')}", headers={
        "Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "portfolio-terraform-plan-custody"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def verify_approval(scope: str, digest: str) -> None:
    ctx = context(scope)
    if not DIGEST.fullmatch(digest):
        raise ValueError("Invalid approved plan digest")
    environment = f"terraform-{scope}-review-dev"
    repo = ctx["GITHUB_REPOSITORY"]
    run = github_api(f"repos/{repo}/actions/runs/{ctx['GITHUB_RUN_ID']}")
    if (run.get("head_sha") != ctx["GITHUB_SHA"] or str(run.get("run_attempt")) != ctx["GITHUB_RUN_ATTEMPT"]
            or run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main"
            or run.get("repository", {}).get("full_name") != repo):
        raise RuntimeError("Plan approval run context changed")
    policy = os.environ.get("PLAN_APPROVAL_POLICY", "maintenance")
    if policy == "consolidated-release":
        if (run.get("path") != ".github/workflows/deploy-pages.yml" or ctx["GITHUB_RUN_ATTEMPT"] != "1"
                or os.environ.get("GITHUB_REF_PROTECTED") != "true"):
            raise RuntimeError("INFRA_AUTHORIZATION: consolidated approval requires a fresh protected Full dispatch")
        spec = importlib.util.spec_from_file_location("release_authorization", Path(__file__).with_name("release-authorization.py"))
        authorization = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(authorization)
        authorization.verify(ctx["GITHUB_SHA"])
        print(f"Consolidated human release approval verified for {scope} plan {digest}.")
        return
    if policy != "maintenance":
        raise RuntimeError("INFRA_AUTHORIZATION: unrecognized plan approval policy")
    approvals = github_api(f"repos/{repo}/actions/runs/{ctx['GITHUB_RUN_ID']}/approvals")
    if not isinstance(approvals, list):
        raise RuntimeError("Invalid plan approval response")
    reviewers = {item.get("user", {}).get("id") for item in approvals
                 if item.get("state") == "approved" and item.get("user", {}).get("type") == "User"
                 and isinstance(item.get("user", {}).get("id"), int)
                 and any(env.get("name") == environment for env in item.get("environments", []))}
    release_reviewers = {item.get("user", {}).get("id") for item in approvals
                         if item.get("state") == "approved" and item.get("user", {}).get("type") == "User"
                         and isinstance(item.get("user", {}).get("id"), int)
                         and any(env.get("name") == "release-dev" for env in item.get("environments", []))}
    if not reviewers or not release_reviewers:
        raise RuntimeError("Separate human release and plan approvals are missing")
    jobs = github_api(f"repos/{repo}/actions/runs/{ctx['GITHUB_RUN_ID']}/jobs?filter=all&per_page=100")
    if jobs.get("total_count") != len(jobs.get("jobs", [])):
        raise RuntimeError("Incomplete plan approval job evidence")
    name = f"Authorize {scope} plan"
    matches = [job for job in jobs["jobs"] if (job.get("name") == name
               or (scope == "diagnostics" and job.get("name", "").endswith(" / " + name)))
               and job.get("conclusion") == "success"
               and str(job.get("run_attempt")) == ctx["GITHUB_RUN_ATTEMPT"]]
    if len(matches) != 1:
        raise RuntimeError("Current attempt has no completed plan approval job")
    query = urllib.parse.urlencode({"environment": environment, "sha": ctx["GITHUB_SHA"], "per_page": "100"})
    deployments = github_api(f"repos/{repo}/deployments?{query}")
    found = 0
    for item in deployments:
        if (item.get("environment") != environment or item.get("sha") != ctx["GITHUB_SHA"]
                or item.get("ref") != "main" or item.get("task") != "deploy"
                or (item.get("performed_via_github_app") or {}).get("slug") != "github-actions"):
            continue
        statuses = github_api(f"repos/{repo}/deployments/{item['id']}/statuses?per_page=100")
        url = f"https://github.com/{repo}/actions/runs/{ctx['GITHUB_RUN_ID']}/job/{matches[0]['id']}"
        if any(status.get("state") == "success" and status.get("log_url") == url for status in statuses):
            found += 1
    if found != 1:
        raise RuntimeError("Plan review deployment is absent or ambiguous")
    print(f"Separate human {scope} plan approval verified for digest {digest}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("verify-storage", "capture-inputs", "seal", "restore", "verify-approval", "start-apply"):
        child = sub.add_parser(name)
        child.add_argument("--scope", choices=sorted(SCOPE), required=True)
        if name == "seal":
            child.add_argument("--plan", type=Path, required=True)
            child.add_argument("--inputs-before-plan", type=Path, required=True)
        elif name in ("capture-inputs", "restore"):
            child.add_argument("--destination", type=Path, required=True)
        elif name == "start-apply":
            child.add_argument("--plan", type=Path, required=True)
            child.add_argument("--log", type=Path, required=True)
        elif name == "verify-approval":
            child.add_argument("--digest", required=True)
    args = parser.parse_args()
    if args.command == "verify-storage":
        context(args.scope)
        storage()
        print("Private plan custody prerequisites verified.")
    elif args.command == "capture-inputs":
        context(args.scope)
        with args.destination.open("xb") as stream:
            stream.write(json.dumps(planning_inputs()).encode())
    elif args.command == "seal":
        seal(args.scope, args.plan, args.inputs_before_plan)
    elif args.command == "restore":
        restore(args.scope, args.destination)
    elif args.command == "start-apply":
        raise SystemExit(start_apply(args.scope, args.plan, args.log))
    else:
        verify_approval(args.scope, args.digest)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(f"Terraform plan custody rejected the operation: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
