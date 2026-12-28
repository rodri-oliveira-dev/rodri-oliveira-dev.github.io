"""Read-only decisions and one-shot dispatch for editorial reconciliation."""
import json
import re
import subprocess
import hashlib
from datetime import datetime, timezone

from release_http import tag_commit

SHA = re.compile(r"[0-9a-f]{40}")
PROFILES = ("deploy-editorial.yml", "deploy-site.yml", "deploy-pages.yml")
INDEXNOW_RECOVERY = "recover-indexnow.yml"
RELEASE_RECOVERY = "recover-release.yml"
ACTIVE = ("queued", "requested", "waiting", "pending", "in_progress")
PUBLICATION_JOBS = {
    "deploy-editorial.yml": ("Deploy editorial GitHub Pages", "Verify editorial publication",
                             "Create editorial immutable tag", "Create editorial GitHub Release"),
    "deploy-site.yml": ("Deploy GitHub Pages", "Verify published Pages site", "Create immutable release tag", "Create GitHub Release"),
    "deploy-pages.yml": ("Deploy GitHub Pages", "Verify published Pages site", "Create immutable release tag", "Create GitHub Release"),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_rows(api, repo, workflow, query):
    rows = []
    for page in range(1, 11):
        result = api(repo, f"actions/workflows/{workflow}/runs?branch=main&{query}&per_page=100&page={page}")
        batch = result["workflow_runs"]
        require(isinstance(batch, list) and type(result["total_count"]) is int and result["total_count"] <= 1000,
                "Incomplete workflow inventory")
        rows.extend(batch)
        if len(batch) < 100:
            require(len(rows) == result["total_count"], "Workflow inventory changed during pagination")
            break
    else:
        require(len(rows) == result["total_count"], "Workflow inventory exceeded bound")
    ids = [row["id"] for row in rows]
    require(all(type(i) is int and i > 0 for i in ids) and len(set(ids)) == len(ids), "Ambiguous workflow inventory")
    for row in rows:
        require(row.get("event") == "workflow_dispatch" and row.get("head_branch") == "main"
                and SHA.fullmatch(row.get("head_sha", "")) and row.get("path", "").split("@", 1)[0] == ".github/workflows/" + workflow
                and (row.get("repository") or {}).get("full_name") == repo, "Unexpected workflow identity")
    return sorted(rows, key=lambda row: row["id"], reverse=True)


def jobs_for(api, repo, run, *, detailed=False, attempt=None):
    attempt = run["run_attempt"] if attempt is None else attempt
    require(type(attempt) is int and attempt > 0, "Invalid run attempt")
    result = api(repo, f"actions/runs/{run['id']}/attempts/{attempt}/jobs?per_page=100")
    jobs = result["jobs"]
    require(result["total_count"] == len(jobs), "Incomplete job inventory")
    names = [job["name"] for job in jobs]
    require(len(names) == len(set(names)) and all(job.get("head_sha") == run["head_sha"]
            and job.get("run_id") == run["id"] and job.get("run_attempt") == attempt for job in jobs),
            "Ambiguous run job identity")
    return {job["name"]: job if detailed else job.get("conclusion") for job in jobs}


def failed_before_pages(workflow, jobs):
    """Require positive evidence that the Pages action did not execute."""
    if workflow not in PROFILES[:2]:
        return False
    pages, *later = PUBLICATION_JOBS[workflow]
    if not all(jobs.get(name, {}).get("conclusion") == "skipped" for name in later):
        return False
    job = jobs.get(pages, {})
    if job.get("conclusion") == "skipped":
        return True
    if job.get("status") != "completed" or job.get("conclusion") != "failure":
        return False
    steps = job.get("steps", [])
    action = "actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346"
    matches = [step for step in steps if step.get("name") in {action, "Run " + action}]
    if len(matches) != 1 or matches[0].get("conclusion") != "skipped":
        return False
    number = matches[0].get("number")
    if type(number) is not int:
        return False
    return any(type(step.get("number")) is int and step["number"] < number
               and step.get("conclusion") == "failure" for step in steps)


def unpublished_deployment(api, repo, deployment):
    """Exclude only terminal GitHub Actions Environment records linked to a
    failed exact run/job where the pinned Pages action provably never ran.
    Missing, partial, or conflicting evidence is not an exclusion."""
    identifier = deployment.get("id")
    sha = deployment.get("sha", "")
    if (type(identifier) is not int or identifier <= 0 or not SHA.fullmatch(sha)
            or deployment.get("ref") != "main" or deployment.get("task") != "deploy"
            or deployment.get("environment") != "github-pages"
            or (deployment.get("performed_via_github_app") or {}).get("slug") != "github-actions"):
        return False
    statuses = api(repo, f"deployments/{identifier}/statuses?per_page=100")
    if (not isinstance(statuses, list) or not 0 < len(statuses) < 100
            or statuses[0].get("state") not in {"failure", "error"}
            or any(s.get("state") not in {"queued", "pending", "in_progress", "failure", "error"} for s in statuses)):
        return False
    url = statuses[0].get("log_url", "")
    match = re.fullmatch(r"https://github\.com/" + re.escape(repo)
                         + r"/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)", url or "")
    if not match or any(s.get("log_url") not in (None, "", url) for s in statuses):
        return False
    run_id, job_id = map(int, match.groups())
    run = api(repo, f"actions/runs/{run_id}")
    path = run.get("path", "").split("@", 1)[0]
    if not path.startswith(".github/workflows/"):
        return False
    workflow = path.removeprefix(".github/workflows/")
    if (workflow not in PROFILES[:2] or run.get("id") != run_id or run.get("head_sha") != sha
            or run.get("head_branch") != "main" or run.get("event") != "workflow_dispatch"
            or (run.get("repository") or {}).get("full_name") != repo
            or run.get("status") != "completed" or run.get("conclusion") != "failure"):
        return False
    jobs = jobs_for(api, repo, run, detailed=True)
    job = jobs.get(PUBLICATION_JOBS[workflow][0], {})
    return (job.get("id") == job_id and job.get("conclusion") == "failure"
            and failed_before_pages(workflow, jobs))


def without_unpublished(api, repo, rows):
    """Filter only proven pre-Pages failures from an already bounded interval."""
    return [row for row in rows if not unpublished_deployment(api, repo, row)]


def validation_only(workflow, jobs):
    return (workflow == "deploy-pages.yml" and jobs.get("Validate release candidate") == "skipped"
            and jobs.get("Verify complete release") == "skipped"
            and "Build and test notifications backend" in jobs and "Generate PDF and build static site" in jobs)


def active_release(api, repo):
    # Query by status, not merely the latest 100 runs, so old waiting approvals remain visible.
    for workflow in (*PROFILES, INDEXNOW_RECOVERY, WEB_PUSH_RECOVERY, RELEASE_RECOVERY):
        for status in ACTIVE:
            for row in run_rows(api, repo, workflow, f"event=workflow_dispatch&status={status}"):
                if row.get("status") != "completed":
                    return f"Production queue occupied by {workflow} run {row['id']}"
    return None


def history(api, repo, sha):
    records = []
    for workflow in PROFILES:
        for row in run_rows(api, repo, workflow, f"event=workflow_dispatch&head_sha={sha}"):
            require(row["head_sha"] == sha, "Run inventory SHA mismatch")
            if row.get("status") != "completed":
                records.append((workflow, row, {}))
                continue
            jobs = jobs_for(api, repo, row)
            if not validation_only(workflow, jobs):
                records.append((workflow, row, jobs))
    return sorted(records, key=lambda item: item[1]["id"], reverse=True)


RESULT_JOBS = {"deploy-editorial.yml": "Verify complete editorial release",
               "deploy-site.yml": "Verify complete site-only release",
               "deploy-pages.yml": "Verify complete release"}


INDEXNOW_CALLER = "Notify search engines"
INDEXNOW_JOB = INDEXNOW_CALLER + " / Submit published public URLs"
RECOVERY_APPROVAL = "Authorize IndexNow recovery"
RECOVERY_PLAN = "Prove IndexNow-only recovery"
WEB_PUSH_PREFIX = {
    PROFILES[0]: "Reconcile Web Push after editorial release / ",
    PROFILES[1]: "Reconcile Web Push after site release / ",
    PROFILES[2]: "Reconcile Web Push after release / ",
}
REQUIRED_RELEASE_JOBS = {
    PROFILES[0]: ("Validate editorial release candidate", "Authorize editorial release",
                 "Restore PDFs and assemble editorial Pages artifact",
                 "Verify durable editorial release before post-processing"),
    PROFILES[1]: ("Validate site-only release candidate", "Authorize site-only release",
                 "Generate PDF and build static site"),
    PROFILES[2]: ("Validate release candidate", "Authorize release", "Plan workload infrastructure",
                 "Authorize workload plan", "Apply reviewed workload plan", "Package notifications backend",
                 "Reconcile diagnostic settings / Validate diagnostic operation and revision",
                 "Reconcile diagnostic settings / Plan diagnostic settings",
                 "Reconcile diagnostic settings / Authorize diagnostics plan",
                 "Reconcile diagnostic settings / Apply reviewed diagnostic settings",
                 "Deploy and verify notifications backend", "Generate PDF and build static site"),
}

RELEASE_SCOPE_JOB = "Record release scope before approval"
FULL_REUSE_JOB = "Revalidate deployed backend without redeploying"
FULL_DEPLOY_JOB = "Deploy and verify notifications backend"
FULL_PACKAGE_JOB = "Package notifications backend"
CONSOLIDATED_DIAGNOSTICS = {
    "Prepare diagnostic settings / Validate diagnostic operation and revision": "success",
    "Prepare diagnostic settings / Plan diagnostic settings": "success",
    "Prepare diagnostic settings / Authorize diagnostics plan": "skipped",
    "Prepare diagnostic settings / Apply reviewed diagnostic settings": "skipped",
    "Reconcile diagnostic settings / Validate diagnostic operation and revision": "success",
    "Reconcile diagnostic settings / Plan diagnostic settings": "skipped",
    "Reconcile diagnostic settings / Authorize diagnostics plan": "skipped",
    "Reconcile diagnostic settings / Apply reviewed diagnostic settings": "success",
}


def release_preparation(workflow, jobs):
    states = dict.fromkeys(REQUIRED_RELEASE_JOBS[workflow], "success")
    if RELEASE_SCOPE_JOB not in jobs:
        return states
    states[RELEASE_SCOPE_JOB] = "success"
    if workflow == PROFILES[2]:
        del states["Authorize workload plan"]
        states.update(CONSOLIDATED_DIAGNOSTICS)
        if jobs.get(FULL_REUSE_JOB) == "success":
            states.update({FULL_REUSE_JOB: "success", FULL_DEPLOY_JOB: "skipped", FULL_PACKAGE_JOB: "skipped"})
        else:
            states[FULL_REUSE_JOB] = "skipped"
    return states


def full_backend_proven(jobs):
    if jobs.get(FULL_REUSE_JOB, {}).get("conclusion") == "success":
        return job_step(jobs[FULL_REUSE_JOB], "Verify approved package, deployment provenance and current health")
    return all(job_step(jobs.get(FULL_DEPLOY_JOB, {}), name) for name in ("Deploy immutable package", "Smoke test"))


def indexnow_only_failure(workflow, run, jobs):
    """Conservatively prove IndexNow and the aggregate gate are the only failures."""
    if (workflow not in PROFILES or run.get("status") != "completed"
            or run.get("conclusion") != "failure" or not positive_id(run.get("run_attempt"))
            or run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main"
            or run.get("path", "").split("@", 1)[0] != ".github/workflows/" + workflow
            or not SHA.fullmatch(run.get("head_sha", ""))):
        return False
    preparation = release_preparation(workflow, jobs)
    required = set(PUBLICATION_JOBS[workflow])
    prefix = WEB_PUSH_PREFIX[workflow]
    required.add(prefix + "Validate durable publication evidence")
    if not all(jobs.get(name) == state for name, state in dict.fromkeys(required, "success").items() | preparation.items()):
        return False
    failed = {INDEXNOW_JOB, RESULT_JOBS[workflow]}
    if not all(jobs.get(name) == "failure" for name in failed):
        return False
    if not web_push_completed(workflow, jobs):
        return False
    allowed = required | set(preparation) | failed | {prefix + name for name in WEB_PUSH_STAGES}
    return release_inventory(workflow, jobs, allowed)


def recovery_job_name(run, *, legacy=False):
    source = f"run {run['id']} SHA {run['head_sha']}"
    return f"Recover IndexNow for {source}" + ("" if legacy else f" attempt {run['run_attempt']}")


def indexnow_recovered(api, repo, workflow, original, jobs):
    if not indexnow_only_failure(workflow, original, jobs):
        return False
    if (original.get("repository") or {}).get("full_name") != repo:
        return False
    proven = []
    for run in run_rows(api, repo, INDEXNOW_RECOVERY, "event=workflow_dispatch&status=success"):
        if (run["id"] <= original["id"] or run.get("status") != "completed"
                or run.get("conclusion") != "success" or run.get("run_attempt") != 1):
            continue
        evidence = jobs_for(api, repo, run, detailed=True)
        name = recovery_job_name(original)
        if original["run_attempt"] == 1 and name not in evidence:
            name = recovery_job_name(original, legacy=True)
        if set(evidence) != {RECOVERY_PLAN, RECOVERY_APPROVAL, name}:
            continue
        if not all(job.get("conclusion") == "success" for job in evidence.values()):
            continue
        steps = evidence[name].get("steps", [])
        for step_name in ("Verify centralized recovery authorization", "Recover confirmed publication"):
            if [step.get("conclusion") for step in steps if step.get("name") == step_name] != ["success"]:
                break
        else:
            proven.append(name)
    require(len(proven) <= 1, "Ambiguous IndexNow recovery: multiple matching receipts")
    if proven == [recovery_job_name(original)]:
        original_indexnow_evidence(api, repo, workflow, original)
    return bool(proven)


WEB_PUSH_RECOVERY = "reconcile-web-push.yml"
WEB_PUSH_RECOVERY_RESOLVE = "Resolve latest effective publication"
WEB_PUSH_RECOVERY_APPROVE = "Authorize Web Push recovery"
WEB_PUSH_RECOVERY_PREFIX = "Reconcile without redeploying / "
WEB_PUSH_STAGES = (
    "Validate durable publication evidence",
    "Enforce privacy and kill-switch gates",
    "Build immutable Web Push orchestrator",
    "Reconcile campaigns and claim bounded work",
    "Enqueue validated campaign IDs",
    "Persist enqueue outcomes",
)
RELEASE_AGGREGATE_STEPS = {
    "deploy-pages.yml": "Reject incomplete release",
    "deploy-site.yml": "Reject incomplete site-only release",
    "deploy-editorial.yml": "Distinguish durable publication from incomplete post-processing",
}
FULL_MIGRATION_JOBS = (
    "Verify named Azure Function Keys after backend deploy",
    "Verify Worker secrets and 100 percent deployment",
    "Confirm owner-controlled registration and cancellation",
)
RECOVERY_TAG = r"[0-9]+\.[0-9]+\.[0-9]+"
RECOVERY_ID = r"[1-9][0-9]*"
WEB_PUSH_RECOVERY_MARKER = re.compile(rf"Record Web Push recovery v[12] for run ({RECOVERY_ID}) tag ({RECOVERY_TAG}) proof ([0-9a-f]{{64}})")
INDEXNOW_SUBMIT = "Select and notify confirmed publication"
INDEXNOW_SAFE_FAILURE = "Record confirmed IndexNow non-submission"


def recovery_time(value):
    try:
        stamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise RuntimeError("Missing or invalid recovery timestamp") from None
    if stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise RuntimeError("Recovery timestamp must be UTC")
    return stamp


def job_step(job, name, conclusion="success"):
    return [(row.get("status"), row.get("conclusion")) for row in job.get("steps", [])
            if row.get("name") == name] == [("completed", conclusion)]


def positive_id(value):
    return type(value) is int and value > 0


def recovery_jobs_complete(jobs):
    ids = [job.get("id") for job in jobs.values()]
    return (all(positive_id(value) for value in ids) and len(set(ids)) == len(ids)
            and all(job.get("status") == "completed" for job in jobs.values()))


def release_inventory(workflow, jobs, allowed):
    if workflow == PROFILES[2]:
        ci = "Build and test notifications backend"
        if jobs.get(ci) != "skipped":
            return False
        allowed.add(ci)
        if set(FULL_MIGRATION_JOBS) & jobs.keys():
            if [jobs.get(name) for name in FULL_MIGRATION_JOBS] not in (["success"] * 3, ["skipped"] * 3):
                return False
            allowed.update(FULL_MIGRATION_JOBS)
    return set(jobs) == allowed


def indexnow_not_submitted(job, step=INDEXNOW_SUBMIT):
    return (job_step(job, step, "skipped")
            or (job_step(job, step, "failure") and job_step(job, INDEXNOW_SAFE_FAILURE)))


def require_previous_indexnow_not_submitted(job, step):
    require(not job_step(job, step), "INDEXNOW_COMPLETE: IndexNow submission already completed in a previous recovery")
    require(job.get("conclusion") == "skipped" or indexnow_not_submitted(job, step),
            "INDEXNOW_UNCERTAIN: Ambiguous previous IndexNow recovery; verify provider acceptance before retrying")


def check_previous_indexnow_recoveries(api, repo, source, current_id=None):
    isolated_name = re.compile(re.escape(recovery_job_name(source, legacy=True)) + r"(?: attempt [1-9][0-9]*)?")
    release_name = f"Resume IndexNow for run {source['id']} / Submit published public URLs"
    for workflow in (INDEXNOW_RECOVERY, RELEASE_RECOVERY):
        for run in run_rows(api, repo, workflow, "event=workflow_dispatch"):
            # Both workflows hold the production release lock. Pending runs have not submitted.
            if run["id"] <= source["id"] or run["id"] == current_id or run.get("status") != "completed":
                continue
            jobs = jobs_for(api, repo, run, detailed=True, attempt=1)
            if workflow == RELEASE_RECOVERY:
                if release_name in jobs:
                    require_previous_indexnow_not_submitted(jobs[release_name], INDEXNOW_SUBMIT)
                continue
            isolated = {name: job for name, job in jobs.items() if name.startswith("Recover IndexNow for run ")}
            if jobs.get(RECOVERY_APPROVAL, {}).get("conclusion") == "success":
                require(len(isolated) == 1,
                        "Ambiguous previous IndexNow recovery: the approved submission job is missing or duplicated")
            for name, job in isolated.items():
                if isolated_name.fullmatch(name):
                    require_previous_indexnow_not_submitted(job, "Recover confirmed publication")


def editorial_indexnow_state(jobs):
    caller, submit = jobs.get(INDEXNOW_CALLER), jobs.get(INDEXNOW_JOB)
    if caller is not None:
        return "pending" if submit is None and caller.get("conclusion") == "skipped" else "ambiguous"
    if submit is not None:
        if submit.get("conclusion") == "success" and job_step(submit, INDEXNOW_SUBMIT):
            return "complete"
        if submit.get("conclusion") == "skipped" or indexnow_not_submitted(submit):
            return "pending"
    return "ambiguous"


def web_push_completed(workflow, conclusions):
    prefix = WEB_PUSH_PREFIX[workflow]
    evidence, *gate, enqueue, persist = [conclusions.get(prefix + name) for name in WEB_PUSH_STAGES]
    return evidence == "success" and (
        (gate == ["skipped"] * 3 and enqueue == persist == "skipped")
        or (gate == ["success"] * 3 and enqueue == persist and enqueue in {"success", "skipped"})
    )


def editorial_recovery_guard(run_id):
    return f"Verify durable editorial recovery for original run {run_id}"


def editorial_recovery_verified(original, conclusions):
    profile = PROFILES[0]
    return (conclusions.get(editorial_recovery_guard(original["id"])) == "success"
            and conclusions.get("Authorize editorial release") == "success"
            and all(conclusions.get(name) == "skipped" for name in (
                "Restore PDFs and assemble editorial Pages artifact", *PUBLICATION_JOBS[profile])))


def attempt_start(api, repo, original, number):
    attempt = api(repo, f"actions/runs/{original['id']}/attempts/{number}")
    require(all(attempt.get(key) == original.get(key) for key in
                ("id", "head_sha", "head_branch", "event", "path"))
            and (attempt.get("repository") or {}).get("full_name") == repo
            and attempt.get("run_attempt") == number and attempt.get("status") == "completed"
            and attempt.get("conclusion") == "failure",
            "Ambiguous release: attempt identity or conclusion changed")
    return recovery_time(attempt.get("run_started_at"))


def preserved_job(prior, job):
    fields = ("conclusion", "steps")
    if prior.get("conclusion") != "skipped":
        fields += ("started_at", "completed_at")
    return all(job.get(field) == prior.get(field) for field in fields)


def verify_original_job_times(jobs, aggregate, started):
    aggregate_start = recovery_time(jobs[aggregate].get("started_at"))
    require(all(started <= recovery_time(job.get("started_at")) <=
                recovery_time(job.get("completed_at")) <= aggregate_start
                for name, job in jobs.items() if name != aggregate and job["conclusion"] == "success"),
            "Ambiguous release: original job chronology is inconsistent")


def fresh_stage_end(jobs, stages, started, seen_ids):
    end = started
    for name in stages:
        job = jobs[name]
        began = recovery_time(job.get("started_at"))
        completed = recovery_time(job.get("completed_at"))
        require(job["id"] not in seen_ids and began <= completed and (end is None or end <= began),
                "Ambiguous release: stage execution or chronology is inconsistent")
        end = completed
    return end


def isolated_attempts(api, repo, workflow, original, classify, stages):
    """Use the original job IDs; later attempt listings can clone carried job records."""
    latest = original.get("run_attempt")
    require(positive_id(latest) and latest <= 10
            and (original.get("repository") or {}).get("full_name") == repo,
            "Ambiguous release: invalid repository or attempt inventory")
    first = previous = previous_end = previous_failure = None
    seen_ids = set()
    aggregate = RESULT_JOBS[workflow]
    for number in range(1, latest + 1):
        jobs = jobs_for(api, repo, original, detailed=True, attempt=number)
        states = {name: job.get("conclusion") for name, job in jobs.items()}
        require(recovery_jobs_complete(jobs) and classify(workflow, original, states),
                "Ambiguous release: missing, inconsistent or non-isolated jobs")
        require(job_step(jobs[aggregate], RELEASE_AGGREGATE_STEPS[workflow], "failure"),
                "Ambiguous release: aggregate failure step is missing")
        failure = next(i for i, name in enumerate(stages) if states[name] == "failure")
        # Historical single-attempt receipts use the original job inventory.
        started = attempt_start(api, repo, original, number) if latest > 1 else None
        lower = 0
        if previous is None:
            first = jobs
            if started is not None:
                verify_original_job_times(jobs, aggregate, started)
        else:
            require(previous_end <= started, "Ambiguous release: attempt chronology is inconsistent")
            require(failure >= previous_failure, "Ambiguous release: failed stage regressed")
            lower = previous_failure
            changed = {aggregate, *stages[lower:failure + 1]}
            require(jobs.keys() == previous.keys() and all(
                preserved_job(previous[name], job) for name, job in jobs.items() if name not in changed
            ), "Ambiguous release: steps outside the failed stage progression changed")
        # Completed predecessors can be carried with a new ID. Every job that
        # advanced (or failed again) must have actually executed in this attempt.
        # Ignore skipped-job timestamps, which Actions regenerates independently.
        end = fresh_stage_end(jobs, (*stages[lower:failure + 1], aggregate), started, seen_ids)
        if stages == (INDEXNOW_JOB,):
            require(indexnow_not_submitted(jobs[INDEXNOW_JOB]),
                    "Ambiguous IndexNow receipt: verify acceptance before attempting another submission")
        else:
            require(job_step(jobs[INDEXNOW_JOB], INDEXNOW_SUBMIT),
                    "Original release IndexNow evidence is incomplete")
        seen_ids.update(job["id"] for job in jobs.values())
        previous, previous_end, previous_failure = jobs, end, failure
    if workflow == PROFILES[2]:
        require(full_backend_proven(first),
                "Original Full backend deploy and smoke are not proven")
    return first, previous_end


def original_indexnow_evidence(api, repo, workflow, original):
    return isolated_attempts(api, repo, workflow, original, indexnow_only_failure, (INDEXNOW_JOB,))


def web_push_only_failure(workflow, run, jobs):
    """Check the complete inventory of an original release attempt."""
    if (workflow not in PROFILES or run.get("status") != "completed"
            or run.get("conclusion") != "failure" or not positive_id(run.get("run_attempt"))
            or run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main"
            or run.get("path", "").split("@", 1)[0] != ".github/workflows/" + workflow
            or not SHA.fullmatch(run.get("head_sha", ""))):
        return False
    preparation = release_preparation(workflow, jobs)
    required = set(PUBLICATION_JOBS[workflow])
    required.add(INDEXNOW_JOB)
    if not all(jobs.get(name) == state for name, state in dict.fromkeys(required, "success").items() | preparation.items()):
        return False
    aggregate = RESULT_JOBS[workflow]
    if jobs.get(aggregate) != "failure":
        return False
    push = [WEB_PUSH_PREFIX[workflow] + name for name in WEB_PUSH_STAGES]
    states = [jobs.get(name) for name in push]
    if states.count("failure") != 1:
        return False
    failed = states.index("failure")
    if states != ["success"] * failed + ["failure"] + ["skipped"] * (len(push) - failed - 1):
        return False
    allowed = required | set(preparation) | set(push) | {aggregate}
    return release_inventory(workflow, jobs, allowed)


def original_web_push_evidence(api, repo, workflow, original):
    require(workflow in WEB_PUSH_PREFIX, "Unknown release workflow for Web Push recovery")
    stages = tuple(WEB_PUSH_PREFIX[workflow] + stage for stage in WEB_PUSH_STAGES)
    return isolated_attempts(api, repo, workflow, original, web_push_only_failure, stages)


def recovery_release_id(api, repo, sha, tag, job):
    release = api(repo, f"releases/tags/{tag}")
    ref = api(repo, f"git/ref/tags/{tag}").get("object", {})
    require(tag_commit(ref, lambda oid: api(repo, f"git/tags/{oid}")) == sha
                    and release.get("tag_name") == tag and positive_id(release.get("id"))
                    and release.get("draft") is False and release.get("prerelease") is False
                    and recovery_time(job.get("started_at")) <= recovery_time(release.get("published_at")) <= recovery_time(job.get("completed_at")),
                    "Release tag, SHA or publication time differs from the original release")
    return release["id"]


def historical_pages_rows(api, repo):
    """Read ordered Pages history until the caller finds its effective deployment."""
    previous = None
    for page in range(1, 101):
        endpoint = "deployments?environment=github-pages&per_page=100"
        if page > 1:
            endpoint += f"&page={page}"
        rows = api(repo, endpoint)
        require(isinstance(rows, list) and len(rows) <= 100
                and all(positive_id(row.get("id")) for row in rows)
                and len({row["id"] for row in rows}) == len(rows),
                "Invalid Pages deployment inventory")
        ordered = sorted(rows, key=lambda row: row["id"], reverse=True)
        if ordered:
            require(previous is None or ordered[0]["id"] < previous,
                    "Pages deployment inventory changed during pagination")
            previous = ordered[-1]["id"]
        yield from ordered
        if len(rows) < 100:
            return
    raise RuntimeError("Pages deployment history exceeded verification limit")


def effective_pages_row_at(api, repo, cutoff):
    for row in historical_pages_rows(api, repo):
        if cutoff is not None and recovery_time(row.get("created_at")) > cutoff:
            continue
        if unpublished_deployment(api, repo, row):
            continue
        require(SHA.fullmatch(row.get("sha", "")) and row.get("ref") == "main"
                and row.get("task") == "deploy" and row.get("environment") == "github-pages"
                and (row.get("performed_via_github_app") or {}).get("slug") == "github-actions",
                "Pages publication superseded or ambiguous")
        return row
    raise RuntimeError("No effective Pages deployment for recovery")


def pages_success_at(api, repo, row, cutoff):
    statuses = api(repo, f"deployments/{row['id']}/statuses?per_page=100")
    require(isinstance(statuses, list) and 0 < len(statuses) < 100,
            "Missing or incomplete Pages status history")
    observed = [status for status in statuses
                if cutoff is None or recovery_time(status.get("created_at")) <= cutoff]
    successes = [status for status in observed if status.get("state") == "success"]
    require(bool(observed) and observed[0].get("state") == "success" and len(successes) == 1
            and positive_id(successes[0].get("id")),
            "Pages publication has no unambiguous success at the recovery time")
    return successes[0]


def recovery_pages_ids(api, repo, original, job, cutoff):
    require(positive_id(job.get("id")), "Invalid Pages deployment job identity")
    job_url = f"https://github.com/{repo}/actions/runs/{original['id']}/job/{job['id']}"
    row = effective_pages_row_at(api, repo, cutoff)
    require(row.get("sha") == original["head_sha"], "Pages publication superseded or ambiguous")
    success = pages_success_at(api, repo, row, cutoff)
    require(success.get("log_url") == job_url, "Pages publication does not match the exact original job")
    return row["id"], success["id"]


def web_push_recovery_marker(api, repo, workflow, original, recovery, tag, jobs, cutoff=None):
    pages, *_, release = PUBLICATION_JOBS[workflow]
    deployment_id, status_id = recovery_pages_ids(api, repo, original, jobs[pages], cutoff)
    release_id = recovery_release_id(api, repo, original["head_sha"], tag, jobs[release])
    attempt = original["run_attempt"]
    version = 1 if attempt == 1 else 2
    proof = {
        "schema": version, "repository": repo, "mode": "enqueue", "authorization": "release-dev", "workflow": workflow,
        "published_sha": original["head_sha"], "source_run": original["id"], "source_attempt": attempt,
        "recovery_sha": recovery["head_sha"], "recovery_run": recovery["id"], "recovery_attempt": 1,
        "deployment": deployment_id, "status": status_id, "release": release_id, "tag": tag,
    }
    digest = hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()
    return f"Record Web Push recovery v{version} for run {original['id']} tag {tag} proof {digest}"


def web_push_recovery_drained(job):
    return (job_step(job, "Verify recovery drained authorized enqueue work")
            or job_step(job, "Verify recovery drained all enqueue work"))


def web_push_effect_receipt(jobs, stages):
    """Prove that authorized enqueue work was drained or that no work remained."""
    for key, check in (
        (stages[0], "Validate mode and exact published SHA"),
        (stages[1], "Fail closed until privacy gates and switches are explicit"),
        (stages[2], "Seal build with revision and run identity"),
        (stages[3], "Validate durable no-work proof"),
    ):
        if jobs[key].get("conclusion") != "success" or not job_step(jobs[key], check):
            return None
    effects = [jobs[key].get("conclusion") for key in stages[-2:]]
    if (effects == ["skipped", "skipped"]
            and job_step(jobs[stages[3]], "Record proven absence of recovery enqueue work")):
        return stages[3]
    if (effects == ["success", "success"]
            and job_step(jobs[stages[-2]], "Send campaign IDs only")
            and web_push_recovery_drained(jobs[stages[-1]])):
        return stages[-1]
    return None


def web_push_recovery_result_job(jobs, original):
    matches = [(name, match) for name in jobs if (match := WEB_PUSH_RECOVERY_MARKER.fullmatch(name))
               and match[1] == str(original["id"])]
    if len(matches) != 1:
        return None
    name, match = matches[0]
    stages = [WEB_PUSH_RECOVERY_PREFIX + stage for stage in WEB_PUSH_STAGES]
    if set(jobs) != {WEB_PUSH_RECOVERY_RESOLVE, WEB_PUSH_RECOVERY_APPROVE, name, *stages}:
        return None
    if not recovery_jobs_complete(jobs):
        return None
    for key, check in (
        (WEB_PUSH_RECOVERY_RESOLVE, "Prove isolated recovery before approval"),
        (WEB_PUSH_RECOVERY_APPROVE, "Record approved execution context"),
        (name, "Verify authorized isolated recovery proof"),
    ):
        if jobs[key].get("conclusion") != "success" or not job_step(jobs[key], check):
            return None
    if web_push_effect_receipt(jobs, stages) is None:
        return None
    return name, match[2]


def web_push_recovered(api, repo, workflow, original):
    original_jobs, failed_at = original_web_push_evidence(api, repo, workflow, original)
    proven = []
    for run in run_rows(api, repo, WEB_PUSH_RECOVERY, "event=workflow_dispatch&status=success"):
        if (run["id"] <= original["id"] or run.get("status") != "completed"
                or run.get("conclusion") != "success" or run.get("run_attempt") != 1):
            continue
        jobs = jobs_for(api, repo, run, detailed=True)
        result = web_push_recovery_result_job(jobs, original)
        if result is None:
            continue
        name, tag = result
        if recovery_time(run.get("created_at")) < failed_at:
            continue
        cutoff = recovery_time(jobs[name].get("completed_at"))
        if not recovery_time(run.get("created_at")) <= recovery_time(jobs[name].get("started_at")) <= cutoff:
            continue
        if any(recovery_time(job.get("completed_at")) > recovery_time(jobs[name].get("started_at"))
               for key, job in jobs.items() if key != name and job.get("conclusion") == "success"):
            continue
        if name == web_push_recovery_marker(api, repo, workflow, original, run, tag, original_jobs, cutoff):
            proven.append(run["id"])
    require(len(proven) <= 1, "Ambiguous Web Push recovery: multiple matching receipts")
    return bool(proven)


def recovered_metadata_candidate(workflow, original, jobs):
    """A completed Pages deployment stopped at smoke, before formal publication."""
    pages, smoke, tag, release = PUBLICATION_JOBS[workflow]
    preparation = release_preparation(workflow, jobs)
    allowed = set(preparation) | {pages, smoke, tag, release, RESULT_JOBS[workflow],
                                  INDEXNOW_CALLER, WEB_PUSH_PREFIX[workflow][:-3]}
    return (original.get("conclusion") == "failure" and original.get("status") == "completed"
            and original.get("run_attempt") == 1
            and jobs.get(pages) == "success" and jobs.get(smoke) == "failure"
            and jobs.get(tag) == jobs.get(release) == "skipped"
            and jobs.get(RESULT_JOBS[workflow]) == "failure"
            and jobs.get(INDEXNOW_CALLER) == "skipped"
            and jobs.get(WEB_PUSH_PREFIX[workflow][:-3]) == "skipped"
            and all(jobs.get(name) == state for name, state in preparation.items())
            and release_inventory(workflow, jobs, allowed))


def metadata_recovery_release(api, repo, original):
    """Find the single bot-authored release receipt, including historical Full baselines."""
    marker = re.compile(rf"<!-- release-metadata-recovery:v1 source={original['id']} "
                        rf"run=({RECOVERY_ID}) sha={original['head_sha']} tag=({RECOVERY_TAG}) -->")
    matches = []
    for page in range(1, 11):
        rows = api(repo, f"releases?per_page=100&page={page}")
        require(isinstance(rows, list) and len(rows) <= 100, "Invalid release inventory")
        for row in rows:
            markers = [line for line in (row.get("body") or "").splitlines()
                       if line.startswith(("<!-- release-publication:", "<!-- release-metadata-recovery:"))]
            for line in markers:
                match = marker.fullmatch(line)
                if match:
                    require(markers == [line] and row.get("tag_name") == match[2]
                            and (row.get("author") or {}).get("login") == "github-actions[bot]"
                            and row.get("draft") is False and row.get("prerelease") is False
                            and positive_id(row.get("id")), "Invalid recovered release receipt")
                    matches.append((int(match[1]), match[2], row["id"]))
        if len(rows) < 100:
            break
    else:
        raise RuntimeError("Incomplete release inventory for metadata recovery")
    require(len(matches) <= 1, "Ambiguous recovered release receipt")
    return matches[0] if matches else None


def metadata_recovery_job(jobs, name, step):
    return (jobs.get(name, {}).get("conclusion") == "success"
            and job_step(jobs[name], step))


def approved_metadata_recovery(jobs):
    return (recovery_jobs_complete(jobs)
            and metadata_recovery_job(jobs, "Prove existing publication and recovery scope",
                                      "Verify immutable archive and public bytes before approval")
            and metadata_recovery_job(jobs, "Prove existing publication and recovery scope",
                                      "Validate immutable input before checking out the publication")
            and metadata_recovery_job(jobs, "Authorize release metadata recovery",
                                      "Record authorization for the planned recovery only"))


def first_recovery_attempt(api, repo, run):
    """Use GitHub's historical attempt result, never a rerun's current conclusion."""
    require(positive_id(run.get("run_attempt")), "Invalid recovery attempt")
    if run["run_attempt"] == 1:
        return run
    first = api(repo, f"actions/runs/{run['id']}/attempts/1")
    require(all(first.get(key) == run.get(key) for key in
                ("id", "head_sha", "head_branch", "event", "path", "created_at"))
            and (first.get("repository") or {}).get("full_name") == repo
            and (first.get("head_repository") or {}).get("full_name") == repo
            and first.get("run_attempt") == 1 and first.get("status") == "completed"
            and first.get("conclusion") in ("success", "failure", "cancelled"),
            "Ambiguous historical recovery attempt")
    return first


def indexnow_effect_receipt(job):
    """The external submission is durable even if the later summary/job fails."""
    checks = ("Verify notification mode and exact revision",
              "Verify centralized release authorization", INDEXNOW_SUBMIT)
    if (job.get("status") != "completed" or job.get("conclusion") not in ("success", "failure", "cancelled")
            or not all(job_step(job, step) for step in checks)):
        return False
    steps = [next(step for step in job["steps"] if step["name"] == name) for name in checks]
    started = recovery_time(job.get("started_at"))
    ended = recovery_time(job.get("completed_at"))
    for step in steps:
        begin = recovery_time(step.get("started_at"))
        finish = recovery_time(step.get("completed_at"))
        if not started <= begin <= finish <= ended:
            return False
        started = finish
    return True


def manual_web_push_claims(api, repo, original, pages_job, metadata_at):
    """Inventory manual enqueue claims while this publication was effective.

    The workflow's head SHA is its code revision, not necessarily the published
    revision. The protected enqueue lock and exact-revision revalidation bind
    preparation to the effective Pages deployment at the time of the job.
    """
    latest = None
    prepare = WEB_PUSH_RECOVERY_PREFIX + WEB_PUSH_STAGES[3]
    for run in run_rows(api, repo, WEB_PUSH_RECOVERY, "event=workflow_dispatch"):
        if (run["id"] <= original["id"] or run.get("status") != "completed"
                or (run.get("head_repository") or {}).get("full_name") != repo):
            continue
        jobs = jobs_for(api, repo, run, detailed=True, attempt=1)
        claim = jobs.get(prepare)
        if claim is None or claim.get("conclusion") == "skipped":
            continue
        # If preparation was explicitly skipped, the claim-writing command never ran.
        if job_step(claim, "Prepare idempotent enqueue manifest", "skipped"):
            continue
        require(claim.get("status") == "completed" and positive_id(claim.get("id")),
                "Incomplete manual Web Push claim history")
        began = recovery_time(claim.get("started_at"))
        ended = recovery_time(claim.get("completed_at"))
        require(began <= ended, "Invalid manual Web Push claim interval")
        if ended < metadata_at:
            continue
        row = effective_pages_row_at(api, repo, began)
        if row.get("sha") != original["head_sha"]:
            # Only exclude a verified successor, not an ambiguous or failed deployment.
            require(recovery_time(row.get("created_at")) > metadata_at,
                    "Manual Web Push claim publication is ambiguous")
            require(job_step(claim, "Revalidate publication immediately before campaign writes"),
                    "Manual Web Push claim cannot be attributed to the successor publication")
            pages_success_at(api, repo, row, began)
            continue
        recovery_pages_ids(api, repo, original, pages_job, began)
        at = (ended, run["id"])
        latest = max(latest, at) if latest else at
    return latest


def metadata_post_recovered(api, repo, workflow, original, conclusions):
    if not recovered_metadata_candidate(workflow, original, conclusions):
        return False
    if ((original.get("repository") or {}).get("full_name") != repo
            or (original.get("head_repository") or {}).get("full_name") != repo
            or original.get("path") != ".github/workflows/" + workflow
            or original.get("event") != "workflow_dispatch" or original.get("head_branch") != "main"
            or not SHA.fullmatch(original.get("head_sha", ""))):
        return False
    receipt = metadata_recovery_release(api, repo, original)
    if receipt is None:
        return False
    metadata_id, tag, release_id = receipt
    original_jobs = jobs_for(api, repo, original, detailed=True, attempt=1)
    require(recovery_jobs_complete(original_jobs)
            and {name: job.get("conclusion") for name, job in original_jobs.items()} == conclusions,
            "Original metadata recovery job inventory changed")
    if workflow == PROFILES[2] and not full_backend_proven(original_jobs):
        return False
    failed_at = recovery_time(original_jobs[RESULT_JOBS[workflow]].get("completed_at"))
    source = original["id"]
    finalize = f"Finalize approved release metadata for run {source}"
    index_prefix = f"Resume IndexNow for run {source}"
    push_prefix = f"Resume Web Push for run {source}"
    index = index_prefix + " / Submit published public URLs"
    push = [push_prefix + " / " + name for name in WEB_PUSH_STAGES]
    guard = "Recheck approved post-release scope"
    proofs = {}
    latest_claim = latest_drain = dry_run = None
    runs = run_rows(api, repo, RELEASE_RECOVERY, "event=workflow_dispatch")
    for run in sorted(runs, key=lambda row: row["id"]):
        if (run["id"] < metadata_id or run["id"] <= source or run.get("status") != "completed"
                or (run.get("head_repository") or {}).get("full_name") != repo):
            continue
        jobs = jobs_for(api, repo, run, detailed=True, attempt=1)
        # A failed/cancelled prepare can have persisted claims. A dry-run never drains them.
        claim = jobs.get(push[3])
        if claim is not None and claim.get("conclusion") != "skipped":
            require(claim.get("status") == "completed" and positive_id(claim.get("id")),
                    "Incomplete Web Push claim history")
            claim_at = (recovery_time(claim.get("completed_at")), run["id"])
            latest_claim = max(latest_claim, claim_at) if latest_claim else claim_at
        if not approved_metadata_recovery(jobs):
            continue
        first = first_recovery_attempt(api, repo, run)
        def skipped(name):
            return jobs.get(name, {}).get("conclusion") == "skipped"
        common = {"Prove existing publication and recovery scope", "Authorize release metadata recovery"}
        skipped_finalize = finalize if finalize in jobs else "Finalize approved release metadata for run ${{ inputs.original_run }}"
        if run["id"] == metadata_id:
            if not (set(jobs) == common | {finalize, guard, index_prefix, push_prefix}
                    and first.get("conclusion") in ("success", "failure", "cancelled")
                    and jobs[finalize].get("conclusion") in ("success", "failure", "cancelled")
                    and skipped(guard) and skipped(index_prefix) and skipped(push_prefix)):
                return False
            published = api(repo, f"releases/tags/{tag}")
            published_at = recovery_time(published.get("published_at"))
            expected_marker = (f"<!-- release-metadata-recovery:v1 source={source} run={metadata_id} "
                               f"sha={original['head_sha']} tag={tag} -->")
            markers = [line for line in (published.get("body") or "").splitlines()
                       if line.startswith(("<!-- release-publication:", "<!-- release-metadata-recovery:"))]
            steps = [step for step in jobs[finalize].get("steps", [])
                     if step.get("name") == "Recheck approved scope and publish only immutable metadata"]
            if not (markers == [expected_marker] and (published.get("author") or {}).get("login") == "github-actions[bot]"
                    and len(steps) == 1 and steps[0].get("status") in ("completed", "in_progress")
                    and steps[0].get("conclusion") in (None, "success", "failure", "cancelled")
                    and recovery_time(steps[0].get("started_at")) <= published_at
                    and recovery_release_id(api, repo, original["head_sha"], tag, jobs[finalize]) == release_id):
                return False
            operation, terminal = "metadata", finalize
        elif ("metadata" in proofs and
              metadata_recovery_job(jobs, guard, "Verify exact publication and pending component")
              and skipped(skipped_finalize)):
            if (set(jobs) == common | {guard, skipped_finalize, index, push_prefix}
                    and first.get("conclusion") in ("success", "failure", "cancelled")
                    and indexnow_effect_receipt(jobs[index])
                    and skipped(push_prefix)):
                operation, terminal = "indexnow", index
            elif (first.get("conclusion") == "success"
                  and set(jobs) == common | {guard, skipped_finalize, index_prefix, *push}
                  and metadata_recovery_job(jobs, push[0], "Validate mode and exact published SHA")
                  and skipped(index_prefix)):
                if all(skipped(name) for name in push[1:]):
                    operation, terminal = "web-push-dry-run", push[0]
                elif (terminal := web_push_effect_receipt(jobs, push)) is not None:
                    operation = "web-push-drained"
                else:
                    continue
            else:
                continue
        else:
            continue
        started = recovery_time(run.get("created_at"))
        ended = recovery_time(jobs[terminal].get("completed_at"))
        require(failed_at <= started <= recovery_time(jobs[terminal].get("started_at")) <= ended,
                "Recovery execution does not follow the original failure")
        sequence = ["Prove existing publication and recovery scope", "Authorize release metadata recovery"]
        if operation != "metadata":
            require(proofs["metadata"] <= recovery_time(jobs[sequence[0]].get("started_at")),
                    "Post-release recovery predates metadata publication")
            sequence.append(guard)
        sequence.append(terminal)
        require(all(recovery_time(jobs[first].get("completed_at")) <= recovery_time(jobs[second].get("started_at"))
                    for first, second in zip(sequence, sequence[1:])), "Recovery jobs violate approved execution order")
        if operation == "web-push-dry-run":
            dry_run = max(dry_run, ended) if dry_run else ended
        elif operation == "web-push-drained":
            # Enqueue completion/no-work must follow all claim attempts. Concordant repeats are valid.
            drained_at = (ended, run["id"])
            latest_drain = max(latest_drain, drained_at) if latest_drain else drained_at
        else:
            require(operation not in proofs, "Ambiguous metadata recovery operation")
            proofs[operation] = ended
    if set(proofs) != {"metadata", "indexnow"}:
        return False
    pages_job = original_jobs[PUBLICATION_JOBS[workflow][0]]
    manual_claim = manual_web_push_claims(api, repo, original, pages_job, proofs["metadata"])
    if manual_claim is not None:
        latest_claim = max(latest_claim, manual_claim) if latest_claim else manual_claim
    if latest_claim is not None:
        if latest_drain is None or latest_drain < latest_claim:
            return False
        push_proven_at = latest_drain[0]
    elif dry_run is not None:
        push_proven_at = dry_run
    else:
        return False
    recovery_pages_ids(api, repo, original, pages_job, max(*proofs.values(), push_proven_at))
    return True


def post_release_recovered(api, repo, workflow, original, jobs):
    if indexnow_only_failure(workflow, original, jobs):
        return indexnow_recovered(api, repo, workflow, original, jobs)
    if web_push_only_failure(workflow, original, jobs):
        return web_push_recovered(api, repo, workflow, original)
    return metadata_post_recovered(api, repo, workflow, original, jobs)


def published_state(records, *, api=None, repo=None):
    # Ignore rejected/no-op attempts after a real publication, but never hide a
    # failed post-release by treating an existing tag as successful delivery.
    original = next((item for item in records if all(item[2].get(name) == "success"
                     for name in PUBLICATION_JOBS[item[0]]) or recovered_metadata_candidate(*item)), None)
    if original is None:
        return "unknown", None
    workflow, run, original_jobs = original
    if recovered_metadata_candidate(workflow, run, original_jobs):
        if api is not None and metadata_post_recovered(api, repo, workflow, run, original_jobs):
            return "complete", run["id"]
        return "manual-recovery", run["id"]
    if run.get("conclusion") == "success" and original_jobs.get(RESULT_JOBS[workflow]) == "success":
        return "complete", run["id"]
    if web_push_only_failure(workflow, run, original_jobs):
        if api is not None and post_release_recovered(api, repo, workflow, run, original_jobs):
            return "complete", run["id"]
        return "manual-recovery", run["id"]
    for candidate_workflow, candidate, jobs in records:
        if candidate["id"] <= run["id"]:
            break
        if (workflow == candidate_workflow == PROFILES[0] and candidate.get("head_sha") == run.get("head_sha")
                and candidate.get("conclusion") == "success" and jobs.get(RESULT_JOBS[workflow]) == "success"
                and ((candidate.get("run_attempt") == 1 and editorial_recovery_verified(run, jobs))
                     or (jobs.get("Verify durable editorial release before post-processing") == "success"
                         and all(jobs.get(name) == "skipped" for name in PUBLICATION_JOBS[workflow])))):
            return "complete", candidate["id"]
    if indexnow_only_failure(workflow, run, original_jobs):
        if api is not None and post_release_recovered(api, repo, workflow, run, original_jobs):
            return "complete", run["id"]
        return "manual-recovery", run["id"]
    return ("recover-editorial" if workflow == "deploy-editorial.yml" and run.get("conclusion") == "failure"
            else "manual-recovery"), run["id"]


def decision(classification, paths, cache_valid):
    if classification == "editorial":
        return ("deploy-editorial.yml", "verified exact PDF cache") if cache_valid else ("deploy-site.yml", "exact PDF cache unavailable or invalid")
    if classification == "site":
        return "deploy-site.yml", "eligible mixed or non-generated site changes"
    if classification == "full":
        return None, "Full required; never automatically dispatch infrastructure"
    return None, "Blocked: eligibility not proven"


def mode_for(paths):
    return "enqueue" if "assets/data/newsletter-articles.json" in paths else "dry-run"


def dispatch(repo, workflow, sha, mode, recovery_id=None, *, execute=subprocess.check_output):
    require(workflow in PROFILES[:2] and SHA.fullmatch(sha) and mode in {"enqueue", "dry-run"}, "Invalid release dispatch")
    inputs = {"expected_sha": sha, "bump": "patch", "web_push_mode": mode}
    if recovery_id is not None:
        require(workflow == PROFILES[0] and type(recovery_id) is int and recovery_id > 0, "Invalid recovery request")
        inputs.update(operation="recover-post-release", recovery_run_id=str(recovery_id))
    # API 2026-03-10 returns the newly created run ID. Do not retry a POST
    # whose response is lost; reconcile the inventory or request explicit retry.
    response = json.loads(execute(["gh", "api", "--method", "POST", "-H", "X-GitHub-Api-Version: 2026-03-10",
        f"repos/{repo}/actions/workflows/{workflow}/dispatches", "--input", "-"],
        input=json.dumps({"ref": "main", "inputs": inputs}), text=True, timeout=45))
    run_id = response.get("workflow_run_id")
    require(type(run_id) is int and run_id > 0, "Dispatch outcome uncertain; inspect Actions before retry")
    return run_id
