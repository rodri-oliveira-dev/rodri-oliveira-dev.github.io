"""Shared inventory and authoritative GitHub Actions evidence for quality gates."""

import re

GITHUB_ACTIONS_APP_ID = 15368
SHA = re.compile(r"[0-9a-f]{40}")
WORKFLOW_CHECKS = {
    "site-validation.yml": ("Site validation", "SonarQube required validation"),
    "accessibility.yml": ("WCAG 2 AA accessibility",),
    "lighthouse.yml": ("Lighthouse quality",),
    "actions-security.yml": ("zizmor security audit",),
    "seo-validation.yml": ("SEO metadata consistency",),
    "adr-guard.yml": ("ADR Guard",),
    "terraform-validation.yml": ("Terraform fmt and validate",),
    "deploy-pages.yml": ("Build and test notifications backend", "Generate PDF and build static site"),
    "pwa.yml": ("PWA Quality Gate",),
    "edge-worker.yml": ("Cloudflare Edge Quality Gate",),
}
REQUIRED_CHECKS = tuple(check for checks in WORKFLOW_CHECKS.values() for check in checks)

VALIDATION_TITLES = {
    "deploy-pages.yml": "Full CI",
    "terraform-validation.yml": "Terraform validate",
    "edge-worker.yml": "Cloudflare Edge validate",
}
VALIDATION_ONLY_JOBS = {
    "deploy-pages.yml": ("Validate release candidate", "Verify complete release"),
    "terraform-validation.yml": ("Validate Terraform Environment OIDC", "Terraform plan (protected)",
                                 "Diagnose foundation plan fingerprint (protected)", "Plan foundation only (protected)"),
    "edge-worker.yml": ("Verify manual Worker publication policy", "Publish reviewed production Worker"),
}
PROOF_STEPS = {
    "SonarQube required validation": "Require SonarCloud approval for the candidate",
    "PWA Quality Gate": "Require PWA matrix or verified no-op",
    "Cloudflare Edge Quality Gate": "Require Cloudflare Edge contracts or verified no-op",
}


def inventory(fetch, path, key):
    """Read all pages, rejecting count changes, truncation and duplicate IDs."""
    endpoint = path + ("&" if "?" in path else "?") + "per_page=100"
    first = fetch(endpoint)
    total = first.get("total_count")
    if type(total) is not int or not 0 <= total < 1000 or len(first[key]) != min(100, total):
        raise RuntimeError(f"Incomplete GitHub {key} inventory")
    records = list(first[key])
    for page, offset in enumerate(range(100, total, 100), start=2):
        result = fetch(f"{endpoint}&page={page}")
        if result.get("total_count") != total or len(result[key]) != min(100, total - offset):
            raise RuntimeError(f"Incomplete GitHub {key} inventory")
        records.extend(result[key])
    ids = [item.get("id") for item in records]
    if any(type(item) is not int or item < 1 for item in ids) or len(set(ids)) != total:
        raise RuntimeError(f"Invalid GitHub {key} inventory")
    return records


def eligible_run(run, workflow, repo, sha, branch, events):
    if (run.get("head_sha") != sha or run.get("head_branch") != branch or run.get("event") not in events
            or (run.get("head_repository") or {}).get("full_name") != repo
            or (run.get("repository") or {}).get("full_name") != repo
            or run.get("path", "").split("@", 1)[0] != f".github/workflows/{workflow}"):
        return False
    if run["event"] == "workflow_dispatch" and workflow in VALIDATION_TITLES:
        return run.get("display_title") == f"{VALIDATION_TITLES[workflow]} on {branch}"
    return True


def latest_main_validation(runs, workflow, repo, sha):
    events = {"schedule", "workflow_dispatch"} if workflow == "lighthouse.yml" else {"push", "workflow_dispatch"}
    candidates = [run for run in runs if eligible_run(run, workflow, repo, sha, "main", events)]
    pushes = [run for run in candidates if run["event"] == "push"]
    return max(pushes or candidates, key=lambda run: run["id"], default=None)


def require_run(fetch, workflow, run, sha, *, main=False):
    run_id, attempt = run.get("id"), run.get("run_attempt")
    if (type(run_id) is not int or run_id < 1 or type(attempt) is not int or attempt < 1
            or run.get("head_sha") != sha or run.get("status") != "completed" or run.get("conclusion") != "success"):
        raise RuntimeError(f"Validation not successful: {workflow}")
    jobs = inventory(fetch, f"actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs")

    def require_job(name, conclusion, marker=None):
        matches = [job for job in jobs if job.get("name") == name]
        if len(matches) != 1:
            raise RuntimeError(f"Missing or ambiguous gate {name} in {workflow}")
        job = matches[0]
        if (job.get("head_sha") != sha or job.get("run_id") != run_id or job.get("run_attempt") != attempt
                or job.get("status") != "completed" or job.get("conclusion") != conclusion):
            raise RuntimeError(f"Unexpected outcome or attempt for {name} in {workflow}")
        if marker and [step.get("conclusion") for step in job.get("steps", []) if step.get("name") == marker] != ["success"]:
            raise RuntimeError(f"Missing required evidence for {name} in {workflow}")
        return job

    confirmed = []
    for name in WORKFLOW_CHECKS[workflow]:
        marker = "Record trusted main audit coverage" if main and name == "Lighthouse quality" else PROOF_STEPS.get(name)
        confirmed.append(require_job(name, "success", marker))
    if run["event"] == "workflow_dispatch":
        for name in VALIDATION_ONLY_JOBS.get(workflow, ()):
            require_job(name, "skipped")
    return confirmed
