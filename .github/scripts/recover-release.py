"""Finalize immutable metadata for a proven, still active Pages publication."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path


def load(filename):
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py").replace("-", "_"),
                                                   Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

backend = load("backend-rollback.py")
evidence = load("release-evidence.py")
publication = load("web-push-release.py")
release = load("site-release.py")
smoke = load("site-only-smoke.py")
authorization = load("release-authorization.py")
routing = load("editorial-routing.py")

PROFILES = {
    ".github/workflows/deploy-pages.yml": ("Validate release candidate", "Deploy GitHub Pages", "Release"),
    ".github/workflows/deploy-site.yml": ("Validate site-only release candidate", "Deploy GitHub Pages", "Site-only release"),
    ".github/workflows/deploy-editorial.yml": ("Validate editorial release candidate", "Deploy editorial GitHub Pages", "Editorial release"),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def matched_job(jobs, name):
    matches = [job for job in jobs if job.get("name") == name]
    require(len(matches) == 1 and matches[0].get("status") == "completed"
            and type(matches[0].get("id")) is int and matches[0].get("run_attempt") == 1,
            f"RECOVERY_PROVENANCE: missing original job {name}")
    return matches[0]


def within_job(job, time):
    return routing.recovery_time(job.get("started_at")) <= time <= routing.recovery_time(job.get("completed_at"))


def step_started_by(steps, time):
    return (len(steps) == 1 and steps[0].get("status") in ("in_progress", "completed")
            and steps[0].get("conclusion") in (None, "success", "failure", "cancelled")
            and bool(steps[0].get("started_at")) and routing.recovery_time(steps[0]["started_at"]) <= time)


def active_deployment(repo, environment, sha, source, job):
    rows = evidence.read(repo, f"deployments?environment={environment}&per_page=1")
    require(len(rows) == 1, f"RECOVERY_STATE: missing active {environment} deployment")
    item = rows[0]
    require(item.get("sha") == sha and item.get("ref") == "main" and item.get("task") == "deploy"
            and item.get("environment") == environment and type(item.get("id")) is int
            and (item.get("performed_via_github_app") or {}).get("slug") == "github-actions",
            f"RECOVERY_PROVENANCE: active {environment} deployment changed or is untrusted")
    statuses = evidence.read(repo, f"deployments/{item['id']}/statuses?per_page=1")
    require(len(statuses) == 1 and routing.positive_id(statuses[0].get("id"))
            and statuses[0].get("state") == "success" and statuses[0].get("log_url") ==
            f"https://github.com/{repo}/actions/runs/{source}/job/{job['id']}",
            f"RECOVERY_PROVENANCE: active {environment} deployment lacks original job binding")
    return item["id"], statuses[0]


def pages_deployment(repo, sha, source, job):
    require(job["conclusion"] in ("success", "failure", "cancelled"),
            "RECOVERY_STATE: original Pages job never ran")
    deployment, status = active_deployment(repo, "github-pages", sha, source, job)
    if job["conclusion"] != "success":
        persisted_at = routing.recovery_time(status.get("created_at"))
        deploy_steps = [step for step in job.get("steps", [])
                        if re.fullmatch(r"Run actions/deploy-pages@[0-9a-f]{40}", step.get("name", ""))]
        require(within_job(job, persisted_at) and step_started_by(deploy_steps, persisted_at),
                "RECOVERY_PROVENANCE: Pages success is outside the original deployment execution")
    return deployment, status["id"]


def original_plan(repo, sha, source, job, label):
    require(job["conclusion"] == "success", "RECOVERY_PROVENANCE: original candidate validation failed")
    log = subprocess.run(["gh", "run", "view", source, "--repo", repo, "--job", str(job["id"]), "--log"],
                         capture_output=True, text=True, encoding="utf-8", timeout=45, check=True).stdout
    pattern = rf"(?:^|Z ){re.escape(label)} candidate: ([0-9]+\.[0-9]+\.[0-9]+) \({sha}\)$"
    plans = [{"tag": tag, "indexnow_scope": "full"} for tag in re.findall(pattern, log, re.MULTILINE)]
    if label == "Editorial release":
        for line in re.findall(r"(?:^|Z )(\{[^\n]+\})$", log, re.MULTILINE):
            try:
                plan = json.loads(line)
            except ValueError:
                continue
            baseline = plan.get("proof") or {}
            if plan.get("operation") == "release" and baseline.get("head") == sha and release.version(plan.get("target_tag", "")):
                base, deployment = baseline.get("published_sha", ""), baseline.get("deployment_id")
                require(publication.SHA.fullmatch(base) and routing.positive_id(deployment),
                        "RECOVERY_PROVENANCE: original editorial IndexNow baseline is incomplete")
                plans.append({"tag": plan["target_tag"], "indexnow_scope": "incremental",
                              "indexnow_base": base, "indexnow_base_deployment": deployment})
    require(len(plans) == 1, "RECOVERY_VERSION: original version is missing or ambiguous")
    return plans[0]


def artifact_archive(repo, artifact):
    process = subprocess.run(["gh", "api", f"repos/{repo}/actions/artifacts/{artifact['id']}/zip"],
                             capture_output=True, timeout=90, check=True)
    require("sha256:" + hashlib.sha256(process.stdout).hexdigest() == artifact["digest"],
            "RECOVERY_INTEGRITY: downloaded Pages archive SHA-256 differs from GitHub")
    return process.stdout


def public_manifest(archive, sha):
    selected = {"sw.js": ("/sw.js", {"application/javascript", "text/javascript"}),
                "index.html": ("/", {"text/html"}), "sitemap.xml": ("/sitemap.xml", {"text/xml", "application/xml"})}
    selected.update({path: ("/" + path, {"application/json"}) for path, _ in publication.CATALOGS.values()})
    selected[publication.AUTHORIAL_CATALOG] = ("/" + publication.AUTHORIAL_CATALOG, {"application/json"})
    selected.update({path.lstrip("/"): (path, {"application/pdf"}) for path in smoke.PDF_PATHS})
    manifest = []
    seen = set()
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        require(bundle.namelist() == ["artifact.tar"], "RECOVERY_INTEGRITY: unexpected Pages archive layout")
        with bundle.open("artifact.tar") as packed, tarfile.open(fileobj=packed, mode="r|") as site:
            for entry in site:
                name = entry.name.removeprefix("./")
                require(name not in seen, "RECOVERY_INTEGRITY: duplicate path in Pages archive")
                seen.add(name)
                if name not in selected:
                    continue
                path, media_types = selected.pop(name)
                require(entry.isfile() and entry.size <= publication.PUBLIC_PROOF_LIMIT,
                        "RECOVERY_INTEGRITY: unexpected public file in Pages archive")
                payload = site.extractfile(entry).read()
                if "application/pdf" not in media_types:
                    expected = subprocess.check_output(["git", "show", f"{sha}:{name}"], stderr=subprocess.DEVNULL)
                    require(payload == expected, f"RECOVERY_INTEGRITY: archive and source differ for {path}")
                manifest.append((path, len(payload), hashlib.sha256(payload).hexdigest(), sorted(media_types)))
    require(not selected, "RECOVERY_INTEGRITY: required public files missing from Pages archive")
    return sorted(manifest, key=lambda row: (row[0] != "/sw.js", row[0]))


def prove(repo, source, sha, tag):
    require(re.fullmatch(r"[1-9][0-9]*", source) and publication.SHA.fullmatch(sha) and release.version(tag),
            "RECOVERY_SCOPE: provide original run ID, exact SHA and original version")
    run = evidence.read(repo, f"actions/runs/{source}")
    profile = PROFILES.get(run.get("path"))
    require(profile and str(run.get("id")) == source and run.get("head_sha") == sha
            and run.get("event") == "workflow_dispatch" and run.get("head_branch") == "main"
            and run.get("status") == "completed" and run.get("conclusion") in ("failure", "cancelled")
            and (run.get("repository") or {}).get("full_name") == repo
            and (run.get("head_repository") or {}).get("full_name") == repo,
            "RECOVERY_PROVENANCE: original run is not a failed or cancelled protected publication")
    response = evidence.read(repo, f"actions/runs/{source}/attempts/1/jobs?per_page=100")
    jobs = response.get("jobs", [])
    require(response.get("total_count") == len(jobs), "RECOVERY_PROVENANCE: incomplete job inventory")
    plan_job, pages, label = profile
    plan = original_plan(repo, sha, source, matched_job(jobs, plan_job), label)
    require(plan["tag"] == tag,
            "RECOVERY_VERSION: requested version differs from original release plan")
    pages_job = matched_job(jobs, pages)
    deployment, deployment_status = pages_deployment(repo, sha, source, pages_job)
    pages_artifact = evidence.artifact(repo, source, sha, "github-pages")
    require(pages_artifact.get("created_at", "9999") <= pages_job["started_at"],
            "RECOVERY_INTEGRITY: Pages artifact was uploaded after the original deployment started")
    proofs = {"pages": deployment, "pages_status": deployment_status,
              "artifact": pages_artifact["id"], "artifact_sha256": pages_artifact["digest"]}
    if profile == PROFILES[".github/workflows/deploy-pages.yml"]:
        for env, name in (("terraform-dev", "Apply reviewed workload plan"),
                          ("diagnostics-dev", "Reconcile diagnostic settings / Apply reviewed diagnostic settings")):
            job = matched_job(jobs, name)
            require(job["conclusion"] == "success", "RECOVERY_STATE: original infrastructure verification failed")
            proofs[env], _ = active_deployment(repo, env, sha, source, job)
        backend_run, backend_sha, backend_digest, _ = backend.active_package(repo, sha)
        require(backend_sha == sha, "RECOVERY_STATE: the active backend differs from the published candidate")
        proofs.update(backend_run=backend_run, backend_sha256=backend_digest)
    manifest = public_manifest(artifact_archive(repo, pages_artifact), sha)
    reference = release.remote_tag(repo, tag)
    require(reference in (None, sha), "RECOVERY_VERSION: immutable tag points to a different commit")
    records = release.release_records(repo)
    published = release.existing_release(records, tag)
    require(not published or reference == sha, "RECOVERY_VERSION: existing release lacks the expected tag")
    require(not any(release.version(row.get("tag_name", "")) > release.version(tag)
                    for row in records if release.version(row.get("tag_name", ""))
                    and not row.get("draft") and not row.get("prerelease")),
            "RECOVERY_VERSION: a newer formal release supersedes this version")
    return dict(proofs, **plan, source=source, workflow=Path(run["path"]).name, sha=sha, tagged=reference is not None,
                published=published["id"] if published else None, manifest=manifest)


def public_check(manifest, origin):
    for path, size, digest, types in manifest:
        publication.require_public_digest(origin + path, size, digest, set(types))


def recovery_runs(repo, source):
    for page in range(1, 11):
        path = f"actions/workflows/recover-release.yml/runs?event=workflow_dispatch&branch=main&per_page=100&page={page}"
        runs = evidence.read(repo, path)["workflow_runs"]
        for run in runs:
            if run["id"] <= int(source):
                continue
            if (run.get("path") == ".github/workflows/recover-release.yml" and run.get("head_branch") == "main"
                    and (run.get("head_repository") or {}).get("full_name") == repo and run["status"] == "completed"):
                yield run
        if len(runs) < 100:
            return
    raise RuntimeError("RECOVERY_HISTORY: recovery inventory exceeds verification limit")


def metadata_marker(source, run, sha, tag):
    return f"<!-- release-metadata-recovery:v1 source={source} run={run} sha={sha} tag={tag} -->"


def original_receipt(proof, markers, jobs, published_at):
    name = routing.PUBLICATION_JOBS[proof["workflow"]][-1]
    step_name = "Publish release for deployed revision"
    candidates = [job for job in jobs if job.get("name") == name and job.get("run_attempt") == 1]
    if len(candidates) != 1:
        return None
    job = candidates[0]
    if (job.get("status") != "completed" or not routing.positive_id(job.get("id"))
            or job.get("conclusion") not in ("success", "failure", "cancelled")):
        return None
    steps = [step for step in job.get("steps", []) if step.get("name") == step_name]
    marker = release.publication_marker(proof["source"], proof["sha"], proof["tag"])
    # Older publishers can prove completion through the named step, even if the job was cancelled afterward.
    has_receipt = markers == [marker] or (not markers and routing.job_step(job, step_name))
    if has_receipt and step_started_by(steps, published_at) and within_job(job, published_at):
        return job
    return None


def post_release_proof(repo, proof, operation):
    source, tag, sha = (proof[key] for key in ("source", "tag", "sha"))
    indexnow_name = f"Resume IndexNow for run {source} / Submit published public URLs"
    require(proof["published"], "POST_RELEASE_PENDING: finalize the release metadata first")
    release_row = publication.published_release_for(repo, sha, tag)
    require((release_row.get("author") or {}).get("login") == "github-actions[bot]"
            and release_row.get("id") == proof["published"],
            "RECOVERY_PROVENANCE: release ID or publisher differs from the verified publication")
    published_at = routing.recovery_time(release_row.get("published_at"))
    markers = [line for line in (release_row.get("body") or "").splitlines()
               if line.startswith(("<!-- release-publication:", "<!-- release-metadata-recovery:"))]
    receipts = []
    original_jobs = backend.all_run_jobs(repo, source)
    original = original_receipt(proof, markers, original_jobs, published_at)
    if original and routing.recovery_release_id(evidence.read, repo, sha, tag, original) == proof["published"]:
        receipts.append({"run": int(source), "job": original["id"], "release": proof["published"]})
    for run in recovery_runs(repo, source):
        jobs = backend.all_run_jobs(repo, str(run["id"]))
        for job in jobs:
            if (job.get("name") == f"Finalize approved release metadata for run {source}"
                    and job.get("status") == "completed" and job.get("run_attempt") == 1
                    and markers == [metadata_marker(source, run["id"], sha, tag)]
                    and within_job(job, published_at)):
                if routing.recovery_release_id(evidence.read, repo, sha, tag, job) == proof["published"]:
                    receipts.append({"run": run["id"], "job": job["id"], "release": proof["published"]})
            if operation == "indexnow" and job.get("name") == indexnow_name:
                if routing.job_step(job, routing.INDEXNOW_SUBMIT):
                    raise RuntimeError("INDEXNOW_COMPLETE: this recovery has already submitted the sitemap")
                require(job.get("conclusion") == "skipped" or routing.indexnow_not_submitted(job),
                        "INDEXNOW_UNCERTAIN: previous POST may have been accepted; confirm with the provider")
    require(len(receipts) == 1, "RECOVERY_PROVENANCE: metadata publication must match exactly one publisher job")
    if operation == "indexnow":
        for job in original_jobs:
            if job.get("name") == routing.INDEXNOW_JOB:
                require(not routing.job_step(job, routing.INDEXNOW_SUBMIT),
                        "INDEXNOW_COMPLETE: the original publication has already submitted the sitemap")
                require(job.get("conclusion") == "skipped" or routing.indexnow_not_submitted(job),
                        "INDEXNOW_UNCERTAIN: original POST may have been accepted")
    return receipts[0]


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    workflow_sha = os.environ["GITHUB_SHA"]
    if sys.argv[1:] in (["verify-pages"], ["verify-artifact"]):
        run = os.environ["GITHUB_RUN_ID"]
        artifact = evidence.artifact(repo, run, workflow_sha, "github-pages")
        require(artifact["digest"] == os.environ["EXPECTED_PAGES_DIGEST"],
                "RELEASE_INTEGRITY: Pages artifact differs from the artifact approved for deployment")
        manifest = public_manifest(artifact_archive(repo, artifact), workflow_sha)
        if sys.argv[1:] == ["verify-pages"]:
            public_check(manifest, publication.canonical_origin(Path.cwd()))
        else:
            evidence.append("GITHUB_STEP_SUMMARY", f"- Arquivo Pages verificado. SHA-256 de /sw.js: `{manifest[0][2]}`.\n")
        return
    sha, source, tag = (os.environ[key] for key in ("PUBLISHED_SHA", "ORIGINAL_RUN", "RELEASE_TAG"))
    operation = os.environ.get("RECOVERY_OPERATION", "metadata")
    mode = os.environ.get("WEB_PUSH_MODE", "dry-run") if operation == "web-push" else "skip"
    require(operation in ("metadata", "indexnow", "web-push") and mode in ("skip", "dry-run", "enqueue"),
            "RECOVERY_SCOPE: invalid recovery operation or mode")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and os.environ.get("GITHUB_REF_PROTECTED") == "true",
            "RELEASE_REPLAY: dispatch recovery again on protected main")
    release.require_main(repo, workflow_sha)
    require(publication.SHA.fullmatch(sha) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, workflow_sha], check=False).returncode == 0,
        "RECOVERY_SCOPE: published revision must belong to protected main ancestry")
    proof = prove(repo, source, sha, tag)
    if operation != "metadata":
        proof["metadata_receipt"] = post_release_proof(repo, proof, operation)
    origin = publication.canonical_origin(Path("published"))
    public_check(proof["manifest"], origin)
    smoke.validate(origin)
    context = dict(proof, repository=repo, workflow_sha=workflow_sha, recovery_run=os.environ["GITHUB_RUN_ID"],
                   operation=operation, web_push_mode=mode)
    digest = hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()
    if sys.argv[1:] == ["plan"]:
        required = operation != "metadata" or proof["published"] is None
        evidence.append("GITHUB_OUTPUT", f"digest={digest}\noperation_required={str(required).lower()}\n"
                        f"indexnow_scope={proof.get('indexnow_scope', 'full')}\n"
                        f"indexnow_base={proof.get('indexnow_base', '')}\n"
                        f"indexnow_base_deployment={proof.get('indexnow_base_deployment', '')}\n")
        rows = ["## AwaitingApproval", "", f"- Escopo SHA-256 `{digest}`"]
        rows.extend(f"- {key}: `{value}`" for key, value in proof.items() if key != "manifest")
        rows += [f"- Operação autorizável: `{operation}`. Modo Web Push: `{mode}`.",
                 "- Terraform, Azure Functions e Pages já publicados. Nenhum deles será reaplicado.", ""]
        evidence.append("GITHUB_STEP_SUMMARY", "\n".join(rows))
        return
    require(sys.argv[1:] == ["apply"] and os.environ.get("EXPECTED_SCOPE_DIGEST") == digest,
            "RECOVERY_INTEGRITY: approved recovery scope changed; dispatch a fresh recovery")
    authorization.verify(sha)
    release.require_main(repo, workflow_sha)
    if operation != "metadata":
        evidence.append("GITHUB_STEP_SUMMARY", f"## PostReleasePending\n\n- `{tag}` · `{sha}` · `{operation}`.\n")
        return
    release.create_tag(repo, sha)
    release.publish_release(repo, sha, receipt=metadata_marker(source, os.environ["GITHUB_RUN_ID"], sha, tag))
    evidence.append("GITHUB_STEP_SUMMARY", f"## ReleasePublished\n\n- `{tag}` · `{sha}`.\n- PostReleasePending.\n")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.SubprocessError, zipfile.BadZipFile, tarfile.TarError) as error:
        sys.exit(str(error) if isinstance(error, RuntimeError) else
                 f"RECOVERY_EVIDENCE: unable to read complete evidence ({type(error).__name__})")
