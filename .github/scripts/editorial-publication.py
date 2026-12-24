"""Reconcile merged editorial PRs with the proven release profile."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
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
    "index.html", "en/index.html", "es/index.html",
}
VALIDATION_WORKFLOWS = (
    "site-validation.yml", "seo-validation.yml", "accessibility.yml",
    "lighthouse.yml", "actions-security.yml", "adr-guard.yml",
    "terraform-validation.yml", "deploy-pages.yml",
)
ACTIVE = {"queued", "requested", "waiting", "pending", "in_progress"}
VALIDATION_WAIT_SECONDS = 55 * 60
LIGHTHOUSE_WAIT_SECONDS = 120 * 60


def sibling(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


site_only = sibling("site_only_release", "site-only-release.py")
release = site_only.release
routing = sibling("editorial_routing", "editorial-routing.py")
eligibility = sibling("editorial_release", "editorial-release.py")
scope = sibling("editorial_validation", "editorial-validation.py")
deploy = sibling("editorial_deploy", "editorial-deploy.py")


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
            if (not pr.get("merged_at") or not SHA.fullmatch(merge_sha) or merge_sha == base
                    or not editorial_branch(branch)
                    or ((pr.get("head") or {}).get("repo") or {}).get("full_name") != repo
                    or (pr.get("base") or {}).get("ref") != "main"):
                continue
            if subprocess.run(["git", "merge-base", "--is-ancestor", base, merge_sha]).returncode != 0:
                continue
            if subprocess.run(["git", "merge-base", "--is-ancestor", merge_sha, head]).returncode != 0:
                continue
            files = api(repo, f"pulls/{pr['number']}/files?per_page=100")
            if not isinstance(files, list) or len(files) >= 100:
                raise RuntimeError("Incomplete merged PR path inventory")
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
    started = time.monotonic()
    while True:
        pending = set()
        lighthouse_active = False
        for workflow in VALIDATION_WORKFLOWS:
            run = chosen_validation(repo, workflow, sha)
            if run is None or run["status"] != "completed":
                pending.add(workflow)
                if workflow == "lighthouse.yml":
                    lighthouse_active = run is not None and run["status"] in ACTIVE
            elif run["conclusion"] != "success":
                raise RuntimeError(f"Main quality gate failed: {workflow} ({run['html_url']})")
        if not pending:
            release.check_runs(repo, sha)
            return True
        elapsed = time.monotonic() - started
        if elapsed >= VALIDATION_WAIT_SECONDS and (pending != {"lighthouse.yml"} or not lighthouse_active):
            raise RuntimeError("Timed out waiting for main quality gates")
        if elapsed >= LIGHTHOUSE_WAIT_SECONDS:
            summary("Lighthouse is still running; the next reconciliation can recheck its result")
            return False
        time.sleep(60 if elapsed >= VALIDATION_WAIT_SECONDS else 15)


def exact_main(repo, sha):
    return (SHA.fullmatch(sha) is not None
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("GITHUB_REF_PROTECTED") == "true"
            and os.environ.get("GITHUB_SHA") == sha
            and release.command("git", "rev-parse", "HEAD") == sha
            and release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") == sha)


def published_base(repo):
    deployment, status, _ = site_only.publication.resolve_publication(repo, None)
    base = deployment["sha"]
    rows = site_only.publication.api(repo, "deployments?environment=github-pages&per_page=100")
    ids = [row["id"] for row in rows]
    if (not ids or any(type(i) is not int or i <= 0 for i in ids) or len(set(ids)) != len(ids)
            or deployment["id"] not in ids or status.get("state") != "success"
            or latest_release(repo) != base
            or routing.without_unpublished(site_only.publication.api, repo,
                                           [row for row in rows if row["id"] > deployment["id"]])):
        raise RuntimeError("Publication baseline unsettled; reconcile Pages and release metadata manually")
    return base


def accepted_request(repo, sha, job):
    """Read the exact receipt emitted by request_release; never infer it from SHA alone."""
    job_id = job.get("id")
    if type(job_id) is not int or job_id <= 0:
        return None
    try:
        logs = release.api(repo, f"actions/jobs/{job_id}/logs")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    pattern = re.compile(r"(?:\d{4}-\d{2}-\d{2}T[0-9:.]+Z )?"
                         r"Requested (deploy-editorial\.yml|deploy-site\.yml) run ([1-9][0-9]*) for "
                         + re.escape(sha) + r"; release-dev approval remains mandatory")
    matches = [match for line in logs.splitlines() if (match := pattern.fullmatch(line))]
    if len(matches) != 1:
        return None
    return matches[0][1], int(matches[0][2])


def prior_dispatch_state(repo, sha, records):
    # Query the same SHA for protected-main reconciliations; PR-close only relays.
    # An accepted request must identify its own release run, never an older one.
    known = {(workflow, run["id"]) for workflow, run, _ in records}
    claimed = set()
    retry_required = False
    endpoint = f"actions/workflows/editorial-publication.yml/runs?head_sha={sha}&per_page=100"
    rows = []
    for page in range(1, 11):
        result = api(repo, endpoint + f"&page={page}")
        rows.extend(result["workflow_runs"])
        if len(result["workflow_runs"]) < 100:
            break
    if len(rows) != result["total_count"] or len({row["id"] for row in rows}) != len(rows):
        raise RuntimeError("Incomplete reconciliation history")
    for row in sorted(rows, key=lambda item: item["id"], reverse=True):
        if str(row["id"]) == os.environ.get("GITHUB_RUN_ID"):
            continue
        if (row.get("head_sha") != sha or row.get("path", "").split("@", 1)[0] != ".github/workflows/editorial-publication.yml"
                or (row.get("repository") or {}).get("full_name") != repo):
            raise RuntimeError("Unexpected reconciliation identity")
        if row.get("event") not in {"schedule", "workflow_dispatch"} or row.get("head_branch") != "main":
            continue  # PR close is a relay, not a release request
        if row.get("status") != "completed":
            continue  # queued reconciliations cannot run until this one releases its lock
        jobs = routing.jobs_for(api, repo, row, detailed=True)
        # A rerun can conceal the original attempt's POST, even if its latest
        # request step was skipped. Never treat its latest attempt as absence.
        if row.get("run_attempt") != 1:
            return "uncertain"
        # jobs_for validated the complete inventory of this exact attempt.
        # A cancelled first attempt with zero jobs could not have executed
        # the dispatch step. GitHub concurrency may replace a pending run.
        # Do not generalize to missing request jobs in nonempty inventories,
        # other conclusions, reruns, or API errors.
        if row.get("conclusion") == "cancelled" and not jobs:
            summary(f"Ignoring cancelled reconciliation run {row['id']}: first attempt has zero jobs")
            continue
        job = jobs.get("Request release profile", {})
        outcome = job.get("conclusion")
        steps = job.get("steps", [])
        dispatch = [step.get("conclusion") for step in steps
                    if step.get("name") == "Recheck classification and dispatch once"]
        markers = [step.get("conclusion") for step in steps
                   if step.get("name") == "Record accepted release request"]
        if outcome == "skipped" and dispatch in ([], ["skipped"]) and markers in ([], ["skipped"]):
            continue
        if (outcome in {"failure", "cancelled", "timed_out", "startup_failure", "action_required"}
                and dispatch == ["skipped"] and markers in ([], ["skipped"])):
            retry_required = True
            continue
        if outcome == "success" and dispatch == ["success"] and markers == ["skipped"]:
            continue  # confirmed no-op; cannot erase an older ambiguous request
        if dispatch == ["success"] and markers == ["success"]:
            receipt = accepted_request(repo, sha, job)
            if receipt in known and receipt not in claimed:
                claimed.add(receipt)
                retry_required = True
                continue
        return "uncertain"
    return "retry" if retry_required else "clear"


def assess(repo, sha, retry_sha, *, wait):
    if os.environ.get("EVENT_NAME") not in {"schedule", "workflow_dispatch"} or not exact_main(repo, sha):
        summary("main advanced or execution is not bound to protected main; no request")
        return None
    if retry_sha and (os.environ.get("EVENT_NAME") != "workflow_dispatch" or retry_sha != sha):
        raise RuntimeError("Explicit retry must bind the exact current main SHA")
    occupied = routing.active_release(api, repo)
    if occupied:
        summary(occupied)
        return None
    base = published_base(repo)
    state, source = routing.published_state(routing.history(api, repo, base), api=api, repo=repo)
    if state != "complete":
        if state == "recover-editorial" and base == sha and retry_sha == sha:
            recovery = deploy.recovery(repo, sha, "auto", str(source), eligibility, site_only, scope)
            return {"head": sha, "base": base, "recovery_id": source, "mode": recovery["web_push_mode"],
                    "classification": "recovery", "proof": recovery["proof"]}
        summary(f"Published SHA {base}: {state}, source run {source}; reconcile post-release before another publication. "
                "For an isolated failure use the authorized IndexNow or Web Push workflow from the recovery runbook.")
        raise RuntimeError("Previous publication processing is incomplete or unproven")
    if base == sha:
        summary(f"Revision {sha} is already published and post-processing complete")
        return None
    paths = changed_paths(base, sha)
    if not paths.intersection(EDITORIAL_FILES):
        summary("No editorial changes since the last published release")
        return None
    proof = eligibility.classify(repo, sha, site_only, scope)
    classification = proof.get("classification")
    if classification not in {"editorial", "site"}:
        _, reason = routing.decision(classification, paths, False)
        summary(reason)
        # Only controlled classification fields and tracked paths; never raw
        # API responses, exceptions, environment or a complete proof payload.
        diagnostic = {key: proof[key] for key in (
            "classification", "reason", "failed_phase", "protected_paths", "unclassified_paths", "path_findings"
        ) if key in proof}
        summary("Eligibility diagnostic: " + json.dumps(diagnostic, sort_keys=True, ensure_ascii=True))
        if classification != "full":
            raise RuntimeError("Editorial routing blocked")
        return None
    if proof.get("head") != sha or proof.get("published_sha") != base or set(proof.get("paths", [])) != paths:
        raise RuntimeError("Classification does not match accumulated publication diff")
    pr = merged_editorial_pr(repo, base, sha)
    if pr is None:
        summary("No confirmed same-repository editorial PR merge since publication")
        return None
    if release.tags_at(sha):
        raise RuntimeError("Candidate already tagged; reconcile metadata rather than dispatching again")
    records = routing.history(api, repo, sha)
    if records:
        workflow, row, jobs = records[0]
        if row.get("status") != "completed":
            summary(f"Release run {row['id']} is already pending or in progress")
            return None
        # Every previous attempt at this candidate must prove that Pages did
        # not run. An absent/failed deployment alone does not prove this.
        for previous_workflow, previous, _ in records:
            if (previous.get("status") != "completed" or previous.get("conclusion") != "failure"
                    or previous.get("run_attempt") != 1
                    or previous_workflow not in routing.PROFILES[:2]
                    or not routing.failed_before_pages(previous_workflow,
                        routing.jobs_for(api, repo, previous, detailed=True))):
                raise RuntimeError(f"Prior release run {previous['id']} requires operator reconciliation")
        if retry_sha != sha:
            summary(f"Release run {row['id']} failed before publication; explicit retry_sha required")
            return None
    dispatch_state = prior_dispatch_state(repo, sha, records)
    if dispatch_state == "uncertain":
        summary("A previous request outcome is uncertain; operator must reconcile the exact request")
        return None
    if dispatch_state == "retry" and retry_sha != sha:
        summary("Previous request failed before dispatch or has a matched receipt; explicit retry_sha required")
        return None
    if wait and not await_validations(repo, sha, base):
        return None
    deploy.check_gates(repo, sha, site_only)
    if not exact_main(repo, sha):
        summary("main advanced while waiting for gates; no request")
        return None
    return {"head": sha, "base": base, "recovery_id": None, "mode": routing.mode_for(paths),
            "classification": classification, "proof": proof}


def request_release(repo, plan, cache_valid, retry_sha):
    sha = plan["head"]
    current = assess(repo, sha, retry_sha, wait=False)
    if current is None:
        return
    if current != plan:
        raise RuntimeError("Routing proof changed after validation; start a new reconciliation")
    if plan["classification"] == "recovery":
        workflow, reason = "deploy-editorial.yml", "explicit recovery of published release; no redeploy"
    else:
        workflow, reason = routing.decision(plan["classification"], plan["proof"]["paths"], cache_valid)
    if workflow is None:
        raise RuntimeError("Invalid routing decision")
    # Check again immediately before the single POST. The receiving preflight
    # also binds expected_sha and the shared production concurrency group.
    occupied = routing.active_release(api, repo)
    if occupied or not exact_main(repo, sha):
        summary(occupied or "main advanced before dispatch; no request")
        return
    summary(f"Request intent: {workflow}, SHA {sha}, base {plan['base']}, mode {plan['mode']}; {reason}")
    run_id = routing.dispatch(repo, workflow, sha, plan["mode"], plan["recovery_id"])
    summary(f"Requested {workflow} run {run_id} for {sha}; release-dev approval remains mandatory")
    return run_id


def main():
    repo = os.environ["GH_REPO"]
    sha = release.command("git", "rev-parse", "HEAD")
    retry_sha = os.environ.get("RETRY_SHA", "")
    operation = sys.argv[1] if len(sys.argv) > 1 else "prepare"
    if operation == "prepare":
        plan = assess(repo, sha, retry_sha, wait=True)
        if plan is not None:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write("plan=" + json.dumps(plan, sort_keys=True, separators=(",", ":")) + "\n")
                out.write(f"classification={plan['classification']}\nsha={sha}\n")
            summary(f"Prepared {plan['classification']} candidate {sha} against {plan['base']}")
    elif operation == "request":
        plan = json.loads(os.environ["ROUTING_PLAN"])
        if plan["head"] != sha:
            raise RuntimeError("Routing checkout SHA mismatch")
        if plan["classification"] == "editorial" and os.environ.get("CACHE_VALID") not in {"true", "false"}:
            raise RuntimeError("Missing exact-cache probe evidence")
        run_id = request_release(repo, plan, os.environ.get("CACHE_VALID") == "true", retry_sha)
        if run_id is not None:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"requested_id={run_id}\n")
    else:
        raise RuntimeError("Unknown reconciliation operation")


if __name__ == "__main__":
    main()
