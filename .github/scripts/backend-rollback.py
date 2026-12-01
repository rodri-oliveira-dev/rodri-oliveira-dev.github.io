"""Select the effectively deployed backend from durable GitHub evidence."""

from __future__ import annotations

import importlib.util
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
SHA = re.compile(r"[0-9a-f]{40}")
RUN_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)")
WORKFLOW = ".github/workflows/deploy-pages.yml"
BACKEND_JOB = "Deploy and verify notifications backend"


def read(repo: str, endpoint: str):
    return json.loads(release.api(repo, endpoint))


def candidate(repo: str, current_sha: str) -> tuple[str, str, str]:
    deployments = read(repo, "deployments?environment=functions-dev&per_page=100")
    if not isinstance(deployments, list) or not deployments:
        raise RuntimeError("No durable backend deployment evidence")
    latest = max(deployments, key=lambda item: item["id"])
    sha = latest.get("sha", "")
    if (latest.get("environment") != "functions-dev" or latest.get("ref") != "main"
            or latest.get("task") != "deploy" or not SHA.fullmatch(sha)
            or not isinstance(latest.get("id"), int)):
        raise RuntimeError("Latest backend deployment is untrusted")
    statuses = read(repo, f"deployments/{latest['id']}/statuses?per_page=100")
    if not isinstance(statuses, list) or not statuses or statuses[0].get("state") != "success":
        raise RuntimeError("Latest backend deployment did not succeed; manual recovery required")
    match = RUN_URL.fullmatch(str(statuses[0].get("log_url", "")))
    if not match or match.group(1) != repo:
        raise RuntimeError("Backend deployment has no trusted run binding")
    run_id = match.group(2)
    run = read(repo, f"actions/runs/{run_id}")
    if (run.get("repository", {}).get("full_name") != repo
            or run.get("event") != "workflow_dispatch"
            or run.get("head_branch") != "main" or run.get("head_sha") != sha
            or run.get("path") != WORKFLOW):
        raise RuntimeError("Backend deployment came from an incompatible workflow")
    jobs = read(repo, f"actions/runs/{run_id}/jobs?filter=latest&per_page=100")
    if jobs.get("total_count") != len(jobs.get("jobs", [])):
        raise RuntimeError("Incomplete backend job evidence")
    matches = [job for job in jobs["jobs"] if job.get("name") == BACKEND_JOB
               and str(job.get("id")) == match.group(3)]
    if len(matches) != 1 or matches[0].get("conclusion") != "success":
        raise RuntimeError("Backend deploy job did not succeed")
    for name in ("Deploy immutable package", "Smoke test"):
        steps = [step for step in matches[0].get("steps", []) if step.get("name") == name]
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
    return run_id, sha, digest


def main() -> None:
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    run_id, rollback_sha, digest = candidate(repo, sha)
    if sys.argv[1] == "verify":
        if (run_id != os.environ["ROLLBACK_RUN_ID"]
                or rollback_sha != os.environ["ROLLBACK_SHA"]
                or digest != os.environ["ROLLBACK_DIGEST"]):
            raise RuntimeError("Backend deployment changed after preflight")
    elif sys.argv[1] == "resolve":
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write(f"rollback_run_id={run_id}\nrollback_sha={rollback_sha}\nrollback_digest={digest}\n")
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write(f"- Backend rollback: run `{run_id}`, SHA `{rollback_sha}`, SHA-256 `{digest}`.\n")
    else:
        raise ValueError("Expected resolve or verify")


if __name__ == "__main__":
    main()
