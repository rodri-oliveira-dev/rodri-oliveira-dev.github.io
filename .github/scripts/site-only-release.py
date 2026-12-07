"""Fail-closed site-only release; never authenticate to Azure or apply Terraform."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def load_sibling(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load_sibling("site_release", "site-release.py")
publication = load_sibling("web_push_release", "web-push-release.py")
revision = load_sibling("pwa_revision", "pwa_revision.py")
SHA = re.compile(r"[0-9a-f]{40}")
FULL_WORKFLOW = ".github/workflows/deploy-pages.yml"
FULL_JOBS = {
    "Validate release candidate",
    "Plan workload infrastructure",
    "Authorize workload plan",
    "Apply reviewed workload plan",
    "Reconcile diagnostic settings / Plan diagnostic settings",
    "Reconcile diagnostic settings / Authorize diagnostics plan",
    "Reconcile diagnostic settings / Apply reviewed diagnostic settings",
    "Package notifications backend",
    "Deploy and verify notifications backend",
}
PUBLIC_PREFIXES = (
    ".well-known/", "assets/", "biblioteca-offline/", "case-studies/", "curriculo/", "en/", "es/",
    "newsletter/", "notificacoes/", "pt-br/", "servicos/", "publicacoes/", "privacidade-web-push/", "docs/",
)
SITE_FILES = {
    ".nojekyll", "1e7dfc65bd806e29edef5985f15cdb79.txt", "BingSiteAuth.xml",
    "favicon.svg", "google03f812d1021f07e7.html", "index.html", "offline.html",
    "robots.txt", "site.webmanifest", "sitemap.xml", "README.md", "README.en.md",
    "README.es.md", "ACCESSIBILITY.md", "AGENTS.md",
    ".github/agent-readiness.json", ".github/AUTOMATION.md",
    ".github/workflows/deploy-site.yml",
    ".github/workflows/editorial-pr.yml", ".github/workflows/editorial-publication.yml",
    ".github/workflows/accessibility.yml", ".github/workflows/lighthouse.yml",
    ".github/workflows/pwa.yml", ".github/workflows/seo-validation.yml",
    ".github/workflows/site-validation.yml",
    ".github/scripts/site-only-release.py", ".github/scripts/site-only-smoke.py",
    ".github/scripts/site-release.py",
    ".github/scripts/editorial-gates.py", ".github/scripts/editorial-merge.py",
    ".github/scripts/editorial-publication.py", ".github/scripts/editorial-rebase.py",
    ".github/scripts/test_editorial_publication.py", ".github/scripts/test_release_policy.py",
    ".github/scripts/wait-newsletter-checks.py", ".github/scripts/test_wait_newsletter_checks.py",
    ".github/workflows/import-newsletter-article.yml",
    ".github/workflows/sync-devto-articles.yml",
    ".github/workflows/sync-hashnode-articles.yml",
    ".github/workflows/sync-newsletter-articles.yml",
    ".github/scripts/test_site_only_smoke.py", ".github/scripts/test_site_release.py",
    ".github/scripts/generate-vcards.cjs", ".github/scripts/test-site-i18n.cjs",
    ".github/scripts/sync-agent-readiness.py", ".github/scripts/test_agent_readiness.py",
    ".github/scripts/test_assemble_site.py", ".github/scripts/assemble-site.py",
    ".github/scripts/generate-resume-pdf.mjs", ".github/scripts/test_resume_pdf_order.py",
    ".github/scripts/sync-seo.py", ".github/scripts/test_sync_seo.py",
    ".github/scripts/test-pwa.cjs", ".github/scripts/test-pwa-browser.cjs",
    ".github/scripts/test-pwa-web-push.mjs", ".github/scripts/test-browser-product.cjs",
    ".github/scripts/test-accessibility-adaptations.cjs",
    ".github/scripts/test-contrast-preference.cjs", ".github/scripts/test-responsive.cjs",
    ".github/scripts/test-select-accessibility-impact.cjs",
    ".github/scripts/test-select-lighthouse-pages.mjs", ".github/scripts/test-services.cjs",
    ".github/scripts/test-webmcp.mjs", ".github/scripts/test-webmcp-services.mjs",
    ".github/scripts/check-contrast.mjs", ".github/scripts/product-coverage.sh",
    ".github/scripts/select-accessibility-impact.cjs",
    ".github/scripts/select-lighthouse-pages.cjs", ".github/scripts/serve-test-site.py",
    ".github/scripts/prepare-web-push-manual-fixture.py",
    ".github/scripts/fixtures/web-push-manual.html",
    ".github/scripts/fixtures/web-push-manual.mjs",
    ".github/scripts/render-newsletter.py", ".github/scripts/generate-newsletter-feed.py",
    ".github/scripts/editorial_catalog.py", ".github/scripts/test_editorial_catalog.py",
    ".github/scripts/render-editorial-library.py", ".github/scripts/render-case-study-reading.py",
    ".github/scripts/test_editorial_library.py", ".github/scripts/test_case_study_reading.py",
    ".github/scripts/test-editorial-browser.cjs",
    ".github/scripts/sync-devto-articles.py", ".github/scripts/sync-hashnode-articles.py",
    ".github/scripts/test_sync_devto_articles.py", ".github/scripts/test_sync_hashnode_articles.py",
}
# Changes in these browser-side integration contracts also require a full release.
PROTECTED_PREFIXES = ("assets/js/web-push", "docs/contracts/web-push")
PROTECTED_FILES = {"sw.js", "docs/privacy/web-push/operational-go.json"}
REQUIRED_RESULT_ENV = (
    "PREFLIGHT_RESULT", "APPROVAL_RESULT", "BUILD_RESULT", "PAGES_DEPLOY_RESULT",
    "PAGES_SMOKE_RESULT", "TAG_RESULT", "RELEASE_RESULT", "INDEXNOW_RESULT",
    "WEB_PUSH_RESULT",
)


def allowed_path(path):
    if path in PROTECTED_FILES or path.startswith(PROTECTED_PREFIXES):
        return False
    return (path in SITE_FILES or path.startswith(PUBLIC_PREFIXES)
            or (path.startswith(".github/skills/portfolio-") and path.endswith(".md")))


def read_json(repo, endpoint):
    return json.loads(release.api(repo, endpoint))


def latest_full_release(repo):
    # Validation-only dispatches execute CI jobs but are never full release evidence.
    # Do not fall back past a failed, cancelled or partial *actual* full release.
    latest = None
    jobs = None
    for page in range(1, 101):
        result = read_json(
            repo, f"actions/workflows/deploy-pages.yml/runs?branch=main&event=workflow_dispatch&per_page=100&page={page}"
        )
        runs = result["workflow_runs"]
        for candidate in sorted(runs, key=lambda item: item["id"], reverse=True):
            candidate_jobs = read_json(repo, f"actions/runs/{candidate['id']}/jobs?filter=latest&per_page=100")
            by_name = {job["name"]: job.get("conclusion") for job in candidate_jobs["jobs"]}
            if (by_name.get("Validate release candidate") == "skipped"
                    and by_name.get("Verify complete release") == "skipped"
                    and "Build and test notifications backend" in by_name):
                continue
            latest, jobs = candidate, candidate_jobs
            break
        if latest is not None or len(runs) < 100:
            break
    if latest is None:
        raise RuntimeError("No full release evidence; run Release and Deploy first")
    if (latest.get("status") != "completed" or latest.get("conclusion") != "success"
            or latest.get("head_branch") != "main" or latest.get("event") != "workflow_dispatch"
            or latest.get("path") != FULL_WORKFLOW
            or not SHA.fullmatch(latest.get("head_sha", ""))):
        raise RuntimeError("Latest full release is not successful; use Release and Deploy")
    if jobs["total_count"] > len(jobs["jobs"]):
        raise RuntimeError("Incomplete full release job evidence")
    for name in FULL_JOBS:
        matches = [job for job in jobs["jobs"] if job["name"] == name]
        if len(matches) != 1 or matches[0].get("conclusion") != "success":
            raise RuntimeError(f"Full release evidence missing successful job: {name}")
    backend = next(job for job in jobs["jobs"] if job["name"] == "Deploy and verify notifications backend")
    for name in ("Deploy immutable package", "Smoke test"):
        steps = [step for step in backend.get("steps", []) if step["name"] == name]
        if len(steps) != 1 or steps[0].get("conclusion") != "success":
            raise RuntimeError(f"Full release evidence missing successful backend step: {name}")
    return latest


def changed_paths(baseline, sha):
    subprocess.run(["git", "merge-base", "--is-ancestor", baseline, sha], check=True)
    result = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", baseline, sha, "--"]
    )
    return [os.fsdecode(path) for path in result.split(b"\0") if path]


def validation_only_full_workflow_delta(baseline):
    """Permit only the CI dispatch adapter in the otherwise protected full workflow."""
    old = subprocess.check_output(
        ["git", "show", f"{baseline}:.github/workflows/deploy-pages.yml"],
        text=True, encoding="utf-8",
    )
    expected = old
    edits = (
        ("        options: [dry-run, enqueue]\n\npermissions:",
         "        options: [dry-run, enqueue]\n      validation_only:\n"
         "        description: Run CI for an automation merge without starting a release\n"
         "        required: false\n        type: boolean\n        default: false\n\npermissions:"),
        ("github.event_name == 'workflow_dispatch'\n      && format('production-release-",
         "github.event_name == 'workflow_dispatch' && inputs.validation_only != true\n"
         "      && format('production-release-"),
        ("cancel-in-progress: ${{ github.event_name != 'workflow_dispatch' }}",
         "cancel-in-progress: ${{ github.event_name != 'workflow_dispatch' || inputs.validation_only == true }}"),
        ("if: github.event_name != 'workflow_dispatch'",
         "if: github.event_name != 'workflow_dispatch' || inputs.validation_only == true"),
        ("\n    if: github.event_name == 'workflow_dispatch'\n",
         "\n    if: github.event_name == 'workflow_dispatch' && inputs.validation_only != true\n"),
        ("(github.event_name != 'workflow_dispatch' || (needs.preflight.result",
         "(github.event_name != 'workflow_dispatch' || inputs.validation_only == true || (needs.preflight.result"),
        ("if: always() && github.event_name == 'workflow_dispatch'",
         "if: always() && github.event_name == 'workflow_dispatch' && inputs.validation_only != true"),
    )
    for before, after in edits:
        if expected.count(before) != 1:
            return False
        expected = expected.replace(before, after, 1)
    return Path(".github/workflows/deploy-pages.yml").read_text(encoding="utf-8") == expected


def generated_worker_only(baseline):
    """Allow a new shell revision, never a change to executable worker code."""
    try:
        previous = subprocess.check_output(
            ["git", "show", f"{baseline}:sw.js"], text=True, encoding="utf-8"
        )
        committed = subprocess.check_output(
            ["git", "show", "HEAD:sw.js"], text=True, encoding="utf-8"
        )
        if committed != Path("sw.js").read_text(encoding="utf-8"):
            return False
        if revision.worker_template(previous) != revision.worker_template(committed):
            return False
        revision.verify(Path.cwd())
        return True
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False


def guard(repo, sha, trusted_main_checkout=False):
    if not SHA.fullmatch(sha) or release.command("git", "rev-parse", "HEAD") != sha:
        raise RuntimeError("Checkout does not match requested SHA")
    if trusted_main_checkout:
        if release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha:
            raise RuntimeError("main advanced during editorial reconciliation")
    else:
        release.require_main(repo, sha)
    if release.api(repo, "pages", "--jq", ".build_type") != "workflow":
        raise RuntimeError("Select GitHub Actions as the Pages source in Settings > Pages")
    baseline = latest_full_release(repo)
    paths = changed_paths(baseline["head_sha"], sha)
    generated_worker = "sw.js" in paths and generated_worker_only(baseline["head_sha"])
    blocked = sorted(path for path in paths if not allowed_path(path)
                     and not (path == "sw.js" and generated_worker)
                     and not (path == ".github/workflows/deploy-pages.yml"
                              and validation_only_full_workflow_delta(baseline["head_sha"])))
    if blocked:
        # repr escapes control characters in untrusted repository paths.
        raise RuntimeError("Full release required for changed paths: " + ", ".join(map(repr, blocked)))
    print(f"Verified successful full release run {baseline['id']} at {baseline['head_sha']}; no protected code changes")
    return baseline


def plan(repo, sha):
    expected = os.environ.get("EXPECTED_SHA", "")
    if expected and (not SHA.fullmatch(expected) or expected != sha):
        raise RuntimeError("Editorial request SHA does not match dispatched main revision")
    baseline = guard(repo, sha)
    release.check_runs(repo, sha)
    existing = release.tags_at(sha)
    published_tags = {item["tag_name"] for item in read_json(repo, "releases?per_page=100")
                      if not item.get("draft") and not item.get("prerelease")}
    if published_tags.intersection(existing):
        raise RuntimeError("Revision already has a published GitHub Release")
    tag = max(existing, key=release.version) if existing else release.next_version(
        release.command("git", "tag", "--list").splitlines(), os.environ["BUMP"]
    )
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        out.write(f"sha={sha}\ntag={tag}\nbaseline_run_id={baseline['id']}\n")
    print(f"Site-only release candidate: {tag} ({sha})")


def recheck(repo, sha):
    baseline = guard(repo, sha)
    if str(baseline["id"]) != os.environ["BASELINE_RUN_ID"]:
        raise RuntimeError("Full release baseline changed; start a new site-only release")
    release.check_runs(repo, sha)


def verify_publication(repo, sha):
    if (os.environ.get("GITHUB_REF") != "refs/heads/main" or not SHA.fullmatch(sha)
            or release.command("git", "rev-parse", "HEAD") != sha):
        raise RuntimeError("Release metadata requires a trusted main checkout")
    deployment, _ = publication.latest_successful_pages_deployment(repo)
    if (deployment.get("sha") != sha or deployment.get("ref") != "main"
            or deployment.get("task") != "deploy" or deployment.get("environment") != "github-pages"):
        raise RuntimeError("Pages publication is missing or superseded; refusing release metadata")


def tag(repo, sha):
    verify_publication(repo, sha)
    release.create_tag(repo, sha)


def publish(repo, sha):
    verify_publication(repo, sha)
    release.publish_release(repo, sha)


def validate_result(_repo, _sha):
    incomplete = [name for name in REQUIRED_RESULT_ENV if os.environ.get(name) != "success"]
    if incomplete:
        raise RuntimeError("Incomplete site-only release jobs: " + ", ".join(incomplete))
    print("Complete site-only release verified")


if __name__ == "__main__":
    {"plan": plan, "recheck": recheck, "tag": tag, "release": publish,
     "result": validate_result}[sys.argv[1]](
        os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    )
