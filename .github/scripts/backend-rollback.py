"""Select the effectively deployed backend from durable GitHub evidence."""

from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def sibling(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = sibling("site_release_for_rollback", "site-release.py")
package = sibling("function_release_for_rollback", "function-release.py")
gateway_policy = sibling("gateway_policy_for_rollback", "gateway-rollback-policy.py")
SHA = re.compile(r"[0-9a-f]{40}")
RUN_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)")
WORKFLOW = ".github/workflows/deploy-pages.yml"
BACKEND_JOB = "Deploy and verify notifications backend"


def read(repo: str, endpoint: str):
    return json.loads(release.api(repo, endpoint))


MUTATION_STEPS = ("Deploy immutable package", "Roll back failed backend deploy")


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


def has_masked_failure_contract(sha: str) -> bool:
    """Verify the historical workflow itself before interpreting masked conclusions."""
    result = subprocess.run(["git", "show", f"{sha}:{WORKFLOW}"],
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return False
    # Only the bound backend job is relevant. Require the exact outcome gate
    # and explicit failing command, not a generic failed job or skipped rollback.
    match = re.search(r"(?ms)^  backend_deploy:\n(.*?)(?=^  [a-z_]+:\n|\Z)", result.stdout)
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


def failed_protected_gateway_deploy(job: dict, sha: str, current_sha: str) -> bool:
    """Recognize a failed protected deploy without treating it as a successful baseline."""
    if sha == current_sha or subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, current_sha], check=False
    ).returncode != 0 or not gateway_policy.authenticated_rollback(sha):
        return False
    steps = job.get("steps", [])
    def conclusion(name: str) -> str | None:
        matches = [step for step in steps if step.get("name") == name]
        if len(matches) != 1 or matches[0].get("status") != "completed":
            return None
        return matches[0].get("conclusion")
    deploy = conclusion("Deploy immutable package")
    smoke = conclusion("Smoke test")
    if (conclusion("Roll back failed backend deploy") != "skipped"
            or conclusion("Verify result and preserve failure") != "failure"):
        return False
    if (deploy, smoke) in (("success", "failure"), ("failure", "skipped")):
        return True
    # GitHub exposes the adjusted conclusion, not the pre-continue-on-error
    # outcome. The historical failure-only gate proves that one operation failed.
    # This evidence permits a newly approved corrective Full, never a baseline.
    return ((deploy, smoke) in (("success", "success"), ("success", "skipped"))
            and has_masked_failure_contract(sha))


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
        if state == "success":
            if job.get("conclusion") != "success":
                raise RuntimeError("Backend deploy job did not succeed")
            return run_id, sha, job, recovery

        trusted_app = (deployment.get("performed_via_github_app") or {}).get("slug") == "github-actions"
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
                and job.get("status") == "completed" and job.get("conclusion") == "failure"
                and failed_protected_gateway_deploy(job, sha, current_sha)):
            recovery.append({"deployment_id": deployment["id"], "run_id": run_id,
                             "run_attempt": job["run_attempt"], "job_id": job["id"],
                             "sha": sha, "state": state})
            continue

        raise RuntimeError("Latest backend deployment did not succeed; manual recovery required")
    raise RuntimeError("No durable successful backend deployment evidence")


def candidate(repo: str, current_sha: str, *, current_run_id: str = "",
              current_attempt: int = 0, verifying: bool = False) -> tuple[str, str, str, str]:
    run_id, sha, job, recovery = deployed_backend(
        repo, current_sha, current_run_id=current_run_id,
        current_attempt=current_attempt, verifying=verifying,
    )
    for name in ("Deploy immutable package", "Smoke test"):
        steps = [step for step in job.get("steps", []) if step.get("name") == name]
        if len(steps) != 1 or steps[0].get("conclusion") != "success":
            raise RuntimeError(f"Missing successful backend step: {name}")
    if current_sha == sha or subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, current_sha], check=False
    ).returncode != 0:
        raise RuntimeError("Deployed backend is not a distinct ancestor of this release")
    artifacts = read(repo, f"actions/runs/{run_id}/artifacts?per_page=100")
    if artifacts.get("total_count") != len(artifacts.get("artifacts", [])):
        raise RuntimeError("Incomplete backend artifact evidence")
    artifact_name = f"notifications-function-{sha}"
    eligible = [item for item in artifacts["artifacts"]
                if item.get("name") == artifact_name and item.get("expired") is False
                and item.get("workflow_run", {}).get("id") == int(run_id)]
    if len(eligible) != 1:
        raise RuntimeError("Rollback package is missing, expired or ambiguous")
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(["gh", "run", "download", run_id, "--repo", repo,
                        "--name", artifact_name, "--dir", directory], check=True,
                       stdout=subprocess.DEVNULL)
        root = Path(directory)
        manifest = root / "manifest.json"
        archive = root / "notifications-function.zip"
        if package.verify(archive, manifest, sha) != sha:
            raise RuntimeError("Invalid rollback package")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if str(data.get("run_id")) != run_id:
            raise RuntimeError("Rollback manifest belongs to a different run")
        digest = data["sha256"]
    recovery_digest = hashlib.sha256(json.dumps(recovery, sort_keys=True).encode()).hexdigest()
    return run_id, sha, digest, recovery_digest


def main() -> None:
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    mode = sys.argv[1]
    if mode not in ("resolve", "verify"):
        raise ValueError("Expected resolve or verify")
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[1-9][0-9]*", run) or not re.fullmatch(r"[1-9][0-9]*", attempt):
        raise ValueError("Invalid current workflow run or attempt")
    if mode == "verify" and os.environ.get("GITHUB_JOB") != "backend_deploy":
        raise RuntimeError("Rollback verification must run in the backend deploy job")
    run_id, rollback_sha, digest, recovery_digest = candidate(
        repo, sha, current_run_id=run, current_attempt=int(attempt), verifying=mode == "verify",
    )
    if mode == "verify":
        if (run_id != os.environ["ROLLBACK_RUN_ID"]
                or rollback_sha != os.environ["ROLLBACK_SHA"]
                or digest != os.environ["ROLLBACK_DIGEST"]
                or recovery_digest != os.environ["ROLLBACK_RECOVERY_DIGEST"]):
            raise RuntimeError("Backend deployment changed after preflight")
    else:
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write(f"rollback_run_id={run_id}\nrollback_sha={rollback_sha}\nrollback_digest={digest}\n"
                      f"rollback_recovery_digest={recovery_digest}\n")
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write(f"- Backend rollback baseline: run `{run_id}`, SHA `{rollback_sha}`, SHA-256 `{digest}`.\n"
                      f"- Failed protected deployment evidence digest: `{recovery_digest}`. "
                      "A corrective Full still requires all release and plan approvals.\n")


if __name__ == "__main__":
    main()
