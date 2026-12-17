"""Proportional editorial gates; evidence is read-only and never authorizes release."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
POLICY = "editorial-gates-v1"
MAX_AGE = timedelta(days=7)
CATALOGS = {
    "assets/data/newsletter-articles.json": ("linkedin", "pt-BR"),
    "assets/data/devto-articles.json": ("devto", "en"),
    "assets/data/hashnode-articles.json": ("hashnode", "es-419"),
}
PAGES = {
    "pt-BR": ("index.html", "publicacoes/index.html"),
    "en": ("en/index.html", "en/publications/index.html"),
    "es-419": ("es/index.html", "es/publicaciones/index.html"),
}
HOME_MARKERS = {"index.html": "NEWSLETTER_ARTICLES", "en/index.html": None, "es/index.html": None}
EDITORIAL = set(CATALOGS) | {p for pages in PAGES.values() for p in pages} | {
    "newsletter/feed.xml", "sitemap.xml", "sw.js"}
GATES = {
    "backend": ("deploy-pages.yml", "Build and test notifications backend", (
        "Restore, build, test and audit",)),
    "terraform": ("terraform-validation.yml", "Terraform fmt and validate", (
        "Check formatting", "Verify signed cross-platform provider lockfiles",
        "Initialize and validate without remote backend", "Test sanitized Terraform plan diagnostics",
        "Test release fingerprint and sanitized comparison", "Run credential-free Terraform unit tests")),
    "accessibility": ("accessibility.yml", "WCAG 2 AA accessibility", (
        "Validate contrast tokens", "Validate accessibility page discovery", "Verify sitemap coverage independently",
        "Run WCAG 2 AA checks", "Validate responsive layout and keyboard navigation",
        "Validate text adaptations and accessibility tree", "Validate contrast preferences")),
}
PROOF_STEP = "Prove proportional editorial scope"


def git(*args):
    return subprocess.check_output(["git", *args])


def api(repo, endpoint):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{repo}/{endpoint}"]))


def load(filename):
    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tree(revision):
    result = {}
    for record in git("ls-tree", "-r", "-z", revision).split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        result[name.decode("utf-8")] = meta.decode("ascii")
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def input_hash(snapshot):
    # Whole tracked tree except the exact, subsequently verified generated inputs.
    # This deliberately includes policy, tooling, dependencies, runtime and locks.
    return digest({name: meta for name, meta in snapshot.items() if name not in EDITORIAL})


def classify(old, new):
    changes = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
    if not changes & CATALOGS.keys() or not changes <= EDITORIAL:
        return None
    if any(p not in old or p not in new or not old[p].startswith("100644 blob ")
           or not new[p].startswith("100644 blob ") for p in changes):
        return None
    if input_hash(old) != input_hash(new):
        return None
    return changes


def block(text, marker):
    start, end = f"<!-- {marker}:START -->", f"<!-- {marker}:END -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError("Invalid generated markers")
    return text.split(start, 1)[1].split(end, 1)[0]


def strip_home(text, marker):
    if marker is None:
        return text  # External imports must preserve authorial homepages byte for byte.
    for name in (marker, "SEO_STRUCTURED_DATA"):
        content = block(text, name)
        text = text.replace(f"<!-- {name}:START -->{content}<!-- {name}:END -->",
                            f"<!-- {name}:GENERATED -->", 1)
    return text


def catalog(text, source, valid_url):
    rows = json.loads(text)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty or invalid catalog")
    allowed = {"url", "title", "description", "publishedAt", "language"}
    allowed |= {"addedAt", "finalUrl", "metadataSource"} if source == "linkedin" else {"tags"}
    result = {}
    raw_urls = set()
    for row in rows:
        if not isinstance(row, dict) or not set(row) <= allowed:
            raise ValueError("Unexpected catalog schema")
        if not isinstance(row.get("title"), str) or not row["title"].strip():
            raise ValueError("Invalid catalog title")
        if row.get("language") not in (*PAGES, "und") or not isinstance(row.get("description", ""), str):
            raise ValueError("Invalid language or description")
        for field in ("url", "finalUrl"):
            if field == "finalUrl" and field not in row:
                continue
            value = row.get(field)
            if (not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f\x7f]", value)
                    or valid_url(value, source) != value):
                raise ValueError("Invalid catalog URL")
        published = row.get("publishedAt")
        if not isinstance(published, str):
            raise ValueError("Missing publication date")
        if source == "linkedin":
            date.fromisoformat(published)
        elif datetime.fromisoformat(published.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Publication time lacks timezone")
        if "tags" in row and (not isinstance(row["tags"], list) or not all(isinstance(tag, str) for tag in row["tags"])):
            raise ValueError("Invalid tags")
        if "addedAt" in row and not isinstance(row["addedAt"], str):
            raise ValueError("Invalid import timestamp")
        if "metadataSource" in row and (not isinstance(row["metadataSource"], dict)
                or not all(isinstance(value, str) for value in row["metadataSource"].values())):
            raise ValueError("Invalid metadata provenance")
        url = row.get("finalUrl", row["url"])
        if url in result or row["url"] in raw_urls:
            raise ValueError("Duplicate catalog URL")
        result[url] = row
        raw_urls.add(row["url"])
    return result


def validate_generated(root=Path.cwd()):
    renderer = load("render-editorial-library.py")
    all_rows = {}
    for name, (source, _) in CATALOGS.items():
        all_rows[name] = catalog((root / name).read_text(encoding="utf-8"), source, renderer.valid_url)
    publications = renderer.load_publications(root)
    for locale, library in renderer.PAGES.items():
        if (root / library).read_text(encoding="utf-8") != renderer.page_html(locale, publications):
            raise ValueError("Editorial library drift")
    for home, marker in HOME_MARKERS.items():
        content = (root / home).read_text(encoding="utf-8")
        if marker and block(content, marker) != "\n" + renderer.newsletter_highlights(publications) + "\n":
            raise ValueError("Editorial homepage drift")
        seo = block(content, "SEO_STRUCTURED_DATA")
        match = re.fullmatch(r'\s*<script type="application/ld\+json">([\s\S]+)</script>\s*', seo)
        if not match or "</script" in match[1].lower():
            raise ValueError("Unsafe generated JSON-LD boundary")
        json.loads(match[1])
    feed = load("generate-newsletter-feed.py")
    rss = feed.build_feed(feed.load_articles())
    ET.indent(rss, space="  ")
    expected = '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding="unicode") + "\n"
    if (root / "newsletter/feed.xml").read_text(encoding="utf-8") != expected:
        raise ValueError("Editorial feed drift")
    load("pwa_revision.py").verify(root)
    return all_rows


def read_at(sha, name):
    return git("show", f"{sha}:{name}").decode("utf-8")


def sitemap_structure(source):
    if re.search(r"<!DOCTYPE|<!ENTITY", source, re.I):
        raise ValueError("Unsupported sitemap declaration")
    root = ET.fromstring(source)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    if root.tag != ns + "urlset" or not list(root):
        raise ValueError("Invalid sitemap")
    for entry in root:
        dates = entry.findall(ns + "lastmod")
        if entry.tag != ns + "url" or len(dates) != 1:
            raise ValueError("Invalid sitemap entry")
        date.fromisoformat(dates[0].text)
        dates[0].text = "DATE"
    return ET.tostring(root)


def prove_scope(base, head):
    subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True)
    old, new = tree(base), tree(head)
    changes = classify(old, new)
    if changes is None:
        raise ValueError("Not a pure editorial delta")
    current = validate_generated()
    renderer = load("render-editorial-library.py")
    pages = changes & {p for values in PAGES.values() for p in values}
    for name, (source, language) in CATALOGS.items():
        if name not in changes:
            continue
        previous = catalog(read_at(base, name), source, renderer.valid_url)
        if not previous.keys() <= current[name].keys():
            raise ValueError("Catalog history removed")
        pages.update(PAGES[language])
        for url in previous.keys() | current[name].keys():
            if previous.get(url) != current[name].get(url):
                for row in (previous.get(url), current[name].get(url)):
                    if row and row["language"] in PAGES:
                        pages.update(PAGES[row["language"]])
    for name, marker in HOME_MARKERS.items():
        if strip_home(read_at(base, name), marker) != strip_home(read_at(head, name), marker):
            raise ValueError("Non-generated homepage change")
    if sitemap_structure(read_at(base, "sitemap.xml")) != sitemap_structure(read_at(head, "sitemap.xml")):
        raise ValueError("Sitemap structure changed")
    revision = load("pwa_revision.py")
    if revision.worker_template(read_at(base, "sw.js")) != revision.worker_template(read_at(head, "sw.js")):
        raise ValueError("Executable worker changed")
    # Keep the historical release-path contract. Redirects do not need incremental WCAG coverage.
    redirects = {"en/publications/index.html", "es/publicaciones/index.html"}
    urls = ["http://127.0.0.1:8080/" + p.removesuffix("index.html") for p in sorted(pages - redirects)]
    return {"input_hash": input_hash(new), "base_input_hash": input_hash(old),
            "changes": sorted(changes), "urls": urls}


def recent_baseline(repo, gate, head, current_id, now, runner):
    workflow, job_name, required = GATES[gate]
    data = api(repo, f"actions/workflows/{workflow}/runs?branch=main&per_page=30")
    runs = sorted(data["workflow_runs"], key=lambda run: run["id"], reverse=True)
    for run in runs:
        if run["id"] == current_id:
            continue
        sha = run.get("head_sha", "")
        if (run["id"] >= current_id or sha == head or not SHA.fullmatch(sha)
                or run.get("head_branch") != "main" or run.get("event") not in {"push", "workflow_dispatch"}
                or run.get("path", "").split("@", 1)[0] != ".github/workflows/" + workflow
                or (run.get("head_repository") or {}).get("full_name") != repo
                or run.get("status") != "completed" or run.get("conclusion") != "success"):
            return None
        completed = datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00"))
        if not timedelta(0) <= now - completed <= MAX_AGE:
            return None
        attempt = run["run_attempt"]
        if type(attempt) is not int or attempt < 1:
            return None
        data = api(repo, f"actions/runs/{run['id']}/attempts/{attempt}/jobs?per_page=100")
        if data["total_count"] != len(data["jobs"]):
            return None
        jobs = [job for job in data["jobs"] if job.get("name") == job_name]
        if len(jobs) != 1 or jobs[0].get("head_sha") != sha:
            return None
        job = jobs[0]
        # A completed production release is not backend CI evidence. It can be
        # passed over only when its actual preflight and final result succeeded.
        if gate == "backend" and run["event"] == "workflow_dispatch" and job.get("conclusion") == "skipped":
            for name in ("Validate release candidate", "Verify complete release"):
                matches = [item for item in data["jobs"] if item.get("name") == name]
                if len(matches) != 1 or matches[0].get("head_sha") != sha or matches[0].get("conclusion") != "success":
                    return None
            continue
        if job.get("conclusion") != "success":
            return None
        if (job.get("run_id") != run["id"] or job.get("run_attempt") != attempt
                or job.get("labels") != [runner] or job.get("runner_group_name") != "GitHub Actions"):
            return None
        completed = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
        if not timedelta(0) <= now - completed <= MAX_AGE:
            return None
        steps = job.get("steps", [])
        if len({step.get("name") for step in steps}) != len(steps):
            return None
        outcomes = {step.get("name"): step.get("conclusion") for step in steps}
        if all(outcomes.get(name) == "success" for name in required):
            return {"sha": sha, "run_id": run["id"], "run_attempt": attempt, "job_id": jobs[0]["id"],
                    "completed_at": job["completed_at"], "workflow": workflow, "job": job_name, "runner": runner}
        # Never use a proportional run as the evidence producer. Traverse only
        # explicitly successful proportional runs, not missing/failed jobs.
        if outcomes.get(PROOF_STEP) != "success":
            return None
        if gate == "accessibility":
            if (outcomes.get("Run editorial WCAG 2 AA checks") != "success"
                    or outcomes.get("Run WCAG 2 AA checks") != "skipped"
                    or any(outcomes.get(name) != "success" for name in required if name != "Run WCAG 2 AA checks")):
                return None
        elif any(outcomes.get(name) != "skipped" for name in required):
            return None
        elif gate == "backend" and outcomes.get("Refresh backend advisory audit") != "success":
            return None
    return None


def plan(gate, env, now):
    head = env.get("GITHUB_SHA", "")
    result = {"policy": POLICY, "policy_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "gate": gate, "head": head, "mode": "full", "urls": [], "reason": "Full gate required"}
    event = env.get("GITHUB_EVENT_NAME")
    requested = env.get("EDITORIAL_SHA", "")
    if event == "workflow_dispatch" and requested:
        if not SHA.fullmatch(requested) or requested != head or env.get("GITHUB_REF") != "refs/heads/main":
            raise RuntimeError("Explicit editorial validation SHA/ref mismatch")
    elif event != "push":
        return result
    if (env.get("GITHUB_REF") != "refs/heads/main" or env.get("GITHUB_REF_PROTECTED") != "true"
            or env.get("GITHUB_RUN_ATTEMPT") != "1"):
        return result
    if not SHA.fullmatch(head) or git("rev-parse", "HEAD").decode().strip() != head:
        raise RuntimeError("Gate checkout SHA mismatch")
    if git("status", "--porcelain"):
        raise RuntimeError("Gate checkout is not clean")
    runner = env.get("EXPECTED_RUNNER", "")
    if (env.get("RUNNER_ENVIRONMENT") != "github-hosted" or env.get("RUNNER_OS") != "Linux"
            or env.get("RUNNER_ARCH") != "X64" or not runner):
        return result
    try:
        repo = env["GITHUB_REPOSITORY"]
        remote = api(repo, "git/ref/heads/main")["object"]["sha"]
        if remote != head:
            raise RuntimeError("main advanced before proportional validation")
        evidence = recent_baseline(repo, gate, head, int(env["GITHUB_RUN_ID"]), now, runner)
        if evidence is None:
            return result
        scope = prove_scope(evidence["sha"], head)
        if api(repo, "git/ref/heads/main")["object"]["sha"] != head:
            raise RuntimeError("main advanced during proportional validation")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, ET.ParseError, SystemExit):
        return result
    result.update(scope, evidence=evidence, mode="incremental" if gate == "accessibility" else "reuse",
                  reason="Exact unchanged inputs and recent integral gate evidence verified")
    return result


def main():
    if sys.argv[1] == "validate":
        validate_generated()
        print("Catalog schema, generated HTML, RSS and PWA verified; SEO remains an independent gate")
        return
    result = plan(sys.argv[1], os.environ, datetime.now(timezone.utc))
    result.update(run_id=os.environ["GITHUB_RUN_ID"], run_attempt=os.environ["GITHUB_RUN_ATTEMPT"])
    body = json.dumps(result, indent=2, sort_keys=True)
    Path(os.environ["RUNNER_TEMP"], "editorial-scope.json").write_text(body, encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f'mode={result["mode"]}\nurls={json.dumps(result["urls"])}\n')
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        out.write("## Proportional gate evidence\n\n```json\n" + body + "\n```\n")
    print(result["mode"] + ": " + result["reason"])


if __name__ == "__main__":
    main()
