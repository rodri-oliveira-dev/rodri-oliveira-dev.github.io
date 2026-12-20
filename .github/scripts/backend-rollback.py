"""Select the effectively deployed backend from durable GitHub evidence."""

from __future__ import annotations

import hashlib
import http.client
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


def sibling(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = sibling("site_release_for_rollback", "site-release.py")
package = sibling("function_release_for_rollback", "function-release.py")
gateway_policy = sibling("gateway_policy_for_rollback", "gateway-rollback-policy.py")
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
RUN_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)")
WORKFLOW = ".github/workflows/deploy-pages.yml"
BACKEND_JOB = "Deploy and verify notifications backend"


def read(repo: str, endpoint: str):
    return json.loads(release.api(repo, endpoint))


MUTATION_STEPS = ("Deploy immutable package", "Roll back failed backend deploy")
ROLLBACK_CHECKS = "Verify restored backend health and origin protection"
ROLLBACK_RECORD = "Record verified rollback"
ROLLBACK_UPLOAD = "Upload verified rollback"
# Exact workflow whose rollback health assertion predates a standalone check.
LEGACY_WORKFLOW_DIGEST = "1a15e15d77df7035d19bc5966a5292f9e513e92c540352fd6f46a8286e3e9fe6"
LEGACY_VERIFY_GROUP = ('##[group]Run python3 .github/scripts/function-release.py verify '
                       '"$RUNNER_TEMP/current-package/notifications-function.zip" '
                       '"$RUNNER_TEMP/current-package/manifest.json" --revision "$RELEASE_SHA"')
LEGACY_HEALTH_GROUP = ('##[group]Run if [ -n "$ROLLBACK_RUN_ID" ]; then curl --fail --silent --show-error '
                       '--retry 8 --retry-delay 5 --retry-all-errors --max-time 15 "$HEALTH_URL" '
                       '| jq -e \'.status == "healthy"\' >/dev/null; fi')
LEGACY_HEALTH_MARKER = ("Backend release failed; automatic rollback ran only if the prior package retained "
                        "gateway authentication. Otherwise roll forward under a new approved release.")
LEGACY_LOG_LIMIT = 2_097_152
LEGACY_LOG_TIMEOUT = 15


class LegacyLogError(RuntimeError):
    def __init__(self, detail: str):
        super().__init__(f"Legacy rollback logs: {detail}; manual recovery required")


class NoRedirect(HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        # Leave even malformed Location headers for the resolver to classify.
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def open_log_response(opener, request: Request):
    try:
        return opener.open(request, timeout=LEGACY_LOG_TIMEOUT)
    except HTTPError as response:
        # Inspect the status and close the response without reading an error body.
        return response


def legacy_log_bytes(repo: str, job_id: int) -> bytes:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise LegacyLogError("authorization token missing")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, flags=re.ASCII) or type(job_id) is not int or job_id <= 0:
        raise LegacyLogError("invalid job identity")
    opener = build_opener(NoRedirect)
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    request = Request(f"https://api.github.com/repos/{repo}/actions/jobs/{job_id}/logs", headers=headers)
    stage = "GitHub API"
    try:
        with open_log_response(opener, request) as response:
            status = response.status
            if status == 429 or (status == 403 and (
                response.headers.get("X-RateLimit-Remaining") == "0" or response.headers.get("Retry-After")
            )):
                raise LegacyLogError(f"GitHub API rate limit (HTTP {status})")
            if status in (401, 403):
                raise LegacyLogError(f"GitHub API authorization failed (HTTP {status})")
            if status != 302:
                reason = "unexpected redirect" if 300 <= status < 400 else "log unavailable"
                raise LegacyLogError(f"GitHub API {reason} (HTTP {status})")
            locations = response.headers.get_all("Location", [])

        if len(locations) != 1 or not re.fullmatch(r"[\x21-\x7e]+", locations[0]):
            raise LegacyLogError("missing or invalid GitHub API redirect (HTTP 302)")
        try:
            target = urlsplit(locations[0])
            valid_target = (target.scheme == "https" and target.hostname and target.port in (None, 443)
                            and target.username is None and not target.fragment and target.path.startswith("/"))
        except ValueError:
            valid_target = False
        if not valid_target:
            raise LegacyLogError("invalid GitHub API redirect (HTTP 302)")

        # The API provides a short-lived signed URL. Keep the bearer token on the API request.
        stage = "signed log download"
        request = Request(locations[0], headers={"Accept-Encoding": "identity"})
        with open_log_response(opener, request) as response:
            status = response.status
            if status != 200:
                rejected = 300 <= status < 400 or status in (401, 403)
                reason = "redirect rejected" if rejected else "unavailable"
                raise LegacyLogError(f"{stage} {reason} (HTTP {status})")
            lengths = response.headers.get_all("Content-Length", [])
            if len(lengths) > 1 or (lengths and not re.fullmatch(r"[0-9]+", lengths[0])):
                raise LegacyLogError("invalid log content length (HTTP 200)")
            # Compare the decimal header without converting an unbounded integer.
            length = (lengths[0].lstrip("0") or "0") if lengths else None
            limit = str(LEGACY_LOG_LIMIT)
            if length is not None and (len(length), length) > (len(limit), limit):
                raise LegacyLogError(f"size exceeds {LEGACY_LOG_LIMIT} bytes (HTTP 200)")
            if (not response.headers.get("Content-Type") or response.headers.get_content_type() != "text/plain"
                    or response.headers.get("Content-Encoding", "identity").lower() != "identity"):
                raise LegacyLogError("invalid log content type or encoding (HTTP 200)")
            body = response.read(LEGACY_LOG_LIMIT + 1)
            if len(body) > LEGACY_LOG_LIMIT:
                raise LegacyLogError(f"size exceeds {LEGACY_LOG_LIMIT} bytes (HTTP 200)")
            if not body or (length is not None and str(len(body)) != length):
                raise LegacyLogError("empty or incomplete log content (HTTP 200)")
            return body
    except TimeoutError:
        raise LegacyLogError(f"{stage} timed out") from None
    except URLError as error:
        reason = "timed out" if isinstance(error.reason, TimeoutError) else "unavailable (transport error)"
        raise LegacyLogError(f"{stage} {reason}") from None
    except http.client.IncompleteRead:
        raise LegacyLogError("incomplete log content (HTTP 200)") from None
    except (OSError, http.client.HTTPException, ValueError):
        raise LegacyLogError(f"{stage} unavailable (transport error)") from None


def all_run_jobs(repo: str, run_id: str) -> list[dict]:
    """Read a complete, consistent set of jobs across all run attempts."""
    jobs = []
    seen = set()
    total = None
    page = 1
    page_size = 100
    while True:
        response = read(repo, f"actions/runs/{run_id}/jobs?filter=all&per_page={page_size}&page={page}")
        if not isinstance(response, dict):
            raise RuntimeError("Incomplete backend job evidence")
        count = response.get("total_count")
        batch = response.get("jobs")
        if type(count) is not int or count < 0 or not isinstance(batch, list):
            raise RuntimeError("Incomplete backend job evidence")
        if total is None:
            total = count
        if count != total or len(batch) != min(page_size, total - len(jobs)):
            raise RuntimeError("Incomplete backend job evidence")
        for job in batch:
            if not isinstance(job, dict) or type(job.get("id")) is not int:
                raise RuntimeError("Incomplete backend job evidence")
            if job["id"] in seen:
                raise RuntimeError("Ambiguous backend job evidence")
            seen.add(job["id"])
            jobs.append(job)
        if len(jobs) == total:
            return jobs
        page += 1


def bound_job(repo: str, deployment: dict, status: dict) -> tuple[str, dict, dict]:
    match = RUN_URL.fullmatch(str(status.get("log_url", "")))
    if not match or match.group(1) != repo:
        raise RuntimeError("Backend deployment has no trusted run binding")
    run_id = match.group(2)
    run = read(repo, f"actions/runs/{run_id}")
    if (run.get("repository", {}).get("full_name") != repo
            or run.get("event") != "workflow_dispatch"
            or run.get("head_branch") != "main" or run.get("head_sha") != deployment["sha"]
            or run.get("path") != WORKFLOW):
        raise RuntimeError("Backend deployment came from an incompatible workflow")
    # A rerun must not erase the evidence of an earlier attempt.
    jobs = all_run_jobs(repo, run_id)
    matches = [job for job in jobs if str(job.get("id")) == match.group(3)]
    if len(matches) != 1 or matches[0].get("name") != BACKEND_JOB:
        raise RuntimeError("Backend deployment has no trusted job binding")
    job = matches[0]
    if (str(job.get("run_id")) != run_id
            or not isinstance(job.get("run_attempt"), int)
            or not isinstance(run.get("run_attempt"), int)
            or not 1 <= job["run_attempt"] <= run["run_attempt"]):
        raise RuntimeError("Backend deployment has no trusted attempt binding")
    return run_id, run, job


def was_not_deployed(job: dict) -> bool:
    # Missing, cancelled or unsuccessful steps are not evidence of no mutation.
    for name in (*MUTATION_STEPS, "Smoke test"):
        steps = [step for step in job.get("steps", []) if step.get("name") == name]
        if (len(steps) != 1 or steps[0].get("status") != "completed"
                or steps[0].get("conclusion") != "skipped"):
            return False
    return True


def workflow_source(sha: str) -> str:
    result = subprocess.run(["git", "show", f"{sha}:{WORKFLOW}"],
                            capture_output=True, text=True, encoding="utf-8", check=False)
    return result.stdout if result.returncode == 0 else ""


def has_masked_failure_contract(sha: str) -> bool:
    """Verify the historical workflow itself before interpreting masked conclusions."""
    # Only the bound backend job is relevant. Require the exact outcome gate
    # and explicit failing command, not a generic failed job or skipped rollback.
    match = re.search(r"(?ms)^  backend_deploy:\n(.*?)(?=^  [a-z_]+:\n|\Z)", workflow_source(sha))
    if not match:
        return False
    job = match.group(1)
    deploy = re.search(r"(?m)^      - name: Deploy immutable package\n        id: deploy\n        continue-on-error: true$", job)
    smoke = re.search(r"(?m)^      - name: Smoke test\n        id: smoke\n        if: steps\.deploy\.outcome == 'success'\n        continue-on-error: true$", job)
    final = re.search(r"(?ms)^      - name: Verify result and preserve failure\n(.*?)(?=^      - name:|\Z)", job)
    if not (deploy and smoke and final):
        return False
    gate = "if: ${{ !cancelled() && (steps.deploy.outcome == 'failure' || steps.smoke.outcome == 'failure') }}"
    return (final.group(1).splitlines()[0].strip() == gate
            and any(line.strip() == "exit 1" for line in final.group(1).splitlines()))


def step_conclusion(job: dict, name: str) -> str | None:
    matches = [step for step in job.get("steps", []) if step.get("name") == name]
    if len(matches) != 1 or matches[0].get("status") != "completed":
        return None
    return matches[0].get("conclusion")


def failed_protected_gateway_deploy(job: dict, sha: str, current_sha: str, *, rollback: str = "skipped") -> bool:
    """Recognize a failed protected deploy without treating it as a successful baseline."""
    if sha == current_sha or subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, current_sha], check=False
    ).returncode != 0 or not gateway_policy.authenticated_rollback(sha):
        return False
    deploy = step_conclusion(job, "Deploy immutable package")
    smoke = step_conclusion(job, "Smoke test")
    if (step_conclusion(job, "Roll back failed backend deploy") != rollback
            or step_conclusion(job, "Verify result and preserve failure") != "failure"):
        return False
    if (deploy, smoke) in (("success", "failure"), ("failure", "skipped")):
        return True
    # GitHub exposes the adjusted conclusion, not the pre-continue-on-error
    # outcome. The historical failure-only gate proves that one operation failed.
    # This evidence permits a newly approved corrective Full, never a baseline.
    return ((deploy, smoke) in (("success", "success"), ("success", "skipped"))
            and has_masked_failure_contract(sha))


def artifact(repo: str, run_id: str, name: str, directory: str) -> None:
    response = read(repo, f"actions/runs/{run_id}/artifacts?per_page=100")
    if response.get("total_count") != len(response.get("artifacts", [])):
        raise RuntimeError("Incomplete backend artifact evidence")
    eligible = [item for item in response["artifacts"]
                if item.get("name") == name and item.get("expired") is False
                and item.get("workflow_run", {}).get("id") == int(run_id)]
    if len(eligible) != 1:
        raise RuntimeError("Rollback artifact is missing, expired or ambiguous")
    subprocess.run(["gh", "run", "download", run_id, "--repo", repo,
                    "--name", name, "--dir", directory], check=True, stdout=subprocess.DEVNULL)


def verified_package(directory: Path, sha: str, run_id: str) -> str:
    manifest = directory / "manifest.json"
    if package.verify(directory / "notifications-function.zip", manifest, sha) != sha:
        raise RuntimeError("Invalid rollback package")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if str(data.get("run_id")) != run_id:
        raise RuntimeError("Rollback manifest belongs to a different run")
    return data["sha256"]


def legacy_receipt(log: str) -> dict:
    """Read only the runner's fixed markers and three non-secret package fields."""
    lines = [re.sub(r"\x1b\[[0-9;]*m", "", line.partition(" ")[2]) for line in log.splitlines()]

    def group(marker):
        starts = [index for index, line in enumerate(lines) if line == marker]
        if len(starts) != 1:
            raise RuntimeError("Missing or ambiguous legacy rollback logs")
        start = starts[0]
        end = lines.index("##[endgroup]", start + 1) if "##[endgroup]" in lines[start + 1:] else len(lines)
        if end == len(lines) or any(line.startswith("##[group]") for line in lines[start + 1:end]):
            raise RuntimeError("Incomplete legacy rollback logs")
        return start, end, lines[start + 1:end]

    def value(key, pattern, block):
        prefix = f"  {key}: "
        matches = [line.removeprefix(prefix) for line in block if line.startswith(prefix)]
        if len(matches) != 1 or not pattern.fullmatch(matches[0]):
            raise RuntimeError("Invalid legacy rollback package binding")
        return matches[0]

    _, verified_end, verified = group(LEGACY_VERIFY_GROUP)
    health_start, health_end, health = group(LEGACY_HEALTH_GROUP)
    # The real marker is emitted after the shell preamble; the printed shell
    # script contains the same text, even when the health assertion fails.
    if (verified_end >= health_start or lines[health_end + 1:health_end + 2] != [LEGACY_HEALTH_MARKER]
            or health.count("shell: /usr/bin/bash -e {0}") != 1):
        raise RuntimeError("Legacy post-rollback health check is indeterminate")
    id_pattern = re.compile(r"[1-9][0-9]*")
    run_id = value("ROLLBACK_RUN_ID", id_pattern, verified)
    if value("ROLLBACK_RUN_ID", id_pattern, health) != run_id:
        raise RuntimeError("Legacy health check is not bound to the restored package")
    return {"run_id": run_id, "sha": value("ROLLBACK_SHA", SHA, verified),
            "sha256": value("ROLLBACK_DIGEST", DIGEST, verified)}


def restored_package(repo: str, run_id: str, run: dict, job: dict, sha: str) -> dict:
    """Read the rollback proof of this failed attempt, independently of the baseline."""
    required = ("Verify package lineage", "Reject anonymous backend package as automatic rollback",
                "Verify approval before backend deployment", "Recheck approved revision before backend deploy")
    if (run.get("conclusion") != "failure" or job["run_attempt"] != run["run_attempt"]
            or step_conclusion(job, "Record successful backend deployment time") != "skipped"
            or any(step_conclusion(job, name) != "success" for name in required)):
        raise RuntimeError("Rollback approval or attempt evidence is incomplete; manual recovery required")

    durable_steps = (ROLLBACK_CHECKS, ROLLBACK_RECORD, ROLLBACK_UPLOAD)
    if all(step_conclusion(job, name) == "success" for name in durable_steps):
        attempt = job["run_attempt"]
        with tempfile.TemporaryDirectory() as directory:
            artifact(repo, run_id, f"backend-rollback-{run_id}-{attempt}", directory)
            receipt = json.loads((Path(directory) / "rollback.json").read_text(encoding="utf-8"))
        if (not isinstance(receipt, dict) or receipt.get("run_id") != run_id
                or receipt.get("attempt") != str(attempt)
                or receipt.get("sha") != sha or receipt.get("scope") != "package-only"):
            raise RuntimeError("Rollback receipt does not match the failed deployment")
        restored = receipt.get("restored")
    elif (any(step.get("name") in durable_steps for step in job.get("steps", []))
          or hashlib.sha256(workflow_source(sha).encode()).hexdigest() != LEGACY_WORKFLOW_DIGEST):
        raise RuntimeError("Post-rollback verification is incomplete; manual recovery required")
    else:
        log = legacy_log_bytes(repo, job["id"])
        try:
            restored = legacy_receipt(log.decode("utf-8"))
        except UnicodeDecodeError:
            raise LegacyLogError("invalid UTF-8 log content (HTTP 200)") from None
        except RuntimeError as error:
            raise LegacyLogError(f"invalid log evidence (HTTP 200): {error}") from None
        print(f"Legacy rollback log verified (API HTTP 302, download HTTP 200, {len(log)} bytes).", flush=True)
    if (not isinstance(restored, dict) or set(restored) != {"run_id", "sha", "sha256"}
            or any(not isinstance(value, str) for value in restored.values())
            or not re.fullmatch(r"[1-9][0-9]*", restored["run_id"])
            or not SHA.fullmatch(restored["sha"]) or not DIGEST.fullmatch(restored["sha256"])):
        raise RuntimeError("Invalid restored package identity")
    package.verify_lineage(sha, restored["sha"])
    if not gateway_policy.authenticated_rollback(restored["sha"]):
        raise RuntimeError("Restored package did not preserve gateway authentication")
    return restored


def current_predeploy_job(job: dict) -> bool:
    # This is called only from the verify step of the bound, current backend job.
    # The jobs API may not yet list future steps; if present, none may have started.
    if job.get("status") != "in_progress" or job.get("conclusion") is not None:
        return False
    for name in (*MUTATION_STEPS, "Smoke test"):
        steps = [step for step in job.get("steps", []) if step.get("name") == name]
        if len(steps) > 1 or any(
            step.get("status") not in ("queued", "pending")
            or step.get("conclusion") is not None or step.get("started_at") is not None
            for step in steps
        ):
            return False
    return True


def deployed_backend(repo: str, current_sha: str, *, current_run_id: str = "",
                     current_attempt: int = 0, verifying: bool = False) -> tuple[str, str, dict, list[dict]]:
    deployments = read(repo, "deployments?environment=functions-dev&per_page=100")
    if not isinstance(deployments, list) or not deployments:
        raise RuntimeError("No durable backend deployment evidence")
    if any(not isinstance(item, dict) or type(item.get("id")) is not int for item in deployments):
        raise RuntimeError("Untrusted backend deployment list")
    if len({item["id"] for item in deployments}) != len(deployments):
        raise RuntimeError("Ambiguous backend deployment list")

    own_deployment_seen = False
    recovery = []
    for deployment in sorted(deployments, key=lambda item: item["id"], reverse=True):
        sha = deployment.get("sha", "")
        if (deployment.get("environment") != "functions-dev" or deployment.get("ref") != "main"
                or deployment.get("task") != "deploy" or not SHA.fullmatch(sha)):
            raise RuntimeError("Latest backend deployment is untrusted")
        statuses = read(repo, f"deployments/{deployment['id']}/statuses?per_page=100")
        if not isinstance(statuses, list) or not statuses:
            raise RuntimeError("Latest backend deployment has no status; manual recovery required")
        status = statuses[0]
        state = status.get("state")
        run_id, run, job = bound_job(repo, deployment, status)
        trusted_app = (deployment.get("performed_via_github_app") or {}).get("slug") == "github-actions"
        if state == "success":
            if not trusted_app or job.get("conclusion") != "success":
                raise RuntimeError("Backend deploy job did not succeed")
            return run_id, sha, job, recovery

        same_run = run_id == current_run_id
        same_attempt = same_run and job["run_attempt"] == current_attempt
        if (trusted_app and verifying and same_attempt and sha == current_sha
                and run["run_attempt"] == current_attempt
                and run.get("status") == "in_progress"
                and state in ("queued", "pending", "in_progress")
                and current_predeploy_job(job)):
            if own_deployment_seen:
                raise RuntimeError("Ambiguous current backend deployment")
            own_deployment_seen = True
            print(f"Ignoring current pre-deploy record {deployment['id']} (run {run_id}, attempt {current_attempt})")
            continue

        prior_completed_run = not same_run and run.get("status") == "completed"
        prior_attempt = (same_run and run["run_attempt"] == current_attempt
                         and job["run_attempt"] < current_attempt)
        if (trusted_app and state in ("failure", "error")
                and (prior_completed_run or prior_attempt)
                and job.get("status") == "completed"
                and job.get("conclusion") in ("failure", "cancelled")
                and was_not_deployed(job)):
            print(f"Ignoring proven non-mutating failed deployment {deployment['id']} (run {run_id}, attempt {job['run_attempt']})")
            continue

        if (trusted_app and state in ("failure", "error")
                and prior_completed_run and run.get("status") == "completed"
                and job.get("status") == "completed" and job.get("conclusion") == "failure"):
            evidence = {"deployment_id": deployment["id"], "run_id": run_id,
                        "run_attempt": job["run_attempt"], "job_id": job["id"],
                        "sha": sha, "state": state}
            if failed_protected_gateway_deploy(job, sha, current_sha):
                recovery.append(evidence)
                continue
            if failed_protected_gateway_deploy(job, sha, current_sha, rollback="success"):
                evidence["restored"] = restored_package(repo, run_id, run, job, sha)
                recovery.append(evidence)
                continue

        raise RuntimeError("Latest backend deployment did not succeed; manual recovery required")
    raise RuntimeError("No durable successful backend deployment evidence")


def active_package(repo: str, current_sha: str, *, current_run_id: str = "",
                   current_attempt: int = 0, verifying: bool = False) -> tuple[str, str, str, str]:
    run_id, sha, job, recovery = deployed_backend(
        repo, current_sha, current_run_id=current_run_id,
        current_attempt=current_attempt, verifying=verifying,
    )
    for name in ("Deploy immutable package", "Smoke test"):
        steps = [step for step in job.get("steps", []) if step.get("name") == name]
        if len(steps) != 1 or steps[0].get("conclusion") != "success":
            raise RuntimeError(f"Missing successful backend step: {name}")
    if current_sha != sha and subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, current_sha], check=False
    ).returncode != 0:
        raise RuntimeError("BACKEND_LINEAGE: deployed backend is outside the selected release ancestry")
    with tempfile.TemporaryDirectory() as directory:
        artifact(repo, run_id, f"notifications-function-{sha}", directory)
        digest = verified_package(Path(directory), sha, run_id)
    expected = {"run_id": run_id, "sha": sha, "sha256": digest}
    if any(item["restored"] != expected for item in recovery if "restored" in item):
        raise RuntimeError("Restored package does not match the last successful backend deployment")
    if current_sha == sha:
        if recovery:
            raise RuntimeError("BACKEND_RECOVERY: intervening failed deployments prevent reuse of this package")
        jobs = [row for row in all_run_jobs(repo, run_id) if row.get("run_attempt") == job["run_attempt"]]
        migration_jobs = {"Verify named Azure Function Keys after backend deploy",
                          "Verify Worker secrets and 100 percent deployment",
                          "Confirm owner-controlled registration and cancellation"}
        preflight = [row for row in jobs if row.get("name") == "Validate release candidate"
                     and row.get("conclusion") == "success"]
        acknowledgment = "Require explicit Function Key migration acknowledgment"
        disposition = step_conclusion(preflight[0], acknowledgment) if len(preflight) == 1 else None
        checks = [row for row in jobs if row.get("name") in migration_jobs]
        dispositions = {"skipped": "skipped", "success": "success"}
        if (disposition not in dispositions or len(checks) != len(migration_jobs)
                or {row["name"] for row in checks} != migration_jobs
                or any(row.get("conclusion") != dispositions[disposition] for row in checks)):
            raise RuntimeError("BACKEND_RECOVERY: Function Key migration disposition remains unproven")
    recovery_digest = hashlib.sha256(json.dumps(recovery, sort_keys=True).encode()).hexdigest()
    return run_id, sha, digest, recovery_digest


def candidate(repo: str, current_sha: str, **context) -> tuple[str, str, str, str]:
    result = active_package(repo, current_sha, **context)
    if result[1] == current_sha:
        raise RuntimeError("BACKEND_ROLLBACK: the active candidate is not a distinct rollback package")
    return result


def main() -> None:
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    mode = sys.argv[1]
    if mode not in ("resolve", "observe", "verify", "record", "reuse"):
        raise ValueError("Expected resolve, observe, verify, record or reuse")
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[1-9][0-9]*", run) or not re.fullmatch(r"[1-9][0-9]*", attempt):
        raise ValueError("Invalid current workflow run or attempt")
    if mode in ("verify", "record") and os.environ.get("GITHUB_JOB") != "backend_deploy":
        raise RuntimeError("Rollback verification must run in the backend deploy job")
    if mode == "record":
        temp = Path(os.environ["RUNNER_TEMP"])
        restored_sha, restored_run = os.environ["ROLLBACK_SHA"], os.environ["ROLLBACK_RUN_ID"]
        digest = verified_package(temp / "rollback-package", restored_sha, restored_run)
        if digest != os.environ["ROLLBACK_DIGEST"]:
            raise RuntimeError("Restored package checksum changed")
        receipt = {"run_id": run, "attempt": attempt, "sha": sha, "scope": "package-only",
                   "restored": {"run_id": restored_run, "sha": restored_sha, "sha256": digest}}
        (temp / "rollback.json").write_text(json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8")
        return
    resolve = active_package if mode in ("observe", "reuse") else candidate
    run_id, rollback_sha, digest, recovery_digest = resolve(
        repo, sha, current_run_id=run, current_attempt=int(attempt), verifying=mode == "verify",
    )
    if mode == "reuse":
        if (rollback_sha != sha or run_id != os.environ["ACTIVE_BACKEND_RUN"]
                or digest != os.environ["ACTIVE_BACKEND_DIGEST"]):
            raise RuntimeError("BACKEND_RECOVERY: active deployment or package changed after approval")
        return
    if mode == "verify":
        if (run_id != os.environ["ROLLBACK_RUN_ID"]
                or rollback_sha != os.environ["ROLLBACK_SHA"]
                or digest != os.environ["ROLLBACK_DIGEST"]
                or recovery_digest != os.environ["ROLLBACK_RECOVERY_DIGEST"]):
            raise RuntimeError("Backend deployment changed after preflight")
    else:
        reuse = rollback_sha == sha
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write(f"active_backend_run={run_id}\nactive_backend_sha={rollback_sha}\n"
                      f"active_backend_digest={digest}\nreuse_backend={str(reuse).lower()}\n")
            if not reuse:
                out.write(f"rollback_run_id={run_id}\nrollback_sha={rollback_sha}\nrollback_digest={digest}\n"
                          f"rollback_recovery_digest={recovery_digest}\n")
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            role = "candidato em produção, sem redeploy" if reuse else "baseline de rollback"
            out.write(f"- Backend ({role}) · run `{run_id}` · SHA `{rollback_sha}` · SHA-256 `{digest}`.\n"
                      f"- Digest das falhas reconciliadas `{recovery_digest}`.\n")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as error:
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with Path(summary).open("a", encoding="utf-8") as out:
                out.write(f"- {error}.\n")
        sys.exit(str(error))
