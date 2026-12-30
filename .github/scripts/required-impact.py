"""Select and consolidate required checks for dependency-sensitive validation."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
DOC_PATH = re.compile(
    r"(?:docs/(?:adr|specs)/[A-Za-z0-9_.-]+\.md|\.github/AUTOMATION\.md|AGENTS\.md|README(?:\.en|\.es)?\.md|"
    r"docs/(?:release-workflows|agent-skills|information-classification|sonarcloud-integration)\.md)"
)
PWA_STEPS = (
    "Verify tested revision",
    "Verify installation, visited pages, offline fallback and reconnect",
    "Verify the Pages 404 document with and without a Service Worker",
    "Verify installed navigation and language resume",
    "Verify installation invitation, scrollable studies and library states",
    "Verify notification management states and responsive layout",
    "Verify article reading, code copying and offline styles",
    "Verify proposed security headers against site routes",
    "Verify analytics consent and network isolation",
    "Exercise the analytics containment prototype with a cached PWA",
)
PWA_CONTRACTS = (
    "Check PWA unit and source contracts",
    "Verify shared screen typography and responsive heading geometry",
    "Verify offline library and actionable fallback",
)
PWA_JOBS = {f"Offline scenarios ({browser})": PWA_STEPS + (PWA_CONTRACTS if browser == "chromium" else ())
            for browser in ("chromium", "firefox", "webkit")}
EDGE_JOBS = {"Edge gateway integration and contract validation": (
    "Verify tested revision",
    "Validate deployment authorization and PWA contracts",
    "Install Worker dependencies from lockfile",
    "Audit Worker dependencies, including build tools",
    "Build and test the isolated Worker",
    "Verify Azure origin contracts without Azure credentials",
    "Validate isolated route configuration without state access",
)}
REQUIRED_JOBS = {"pwa": PWA_JOBS, "edge": EDGE_JOBS}


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.PIPE, timeout=40)


def comparison(event, sha, payload):
    if not SHA.fullmatch(sha) or git("rev-parse", "HEAD").decode().strip() != sha:
        raise ValueError("Cannot verify the checkout revision")
    if event == "workflow_dispatch":
        return None
    if event == "pull_request":
        pr = payload.get("pull_request", {})
        base, head = pr.get("base", {}).get("sha", ""), pr.get("head", {}).get("sha", "")
        if (not SHA.fullmatch(base) or not SHA.fullmatch(head)
                or git("rev-list", "--parents", "-n", "1", sha).decode().split() != [sha, base, head]):
            raise ValueError("Cannot verify both parents of the PR merge revision")
        return base
    if event == "push":
        base = payload.get("before", "")
        if (not SHA.fullmatch(base) or base == "0" * 40 or payload.get("after") != sha
                or payload.get("forced")):
            raise ValueError("Cannot verify the push comparison range")
        git("merge-base", "--is-ancestor", base, sha)
        return base
    raise ValueError("Unrecognized validation event")


def docs_only(diff):
    """Accept only complete, regular-file changes to known internal prose."""
    if not diff:
        return True
    records = diff.split(b"\0")
    if records.pop() != b"" or len(records) % 2:
        raise ValueError("Incomplete Git diff")
    for metadata, path in zip(records[::2], records[1::2]):
        header = metadata.decode("ascii").split()
        if (len(header) != 5 or header[-1] not in {"A", "D", "M"}
                or not set(header[:2]) <= {":000000", ":100644", "000000", "100644"}
                or not DOC_PATH.fullmatch(path.decode("utf-8"))):
            return False
    return True


def select(event, sha, payload):
    try:
        base = comparison(event, sha, payload)
        if base is None:
            return "full", "Manual validation requests always run the full suite."
        delta = git("diff", "--raw", "-z", "--no-renames", "--no-ext-diff", "--ignore-submodules=none", base, sha, "--")
        mode = "noop" if docs_only(delta) else "full"
        scope = "Only verified internal documentation or an unchanged tree" if mode == "noop" else "Relevant or unclassified paths"
        return mode, f"{scope} in the full Git comparison `{base}` → `{sha}`."
    except (ValueError, OSError, subprocess.SubprocessError):
        return "full", "The comparison could not be proven. The full suite is required."


def verify_jobs(payload, required, sha, run, attempt):
    jobs = payload["jobs"]
    if payload["total_count"] != len(jobs):
        raise ValueError("Incomplete workflow job evidence")
    for name, steps in required.items():
        matches = [job for job in jobs if job.get("name") == name]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous job evidence for {name}")
        job = matches[0]
        if (job.get("head_sha") != sha or job.get("run_id") != run or job.get("run_attempt") != attempt
                or job.get("status") != "completed" or job.get("conclusion") != "success"):
            raise ValueError(f"Unsuccessful or mismatched job evidence for {name}")
        for step in steps:
            outcomes = [item.get("conclusion") for item in job.get("steps", []) if item.get("name") == step]
            if outcomes != ["success"]:
                raise ValueError(f"Missing or unsuccessful step {step} in {name}")


def consolidate(mode, selector_result, work_result, proof_sha, proof_attempt, sha, attempt):
    if selector_result != "success" or proof_sha != sha or proof_attempt != attempt:
        raise ValueError("Missing impact decision for this revision and attempt")
    if (mode, work_result) not in {("noop", "skipped"), ("full", "success")}:
        raise ValueError("Validation did not complete as required by the impact decision")


def append(variable, message):
    with Path(os.environ[variable]).open("a", encoding="utf-8") as stream:
        stream.write(message + "\n")


def main(command):
    event, sha, attempt = (os.environ[name] for name in ("GITHUB_EVENT_NAME", "GITHUB_SHA", "GITHUB_RUN_ATTEMPT"))
    if command == "select":
        payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        mode, reason = select(event, sha, payload)
        append("GITHUB_OUTPUT", f"mode={mode}\nsha={sha}\nattempt={attempt}")
        append("GITHUB_STEP_SUMMARY", reason)
        return
    mode, selector, work, proof_sha, proof_attempt = (os.environ[name] for name in (
        "VALIDATION_MODE", "SELECTOR_RESULT", "WORK_RESULT", "PROOF_SHA", "PROOF_ATTEMPT"))
    consolidate(mode, selector, work, proof_sha, proof_attempt, sha, attempt)
    if mode == "full":
        repo, head, run = (os.environ[name] for name in ("GITHUB_REPOSITORY", "CHECK_HEAD_SHA", "GITHUB_RUN_ID"))
        response = subprocess.check_output(["gh", "api", f"repos/{repo}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100"], timeout=60)
        verify_jobs(json.loads(response), REQUIRED_JOBS[command], head, int(run), int(attempt))
    append("GITHUB_STEP_SUMMARY", f"{command.upper()} validation `{mode}` verified for `{sha}` in attempt {attempt}.")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
