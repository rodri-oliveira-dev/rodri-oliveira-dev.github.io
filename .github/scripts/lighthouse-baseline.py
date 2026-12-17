"""Read-only proof for incremental Lighthouse dispatch; never authorizes a release."""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
COVERAGE_STEP = "Record trusted main audit coverage"
# GitHub allows up to 256 measurement jobs, plus plan and quality.
MAX_JOBS = 258


def load_publication():
    spec = importlib.util.spec_from_file_location("editorial_publication", Path(__file__).with_name("editorial-publication.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verified_baseline(repo, base, head, event_sha, ref, publication):
    if ref != "refs/heads/main" or not SHA.fullmatch(head) or event_sha != head:
        raise RuntimeError("Incremental Lighthouse requires the exact main event SHA")
    release = publication.release
    if release.command("git", "rev-parse", "HEAD") != head:
        raise RuntimeError("Lighthouse checkout does not match the requested head")
    if release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != head:
        raise RuntimeError("main advanced before Lighthouse validation")
    if not SHA.fullmatch(base) or base == head:
        return ""
    try:
        if publication.latest_release(repo) != base:
            return ""
        # Accept only the trusted main coverage marker of the exact attempt.
        # A successful no-op or partial audit without that marker is not a
        # baseline. The first marked run must be full; later incremental runs
        # inherit coverage only through this verifier and a proven diff.
        candidates = publication.runs(repo, "lighthouse.yml", base)
        candidates = [run for run in candidates if run.get("head_sha") == base
                      and run.get("head_branch") == "main"
                      and run.get("event") in {"workflow_dispatch", "schedule"}
                      and run.get("path", "").split("@", 1)[0] == ".github/workflows/lighthouse.yml"
                      and (run.get("repository") or {}).get("full_name") == repo]
        if not candidates:
            return ""
        latest = max(candidates, key=lambda run: run["id"])
        if latest.get("status") != "completed" or latest.get("conclusion") != "success":
            return ""
        attempt = latest["run_attempt"]
        if type(attempt) is not int or attempt < 1:
            return ""
        endpoint = f"actions/runs/{latest['id']}/attempts/{attempt}/jobs?per_page=100"
        first = publication.api(repo, endpoint)
        total = first["total_count"]
        if type(total) is not int or not 1 <= total <= MAX_JOBS or len(first["jobs"]) != min(total, 100):
            return ""
        jobs = list(first["jobs"])
        for page, offset in enumerate(range(100, total, 100), start=2):
            more = publication.api(repo, f"{endpoint}&page={page}")
            if more["total_count"] != total or len(more["jobs"]) != min(total - offset, 100):
                return ""
            jobs.extend(more["jobs"])
        if total > 100 and len({job["id"] for job in jobs}) != total:
            return ""
        quality = [job for job in jobs if job.get("name") == "Lighthouse quality"]
        if len(quality) != 1:
            return ""
        job = quality[0]
        if (job.get("conclusion") != "success" or job.get("head_sha") != base
                or job.get("run_id") != latest["id"] or job.get("run_attempt") != attempt):
            return ""
        marker = [step for step in job.get("steps", []) if step.get("name") == COVERAGE_STEP]
        if len(marker) != 1 or marker[0].get("conclusion") != "success":
            return ""
        subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return ""
    return base


def main():
    base = verified_baseline(os.environ["GH_REPO"], os.environ.get("BASE_SHA", ""),
                             os.environ.get("HEAD_SHA", ""), os.environ.get("GITHUB_SHA", ""),
                             os.environ.get("GITHUB_REF", ""), load_publication())
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"base={base}\n")
    print("Published Lighthouse baseline verified" if base else "Baseline unavailable; complete audit required")


if __name__ == "__main__":
    main()
