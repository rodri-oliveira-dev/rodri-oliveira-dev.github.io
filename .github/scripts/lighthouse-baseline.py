"""Read-only proof for incremental Lighthouse dispatch; never authorizes a release."""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")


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
        # Confirm the Lighthouse workflow itself on the published main SHA.
        # Other historical gates (especially Full release jobs) are not
        # equivalent evidence of a Lighthouse audit.
        candidates = publication.runs(repo, "lighthouse.yml", base)
        candidates = [run for run in candidates if run.get("head_sha") == base
                      and run.get("head_branch") == "main"
                      and run.get("event") in {"push", "workflow_dispatch", "schedule"}]
        if not candidates:
            return ""
        push = [run for run in candidates if run["event"] == "push"]
        latest = max(push or candidates, key=lambda run: run["id"])
        if latest.get("status") != "completed" or latest.get("conclusion") != "success":
            return ""
        jobs = publication.api(repo, f"actions/runs/{latest['id']}/attempts/{latest['run_attempt']}/jobs?per_page=100")
        if jobs["total_count"] != len(jobs["jobs"]):
            return ""
        quality = [job for job in jobs["jobs"] if job.get("name") == "Lighthouse quality"]
        if len(quality) != 1 or quality[0].get("conclusion") != "success":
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
