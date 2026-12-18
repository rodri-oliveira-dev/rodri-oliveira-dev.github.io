"""Recover only IndexNow for a proven, still-current, otherwise complete release."""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import re
import sys
from pathlib import Path


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


index = load("indexnow-payload")
routing = index.routing
publication = load("web-push-release")
require = routing.require
ID = re.compile(r"[1-9][0-9]*")


def context(repo, source, head, env):
    revision = env.get("GITHUB_SHA", "")
    run_id = env.get("GITHUB_RUN_ID", "")
    require(routing.SHA.fullmatch(head) and routing.SHA.fullmatch(revision)
            and ID.fullmatch(source) and ID.fullmatch(run_id) and source != run_id
            and env.get("CONFIRM_FULL_SITEMAP") == "true"
            and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_REF_PROTECTED") == "true"
            and env.get("GITHUB_RUN_ATTEMPT") == "1", "Invalid recovery execution context")
    require(index.git("rev-parse", "HEAD").decode().strip() == revision
            and not index.git("status", "--porcelain"), "Recovery checkout mismatch")
    require(publication.api(repo, "git/ref/heads/main").get("object", {}).get("sha") == revision,
            "main advanced during recovery")
    run = publication.api(repo, f"actions/runs/{run_id}")
    require(str(run.get("id")) == run_id and run.get("head_sha") == revision
            and run.get("head_branch") == "main" and run.get("event") == "workflow_dispatch"
            and run.get("run_attempt") == 1
            and run.get("path", "").split("@", 1)[0] == ".github/workflows/" + routing.INDEXNOW_RECOVERY
            and (run.get("repository") or {}).get("full_name") == repo,
            "Unexpected recovery workflow identity")
    index.git("merge-base", "--is-ancestor", head, revision)


def plan(repo, source, head, key, env):
    context(repo, source, head, env)
    run = publication.api(repo, f"actions/runs/{source}")
    workflow = run.get("path", "").split("@", 1)[0].removeprefix(".github/workflows/")
    require(str(run.get("id")) == source and run.get("head_sha") == head
            and (run.get("repository") or {}).get("full_name") == repo
            and workflow in routing.PROFILES, "Invalid original release identity")
    jobs, failed_at = routing.original_indexnow_evidence(publication.api, repo, workflow, run)
    recovery_run = publication.api(repo, f"actions/runs/{env['GITHUB_RUN_ID']}")
    require(routing.recovery_time(recovery_run.get("created_at")) >= failed_at,
            "Recovery must be dispatched after the original failure")
    check_previous_recoveries(repo, run, int(env["GITHUB_RUN_ID"]))
    current, status, release = publication.resolve_publication(repo, head)
    pages = jobs[routing.PUBLICATION_JOBS[workflow][0]]
    require(type(pages.get("id")) is int and pages["id"] > 0
            and status.get("log_url") == f"https://github.com/{repo}/actions/runs/{source}/job/{pages['id']}"
            and (current.get("performed_via_github_app") or {}).get("slug") == "github-actions",
            "Published Pages deployment is not linked to the original release job")
    require(json.loads(index.read_at(head, ".github/site-domain.json"))["canonicalOrigin"] == index.ORIGIN
            and re.fullmatch(r"[A-Za-z0-9-]{8,128}", key)
            and index.read_at(head, key + ".txt") in (key, key + "\n"), "Invalid published domain or ownership key")
    base, previous_id = "", ""
    if workflow == routing.PROFILES[0]:
        rows = publication.api(repo, "deployments?environment=github-pages&per_page=100")
        require(isinstance(rows, list) and bool(rows), "Missing prior deployment inventory")
        ordered = sorted(rows, key=lambda item: item["id"], reverse=True)
        require(ordered[0]["id"] == current["id"], "Current publication superseded")
        previous = next((row for row in ordered[1:] if not routing.unpublished_deployment(
            publication.api, repo, row)), None)
        require(previous is not None, "Prior editorial publication not proven")
        base, previous_id = previous["sha"], str(previous["id"])
        require(json.loads(index.read_at(base, ".github/site-domain.json"))["canonicalOrigin"] == index.ORIGIN,
                "Prior canonical origin differs")
    proof = index.publication(repo, head, release["tag_name"], base, previous_id, publication)
    deployment_id, status_id = routing.recovery_pages_ids(publication.api, repo, run, pages, None)
    release_id = routing.recovery_release_id(publication.api, repo, head, release["tag_name"],
                                             jobs[routing.PUBLICATION_JOBS[workflow][-1]])
    require(proof["deployment"] == deployment_id == current["id"]
            and proof["status"] == status_id == status["id"] and proof["release"] == release_id,
            "Publication changed during recovery planning")
    feed = index.xml(index.read_at(head, "newsletter/feed.xml"))
    require(feed.tag == "rss" and feed.find("channel") is not None, "Invalid published newsletter feed")
    urls = set(index.sitemap(index.read_at(head, "sitemap.xml"))) | {index.FEED}
    if base:
        urls.update(index.sitemap(index.read_at(base, "sitemap.xml")))
    return {"repository": repo, "source_run": int(source), "source_attempt": run["run_attempt"],
            "publication_attempt": 1, "workflow": workflow, "scope": "full-sitemap",
            "recovery_run": recovery_run["id"], "recovery_attempt": 1, "recovery_sha": env["GITHUB_SHA"],
            "proof": proof, "urls": sorted(urls)}


def check_previous_recoveries(repo, source, current_id):
    for run in routing.run_rows(publication.api, repo, routing.INDEXNOW_RECOVERY, "event=workflow_dispatch"):
        if run["id"] <= source["id"] or run["id"] == current_id:
            continue
        # The lock prevents another recovery from executing while this one is active.
        # Queued dispatches may remain pending or be replaced by GitHub.
        if run.get("status") != "completed":
            continue
        jobs = routing.jobs_for(publication.api, repo, run, detailed=True, attempt=1)
        recovery_jobs = {name: job for name, job in jobs.items() if name.startswith("Recover IndexNow for run ")}
        if jobs.get(routing.RECOVERY_APPROVAL, {}).get("conclusion") == "success":
            require(len(recovery_jobs) == 1,
                    "Ambiguous previous IndexNow recovery: the approved submission job is missing or duplicated")
        prefix = routing.recovery_job_name(source, legacy=True)
        for name, job in recovery_jobs.items():
            if name != prefix and not re.fullmatch(re.escape(prefix) + r" attempt [1-9][0-9]*", name):
                continue
            if routing.job_step(job, "Recover confirmed publication"):
                raise RuntimeError("IndexNow submission already completed in a previous recovery")
            require(job.get("conclusion") == "skipped"
                    or routing.indexnow_not_submitted(job, "Recover confirmed publication"),
                    "Ambiguous previous IndexNow recovery: verify provider acceptance before retrying")


def recover(repo, source, head, key, env, selected):
    def recheck():
        require(plan(repo, source, head, key, env) == selected, "Recovery evidence changed")

    result = index.notify(selected["urls"], key, recheck)
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
        out.write(f"## IndexNow recovery\n\n- Original run: {source}\n- Published SHA: {head}\n"
                  f"- Source attempt: {selected['source_attempt']}\n"
                  f"- Release: {selected['proof']['tag']}\n- Scope: explicitly authorized full sitemap\n"
                  f"- URLs: {len(selected['urls'])}\n- Result: {result}\n"
                  "- No Pages, tag, release, Terraform, backend or Web Push mutation.\n")


def main():
    env = os.environ
    repo, source, head, key = (env[name] for name in
                              ("GITHUB_REPOSITORY", "SOURCE_RUN_ID", "PUBLISHED_SHA", "INDEXNOW_KEY"))
    if sys.argv[1] == "plan":
        selected = plan(repo, source, head, key, env)
        # Only public correlation metadata crosses the approval boundary.
        digest = hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest()
        with Path(env["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write(f"digest={digest}\nsource_attempt={selected['source_attempt']}\n")
        with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write(f"## IndexNow-only recovery preview\n\n- Original run: {source} / attempt {selected['source_attempt']}\n"
                      f"- Published SHA: {head}\n- Release: {selected['proof']['tag']}\n"
                      f"- Full sitemap URLs: {len(selected['urls'])}\n- Plan SHA-256: {digest}\n")
    elif sys.argv[1] == "recover":
        with index.before_submission():
            selected = plan(repo, source, head, key, env)
            digest = hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest()
            require(digest == env["PLAN_DIGEST"], "Recovery plan no longer matches approved preview")
        try:
            recover(repo, source, head, key, env, selected)
        except index.NotSubmitted:
            index.record_safe_failure()
            raise
    else:
        raise RuntimeError("Unknown IndexNow recovery operation")


if __name__ == "__main__":
    main()
