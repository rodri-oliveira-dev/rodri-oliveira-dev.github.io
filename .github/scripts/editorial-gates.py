"""Require the same editorial PR checks with either automation token."""
from __future__ import annotations

import os
import subprocess
import time
from datetime import datetime, timezone

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("editorial_checks", Path(__file__).with_name("wait-newsletter-checks.py"))
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

WORKFLOWS = (
    "site-validation.yml", "seo-validation.yml", "accessibility.yml",
    "lighthouse.yml", "actions-security.yml", "adr-guard.yml",
    "terraform-validation.yml", "deploy-pages.yml",
)


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def candidate(repo, number, branch, token):
    pr = checks.api_get(f"repos/{repo}/pulls/{number}", token)
    if (pr.get("state") != "open" or pr.get("base", {}).get("ref") != "main"
            or pr.get("head", {}).get("ref") != branch
            or (pr.get("head", {}).get("repo") or {}).get("full_name") != repo):
        raise RuntimeError("Editorial PR origin, branch or base changed")
    sha = pr.get("head", {}).get("sha", "")
    if len(sha) != 40:
        raise RuntimeError("Invalid editorial PR head SHA")
    return sha


def dispatched_run(repo, workflow, branch, sha, started, token):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        data = checks.api_get(
            f"repos/{repo}/actions/workflows/{workflow}/runs?branch={branch}&head_sha={sha}&event=workflow_dispatch&per_page=30",
            token,
        )
        matches = [run for run in data.get("workflow_runs", [])
                   if run.get("head_sha") == sha and run.get("event") == "workflow_dispatch"
                   and run.get("created_at", "") >= started]
        if matches:
            return max(matches, key=lambda run: run["id"])["id"]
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
            gh(*args)
        for workflow in WORKFLOWS:
            run_id = dispatched_run(repo, workflow, branch, sha, started, token)
            gh("run", "watch", str(run_id), "--repo", repo, "--exit-status")
        checks.wait_for_checks(repo, number, token, sha)
    if candidate(repo, number, branch, token) != sha:
        raise RuntimeError("Editorial PR head changed after quality gates")
    print(f"All editorial gates passed for PR #{number} at {sha}")


if __name__ == "__main__":
    main()
