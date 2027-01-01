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
routing = load_sibling("editorial_routing", "editorial-routing.py")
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
    ".well-known/", "artigos/", "assets/", "biblioteca-offline/", "case-studies/", "curriculo/", "en/", "es/",
    "newsletter/", "notificacoes/", "pt-br/", "servicos/", "privacidade-web-push/", "docs/",
)
SITE_FILES = {
    ".nojekyll", "1e7dfc65bd806e29edef5985f15cdb79.txt", "BingSiteAuth.xml",
    "favicon.svg", "google03f812d1021f07e7.html", "index.html", "offline.html",
    "robots.txt", "llms.txt", "site.webmanifest", "sitemap.xml", "README.md", "README.en.md",
    "livros/engenharia-dotnet/index.html", "livros/engenharia-dotnet/feed.xml",
    "README.es.md", "ACCESSIBILITY.md", "AGENTS.md",
    ".github/agent-readiness.json", ".github/AUTOMATION.md",
    ".github/scripts/test_editorial_publication.py", ".github/scripts/test_release_policy.py",
    ".github/scripts/test_wait_newsletter_checks.py",
    ".github/scripts/test_site_only_smoke.py", ".github/scripts/test_site_release.py",
    ".github/scripts/generate-vcards.cjs", ".github/scripts/test-site-i18n.cjs",
    ".github/scripts/render-book.py", ".github/scripts/generate-book-feed.py", ".github/scripts/test_book_catalog.py",
    ".github/scripts/sync-agent-readiness.py", ".github/scripts/test_agent_readiness.py",
    ".github/scripts/test_assemble_site.py",
    ".github/scripts/generate-resume-pdf.mjs", ".github/scripts/test_resume_pdf_order.py",
    ".github/scripts/sync-seo.py", ".github/scripts/test_sync_seo.py",
    ".github/scripts/test-pwa.cjs", ".github/scripts/test-pwa-browser.cjs",
    ".github/scripts/test-analytics-unit.cjs", ".github/scripts/test-analytics.cjs",
    ".github/scripts/test-pwa-analytics-containment.cjs",
    ".github/scripts/test-pwa-web-push.mjs", ".github/scripts/test-browser-product.cjs",
    ".github/scripts/test-accessibility-adaptations.cjs",
    ".github/scripts/test-contrast-preference.cjs", ".github/scripts/test-responsive.cjs",
    ".github/scripts/test-select-accessibility-impact.cjs",
    ".github/scripts/test-select-lighthouse-pages.mjs", ".github/scripts/test-services.cjs",
    ".github/scripts/test-webmcp.mjs", ".github/scripts/test-webmcp-services.mjs",
    ".github/scripts/webmcp_origin_trial.py",
    ".github/scripts/editorial_content.py", ".github/scripts/test_editorial_content.py",
    ".github/scripts/render-authorial-articles.py", ".github/scripts/test_render_authorial_articles.py",
    ".github/scripts/generate-authorial-feeds.py", ".github/scripts/test_authorial_seo.py",
    ".github/scripts/validate-authorial-seo.py", ".github/scripts/test-authorial-browser.cjs",
    ".github/scripts/build-authorial-site.py",
    ".github/scripts/check-contrast.mjs", ".github/scripts/product-coverage.sh",
    ".github/scripts/select-accessibility-impact.cjs",
    ".github/scripts/select-lighthouse-pages.cjs", ".github/scripts/serve-test-site.py",
    ".github/scripts/render-newsletter.py", ".github/scripts/generate-newsletter-feed.py",
    ".github/scripts/editorial_catalog.py", ".github/scripts/test_editorial_catalog.py",
    ".github/scripts/render-editorial-library.py", ".github/scripts/render-case-study-reading.py",
    ".github/scripts/test_editorial_library.py", ".github/scripts/test_case_study_reading.py",
    ".github/scripts/sync-devto-articles.py", ".github/scripts/sync-hashnode-articles.py",
    ".github/scripts/test_sync_devto_articles.py", ".github/scripts/test_sync_hashnode_articles.py",
}
# A reviewed script must be named here; a test-* prefix does not confer eligibility.
SITE_TOOLING = {
    ".github/scripts/capture-issue-334-evidence.cjs",
    ".github/scripts/capture-pwa-screenshots.cjs",
    ".github/scripts/test-pwa-installed.cjs",
    ".github/scripts/test-pwa-ux-regressions.cjs",
    ".github/scripts/test-pwa-authorial-reading.cjs",
    ".github/scripts/test-security-edge-policy.cjs",
    ".github/scripts/test-security-edge-browser.cjs",
    ".github/scripts/test_site_domain.py",
    ".github/scripts/test_pwa_revision.py",
    ".github/scripts/test_import_newsletter.py",
    ".github/scripts/import-newsletter.py",
    "scripts/security/test_zap_dast.py",
    "scripts/security/test_zap_helpers.py",
    "scripts/security/test_zap_runner.py",
}
# These take precedence over every eligible category, including docs and assets.
PROTECTED_FILES = {
    ".github/scripts/book_catalog.py", ".github/scripts/book_downloads.py", ".github/scripts/book_release_notes.py",
    ".github/scripts/sync-book.py",
    ".github/scripts/book-sync-pr.py", ".github/scripts/book-edge-proof.cjs",
    ".github/scripts/site-only-release.py", ".github/scripts/site-release.py",
    ".github/scripts/site-only-smoke.py", ".github/scripts/assemble-site.py",
    ".github/scripts/pwa_revision.py", ".github/scripts/wait-newsletter-checks.py",
    ".github/scripts/quality_checks.py", ".github/scripts/required-impact.py",
    ".github/scripts/sonar-required.py", ".github/rulesets/main-required-quality-gates.json",
    ".github/scripts/print-security-edge-rules.cjs",
    ".github/scripts/site_domain.py", ".github/scripts/site-domain.cjs",
    ".github/scripts/homologate-domain-edge.ps1",
    ".github/scripts/test-homologate-domain-edge.ps1",
    "scripts/security/zap_dast.py",
    ".github/scripts/editorial-gates.py", ".github/scripts/editorial-merge.py",
    ".github/scripts/editorial-publication.py", ".github/scripts/editorial-rebase.py",
    ".github/scripts/editorial-release.py", ".github/editorial-release-policy.json",
    ".github/scripts/test_editorial_release.py",
    ".github/scripts/editorial-deploy.py", ".github/scripts/editorial-smoke.py",
    ".github/scripts/editorial-routing.py", ".github/scripts/test_editorial_routing.py",
    ".github/scripts/editorial-validation.py", ".github/scripts/resume-pdf-cache.py",
    ".github/scripts/test_resume_pdf_cache.py",
    ".github/scripts/indexnow-mode.py", ".github/scripts/indexnow-payload.py",
    ".github/scripts/indexnow-recovery.py", ".github/scripts/test_indexnow_recovery.py",
    ".github/scripts/function-release.py", ".github/scripts/backend-rollback.py",
    ".github/scripts/test_gateway_release_contract.py",
    ".github/scripts/web-push-release.py", ".github/scripts/web-push-authorization.py",
    ".github/scripts/release_http.py", ".github/scripts/verify-web-push-smoke.py",
    ".github/scripts/release-config.py", ".github/scripts/release-authorization.py",
    ".github/scripts/test_release_workflow_authorization.py",
    ".github/scripts/dotnet-sdk.sh", ".github/scripts/test_dotnet_sdk.py",
    ".github/scripts/prepare-web-push-manual-fixture.py",
    ".github/scripts/fixtures/web-push-manual.html",
    ".github/scripts/fixtures/web-push-manual.mjs",
    ".github/scripts/fixtures/web-push-consent.json",
    ".github/pwa-shell-policy.json", ".github/site-domain.json",
    ".github/site-domain.schema.json",
    "zizmor.yml", "sonar-project.properties",
}
SITE_ROOT_CONFIG = {".cspell.json", "lighthouserc.cjs"}
SITE_GITHUB_CONFIG = {
    ".github/agent-readiness.json", ".github/site-language-order.json", ".github/webmcp-origin-trial.json",
}
DRAFT_SUFFIXES = {".md", ".svg", ".html"}
PROTECTED_SCRIPT_PREFIXES = (
    ".github/scripts/terraform-", ".github/scripts/test_terraform_",
    ".github/scripts/verify-", ".github/scripts/test_verify_",
    ".github/scripts/web_push_", ".github/scripts/web-push-",
    ".github/scripts/test_web_push_", ".github/scripts/test_function_",
    ".github/scripts/run-diagnostics-", ".github/scripts/review-terraform-",
    ".github/scripts/validate-state-", ".github/scripts/test_validate_state_",
)
REQUIRED_RESULT_ENV = (
    "PREFLIGHT_RESULT", "APPROVAL_RESULT", "BUILD_RESULT", "PAGES_DEPLOY_RESULT",
    "PAGES_SMOKE_RESULT", "TAG_RESULT", "RELEASE_RESULT", "INDEXNOW_RESULT",
    "WEB_PUSH_RESULT",
)


def classify_path(path):
    """Return (decision, category, reason), with protected rules taking precedence."""
    if (not path or path.startswith("/") or "\\" in path
            or any(part in ("", ".", "..") for part in path.split("/"))
            or any(ord(char) < 32 for char in path)):
        return "unknown", "invalid path", "non-canonical Git path"
    if path == "sw.js":
        return "protected", "service worker", "executable worker code unless generated revision verifies"
    if path == ".github/workflows/deploy-pages.yml":
        return "protected", "release workflow", "Full release workflow; only exact validation adapter is exempt"
    if path.startswith("backend/"):
        return "protected", "backend", ".NET source, projects, dependencies and configuration"
    if path in {".gitattributes", ".github/dependabot.yml"}:
        return "protected", "repository automation", "checkout integrity or automated dependency policy"
    if path.startswith("edge/cloudflare-worker/"):
        return "protected", "edge worker", "Cloudflare runtime, dependencies or operational validation; review edge deployment separately"
    if path.startswith("infra/"):
        return "protected", "infrastructure", "Terraform, identity, RBAC or cloud configuration"
    if path.startswith(".github/workflows/"):
        return "protected", "workflow", "workflow execution or quality gate contract"
    if path.startswith(("assets/js/web-push", "docs/contracts/web-push/")):
        return "protected", "Web Push contract", "browser or documented Web Push integration contract"
    if path.startswith("docs/privacy/web-push/"):
        return "protected", "Web Push privacy", "privacy, consent or operational authorization contract"
    if path == "docs/adr/0025-harmonizar-releases-e-autorizacao-operacional.md":
        return "protected", "Web Push authorization", "versioned owner authorization is read by release preflight"
    if path in PROTECTED_FILES:
        return "protected", "release operation", "release, authorization or operational security code"
    if path.startswith(PROTECTED_SCRIPT_PREFIXES):
        return "protected", "backend/infrastructure tooling", "cloud, identity, Web Push or release validation code"
    if path == ".github/security-edge-policy.json":
        return "eligible", "edge validation proposal", "declarative frontend proposal; disabled state verified at preflight"
    if path in SITE_GITHUB_CONFIG:
        return "eligible", "site metadata", "versioned configuration for static site metadata"
    if path in SITE_ROOT_CONFIG or (path.startswith(".cspell/") and path.endswith(".txt")):
        return "eligible", "frontend quality", "CSpell or Lighthouse site configuration"
    if path.startswith(".github/drafts/"):
        name = Path(path).name
        if Path(path).suffix in DRAFT_SUFFIXES or name in ("render_diagrams.py", "render_previews.py"):
            return "eligible", "editorial draft", "non-published editorial source or local renderer"
        return "unknown", "editorial draft", "draft file type requires review"
    if path.startswith("content/articles/"):
        parts = path.split("/")
        if len(parts) == 4 and parts[2] in {"pt-BR", "en", "es-419"} and path.endswith(".md"):
            return "eligible", "authorial source", "validated Markdown source for static site"
        return "unknown", "authorial source", "unreviewed editorial content path"
    if path in SITE_TOOLING:
        return "eligible", "site tooling", "reviewed site content, evidence, validation or DAST script"
    if path.startswith(".agents/skills/portfolio-") and path.endswith(".md"):
        return "eligible", "documentation", "portfolio maintenance skill"
    if path == "CHANGELOG.md" or path.startswith("docs/"):
        return "eligible", "documentation", "public documentation or evidence"
    if path.startswith(PUBLIC_PREFIXES):
        return "eligible", "site content", "static frontend, editorial content or site asset"
    if path in SITE_FILES:
        return "eligible", "site metadata/tooling", "reviewed static file or site utility"
    return "unknown", "unclassified", "path has no reviewed Site Only category"


def allowed_path(path):
    return classify_path(path)[0] == "eligible"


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
    if (latest.get("status") != "completed"
            or latest.get("head_branch") != "main" or latest.get("event") != "workflow_dispatch"
            or latest.get("path") != FULL_WORKFLOW
            or not SHA.fullmatch(latest.get("head_sha", ""))):
        raise RuntimeError("Latest full release is not successful; use Release and Deploy")
    if jobs["total_count"] != len(jobs["jobs"]):
        raise RuntimeError("Incomplete full release job evidence")
    if latest.get("conclusion") != "success":
        if not routing.positive_id(latest.get("run_attempt")):
            raise RuntimeError("Latest full release has no usable attempt evidence")
        exact = routing.jobs_for(read_json, repo, latest)
        if exact != {job["name"]: job.get("conclusion") for job in jobs["jobs"]}:
            raise RuntimeError("Full release jobs changed during attempt verification")
        if not routing.post_release_recovered(read_json, repo, routing.PROFILES[2], latest, exact):
            raise RuntimeError("Latest full release is not successful; use Release and Deploy or authorized recovery")
    by_name = {job["name"]: job for job in jobs["jobs"]}
    modern = routing.RELEASE_SCOPE_JOB in by_name
    if modern:
        expected = routing.release_preparation(routing.PROFILES[2],
                                               {name: job.get("conclusion") for name, job in by_name.items()})
    else:
        expected = dict.fromkeys(FULL_JOBS, "success")
    if len(by_name) != len(jobs["jobs"]) or any(by_name.get(name, {}).get("conclusion") != state
                                               for name, state in expected.items()):
        raise RuntimeError("Full release evidence missing required preparation or deployment jobs")
    if not routing.full_backend_proven(by_name):
        raise RuntimeError("Full release evidence missing successful backend step")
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


def declarative_edge_policy_only():
    """The proposal may validate frontend headers, never enable an edge operation."""
    try:
        policy = json.loads(Path(".github/security-edge-policy.json").read_text(encoding="utf-8"))
        return (type(policy.get("schemaVersion")) is int and policy["schemaVersion"] == 1
                and policy.get("status") == "proposed"
                and policy.get("enabled") is False)
    except (OSError, ValueError, AttributeError):
        return False


def report_eligibility(sha, baseline, paths, classifications):
    print(f"Site Only candidate: {sha}")
    print(f"Last successful Full baseline: run {baseline['id']} at {baseline['head_sha']}")
    print(f"Accumulated changed paths: {len(paths)}")
    categories = sorted({category for decision, category, _ in classifications.values()
                         if decision == "eligible"})
    print("Eligible categories: " + (", ".join(categories) if categories else "none"))
    protected = [(path, data) for path, data in classifications.items() if data[0] == "protected"]
    unknown = [(path, data) for path, data in classifications.items() if data[0] == "unknown"]
    print(f"Protected paths: {len(protected)}; unknown paths: {len(unknown)}")
    for label, items in (("PROTECTED", protected), ("UNKNOWN", unknown)):
        for path, (_, category, reason) in sorted(items):
            print(f"{label} {path!r} [{category}]: {reason}")
    if protected:
        print("Required release: Full")
    elif unknown:
        print("Required release: blocked pending path classification")
    else:
        print("Required release: Site Only eligible")
    return protected, unknown


def classify_changes(baseline_sha, paths):
    """Shared Site Only classification, including the existing exact exemptions."""
    classifications = {path: classify_path(path) for path in paths}
    if "sw.js" in classifications and generated_worker_only(baseline_sha):
        classifications["sw.js"] = ("eligible", "generated service worker", "revision and worker template verified")
    if (".github/workflows/deploy-pages.yml" in classifications
            and validation_only_full_workflow_delta(baseline_sha)):
        classifications[".github/workflows/deploy-pages.yml"] = (
            "eligible", "Full CI adapter", "exact validation-only delta verified")
    if (".github/security-edge-policy.json" in classifications
            and not declarative_edge_policy_only()):
        classifications[".github/security-edge-policy.json"] = (
            "protected", "edge operation", "policy is no longer a disabled frontend validation proposal")
    return classifications


def guard(repo, sha, trusted_main_checkout=False):
    if not SHA.fullmatch(sha) or release.command("git", "rev-parse", "HEAD") != sha:
        print(f"Site Only candidate: {sha!r}; SHA validation failed; required release: blocked")
        raise RuntimeError("Checkout does not match requested SHA")
    if trusted_main_checkout:
        if release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha:
            print(f"Site Only candidate: {sha}; main SHA validation failed; required release: blocked")
            raise RuntimeError("main advanced during editorial reconciliation")
    else:
        release.require_main(repo, sha)
    if release.api(repo, "pages", "--jq", ".build_type") != "workflow":
        print(f"Site Only candidate: {sha}; Pages source validation failed; required release: blocked")
        raise RuntimeError("Select GitHub Actions as the Pages source in Settings > Pages")
    try:
        baseline = latest_full_release(repo)
        paths = changed_paths(baseline["head_sha"], sha)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Site Only candidate: {sha}")
        print("Last successful Full baseline: unavailable or invalid")
        print("Baseline validation failed; required release: blocked")
        raise RuntimeError(f"Full release baseline validation failed: {exc}") from exc
    classifications = classify_changes(baseline["head_sha"], paths)
    protected, unknown = report_eligibility(sha, baseline, paths, classifications)
    if protected:
        raise RuntimeError("Full release required for changed paths: "
                           + ", ".join(repr(path) for path, _ in protected))
    if unknown:
        raise RuntimeError("Site Only blocked by unknown paths: "
                           + ", ".join(repr(path) for path, _ in unknown))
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
    release.require_main(repo, sha)
    deployment, _ = publication.latest_successful_pages_deployment(repo)
    if (deployment.get("sha") != sha or deployment.get("ref") != "main"
            or deployment.get("task") != "deploy" or deployment.get("environment") != "github-pages"):
        raise RuntimeError("Pages publication is missing or superseded; refusing release metadata")


def tag(repo, sha):
    verify_publication(repo, sha)
    release.create_tag(repo, sha)


def publish(repo, sha):
    verify_publication(repo, sha)
    run, tag = os.environ["GITHUB_RUN_ID"], os.environ["RELEASE_TAG"]
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or not re.fullmatch(r"[1-9][0-9]*", run):
        raise RuntimeError("RELEASE_REPLAY: publish from a fresh authorized dispatch or use recovery")
    release.publish_release(repo, sha, receipt=release.publication_marker(run, sha, tag))


def validate_result(_repo, _sha):
    incomplete = [name for name in REQUIRED_RESULT_ENV if os.environ.get(name) != "success"]
    if incomplete:
        if os.environ.get("RELEASE_RESULT") == "success" and "WEB_PUSH_RESULT" in incomplete:
            print("Release published. Web Push pending. Check isolated recovery eligibility before a fresh dispatch.")
        elif os.environ.get("PAGES_DEPLOY_RESULT") == "success" and "PAGES_SMOKE_RESULT" in incomplete:
            print("Pages deployed. Public validation failed before release metadata. Investigate the served revision.")
        raise RuntimeError("Incomplete site-only release jobs: " + ", ".join(incomplete))
    print("Complete site-only release verified")


if __name__ == "__main__":
    {"plan": plan, "recheck": recheck, "tag": tag, "release": publish,
     "result": validate_result}[sys.argv[1]](
        os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    )
