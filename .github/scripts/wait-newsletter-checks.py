#!/usr/bin/env python3
"""Wait for required editorial pull-request checks using GitHub's REST API.

Unlike `gh pr checks --watch`, this avoids a long-lived GraphQL polling
session. An unavailable API never counts as a successful quality gate.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode

import quality_checks

REQUIRED_CHECKS = quality_checks.REQUIRED_CHECKS
POLL_SECONDS = 10
TIMEOUT_SECONDS = 40 * 60
API_RETRIES = 12
TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}


def evaluate_checks(payload: dict) -> tuple[str, str]:
    """Return (success|pending|failure, human-readable status).

    Duplicate check-runs can occur after reruns; use the newest run by ID.
    Optional third-party checks cannot satisfy a required context.
    """
    observed: dict[str, dict] = {}
    for run in payload.get("check_runs", []):
        if not isinstance(run, dict):
            continue
        name = run.get("name")
        app = run.get("app") or {}
        if name not in REQUIRED_CHECKS or app.get("id") != quality_checks.GITHUB_ACTIONS_APP_ID:
            continue
        if name not in observed or int(run.get("id") or 0) > int(observed[name].get("id") or 0):
            observed[name] = run

    pending = False
    failed = False
    summary = []
    for name in REQUIRED_CHECKS:
        run = observed.get(name)
        if run is None:
            state = "missing"
            pending = True
        elif run.get("status") != "completed":
            state = run.get("status") or "pending"
            pending = True
        else:
            state = run.get("conclusion") or "unknown"
            if state != "success":
                failed = True
        summary.append(f"{name}: {state}")

    return ("failure" if failed else "pending" if pending else "success"), "; ".join(summary)


def api_get(path: str, token: str) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "newsletter-quality-gates",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    for attempt in range(1, API_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code not in TRANSIENT_HTTP_CODES:
                raise
            if attempt == API_RETRIES:
                raise
            print(
                f"Temporary GitHub API error ({exc}); retrying "
                f"{attempt}/{API_RETRIES - 1}...",
                flush=True,
            )
            time.sleep(POLL_SECONDS)

    raise RuntimeError("GitHub API retries exhausted")


def workflow_evidence(fetch, repo, branch, sha, attempted):
    event = "workflow_dispatch" if attempted is not None else "pull_request"
    if attempted is not None and set(attempted) != set(quality_checks.WORKFLOW_CHECKS):
        raise RuntimeError("Missing an explicit editorial validation dispatch")
    query = urlencode({"branch": branch, "head_sha": sha, "event": event})
    runs = quality_checks.inventory(fetch, f"actions/runs?{query}", "workflow_runs")
    evidence = []
    pending = []
    for workflow in quality_checks.WORKFLOW_CHECKS:
        matches = [run for run in runs if quality_checks.eligible_run(run, workflow, repo, sha, branch, {event})
                   and (attempted is None or run["id"] == attempted[workflow])]
        selected = max(matches, key=lambda run: run["id"], default=None)
        if selected is None or selected.get("status") != "completed":
            pending.append(workflow)
        elif selected.get("conclusion") != "success":
            raise RuntimeError(f"Editorial validation failed for {workflow}")
        else:
            evidence.append((workflow, selected))
    if pending:
        return "pending", "Waiting for " + ", ".join(pending)

    selected_checks = set()
    for workflow, run in evidence:
        for job in quality_checks.require_run(fetch, workflow, run, sha):
            url = job.get("check_run_url", "")
            prefix = f"https://api.github.com/repos/{repo}/check-runs/"
            if not url.startswith(prefix) or not url.removeprefix(prefix).isdigit():
                raise RuntimeError(f"Missing Actions check identity for {job['name']}")
            selected_checks.add((int(url.removeprefix(prefix)), job["name"]))
    checks = quality_checks.inventory(fetch, f"commits/{sha}/check-runs?filter=all", "check_runs")
    return evaluate_checks({"check_runs": [check for check in checks
                                          if (check["id"], check["name"]) in selected_checks
                                          and check.get("head_sha") == sha]})


def wait_for_checks(repo: str, pr_number: str, token: str, expected_sha: str | None = None, *, attempted=None) -> None:
    if not repo or not pr_number or not token:
        raise SystemExit("Missing repository, PR number, or GitHub token.")

    def fetch(path):
        return api_get(f"repos/{repo}/{path}", token)

    pr = fetch(f"pulls/{pr_number}")
    head = pr.get("head") or {}
    head_sha, branch = head.get("sha", ""), head.get("ref", "")
    if (not quality_checks.SHA.fullmatch(head_sha) or not branch or pr.get("state") != "open"
            or pr.get("base", {}).get("ref") != "main" or (head.get("repo") or {}).get("full_name") != repo):
        raise SystemExit("Could not verify the open internal editorial pull request.")
    if expected_sha and head_sha != expected_sha:
        raise SystemExit("Pull request head changed during validation.")

    print(f"Waiting for required checks on PR #{pr_number} ({head_sha})...", flush=True)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    previous_summary = None

    while time.monotonic() < deadline:
        state, summary = workflow_evidence(fetch, repo, branch, head_sha, attempted)
        if summary != previous_summary:
            print(summary, flush=True)
            previous_summary = summary

        if state == "failure":
            raise SystemExit("A required quality gate did not pass.")
        if state == "success":
            current = fetch(f"pulls/{pr_number}")
            if current.get("state") != "open" or current.get("head", {}).get("sha") != head_sha:
                raise SystemExit("Pull request changed during validation.")
            print("All required editorial quality gates passed.", flush=True)
            return

        time.sleep(POLL_SECONDS)

    raise SystemExit("Timed out waiting for all required quality gates; merge blocked.")


def main() -> None:
    wait_for_checks(os.environ["GH_REPO"], os.environ["PR_NUMBER"], os.environ["GH_TOKEN"])


if __name__ == "__main__":
    main()
