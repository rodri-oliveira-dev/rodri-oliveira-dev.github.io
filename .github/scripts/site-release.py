"""Plan, tag and publish a coordinated immutable release using the GitHub CLI."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from release_http import tag_commit

SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
REQUIRED = ("site-validation.yml", "accessibility.yml", "actions-security.yml",
            "seo-validation.yml", "adr-guard.yml", "terraform-validation.yml",
            "deploy-pages.yml")
OPTIONAL = ("pwa.yml", "lighthouse.yml")


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def api(repo, endpoint, *args):
    return command("gh", "api", f"repos/{repo}/{endpoint}", *args)


def version(tag):
    match = SEMVER.fullmatch(tag)
    return tuple(map(int, match.groups())) if match else None


def next_version(tags, bump):
    major, minor, patch = max((version(t) for t in tags if version(t) is not None),
                              default=(0, 0, 0))
    if bump == "major":
        major, minor, patch = major + 1, 0, 0
    elif bump == "minor":
        minor, patch = minor + 1, 0
    elif bump == "patch":
        patch += 1
    else:
        raise ValueError("Invalid version increment")
    return f"{major}.{minor}.{patch}"


def tags_at(sha):
    return [t for t in command("git", "tag", "--points-at", sha).splitlines()
            if version(t) is not None]


def remote_tag(repo, tag):
    refs = json.loads(api(repo, f"git/matching-refs/tags/{tag}"))
    matches = [ref["object"] for ref in refs if ref.get("ref") == f"refs/tags/{tag}"]
    if not matches:
        return None
    if len(matches) != 1:
        raise RuntimeError(f"RELEASE_TAG: ambiguous ref for {tag}")
    sha = tag_commit(matches[0], lambda oid: json.loads(api(repo, f"git/tags/{oid}")))
    if sha is None:
        raise RuntimeError(f"RELEASE_TAG: {tag} does not resolve to a commit")
    return sha


def require_main(repo, sha):
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise RuntimeError("Release is restricted to main")
    if api(repo, "git/ref/heads/main", "--jq", ".object.sha") != sha:
        raise RuntimeError("main advanced; start a new release for its current head")


def check_runs(repo, sha):
    for workflow in REQUIRED + OPTIONAL:
        runs = json.loads(api(repo, f"actions/workflows/{workflow}/runs?branch=main&head_sha={sha}&per_page=100"))
        matches = [run for run in runs["workflow_runs"]
                   if run["head_sha"] == sha and run["event"] in ("push", "workflow_dispatch")]
        if not matches:
            if workflow in REQUIRED:
                raise RuntimeError(f"Missing validation for {workflow} at {sha}; run it on main first")
            continue
        # A failed push must not be concealed by an explicitly dispatched run.
        push_runs = [run for run in matches if run["event"] == "push"]
        latest = max(push_runs or matches, key=lambda run: run["id"])
        if latest["status"] != "completed" or latest["conclusion"] != "success":
            raise RuntimeError(f"Validation not successful: {workflow} ({latest['html_url']})")
        if workflow == "deploy-pages.yml" and latest["event"] == "workflow_dispatch":
            jobs = json.loads(api(repo, f"actions/runs/{latest['id']}/jobs?filter=latest&per_page=100"))
            if jobs["total_count"] > len(jobs["jobs"]):
                raise RuntimeError("Incomplete release CI job evidence")
            by_name = {job["name"]: job["conclusion"] for job in jobs["jobs"]}
            if (by_name.get("Build and test notifications backend") != "success"
                    or by_name.get("Generate PDF and build static site") != "success"
                    or by_name.get("Verify complete release") != "skipped"):
                raise RuntimeError("Dispatched full workflow was not validation-only CI")
        print(f"Validated {workflow}: {latest['html_url']}")


def plan(repo, sha):
    require_main(repo, sha)
    if api(repo, "pages", "--jq", ".build_type") != "workflow":
        raise RuntimeError("Select GitHub Actions as the Pages source in Settings > Pages")
    check_runs(repo, sha)
    existing = tags_at(sha)
    tag = max(existing, key=version) if existing else next_version(
        command("git", "tag", "--list").splitlines(), os.environ["BUMP"])
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        out.write(f"tag={tag}\n")
        out.write(f"sha={sha}\n")
    print(f"Release candidate: {tag} ({sha})")


def create_tag(repo, sha):
    tag = os.environ["RELEASE_TAG"]
    if version(tag) is None:
        raise RuntimeError("Invalid release tag")
    existing = remote_tag(repo, tag)
    if existing is not None:
        if existing != sha:
            raise RuntimeError(f"RELEASE_TAG: immutable tag {tag} belongs to a different SHA")
        return
    tag_object = api(repo, "git/tags", "--method", "POST",
                     "-f", f"tag={tag}", "-f", f"message=Release {tag}",
                     "-f", f"object={sha}", "-f", "type=commit", "--jq", ".sha")
    try:
        api(repo, "git/refs", "--method", "POST", "-f", f"ref=refs/tags/{tag}",
            "-f", f"sha={tag_object}")
    except subprocess.CalledProcessError:
        if remote_tag(repo, tag) != sha:
            raise


def release_records(repo):
    pages = api(repo, "releases?per_page=100", "--paginate", "--slurp")
    return [release for page in json.loads(pages) for release in page]


def existing_release(records, tag):
    matches = [record for record in records if record.get("tag_name") == tag]
    if not matches:
        return None
    if len(matches) != 1 or matches[0].get("draft") or matches[0].get("prerelease"):
        raise RuntimeError(f"RELEASE_METADATA: inspect conflicting draft or pre-release for {tag}")
    return matches[0]


def publication_marker(run, sha, tag):
    return f"<!-- release-publication:v1 run={run} sha={sha} tag={tag} -->"


def publish_release(repo, sha, *, receipt=""):
    tag = os.environ["RELEASE_TAG"]
    if version(tag) is None:
        raise RuntimeError("Invalid release tag")
    if remote_tag(repo, tag) != sha:
        raise RuntimeError(f"Tag {tag} does not point to the deployed commit")
    records = release_records(repo)
    existing = existing_release(records, tag)
    if existing:
        if receipt and receipt not in (existing.get("body") or "").splitlines():
            raise RuntimeError("RELEASE_METADATA: existing release has a different publication receipt")
        print(f"Release {tag} already exists")
        return
    release_tags = [item.get("tag_name", "") for item in records if not item.get("draft") and not item.get("prerelease")]
    previous = [t for t in release_tags if version(t) is not None and version(t) < version(tag)]
    previous = max(previous, key=version) if previous else None
    args = ["gh", "release", "create", tag, "--repo", repo, "--verify-tag",
            "--title", f"Release {tag}"]
    if previous:
        # GitHub generates PR-based notes across the entire release interval.
        args += ["--generate-notes", "--notes-start-tag", previous]
        if receipt:
            args += ["--notes", receipt + "\n"]
    else:
        # Legacy tags were created per merge, not per published GitHub Release.
        # Start the first changelog with the full first-parent history.
        notes = command("git", "log", "--first-parent", "--format=- %s (%h)", sha)
        notes_path = Path(os.environ["RUNNER_TEMP"]) / "site-release-notes.md"
        prefix = f"{receipt}\n\n" if receipt else ""
        notes_path.write_text(f"{prefix}## Changes\n\n{notes}\n", encoding="utf-8")
        args += ["--notes-file", str(notes_path)]
    try:
        print(command(*args))
    except subprocess.CalledProcessError:
        existing = existing_release(release_records(repo), tag)
        if (remote_tag(repo, tag) != sha or not existing
                or (receipt and receipt not in (existing.get("body") or "").splitlines())):
            raise


def main():
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    {"plan": plan, "tag": create_tag, "release": publish_release}[sys.argv[1]](repo, sha)


if __name__ == "__main__":
    main()
