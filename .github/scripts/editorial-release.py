"""Read-only release classification. Never authorizes or starts a deployment."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
POLICY_PATH = ".github/editorial-release-policy.json"


def load(filename):
    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


routing = load("editorial-routing.py")


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd).decode("utf-8").strip()


def ancestor(base, head):
    return subprocess.run(["git", "merge-base", "--is-ancestor", base, head],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def require_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("Invalid immutable SHA")
    return value


def policy(scope):
    raw = Path(POLICY_PATH).read_bytes()
    data = json.loads(raw)
    if (set(data) != {"schema_version", "max_merges", "paths", "branches", "newsletter_import_pattern"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1
            or type(data["max_merges"]) is not int or not 1 <= data["max_merges"] <= 30
            or len(data["paths"]) != len(scope.EDITORIAL) or set(data["paths"]) != scope.EDITORIAL
            or data["branches"] != {"automation/sync-newsletter-articles": ["linkedin"],
                                    "automation/sync-devto-articles": ["devto"],
                                    "automation/sync-hashnode-articles": ["hashnode"],
                                    "automation/sync-rss-articles": ["devto", "hashnode"]}
            or data["newsletter_import_pattern"] != r"automation/import-newsletter-article-[0-9]+"):
        raise ValueError("Unsupported editorial release policy")
    return data, hashlib.sha256(raw).hexdigest()


def require_main(repo, head, site):
    require_sha(head)
    if (os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_REF_PROTECTED") != "true"
            or os.environ.get("GITHUB_SHA") != head
            or git("rev-parse", "HEAD") != head
            or git("status", "--porcelain", "--untracked-files=normal")
            or site.release.api(repo, "git/ref/heads/main", "--jq", ".object.sha") != head):
        raise RuntimeError("Candidate is not the exact clean protected main revision")
    if site.release.api(repo, "pages", "--jq", ".build_type") != "workflow":
        raise RuntimeError("Pages source is not GitHub Actions")


def baseline(repo, head, site, *, own_pending_id=None):
    publication = site.publication
    deployment, status, release = publication.resolve_publication(repo, None)
    base = require_sha(deployment["sha"])
    if status.get("state") != "success" or type(deployment.get("id")) is not int or type(status.get("id")) is not int:
        raise ValueError("Invalid Pages deployment evidence")
    # A newer attempted deployment can supersede the selected successful one.
    deployments = publication.api(repo, "deployments?environment=github-pages&per_page=100")
    # Exclude only this exact caller-verified pending job and proven terminal
    # pre-Pages failures. A newer ambiguous/publication record blocks.
    ids = [item["id"] for item in deployments]
    if (not ids or any(type(i) is not int or i <= 0 for i in ids) or len(ids) != len(set(ids))
            or deployment["id"] not in ids or own_pending_id == deployment["id"]):
        raise ValueError("Pages publication is superseded or not settled")
    newer = [item for item in deployments if item["id"] > deployment["id"] and item["id"] != own_pending_id]
    if routing.without_unpublished(publication.api, repo, newer):
        raise ValueError("Pages publication is superseded or not settled")
    tag = release["tag_name"]
    if site.release.version(tag) is None or publication.tag_sha(repo, tag) != base:
        raise ValueError("Published release tag does not identify Pages revision")
    # Confirm the latest stable semantic release, with bounded complete pagination.
    tags = []
    for page in range(1, 11):
        rows = publication.api(repo, f"releases?per_page=100&page={page}")
        if not isinstance(rows, list):
            raise ValueError("Invalid release inventory")
        tags.extend(item["tag_name"] for item in rows if not item.get("draft") and not item.get("prerelease")
                    and site.release.version(item.get("tag_name", "")) is not None)
        if len(rows) < 100:
            break
    else:
        raise ValueError("Incomplete release inventory")
    if not tags or max(tags, key=site.release.version) != tag or len(tags) != len(set(tags)):
        raise ValueError("Latest stable release does not match Pages")
    full = site.latest_full_release(repo)
    full_sha = require_sha(full["head_sha"])
    if not ancestor(full_sha, base) or not ancestor(base, head):
        raise ValueError("Full, Pages and candidate ancestry is inconsistent")
    return {"published_sha": base, "deployment_id": deployment["id"], "status_id": status["id"],
            "release_id": release["id"], "tag": tag, "full_sha": full_sha, "full_run_id": full["id"],
            "full_run_attempt": full["run_attempt"]}


def classify_site(site, scope, full, head):
    paths = site.changed_paths(full, head)
    # Same precedence and exact exemptions as Site Only. Do not weaken it.
    classes = site.classify_changes(full, paths)
    if any(value[0] == "unknown" for value in classes.values()):
        return "blocked", paths, "Unclassified changes require review"
    protected = {path for path, value in classes.items() if value[0] == "protected"}
    if protected:
        # A revision-only worker with invalid hashes is not a functional change.
        # It is invalid content, not a reason to deploy the backend.
        if "sw.js" in protected:
            old = scope.read_at(full, "sw.js")
            new = scope.read_at(head, "sw.js")
            if site.revision.worker_template(old) == site.revision.worker_template(new):
                return "blocked", paths, "Invalid generated worker revision"
        return "full", paths, "Protected changes require Full"
    return "site", paths, "Site Only eligible under Full baseline"


def source_names(data, branch):
    if branch in data["branches"]:
        return set(data["branches"][branch])
    if re.fullmatch(data["newsletter_import_pattern"], branch):
        return {"linkedin"}
    return set()


def merged_pr(repo, parent, commit, sources, data, api):
    options = api(repo, f"commits/{commit}/pulls?per_page=100")
    if not isinstance(options, list) or len(options) >= 100:
        raise ValueError("Ambiguous associated PR inventory")
    matches = [item for item in options if item.get("merge_commit_sha") == commit]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous exact merged PR")
    number = matches[0]["number"]
    pr = api(repo, f"pulls/{number}")
    head = pr.get("head") or {}
    base = pr.get("base") or {}
    if (pr.get("number") != number or pr.get("state") != "closed" or pr.get("merged") is not True
            or not pr.get("merged_at") or pr.get("merge_commit_sha") != commit
            or (head.get("repo") or {}).get("full_name") != repo
            or (base.get("repo") or {}).get("full_name") != repo or base.get("ref") != "main"
            or not sources or not sources <= source_names(data, head.get("ref", ""))):
        raise ValueError("PR provenance or source does not match editorial merge")
    pr_sha = require_sha(head.get("sha"))
    original = api(repo, f"commits/{pr_sha}")
    if (original.get("sha") != pr_sha or [item.get("sha") for item in original["parents"]] != [parent]
            or original["commit"]["tree"]["sha"] != git("rev-parse", f"{commit}^{{tree}}")):
        raise ValueError("PR was not rendered from the exact parent or merged tree differs")
    parents = git("rev-list", "--parents", "-n", "1", commit).split()[1:]
    if parents not in ([parent], [parent, pr_sha]):
        raise ValueError("Unsupported merge ancestry")
    instant = datetime.fromisoformat(original["commit"]["committer"]["date"].replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("PR rendering date lacks timezone")
    return {"number": number, "merge_sha": commit, "pr_head": pr_sha,
            "sources": sorted(sources), "render_day": instant.astimezone(timezone.utc).date().isoformat()}


# Executed only inside an isolated local clone of the trusted parent. Pin the
# existing SEO generator clock to the original import commit's UTC date.
REPLAY = r'''
import importlib.util, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path('.github/scripts').resolve()))
def load(name):
    spec = importlib.util.spec_from_file_location(name, Path('.github/scripts') / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
instant = datetime.fromisoformat(sys.argv[1] + 'T00:00:00+00:00')
class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)
def seo():
    module = load('sync-seo')
    module.datetime = Clock
    module.main()
sources = sys.argv[2:]
rebase = load('editorial-rebase')
if sources == ['linkedin']:
    rebase.main('newsletter', seo_runner=seo)
else:
    rebase.main('rss', tuple(sources), seo_runner=seo)
load('editorial-validation').validate_generated()
'''


def reconstruct(parent, commit, changes, evidence, scope):
    root = Path.cwd().resolve()
    with tempfile.TemporaryDirectory(prefix="editorial-proof-") as tmp:
        checkout = Path(tmp) / "repo"
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "clone", "--shared", "--no-checkout",
                        "--local", str(root), str(checkout)], check=True, stdout=subprocess.DEVNULL)
        # No fetch or remote write; the clone uses local Git objects only.
        git("-c", "core.hooksPath=/dev/null", "checkout", "--detach", parent, cwd=checkout)
        catalogs = sorted(changes & scope.CATALOGS.keys())
        git("restore", "--source=" + commit, "--", *catalogs, cwd=checkout)
        # Explicit validation of new and old catalog schema and cumulative history.
        renderer = scope.load("render-editorial-library.py")
        for path in catalogs:
            source, _ = scope.CATALOGS[path]
            old = scope.catalog(scope.read_at(parent, path), source, renderer.valid_url)
            new = scope.catalog((checkout / path).read_text(encoding="utf-8"), source, renderer.valid_url)
            if not old.keys() <= new.keys():
                raise ValueError("Catalog history removed")
        # All renderer code is identical at parent/head, proven before invocation.
        # Give the local replay no GitHub token or inherited cloud credentials.
        environment = {name: os.environ[name] for name in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT")
                       if name in os.environ}
        environment.update(HOME=tmp, TZ="UTC", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run([sys.executable, "-B", "-c", REPLAY, evidence["render_day"], *evidence["sources"]],
                       cwd=checkout, env=environment, check=True, timeout=120)
        actual = set(git("diff", "--name-only", "--no-renames", "HEAD", "--", cwd=checkout).splitlines())
        if actual != changes or git("ls-files", "--others", "--exclude-standard", cwd=checkout):
            raise ValueError("Reconstruction produced a different path set")
        for path in scope.EDITORIAL:
            if (checkout / path).read_bytes() != subprocess.check_output(["git", "show", f"{commit}:{path}"]):
                raise ValueError("Deterministic reconstruction mismatch")


def editorial_history(repo, base, head, data, scope, api):
    if scope.classify(scope.tree(base), scope.tree(head)) is None:
        raise ValueError("Accumulated delta is not pure editorial")
    commits = git("rev-list", "--first-parent", "--reverse", f"{base}..{head}").splitlines()
    if not commits or len(commits) > data["max_merges"]:
        raise ValueError("Editorial interval is empty or exceeds proof budget")
    parent = base
    evidence = []
    for commit in commits:
        require_sha(commit)
        if git("rev-parse", f"{commit}^1") != parent:
            raise ValueError("Published base is not on first-parent history")
        changes = scope.classify(scope.tree(parent), scope.tree(commit))
        if changes is None:
            raise ValueError("Non-editorial change in accumulated merge history")
        for home, marker in scope.HOME_MARKERS.items():
            if scope.strip_home(scope.read_at(parent, home), marker) != scope.strip_home(scope.read_at(commit, home), marker):
                raise ValueError("Non-generated homepage change")
        if scope.sitemap_structure(scope.read_at(parent, "sitemap.xml")) != scope.sitemap_structure(scope.read_at(commit, "sitemap.xml")):
            raise ValueError("Sitemap structure changed")
        sources = {scope.CATALOGS[path][0] for path in changes & scope.CATALOGS.keys()}
        proof = merged_pr(repo, parent, commit, sources, data, api)
        reconstruct(parent, commit, changes, proof, scope)
        evidence.append(proof)
        parent = commit
    if parent != head:
        raise ValueError("Editorial history does not reach candidate")
    return evidence


def classify(repo, head, site, scope, *, own_pending_id=None):
    result = {"classification": "blocked", "head": head, "reason": "Eligibility evidence unavailable"}
    phase = "candidate"
    try:
        require_main(repo, head, site)
        phase = "policy"
        data, digest = policy(scope)
        phase = "baseline"
        first = baseline(repo, head, site, own_pending_id=own_pending_id)
        result.update(first, policy_version=data["schema_version"], policy_sha256=digest)
        base = first["published_sha"]
        phase = "full-scope"
        mode, full_paths, reason = classify_site(site, scope, first["full_sha"], head)
        result.update(full_paths=sorted(full_paths))
        if base == head:
            result.update(classification="blocked", reason="Candidate is already published", no_change=True)
        elif mode != "site":
            result.update(classification=mode, reason=reason)
        else:
            phase = "editorial-scope"
            old, new = scope.tree(base), scope.tree(head)
            paths = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
            result.update(paths=sorted(paths))
            if not paths:
                result.update(classification="blocked", reason="No accumulated content change", no_change=True)
            elif scope.classify(old, new) is None:
                if paths <= scope.EDITORIAL and paths & scope.CATALOGS.keys():
                    result.update(classification="blocked", reason="Invalid editorial file mode or missing catalog/artifact")
                else:
                    result.update(classification="site", reason="Not an exclusive editorial catalog delta")
            else:
                # Ordinary manual homepage/library edits are Site Only, not Editorial Only.
                if any(scope.strip_home(scope.read_at(base, home), marker) != scope.strip_home(scope.read_at(head, home), marker)
                       for home, marker in scope.HOME_MARKERS.items()):
                    result.update(classification="site", reason="Homepage changed outside generated blocks")
                else:
                    phase = "provenance-and-reconstruction"
                    result.update(prs=editorial_history(repo, base, head, data, scope, site.publication.api),
                                  classification="editorial", reason="All editorial merges and deterministic artifacts verified")
        phase = "recheck"
        require_main(repo, head, site)
        if baseline(repo, head, site, own_pending_id=own_pending_id) != first:
            raise RuntimeError("Published or Full baseline changed during classification")
        require_main(repo, head, site)
    except (RuntimeError, ValueError, OSError, KeyError, TypeError, AttributeError, ET.ParseError,
            subprocess.SubprocessError, SystemExit):
        # No external data or raw subprocess exceptions in release evidence.
        result.update(classification="blocked", reason="Eligibility proof failed or changed", failed_phase=phase)
        result.pop("prs", None)
        result.pop("no_change", None)
    return result


def main():
    head = os.environ.get("EXPECTED_SHA", "")
    result = classify(os.environ["GITHUB_REPOSITORY"], head, load("site-only-release.py"), load("editorial-validation.py"))
    body = json.dumps(result, sort_keys=True, indent=2)
    print(body)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f'classification={result["classification"]}\nhead={result["head"] if SHA.fullmatch(result["head"]) else ""}\n')
    if os.environ.get("RUNNER_TEMP"):
        Path(os.environ["RUNNER_TEMP"], "editorial-release-proof.json").write_text(body + "\n", encoding="utf-8")
    return 1 if result["classification"] == "blocked" and not result.get("no_change") else 0


if __name__ == "__main__":
    raise SystemExit(main())
