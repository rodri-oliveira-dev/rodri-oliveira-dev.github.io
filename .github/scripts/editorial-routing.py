"""Read-only decisions and one-shot dispatch for editorial reconciliation."""
import json
import re
import subprocess

SHA = re.compile(r"[0-9a-f]{40}")
PROFILES = ("deploy-editorial.yml", "deploy-site.yml", "deploy-pages.yml")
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


def validation_only(workflow, jobs):
    return (workflow == "deploy-pages.yml" and jobs.get("Validate release candidate") == "skipped"
            and jobs.get("Verify complete release") == "skipped"
            and "Build and test notifications backend" in jobs and "Generate PDF and build static site" in jobs)


def active_release(api, repo):
    # Query by status, not merely the latest 100 runs, so old waiting approvals remain visible.
    for workflow in PROFILES:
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


def published_state(records):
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
