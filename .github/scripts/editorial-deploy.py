"""Bind Editorial Only to a reviewed candidate and durable publication evidence."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path


SHA = re.compile(r"[0-9a-f]{40}")
ID = re.compile(r"[1-9][0-9]*")
WORKFLOW = ".github/workflows/deploy-editorial.yml"
PDFS = ("curriculo/rodrigo-de-oliveira.pdf", "en/resume/rodrigo-de-oliveira.pdf",
        "es/curriculo/rodrigo-de-oliveira.pdf")


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


routing = load("editorial-routing")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def mode_for(paths):
    return "enqueue" if "assets/data/newsletter-articles.json" in paths else "dry-run"


def check_gates(repo, head, site):
    site.release.check_runs(repo, head)
    checks = site.publication.api(repo, f"commits/{head}/check-runs?filter=latest&per_page=100")
    require(checks["total_count"] == len(checks["check_runs"]), "Incomplete check inventory")
    monitor = load("wait-newsletter-checks")
    require(monitor.evaluate_checks(checks)[0] == "success", "All nine editorial checks must succeed")


def candidate(repo, head, requested, editorial, site, scope, *, own_pending_id=None):
    proof = editorial.classify(repo, head, site, scope, own_pending_id=own_pending_id)
    require(proof.get("classification") == "editorial" and proof.get("head") == head,
            "Editorial Only ineligible; use the classified release profile or resolve the block")
    mode = mode_for(proof["paths"])
    require(requested in ("auto", mode), "Web Push mode differs from proven editorial scope")
    check_gates(repo, head, site)
    require(not site.release.tags_at(head), "Candidate already tagged; reconcile instead of redeploying")
    tag = site.release.next_version(site.release.command("git", "tag", "--list").splitlines(), "patch")
    editorial.require_main(repo, head, site)
    require(editorial.baseline(repo, head, site, own_pending_id=own_pending_id) == {key: proof[key] for key in (
        "published_sha", "deployment_id", "status_id", "release_id", "tag", "full_sha", "full_run_id", "full_run_attempt")},
        "Publication baseline changed before authorization")
    return {"operation": "release", "proof": proof, "target_tag": tag, "web_push_mode": mode}


def own_pending_pages(repo, head, prior_id, publication, env):
    """GitHub may create the Environment deployment before the deploy step."""
    rows = publication.api(repo, "deployments?environment=github-pages&per_page=100")
    require(isinstance(rows, list) and rows, "Missing Pages inventory")
    ids = [row["id"] for row in rows]
    require(all(type(value) is int and value > 0 for value in ids) and len(set(ids)) == len(ids), "Ambiguous Pages inventory")
    require(prior_id in ids, "Previous Pages baseline missing")
    newer = sorted((row for row in rows if row["id"] > prior_id), key=lambda row: row["id"], reverse=True)
    # The newest may be the current in-progress Environment; older records
    # must independently prove no Pages action ran.
    if len(newer) > 1:
        newer = newer[:1] + routing.without_unpublished(publication.api, repo, newer[1:])
    if not newer:
        return None
    require(len(newer) == 1, "More than one newer Pages deployment")
    item = newer[0]
    require(item.get("sha") == head and item.get("ref") == "main" and item.get("task") == "deploy"
            and item.get("environment") == "github-pages"
            and (item.get("performed_via_github_app") or {}).get("slug") == "github-actions", "Unexpected Pages deployment")
    statuses = publication.api(repo, f"deployments/{item['id']}/statuses?per_page=100")
    require(isinstance(statuses, list) and 0 < len(statuses) < 100
            and statuses[0].get("state") in {"queued", "pending", "in_progress"}
            and all(status.get("state") in {"queued", "pending", "in_progress"} for status in statuses),
            "New Pages deployment is not an unexecuted Environment job")
    run_id, attempt = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]
    require(ID.fullmatch(run_id) and ID.fullmatch(attempt), "Invalid run context")
    jobs = publication.api(repo, f"actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    require(jobs["total_count"] == len(jobs["jobs"]), "Incomplete current attempt")
    matches = [job for job in jobs["jobs"] if job["name"] == "Deploy editorial GitHub Pages"
               and job.get("head_sha") == head and job.get("status") == "in_progress"
               and str(job.get("run_attempt")) == attempt and str(job.get("run_id")) == run_id]
    require(len(matches) == 1 and statuses[0].get("log_url") ==
            f"https://github.com/{repo}/actions/runs/{run_id}/job/{matches[0]['id']}",
            "New Pages deployment does not belong to this exact job")
    return item["id"]


def current_pages(repo, head, proof, publication):
    rows = publication.api(repo, "deployments?environment=github-pages&per_page=100")
    require(isinstance(rows, list) and len(rows) >= 2, "Missing Pages deployment history")
    ids = [row["id"] for row in rows]
    require(all(type(i) is int and i > 0 for i in ids) and len(ids) == len(set(ids)), "Ambiguous Pages deployments")
    ordered = sorted(rows, key=lambda row: row["id"], reverse=True)
    current = ordered[0]
    previous_rows = [row for row in ordered[1:] if row["id"] >= proof["deployment_id"]]
    require(previous_rows and previous_rows[-1]["id"] == proof["deployment_id"], "Previous Pages baseline superseded")
    require(not routing.without_unpublished(publication.api, repo, previous_rows[:-1]),
            "Previous Pages baseline superseded")
    previous = previous_rows[-1]
    for row, sha in ((current, head), (previous, proof["published_sha"])):
        require(row.get("sha") == sha and row.get("ref") == "main" and row.get("task") == "deploy"
                and row.get("environment") == "github-pages", "Pages identity mismatch")
    require(previous["id"] == proof["deployment_id"], "Previous Pages baseline superseded")
    statuses = publication.api(repo, f"deployments/{current['id']}/statuses?per_page=1")
    require(statuses and statuses[0].get("state") == "success", "Current Pages deployment not successful")
    old = publication.api(repo, f"deployments/{previous['id']}/statuses?per_page=100")
    require(old and len(old) < 100 and old[0].get("state") in {"success", "inactive"}
            and any(s.get("id") == proof["status_id"] and s.get("state") == "success" for s in old),
            "Previous successful Pages status not proven")
    prior = publication.published_release_for(repo, proof["published_sha"], proof["tag"])
    require(prior["id"] == proof["release_id"], "Previous release identity changed")
    return current["id"]


def post_guard(repo, head, plan, editorial, site, published=False):
    proof = plan["proof"]
    require(proof["head"] == head, "Candidate proof SHA differs")
    editorial.require_main(repo, head, site)
    full = site.latest_full_release(repo)
    require((full["id"], full["run_attempt"], full["head_sha"]) ==
            (proof["full_run_id"], proof["full_run_attempt"], proof["full_sha"]), "Full baseline changed")
    check_gates(repo, head, site)
    current_pages(repo, head, proof, site.publication)
    if published:
        site.publication.resolve_publication(repo, head, plan["target_tag"])
    editorial.require_main(repo, head, site)


def check_recovery_notifications(api, repo, run, jobs):
    workflow = routing.PROFILES[0]
    states = {name: job.get("conclusion") for name, job in jobs.items()}
    require(not routing.indexnow_only_failure(workflow, run, states)
            and not routing.web_push_only_failure(workflow, run, states),
            "Use the standalone recovery workflow for the isolated failure")
    indexnow = routing.editorial_indexnow_state(jobs)
    require(indexnow != "ambiguous", "Editorial recovery requires a proven IndexNow receipt or non-submission")
    completed = {"indexnow": indexnow == "complete", "web_push": routing.web_push_completed(workflow, states)}
    for prior in routing.run_rows(api, repo, workflow, f"event=workflow_dispatch&head_sha={run['head_sha']}"):
        if prior["id"] <= run["id"] or prior["status"] != "completed":
            continue
        require(prior["head_sha"] == run["head_sha"] and prior.get("run_attempt") == 1,
                "Ambiguous subsequent Editorial Only attempt; inspect prior effects")
        previous = routing.jobs_for(api, repo, prior, detailed=True)
        if not previous and prior.get("conclusion") == "cancelled":
            continue
        state = routing.editorial_indexnow_state(previous)
        conclusions = {name: job.get("conclusion") for name, job in previous.items()}
        verified = routing.editorial_recovery_verified(run, conclusions)
        require(state == "pending" or (state == "complete" and verified),
                "A subsequent Editorial Only run has an unbound or ambiguous IndexNow receipt")
        if verified:
            completed["indexnow"] |= state == "complete"
            prefix = routing.WEB_PUSH_PREFIX[workflow]
            prepare = previous.get(prefix + "Reconcile campaigns and claim bounded work", {})
            persist = previous.get(prefix + "Persist enqueue outcomes", {})
            drained = (routing.job_step(prepare, "Record proven absence of recovery enqueue work")
                       or routing.job_step(persist, "Verify recovery drained all enqueue work"))
            dry_run = conclusions.get(prefix + routing.WEB_PUSH_STAGES[1]) == "skipped"
            completed["web_push"] |= routing.web_push_completed(workflow, conclusions) and (dry_run or drained)
    return {component: not done for component, done in completed.items()}


def recovery(repo, head, requested, run_id, editorial, site, scope):
    """A fresh approval may retry post-release effects; never redeploy or retag."""
    require(ID.fullmatch(run_id) and run_id != os.environ.get("GITHUB_RUN_ID"), "Invalid recovery run ID")
    editorial.require_main(repo, head, site)
    api = site.publication.api
    run = api(repo, f"actions/runs/{run_id}")
    require(str(run.get("id")) == run_id and run.get("head_sha") == head and run.get("head_branch") == "main"
            and run.get("path", "").split("@", 1)[0] == WORKFLOW and run.get("event") == "workflow_dispatch"
            and run.get("status") == "completed" and run.get("conclusion") == "failure"
            and (run.get("repository") or {}).get("full_name") == repo, "Recovery source is not a failed editorial release")
    attempt = run["run_attempt"]
    require(attempt == 1, "Editorial recovery across attempts requires a proven standalone recovery")
    jobs = routing.jobs_for(api, repo, run, detailed=True)
    pages, *_, release_job = routing.PUBLICATION_JOBS[routing.PROFILES[0]]
    for name in routing.PUBLICATION_JOBS[routing.PROFILES[0]]:
        require(jobs.get(name, {}).get("conclusion") == "success",
                "Recovery requires completed Pages, smoke, tag and release")
    notifications = check_recovery_notifications(api, repo, run, jobs)
    current, status, released = site.publication.resolve_publication(repo, head)
    require(routing.recovery_pages_ids(api, repo, run, jobs[pages], None) == (current["id"], status["id"]),
            "Editorial recovery Pages evidence changed")
    require(routing.recovery_release_id(api, repo, head, released["tag_name"], jobs[release_job]) == released["id"],
            "Editorial recovery release evidence changed")
    rows = sorted(api(repo, "deployments?environment=github-pages&per_page=100"), key=lambda row: row["id"], reverse=True)
    require(len(rows) >= 2 and rows[0]["id"] == current["id"], "Recovery publication superseded")
    # Stop at the first non-excludable record; IndexNow independently proves
    # its successful status, release and ancestry before effects.
    for previous in rows[1:]:
        if not routing.unpublished_deployment(api, repo, previous):
            break
    else:
        raise RuntimeError("Missing prior published baseline")
    base = editorial.require_sha(previous["sha"])
    index = load("indexnow-payload")
    durable = index.publication(repo, head, released["tag_name"], base, str(previous["id"]), site.publication)
    full = site.latest_full_release(repo)
    require(editorial.ancestor(full["head_sha"], base) and editorial.classify_site(site, scope, full["head_sha"], head)[0] == "site",
            "Recovery scope no longer eligible")
    data, digest = editorial.policy(scope)
    prs = editorial.editorial_history(repo, base, head, data, scope, api)
    paths = sorted(site.changed_paths(base, head))
    mode = mode_for(paths)
    require(requested in ("auto", mode), "Recovery mode differs from proven scope")
    proof = {"classification": "editorial", "head": head, "published_sha": base,
             "deployment_id": previous["id"], "status_id": durable["previous_status"],
             "release_id": durable["previous_release"], "tag": durable["previous_tag"],
             "full_sha": full["head_sha"], "full_run_id": full["id"], "full_run_attempt": full["run_attempt"],
             "paths": paths, "prs": prs, "policy_sha256": digest, "policy_version": data["schema_version"]}
    plan = {"operation": "recover-post-release", "proof": proof, "target_tag": released["tag_name"], "web_push_mode": mode,
            "recovery_run_id": run_id, "recovery_attempt": attempt, "notifications": notifications}
    check_gates(repo, head, site)
    post_guard(repo, head, plan, editorial, site, published=True)
    return plan


def pdf_hashes(root):
    result = {}
    for path in PDFS:
        file = root / path
        require(file.is_file() and not file.is_symlink(), "Missing or invalid PDF")
        body = file.read_bytes()
        require(body.startswith(b"%PDF-") and 10_000 <= len(body) <= 20_000_000, "Invalid PDF payload")
        result[path] = hashlib.sha256(body).hexdigest()
    return result


def result(env):
    required = ("PREFLIGHT_RESULT", "APPROVAL_RESULT")
    releasing = env.get("OPERATION") == "release"
    if releasing:
        required += ("BUILD_RESULT", "PAGES_RESULT", "SMOKE_RESULT", "TAG_RESULT", "RELEASE_RESULT")
        published = all(env.get(key) == "success" for key in ("PAGES_RESULT", "SMOKE_RESULT", "TAG_RESULT", "RELEASE_RESULT"))
    else:
        require(env.get("OPERATION") == "recover-post-release", "Invalid result operation")
        published = env.get("PREFLIGHT_RESULT") == "success"
        require(all(env.get(key) == "skipped" for key in ("BUILD_RESULT", "PAGES_RESULT", "SMOKE_RESULT", "TAG_RESULT", "RELEASE_RESULT")),
                "Recovery must not deploy or create metadata")
    required += ("POST_GUARD_RESULT",)
    failed = [key for key in required if env.get(key) != "success"]
    for component in ("INDEXNOW", "WEB_PUSH"):
        key = f"{component}_RESULT"
        planned = "true" if releasing else env.get(f"RUN_{component}")
        if planned not in ("true", "false") or env.get(key) != ("success" if planned == "true" else "skipped"):
            failed.append(key)
    if published:
        state = "published; post-processing incomplete" if failed else "published; post-processing complete"
    elif env.get("PAGES_RESULT") == "success":
        state = "Pages deployed; smoke or release metadata incomplete; investigate before retry"
    else:
        state = "release not confirmed"
    print(state)
    if env.get("GITHUB_STEP_SUMMARY"):
        with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write("## Editorial Only result\n\n" + state + "\n\nIncomplete jobs: " + (", ".join(failed) or "none") + "\n")
    require(not failed, "Incomplete Editorial Only jobs: " + ", ".join(failed))


def output(values):
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        for key, value in values.items():
            out.write(f"{key}={value}\n")


def main():
    env = os.environ
    command = sys.argv[1]
    if command == "result":
        result(env)
        return
    if command == "pdf-hashes":
        output({"pdf_hashes": json.dumps(pdf_hashes(Path(sys.argv[2])), sort_keys=True, separators=(",", ":"))})
        return
    repo, head = env["GITHUB_REPOSITORY"], env["EXPECTED_SHA"]
    require(SHA.fullmatch(head) and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_SHA"] == head,
            "Invalid editorial dispatch revision")
    editorial, site, scope = (load(name) for name in ("editorial-release", "site-only-release", "editorial-validation"))
    if command == "plan":
        require(env["BUMP"] == "patch", "Editorial Only requires patch bump")
        if env["OPERATION"] == "release":
            require(not env.get("RECOVERY_RUN_ID"), "Recovery ID supplied for normal release")
            plan = candidate(repo, head, env["REQUESTED_MODE"], editorial, site, scope)
        elif env["OPERATION"] == "recover-post-release":
            plan = recovery(repo, head, env["REQUESTED_MODE"], env["RECOVERY_RUN_ID"], editorial, site, scope)
        else:
            raise RuntimeError("Invalid editorial operation")
        proof = plan["proof"]
        body = json.dumps(plan, sort_keys=True, separators=(",", ":"))
        notifications = plan.get("notifications", {"indexnow": True, "web_push": True})
        recovery_guard = routing.editorial_recovery_guard(plan["recovery_run_id"]) if "recovery_run_id" in plan else ""
        output({"plan": body, "sha": head, "tag": plan["target_tag"], "mode": plan["web_push_mode"],
                "base_sha": proof["published_sha"], "base_deployment_id": proof["deployment_id"],
                "recovery_guard": recovery_guard, "run_indexnow": str(notifications["indexnow"]).lower(),
                "run_web_push": str(notifications["web_push"]).lower()})
        Path(env["RUNNER_TEMP"], "editorial-release-plan.json").write_text(body + "\n", encoding="utf-8")
        print(body)
        return
    plan = json.loads(env["RELEASE_PLAN"])
    require(plan["proof"]["head"] == head, "Preflight proof revision mismatch")
    if command == "recheck":
        pending = own_pending_pages(repo, head, plan["proof"]["deployment_id"], site.publication, env)
        require(plan["operation"] == "release" and candidate(repo, head, plan["web_push_mode"], editorial, site, scope,
                                                            own_pending_id=pending) == plan,
                "Editorial preflight changed; restart with new approval")
        require(own_pending_pages(repo, head, plan["proof"]["deployment_id"], site.publication, env) == pending,
                "Pages deployment state changed during recheck")
        editorial.require_main(repo, head, site)
    elif command == "post-publication" and plan["operation"] == "recover-post-release":
        require(recovery(repo, head, plan["web_push_mode"], plan["recovery_run_id"], editorial, site, scope) == plan,
                "Editorial recovery proof changed after approval")
    elif command in ("before-metadata", "post-publication"):
        post_guard(repo, head, plan, editorial, site, published=command == "post-publication")
        if command == "before-metadata":
            require(plan["operation"] == "release", "Recovery cannot create release metadata")
    else:
        raise RuntimeError("Invalid editorial command")


if __name__ == "__main__":
    main()
