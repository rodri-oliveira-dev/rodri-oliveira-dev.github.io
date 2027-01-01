"""Build and propose a verified snapshot on the dedicated book synchronization ref."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from book_catalog import ROUTES, RSS_ROUTE, SHA, SITE_ORIGIN, SNAPSHOT, load_snapshot, unique_object
from book_downloads import SNAPSHOT as DOWNLOADS, load_snapshot as load_downloads, validate as validate_downloads
from pwa_revision import worker_template


BRANCH = "editorial/sync-book"
REF = f"refs/heads/{BRANCH}"
TITLE = "content: sync Engenharia .NET book"
PAGES = {Path(route.strip("/")) / "index.html" for route in ROUTES.values()}
FEED = Path(RSS_ROUTE.lstrip("/"))
SITEMAP = Path("sitemap.xml")
FILES = PAGES | {SNAPSHOT, DOWNLOADS, FEED, SITEMAP, Path("sw.js")}


def command(*args):
    return subprocess.check_output(args).decode("utf-8").strip()


def git(*args):
    return command("git", *args)


def run_script(name, *args):
    subprocess.run([sys.executable, f".github/scripts/{name}.py", *args], check=True)


def changed_paths(*args):
    changed = git("diff", "--name-only", "-z", *args).split("\0")
    if not args:
        changed.extend(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return {Path(name) for name in changed if name}


def check_scope(paths):
    if not paths & {SNAPSHOT, DOWNLOADS} or paths - FILES:
        raise ValueError("The candidate changes files outside the book synchronization contract")
    if SNAPSHOT not in paths and FEED in paths:
        raise ValueError("A download counter candidate cannot change the book RSS feed")


def prepare(candidate):
    if git("status", "--porcelain"):
        raise ValueError("Book synchronization needs a clean checkout")
    snapshots = {path for path in (SNAPSHOT, DOWNLOADS) if (candidate / path).is_file()}
    if not snapshots:
        raise ValueError("The book candidate has no snapshot")
    if SNAPSHOT in snapshots:
        load_snapshot(candidate)
    if DOWNLOADS in snapshots:
        load_downloads(candidate)
    for path in snapshots:
        path.write_bytes((candidate / path).read_bytes())
    run_script("render-book")
    run_script("generate-book-feed")
    run_script("sync-seo")
    run_script("pwa_revision", "--write")
    run_script("render-book", "--check")
    run_script("generate-book-feed", "--check")
    run_script("pwa_revision")
    check_scope(changed_paths())
    git("diff", "--check")


def remote_ref(ref):
    fields = git("ls-remote", "--refs", "origin", ref).split()
    if not fields:
        return ""
    if len(fields) != 2 or not SHA.fullmatch(fields[0]) or fields[1] != ref:
        raise ValueError("Unexpected Git response while checking a synchronization ref")
    return fields[0]


def sitemap_without_book_days(sitemap):
    for route in ROUTES.values():
        locator = re.escape(f"<loc>{SITE_ORIGIN}{route}</loc>")
        sitemap = re.sub(rf"({locator}(?:(?!</url>)[\s\S])*?<lastmod>)\d{{4}}-\d{{2}}-\d{{2}}(</lastmod>)",
                         r"\1\2", sitemap)
    return sitemap


def equivalent_candidate(remote):
    if changed_paths("--cached", remote, "--", *sorted(path.as_posix() for path in FILES - {SITEMAP, DOWNLOADS})):
        return False
    if changed_paths("--cached", remote, "--", DOWNLOADS.as_posix()):
        relative = DOWNLOADS.as_posix()
        candidate = download_observation(f":{relative}")
        previous = download_observation(f"{remote}:{relative}")
        if candidate != previous:
            return False
    return sitemap_without_book_days(git("show", ":sitemap.xml")) == sitemap_without_book_days(
        git("show", f"{remote}:sitemap.xml"))


def download_observation(ref):
    try:
        blob = git("rev-parse", "--verify", "--quiet", ref)
    except subprocess.CalledProcessError:
        return None
    raw = git("cat-file", "blob", blob)
    snapshot = validate_downloads(json.loads(raw, object_pairs_hook=unique_object))
    del snapshot["observedAt"]
    return snapshot


def pull_request(repo):
    rows = json.loads(command("gh", "pr", "list", "--repo", repo, "--head", BRANCH,
                              "--state", "open", "--json", "number,url,body,baseRefName,isCrossRepository"))
    ours = [row for row in rows if not row["isCrossRepository"]]
    if len(ours) > 1 or (ours and ours[0]["baseRefName"] != "main"):
        raise ValueError("Unexpected open PR for the dedicated synchronization branch")
    return ours[0] if ours else None


def closed_candidate(repo, remote):
    rows = json.loads(command("gh", "pr", "list", "--repo", repo, "--head", BRANCH, "--base", "main",
                              "--state", "closed", "--limit", "100",
                              "--json", "url,headRefOid,isCrossRepository"))
    return next((row["url"] for row in rows if not row["isCrossRepository"] and row["headRefOid"] == remote), None)


def publish(repo, base, run_url):
    if not SHA.fullmatch(base) or git("rev-parse", "HEAD") != base:
        raise ValueError("Book candidate checkout differs from the collection revision")
    paths = changed_paths()
    check_scope(paths)
    if worker_template(git("show", f"{base}:sw.js")) != worker_template(Path("sw.js").read_text(encoding="utf-8").strip()):
        raise ValueError("Book synchronization changed Service Worker logic")
    git("add", "--", *sorted(path.as_posix() for path in paths))
    git("diff", "--cached", "--check")
    if remote_ref("refs/heads/main") != base:
        raise ValueError("main advanced after collection; prepare a new candidate")
    existing = pull_request(repo)
    remote = remote_ref(REF)
    same = False
    if remote:
        git("fetch", "--no-tags", "--depth=2", "origin", REF)
        if git("rev-parse", "FETCH_HEAD") != remote:
            raise ValueError("The book synchronization branch advanced during verification")
        parent = git("rev-list", "--parents", "-n", "1", remote).split()
        if len(parent) != 2 or git("show", "-s", "--format=%an <%ae>%n%s", remote) != (
                "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>\n" + TITLE):
            raise ValueError("The book synchronization branch contains changes outside automation")
        check_scope(changed_paths(parent[1], remote))
        same = parent[1] == base and equivalent_candidate(remote)
    elif existing:
        raise ValueError("Open book synchronization PR has no remote branch")

    if same:
        target = remote
        marker = f"<!-- book-sync:{target} -->"
        if existing and marker in existing["body"].splitlines():
            return existing["url"]
        if not existing:
            closed = closed_candidate(repo, remote)
            if closed:
                return closed
        provenance = git("show", "-s", "--format=%b", remote)
        prefix = f"Book-Sync-Run: https://github.com/{repo}/actions/runs/"
        if not re.fullmatch(re.escape(prefix) + r"[0-9]+", provenance):
            raise ValueError("The existing book synchronization commit lacks collection provenance")
        run_url = provenance.removeprefix("Book-Sync-Run: ")
    else:
        git("-c", "user.name=github-actions[bot]", "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-m", TITLE,
            "-m", f"Book-Sync-Run: {run_url}")
        target = git("rev-parse", "HEAD")
        marker = f"<!-- book-sync:{target} -->"
        run_script("editorial-rebase", "verify-main")
        git("push", f"--force-with-lease={REF}:{remote}", "origin", f"HEAD:{REF}")

    if remote_ref("refs/heads/main") != base:
        raise ValueError("main advanced before PR publication; prepare a new candidate")
    subject = "Atualiza o snapshot editorial de Engenharia .NET e seus derivados. refs #549 e #552."
    if DOWNLOADS in paths:
        metric = "Atualiza a contagem pública de downloads oficiais de Engenharia .NET. refs #593."
        subject = f"{subject}\n\n{metric}" if SNAPSHOT in paths else metric
    review = ("Revise a edição vigente, os eventos editoriais e os derivados"
              if SNAPSHOT in paths else "Revise a contagem e os derivados das três páginas")
    body = f"""{subject}

- Base aprovada da coleta: `{base}`.
- [Coleta, validações e origem dos dados]({run_url}).
- {review} antes de aprovar os checks do PR.
- A publicação segue o fluxo de release aprovado do portfólio.

{marker}
"""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "pr.md"
        path.write_text(body, encoding="utf-8")
        if existing:
            command("gh", "pr", "edit", str(existing["number"]), "--repo", repo, "--body-file", str(path))
            return existing["url"]
        return command("gh", "pr", "create", "--repo", repo, "--base", "main", "--head", BRANCH,
                       "--title", TITLE, "--body-file", str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="operation", required=True)
    subcommands.add_parser("prepare").add_argument("candidate", type=Path)
    subcommands.add_parser("publish")
    args = parser.parse_args()
    if args.operation == "prepare":
        prepare(args.candidate)
    else:
        repo = os.environ["GITHUB_REPOSITORY"]
        url = f"https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        print(publish(repo, os.environ["GITHUB_SHA"], url))


if __name__ == "__main__":
    main()
