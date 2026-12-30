"""Require the same editorial PR checks with either automation token."""
from __future__ import annotations

import os
import subprocess
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

import importlib.util
from pathlib import Path

import quality_checks

spec = importlib.util.spec_from_file_location("editorial_checks", Path(__file__).with_name("wait-newsletter-checks.py"))
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

WORKFLOWS = tuple(quality_checks.WORKFLOW_CHECKS)


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def candidate(repo, number, branch, token):
    pr = checks.api_get(f"repos/{repo}/pulls/{number}", token)
    if (pr.get("state") != "open" or pr.get("base", {}).get("ref") != "main"
            or pr.get("head", {}).get("ref") != branch
            or (pr.get("head", {}).get("repo") or {}).get("full_name") != repo):
        raise RuntimeError("Editorial PR origin, branch or base changed")
    sha = pr.get("head", {}).get("sha", "")
    if not quality_checks.SHA.fullmatch(sha):
        raise RuntimeError("Invalid editorial PR head SHA")
    return sha


def dispatched_run(repo, workflow, branch, sha, started, token):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        query = urlencode({"branch": branch, "head_sha": sha, "event": "workflow_dispatch"})
        data = quality_checks.inventory(lambda path: checks.api_get(f"repos/{repo}/{path}", token),
                                        f"actions/workflows/{workflow}/runs?{query}", "workflow_runs")
        matches = [run for run in data if quality_checks.eligible_run(run, workflow, repo, sha, branch, {"workflow_dispatch"})
                   and (run.get("actor") or {}).get("id") == 41898282 and run.get("created_at", "") >= started]
        if len(matches) == 1:
            return matches[0]["id"]
        if matches:
            raise RuntimeError(f"Ambiguous editorial dispatch for {workflow} at {sha}")
        time.sleep(3)
    raise RuntimeError(f"Dispatched {workflow} run was not found for {sha}")


def main():
    repo, number, branch, token = (os.environ[name] for name in
                                   ("GH_REPO", "PR_NUMBER", "PR_BRANCH", "GH_TOKEN"))
    sha = candidate(repo, number, branch, token)
    if os.environ["DEDICATED_TOKEN"] == "true":
        checks.wait_for_checks(repo, number, token, sha)
    else:
        started = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        for workflow in WORKFLOWS:
            args = ["workflow", "run", workflow, "--repo", repo, "--ref", branch]
            if workflow == "site-validation.yml":
                args += ["-f", f"editorial_pr={number}"]
            elif workflow == "deploy-pages.yml":
                args += ["-f", "validation_only=true"]
            elif workflow == "terraform-validation.yml":
                args += ["-f", "operation=validate"]
            elif workflow == "edge-worker.yml":
                args += ["-f", "target=validate"]
            gh(*args)
        attempted = {workflow: dispatched_run(repo, workflow, branch, sha, started, token) for workflow in WORKFLOWS}
        checks.wait_for_checks(repo, number, token, sha, attempted=attempted)
    if candidate(repo, number, branch, token) != sha:
        raise RuntimeError("Editorial PR head changed after quality gates")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"sha={sha}\n")
    print(f"All editorial gates passed for PR #{number} at {sha}")


if __name__ == "__main__":
    main()
