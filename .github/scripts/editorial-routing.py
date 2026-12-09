"""Read-only decisions and one-shot dispatch for editorial reconciliation."""
import json
import re
import subprocess

SHA = re.compile(r"[0-9a-f]{40}")
PROFILES = ("deploy-editorial.yml", "deploy-site.yml", "deploy-pages.yml")
INDEXNOW_RECOVERY = "recover-indexnow.yml"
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


def jobs_for(api, repo, run, *, detailed=False):
    attempt = run["run_attempt"]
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
    for workflow in (*PROFILES, INDEXNOW_RECOVERY):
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


INDEXNOW_JOB = "Notify search engines / Submit published public URLs"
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


def indexnow_only_failure(workflow, run, jobs):
    """Conservatively prove IndexNow and the aggregate gate are the only failures."""
    if (workflow not in PROFILES or run.get("status") != "completed"
            or run.get("conclusion") != "failure" or run.get("run_attempt") != 1
            or run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main"
            or run.get("path", "").split("@", 1)[0] != ".github/workflows/" + workflow
            or not SHA.fullmatch(run.get("head_sha", ""))):
        return False
    required = set(PUBLICATION_JOBS[workflow]) | set(REQUIRED_RELEASE_JOBS[workflow])
    prefix = WEB_PUSH_PREFIX[workflow]
    required.add(prefix + "Validate durable publication evidence")
    if not all(jobs.get(name) == "success" for name in required):
        return False
    failed = {INDEXNOW_JOB, RESULT_JOBS[workflow]}
    if not all(jobs.get(name) == "failure" for name in failed):
        return False
    gate = [prefix + name for name in ("Enforce privacy and kill-switch gates",
            "Build immutable Web Push orchestrator", "Reconcile campaigns and claim bounded work")]
    effects = [prefix + name for name in ("Enqueue validated campaign IDs", "Persist enqueue outcomes")]
    gate_states, effect_states = [jobs.get(n) for n in gate], [jobs.get(n) for n in effects]
    if not ((gate_states == ["skipped"] * 3 and effect_states == ["skipped"] * 2)
            or (gate_states == ["success"] * 3 and effect_states in (["success"] * 2, ["skipped"] * 2))):
        return False
    allowed = required | failed | set(gate) | set(effects)
    if workflow == PROFILES[2]:
        allowed.add("Build and test notifications backend")
        if jobs.get("Build and test notifications backend") != "skipped":
            return False
    return set(jobs) == allowed


def recovery_job_name(run):
    return f"Recover IndexNow for run {run['id']} SHA {run['head_sha']}"


def indexnow_recovered(api, repo, workflow, original, jobs):
    if not indexnow_only_failure(workflow, original, jobs):
        return False
    if (original.get("repository") or {}).get("full_name") != repo:
        return False
    for run in run_rows(api, repo, INDEXNOW_RECOVERY, "event=workflow_dispatch&status=success"):
        if (run["id"] <= original["id"] or run.get("status") != "completed"
                or run.get("conclusion") != "success" or run.get("run_attempt") != 1):
            continue
        evidence = jobs_for(api, repo, run, detailed=True)
        name = recovery_job_name(original)
        if set(evidence) != {RECOVERY_PLAN, RECOVERY_APPROVAL, name}:
            continue
        if not all(job.get("conclusion") == "success" for job in evidence.values()):
            continue
        steps = evidence[name].get("steps", [])
        for step_name in ("Verify centralized recovery authorization", "Recover confirmed publication"):
            if [step.get("conclusion") for step in steps if step.get("name") == step_name] != ["success"]:
                break
        else:
            return True
    return False


def published_state(records, *, api=None, repo=None):
    # Ignore rejected/no-op attempts after a real publication, but never hide a
    # failed post-release by treating an existing tag as successful delivery.
    original = next((item for item in records if all(item[2].get(name) == "success"
                     for name in PUBLICATION_JOBS[item[0]])), None)
    if original is None:
        return "unknown", None
    workflow, run, original_jobs = original
    if run.get("conclusion") == "success" and original_jobs.get(RESULT_JOBS[workflow]) == "success":
        return "complete", run["id"]
    for candidate_workflow, candidate, jobs in records:
        if candidate["id"] <= run["id"]:
            break
        if (candidate_workflow == "deploy-editorial.yml" and candidate.get("conclusion") == "success"
                and jobs.get("Verify complete editorial release") == "success"
                and jobs.get("Verify durable editorial release before post-processing") == "success"
                and all(jobs.get(name) == "skipped" for name in PUBLICATION_JOBS[candidate_workflow])):
            return "complete", candidate["id"]
    if indexnow_only_failure(workflow, run, original_jobs):
        if api is not None and indexnow_recovered(api, repo, workflow, run, original_jobs):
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
