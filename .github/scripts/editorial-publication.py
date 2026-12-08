"""Reconcile merged editorial PRs with the existing Site Only release."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import time
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
FIXED_BRANCHES = {
    "automation/sync-devto-articles", "automation/sync-hashnode-articles",
    "automation/sync-newsletter-articles", "automation/sync-rss-articles",
}
EDITORIAL_FILES = {
    "assets/data/newsletter-articles.json", "assets/data/devto-articles.json",
    "assets/data/hashnode-articles.json", "newsletter/feed.xml",
    "index.html", "en/index.html", "es/index.html", "publicacoes/index.html",
    "en/publications/index.html", "es/publicaciones/index.html",
}
VALIDATION_WORKFLOWS = (
    "site-validation.yml", "seo-validation.yml", "accessibility.yml",
    "lighthouse.yml", "actions-security.yml", "adr-guard.yml",
    "terraform-validation.yml", "deploy-pages.yml",
)
ACTIVE = {"queued", "requested", "waiting", "pending", "in_progress"}


def sibling(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


site_only = sibling("site_only_release", "site-only-release.py")
release = site_only.release


def api(repo, path):
    return json.loads(release.api(repo, path))


def summary(message):
    print(message, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as out:
            out.write(message + "\n")


def latest_release(repo):
    published = [item for item in api(repo, "releases?per_page=100")
                 if not item.get("draft") and not item.get("prerelease")
                 and release.version(item.get("tag_name", "")) is not None]
    if not published:
        raise RuntimeError("No published release baseline; complete a full release first")
    selected = max(published, key=lambda item: release.version(item["tag_name"]))
    sha = release.command("git", "rev-list", "-n", "1", selected["tag_name"])
    if not SHA.fullmatch(sha):
        raise RuntimeError("Published release tag has no valid commit")
    return sha


def changed_paths(base, head):
    subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True)
    return set(site_only.changed_paths(base, head))


def editorial_branch(branch):
    return (branch in FIXED_BRANCHES
            or re.fullmatch(r"automation/import-newsletter-article-[0-9]+", branch) is not None)


def merged_editorial_pr(repo, base, head):
    for page in range(1, 21):
        prs = api(repo, f"pulls?state=closed&sort=updated&direction=desc&per_page=100&page={page}")
        if not prs:
            return None
        for pr in prs:
            merge_sha = (pr.get("merge_commit_sha") or "")
            branch = (pr.get("head") or {}).get("ref", "")
            if (not pr.get("merged_at") or not SHA.fullmatch(merge_sha)
                    or not editorial_branch(branch)
                    or ((pr.get("head") or {}).get("repo") or {}).get("full_name") != repo
                    or (pr.get("base") or {}).get("ref") != "main"):
                continue
            if subprocess.run(["git", "merge-base", "--is-ancestor", base, merge_sha]).returncode != 0:
                continue
            if subprocess.run(["git", "merge-base", "--is-ancestor", merge_sha, head]).returncode != 0:
                continue
            files = api(repo, f"pulls/{pr['number']}/files?per_page=100")
            if any(item.get("filename") in EDITORIAL_FILES for item in files):
                return pr["number"]
    raise RuntimeError("Merged PR search exceeded 2,000 records; review publication manually")


def runs(repo, workflow, sha):
    result = api(repo, f"actions/workflows/{workflow}/runs?branch=main&head_sha={sha}&per_page=100")
    return [item for item in result["workflow_runs"] if item.get("head_sha") == sha]


def chosen_validation(repo, workflow, sha):
    options = [item for item in runs(repo, workflow, sha)
               if item.get("event") in ("push", "workflow_dispatch")]
    push = [item for item in options if item["event"] == "push"]
    return max(push or options, key=lambda item: item["id"]) if options else None


def dispatch_validation(repo, workflow, base=None, sha=None):
    if sha is not None and (not SHA.fullmatch(sha)
            or release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha):
        raise RuntimeError("main advanced before validation dispatch")
    args = ["gh", "workflow", "run", workflow, "--repo", repo, "--ref", "main"]
    if workflow == "deploy-pages.yml":
        args += ["-f", "validation_only=true"]
    elif workflow == "terraform-validation.yml":
        args += ["-f", "operation=validate"]
    elif workflow == "lighthouse.yml" and base is not None and sha is not None:
        if not SHA.fullmatch(base) or not SHA.fullmatch(sha) or base == sha:
            raise RuntimeError("Invalid Lighthouse editorial comparison")
        args += ["-f", "mode=incremental", "-f", f"base_sha={base}", "-f", f"head_sha={sha}"]
    if workflow in {"deploy-pages.yml", "terraform-validation.yml", "accessibility.yml"} and base is not None and sha is not None:
        args += ["-f", f"editorial_sha={sha}"]
    subprocess.run(args, check=True)


def missing_validations(repo, sha, workflows):
    missing = []
    for workflow in workflows:
        run = chosen_validation(repo, workflow, sha)
        if run is None:
            missing.append(workflow)
        elif run["status"] == "completed" and run["conclusion"] != "success":
            raise RuntimeError(f"Main quality gate failed: {workflow} ({run['html_url']})")
    return missing


def dispatch_missing_validations(repo, sha, base):
    missing = missing_validations(repo, sha, VALIDATION_WORKFLOWS)
    # Lighthouse has no push trigger. Start it immediately, but give the
    # seven automatic push workflows time to become visible before dispatching.
    if "lighthouse.yml" in missing:
        dispatch_validation(repo, "lighthouse.yml", base, sha)
        missing.remove("lighthouse.yml")
    for _ in range(6):
        if not missing:
            break
        time.sleep(5)
        missing = missing_validations(repo, sha, missing)
    for workflow in missing_validations(repo, sha, missing):
        dispatch_validation(repo, workflow, base, sha)


def await_validations(repo, sha, base=None):
    dispatch_missing_validations(repo, sha, base)
    deadline = time.monotonic() + 55 * 60
    while time.monotonic() < deadline:
        all_done = True
        for workflow in VALIDATION_WORKFLOWS:
            run = chosen_validation(repo, workflow, sha)
            if run is None or run["status"] != "completed":
                all_done = False
            elif run["conclusion"] != "success":
                raise RuntimeError(f"Main quality gate failed: {workflow} ({run['html_url']})")
        if all_done:
            release.check_runs(repo, sha)
            return
        time.sleep(15)
    raise RuntimeError("Timed out waiting for main quality gates")


def active_or_failed_release(repo, sha, event):
    for workflow in ("deploy-site.yml", "deploy-pages.yml"):
        for run in runs(repo, workflow, sha):
            if run.get("event") != "workflow_dispatch":
                continue
            if run["status"] in ACTIVE:
                return f"Release run {run['id']} is already pending or in progress"
            if (workflow == "deploy-site.yml" and run.get("conclusion") == "failure"
                    and event != "workflow_dispatch"):
                return f"Site Only run {run['id']} failed; dispatch reconciliation manually to retry"
    # A release for a different SHA also owns the shared production queue.
    for workflow in ("deploy-site.yml", "deploy-pages.yml"):
        data = api(repo, f"actions/workflows/{workflow}/runs?branch=main&event=workflow_dispatch&per_page=100")
        if any(item.get("status") in ACTIVE for item in data["workflow_runs"]):
            return "Another production release is pending or in progress"
    return None


def request_release(repo, sha, mode):
    if release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha:
        summary("main advanced during reconciliation; the next run will assess its new HEAD")
        return
    subprocess.run(["gh", "workflow", "run", "deploy-site.yml", "--repo", repo,
                    "--ref", "main", "-f", "bump=patch", "-f", f"web_push_mode={mode}",
                    "-f", f"expected_sha={sha}"], check=True)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if any(item.get("event") == "workflow_dispatch" for item in runs(repo, "deploy-site.yml", sha)):
            break
        time.sleep(3)
    else:
        raise RuntimeError("Site Only dispatch was accepted but no run became visible")
    summary(f"Requested Site Only patch release for `{sha}` with Web Push `{mode}`; release-dev remains the sole human approval")


def main():
    repo = os.environ["GH_REPO"]
    sha = release.command("git", "rev-parse", "HEAD")
    if not SHA.fullmatch(sha):
        raise RuntimeError("Invalid checked-out main revision")
    if release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha:
        summary("main advanced during reconciliation; the next run will assess its new HEAD")
        return
    base = latest_release(repo)
    if base == sha:
        summary(f"Revision `{sha}` already has a published release")
        return
    paths = changed_paths(base, sha)
    if not paths.intersection(EDITORIAL_FILES):
        summary("No editorial changes since the last published release")
        return
    pr = merged_editorial_pr(repo, base, sha)
    if pr is None:
        summary("No confirmed same-repository editorial PR merge since the last release")
        return
    blocked = active_or_failed_release(repo, sha, os.environ["EVENT_NAME"])
    if blocked:
        summary(blocked)
        return
    try:
        site_only.guard(repo, sha, trusted_main_checkout=True)
    except RuntimeError as exc:
        summary(f"Site Only is ineligible for `{sha}`: {exc}")
        return
    await_validations(repo, sha, base)
    mode = "enqueue" if "assets/data/newsletter-articles.json" in paths else "dry-run"
    summary(f"Confirmed editorial PR #{pr} and all main quality gates for `{sha}`")
    request_release(repo, sha, mode)


if __name__ == "__main__":
    main()
