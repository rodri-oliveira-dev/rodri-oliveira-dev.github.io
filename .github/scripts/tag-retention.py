"""Conservative retention for legacy per-merge tags; never delete published releases."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

LIMIT = 60
LEGACY_END = (1, 8, 0)  # First fully protected release series; never prune newer tags.
SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def version(name):
    match = SEMVER.fullmatch(name)
    return tuple(map(int, match.groups())) if match else None


def run(*args, env=None):
    return subprocess.check_output(args, text=True, env=env).strip()


def api(endpoint, *args):
    suffix = f"/{endpoint}" if endpoint else ""
    return run("gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}{suffix}", *args)


def release_tags():
    # GitHub lists draft releases only for callers with push access.
    # Both jobs use a job-scoped Contents write GITHUB_TOKEN, without ruleset bypass.
    # Refuse to plan or apply if the API cannot confirm push access.
    if api("", "--jq", ".permissions.push == true") != "true":
        raise RuntimeError("Cannot establish draft release visibility: push access required")
    return set(api("releases?per_page=100", "--paginate", "--jq", ".[].tag_name").splitlines())


def choose(tags, releases, pinned, protected_commits, limit=LIMIT):
    """tags maps name to exact ref SHA, peeled commit and main ancestry."""
    protected, eligible = {}, []
    versions = [name for name in tags if version(name) is not None]
    newest = max(versions, key=version) if versions else None
    for name, ref in sorted(tags.items()):
        reasons = []
        v = version(name)
        if name in releases:
            reasons.append("release")
        if name in pinned:
            reasons.append("explicit pin")
        if v is None or v >= LEGACY_END or name == newest:
            reasons.append("non-legacy/version floor")
        if not ref["reachable"] or ref["commit"] in protected_commits:
            reasons.append("unmerged or deployment/main commit")
        if reasons:
            protected[name] = reasons
        else:
            eligible.append(name)
    if len(protected) > limit:
        raise RuntimeError(f"{len(protected)} protected tags exceed limit {limit}; no deletion permitted")
    eligible.sort(key=version, reverse=True)
    keep = eligible[:limit - len(protected)]
    delete = sorted(set(eligible) - set(keep), key=version)
    return {"protected": protected, "retained_legacy": keep, "delete": delete}


def remote_tags():
    result = {}
    for line in run("git", "ls-remote", "--refs", "--tags", "origin").splitlines():
        oid, ref = line.split("\t")
        if not ref.startswith("refs/tags/") or ref[10:] in result:
            raise RuntimeError("Unexpected remote tag inventory")
        result[ref[10:]] = oid
    return result


def inventory():
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise RuntimeError("Retention must run on main")
    main = run("git", "rev-parse", "HEAD")
    if main != os.environ["GITHUB_SHA"] or api("git/ref/heads/main", "--jq", ".object.sha") != main:
        raise RuntimeError("main advanced; rerun retention")
    remote = remote_tags()
    local = {}
    for line in run("git", "for-each-ref", "--format=%(objectname) %(refname)", "refs/tags").splitlines():
        oid, ref = line.split(" ", 1)
        local[ref[10:]] = oid
    if local != remote:
        raise RuntimeError("Incomplete or stale local tag inventory")
    # Check push access before selecting any candidates; API errors abort the run.
    # Only tags that already exist remotely are relevant; do not expose names of
    # unpublished drafts for tags that do not yet exist in a public artifact.
    releases = release_tags() & remote.keys()
    # Protect recent deployment revisions regardless of status/environment.
    deployments = set(api("deployments?per_page=100", "--jq", ".[].sha").splitlines())
    pins = set(os.environ.get("TAG_RETENTION_PROTECTED_TAGS", "").split())
    if pins - remote.keys():
        raise RuntimeError("Configured protected tags do not exist")
    tags = {}
    for name, oid in sorted(remote.items()):
        ref = f"refs/tags/{name}"
        try:
            commit = run("git", "rev-parse", "--verify", f"{ref}^{{commit}}")
        except subprocess.CalledProcessError:
            commit = None
        reachable = False
        if commit:
            code = subprocess.run(["git", "merge-base", "--is-ancestor", commit, main], check=False).returncode
            if code not in (0, 1):
                raise RuntimeError("Cannot verify tag ancestry")
            reachable = code == 0
        tags[name] = {"oid": oid, "commit": commit, "reachable": reachable}
    selection = choose(tags, releases, pins, deployments | {main})
    return {"repository": os.environ["GITHUB_REPOSITORY"], "main": main,
            "limit": LIMIT, "tags": tags, "releases": sorted(releases),
            "pins": sorted(pins), "deployment_commits": sorted(deployments), **selection}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def report(plan):
    lines = ["## Tag retention", f"- Tags: {len(plan['tags'])}",
             f"- Protected: {len(plan['protected'])}",
             f"- Delete candidates: {len(plan['delete'])}",
             f"- Expected remaining: {len(plan['tags']) - len(plan['delete'])}",
             "", "### Candidates (oldest first)"]
    lines += [f"- `{name}`" for name in plan["delete"]] or ["- None"]
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")


def make_plan(directory):
    plan = inventory()
    directory.mkdir(parents=True, exist_ok=True)
    if plan["delete"]:
        bundle = directory / "tags.bundle"
        refs = [f"refs/tags/{name}" for name in plan["delete"]]
        run("git", "bundle", "create", str(bundle), *refs)
        run("git", "bundle", "verify", str(bundle))
        verify_bundle(bundle, plan)
        (directory / "bundle.sha256").write_text(digest(bundle) + "\n", encoding="utf-8")
    (directory / "plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report(plan)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        out.write(f"count={len(plan['delete'])}\n")


def verify_bundle(bundle, plan):
    expected = {f"refs/tags/{name}": plan["tags"][name]["oid"] for name in plan["delete"]}
    actual = {}
    for line in run("git", "bundle", "list-heads", str(bundle)).splitlines():
        oid, ref = line.split(" ", 1)
        actual[ref] = oid
    if actual != expected:
        raise RuntimeError("Bundle does not contain exact candidate refs")


def apply(directory):
    saved = json.loads((directory / "plan.json").read_text(encoding="utf-8"))
    current = inventory()
    if current != saved:
        raise RuntimeError("Inventory changed since backup; start a new run")
    if not current["delete"]:
        return
    bundle = directory / "tags.bundle"
    if digest(bundle) != (directory / "bundle.sha256").read_text(encoding="utf-8").strip():
        raise RuntimeError("Backup digest mismatch")
    run("git", "bundle", "verify", str(bundle))
    verify_bundle(bundle, current)
    token = os.environ.get("RETENTION_TOKEN")
    if not token:
        raise RuntimeError("Dedicated retention credential is missing")
    # Use a temporary credential helper only for the atomic, SHA-leased deletion.
    env = {**os.environ, "GH_TOKEN": token, "GIT_TERMINAL_PROMPT": "0"}
    refs = [f"refs/tags/{name}" for name in current["delete"]]
    leases = [f"--force-with-lease={ref}:{current['tags'][ref[10:]]['oid']}" for ref in refs]
    run("git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
        "push", "--atomic", *leases, "origin", *[f":{ref}" for ref in refs], env=env)
    expected = {name: item["oid"] for name, item in current["tags"].items()
                if name not in current["delete"]}
    if remote_tags() != expected:
        raise RuntimeError("Post-delete inventory differs from expected; inspect backup and remote")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
        out.write(f"## Applied retention\nDeleted {len(refs)} tags; {len(expected)} remain.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["plan", "apply"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    (make_plan if args.mode == "plan" else apply)(args.directory)
