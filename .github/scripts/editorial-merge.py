"""Merge only the validated PR, or leave it for branch-policy auto-merge."""
from __future__ import annotations

import json
import os
import subprocess

from quality_checks import SHA


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def pr_state(repo, number):
    return json.loads(gh("pr", "view", number, "--repo", repo, "--json",
                         "state,mergedAt,mergeCommit,headRefName,headRefOid,baseRefName"))


def main():
    repo, number, branch = (os.environ[name] for name in ("GH_REPO", "PR_NUMBER", "PR_BRANCH"))
    expected = os.environ["EXPECTED_SHA"]
    state = pr_state(repo, number)
    if (not SHA.fullmatch(expected) or state["baseRefName"] != "main"
            or state["headRefName"] != branch or state["headRefOid"] != expected):
        raise RuntimeError("Editorial PR identity changed after validation")
    merge_args = ("--repo", repo, "--match-head-commit", expected, "--squash", "--delete-branch")
    if not state.get("mergedAt"):
        try:
            gh("pr", "merge", number, *merge_args)
        except subprocess.CalledProcessError:
            state = pr_state(repo, number)
            if state.get("mergedAt"):
                pass
            elif state["state"] == "OPEN" and state["headRefOid"] == expected:
                try:
                    gh("pr", "merge", number, "--auto", *merge_args)
                except subprocess.CalledProcessError:
                    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                        summary.write(f"Editorial PR #{number} remains blocked; auto-merge is unavailable or denied by branch policy. No publication was requested.\n")
                    raise
            else:
                raise RuntimeError("Editorial PR closed without merge")
    state = pr_state(repo, number)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        if state.get("mergedAt"):
            sha = (state.get("mergeCommit") or {}).get("oid", "")
            if len(sha) != 40:
                raise RuntimeError("Merged PR has no valid merge SHA")
            summary.write(f"Editorial PR #{number} merged at `{sha}`. Publication reconciliation follows.\n")
        else:
            summary.write(f"Editorial PR #{number} awaits auto-merge. Publication starts only after a confirmed merge.\n")


if __name__ == "__main__":
    main()
