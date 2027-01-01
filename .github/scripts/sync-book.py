"""Prepare a verified book snapshot candidate without writing the published tree."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from book_catalog import (
    BOOK_ID, DIGEST, ID, MAX_ASSET_BYTES, REPOSITORY, ROADMAP_PATH, ROOT, SHA, SLUG, asset_url, blob_url,
    event_id, load_snapshot, matches, serialized, sort_events, unique_object, upgrade_snapshot, valid_day, validate_snapshot,
)
import book_downloads
from book_release_notes import extract_notes, render_notes


API = f"https://api.github.com/repos/{REPOSITORY}"
RAW = f"https://raw.githubusercontent.com/{REPOSITORY}"
SOURCE_HOSTS = {"api.github.com", "raw.githubusercontent.com"}
DOWNLOAD_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
EMBARGOED = {"draft", "prerelease"}
MAX_JSON = 8 * 1024 * 1024
MAX_MARKDOWN = 512 * 1024
CENTRAL_AREA = re.compile(rf"^\d+\. \[([^\]]+)\]\(({SLUG})/indice\.md\)")
CENTRAL_CHAPTER = re.compile(rf"^- \[({ID}) — ([^\]]+)\]\(({SLUG}/c[0-9]+-{SLUG}\.md)\)$")
AREA_CHAPTER = re.compile(rf"^- \*\*({ID}) · [^*\n]+:\*\*\s*\[([^\]]+)\]\((c[0-9]+-{SLUG}\.md)\)", re.M)
ROADMAP_HEADING = re.compile(r"^### ([1-9][0-9]?)\. (.+)$", re.M)
ROADMAP_CHAPTER = re.compile(rf"\[({ID})\]\(([^\s)]+)\)")
METADATA_DAY = {
    "publication": re.compile(r"^> \*\*Data de publicação:\*\* (\S+)\s*$", re.M),
    "revision": re.compile(r"^> \*\*Última revisão:\*\* (\S+)\s*$", re.M),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def safe_remote(url, hosts):
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.hostname in hosts and parsed.port in (None, 443)
            and parsed.username is None and parsed.password is None and not parsed.fragment)


def fetch(url, limit, hosts=SOURCE_HOSTS):
    opener = build_opener(NoRedirect())
    current = url
    for _ in range(4):
        if not safe_remote(current, hosts):
            raise ValueError("Book source redirected outside its HTTPS allowlist")
        for attempt in range(2):
            try:
                request = Request(current, headers={"User-Agent": "engenharia-dotnet-portfolio-sync"})
                with opener.open(request, timeout=12) as response:
                    length = response.headers.get("Content-Length")
                    if length and int(length) > limit:
                        raise ValueError("Book source exceeds the allowed size")
                    body = response.read(limit + 1)
                    if len(body) > limit or (length and len(body) != int(length)):
                        raise ValueError("Book source body exceeds its declared or allowed size")
                    return body
            except HTTPError as error:
                if hosts == DOWNLOAD_HOSTS and error.code in {301, 302, 303, 307, 308}:
                    current = error.headers.get("Location", "")
                    break
                if attempt or error.code not in {429, 502, 503, 504}:
                    raise ValueError(f"Book source returned HTTP {error.code}") from None
            except (URLError, TimeoutError):
                if attempt:
                    raise ValueError("Book source unavailable") from None
            time.sleep(1)
        else:
            raise ValueError("Book source retry limit exceeded")
    raise ValueError("Book asset redirect limit exceeded")


class GitHubSource:
    def json(self, endpoint):
        return json.loads(fetch(API + endpoint, MAX_JSON), object_pairs_hook=unique_object)

    def head(self):
        result = self.json("/git/ref/heads/main")["object"]
        if result["type"] != "commit" or not matches(result["sha"], SHA):
            raise ValueError("Invalid book main revision")
        return result["sha"]

    def tree(self, commit):
        metadata = self.json(f"/git/commits/{commit}")
        tree = metadata["tree"]["sha"]
        if not matches(tree, SHA) or metadata.get("sha") != commit:
            raise ValueError("Invalid book commit or tree")
        result = self.json(f"/git/trees/{tree}?recursive=1")
        if result.get("truncated") is not False:
            raise ValueError("Incomplete book tree")
        return {item["path"]: item["sha"] for item in result["tree"]
                if item["type"] == "blob" and item["mode"] in {"100644", "100755"} and matches(item["sha"], SHA)}

    def markdown(self, commit, path):
        return fetch(f"{RAW}/{commit}/{path}", MAX_MARKDOWN).decode("utf-8")

    def ancestor(self, older, newer):
        return older == newer or self.json(f"/compare/{older}...{newer}")["status"] == "ahead"

    def tags(self):
        page_size = 100
        seen = set()
        for page in range(1, 101):
            releases = self.json(f"/releases?per_page={page_size}&page={page}")
            if not isinstance(releases, list) or len(releases) > page_size:
                raise ValueError("Invalid book release list")
            for release in releases:
                if (not isinstance(release, dict) or not isinstance(release.get("tag_name"), str)
                        or any(type(release.get(flag)) is not bool for flag in EMBARGOED)
                        or release["tag_name"] in seen):
                    raise ValueError("Invalid or repeated release in the book inventory")
                seen.add(release["tag_name"])
                if release["tag_name"].startswith("livro-") and not any(release[flag] for flag in EMBARGOED):
                    yield release
            if len(releases) < page_size:
                return
        raise ValueError("Book release inventory exceeds its page limit")

    def tag_commit(self, tag):
        pointer = self.json(f"/git/ref/tags/{tag}")["object"]
        for _ in range(4):
            if not matches(pointer["sha"], SHA):
                break
            if pointer["type"] == "commit":
                return pointer["sha"]
            if pointer["type"] != "tag":
                break
            pointer = self.json(f'/git/tags/{pointer["sha"]}')["object"]
        raise ValueError("Unresolved book release tag")

    def verify(self, edition, official):
        with tempfile.TemporaryDirectory(prefix="book-edition-") as directory:
            root = Path(directory)
            for name, item in official.items():
                body = fetch(item["browser_download_url"], item["size"], DOWNLOAD_HOSTS)
                if len(body) != item["size"] or (item.get("digest") and
                        "sha256:" + hashlib.sha256(body).hexdigest() != item["digest"]):
                    raise ValueError("Book release asset bytes disagree with public metadata")
                (root / name).write_bytes(body)
            hashes = (root / "SHA256SUMS").read_text(encoding="ascii").splitlines()
            expected = {f'{item["sha256"]}  {item["name"]}' for item in edition["assets"].values()}
            if set(hashes) != expected or len(hashes) != len(expected):
                raise ValueError("Book SHA256SUMS differs from public digests")
            for asset in edition["assets"].values():
                path = root / asset["name"]
                result = subprocess.run([
                    "gh", "attestation", "verify", str(path), "--repo", REPOSITORY,
                    "--signer-workflow", f"{REPOSITORY}/.github/workflows/publicar-livro.yml",
                    "--source-ref", "refs/heads/main", "--source-digest", edition["sourceCommit"],
                    "--deny-self-hosted-runners", "--bundle", f"{path}.sigstore.json", "--format", "json",
                ], capture_output=True, timeout=45, check=False)
                if result.returncode:
                    raise ValueError("Book edition attestation verification failed")


def catalog_entries(source, head, tree):
    central_path = "docs/indice.md"
    required = {central_path, ROADMAP_PATH, "LICENSE-CODE"}
    if not required <= tree.keys():
        raise ValueError("Missing required book source path")
    central = source.markdown(head, central_path)
    expected = {}
    area_index = []
    for line in central.splitlines():
        if match := CENTRAL_CHAPTER.match(line):
            cid, title, relative_path = match.groups()
            if cid in expected:
                raise ValueError("Duplicate chapter in central book index")
            expected[cid] = (title, f"docs/{relative_path}")
        if match := CENTRAL_AREA.match(line):
            area_index.append(match.groups())
    if not expected or not area_index or len(expected) > 500 or len(area_index) > 40:
        raise ValueError("Missing or excessive book catalog entries")
    areas, chapters = [], {}
    for title, key in area_index:
        path = f"docs/{key}/indice.md"
        if path not in tree:
            raise ValueError("Missing area index at pinned source commit")
        entries = AREA_CHAPTER.findall(source.markdown(head, path))
        chapter_ids = []
        for cid, chapter_title, filename in entries:
            chapter_path = f"docs/{key}/{filename}"
            title_from_area = " ".join(chapter_title.split())
            if cid in chapters or expected.get(cid) != (title_from_area, chapter_path) or chapter_path not in tree:
                raise ValueError("Book area index disagrees with the central index or pinned source")
            chapter_ids.append(cid)
            chapters[cid] = {"id": cid, "areaId": key, "title": title_from_area, "path": chapter_path}
        areas.append({"id": key, "title": title, "path": path, "chapterIds": chapter_ids})
    if set(expected) != set(chapters):
        raise ValueError("Incomplete book area coverage")
    return areas, chapters


def study_paths(markdown, chapters):
    _, section, sequence = markdown.partition("## Sequência de leitura\n")
    if not section:
        raise ValueError("Missing reading sequence in the book roadmap")
    sequence = sequence.split("\n## ", 1)[0]
    headings = list(ROADMAP_HEADING.finditer(sequence))
    if not headings:
        raise ValueError("Missing numbered study paths in the book roadmap")
    paths = []
    for index, heading in enumerate(headings):
        number, title = heading.groups()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(sequence)
        chapter_ids = {}
        for cid, relative in ROADMAP_CHAPTER.findall(sequence[heading.end():end]):
            if chapters.get(cid, {}).get("path") != f"docs/{relative}":
                raise ValueError("Study path chapter disagrees with the public catalog")
            chapter_ids[cid] = None
        if not chapter_ids:
            raise ValueError("A published study path has no chapter references")
        paths.append({"id": f"roadmap-{number}", "title": title, "chapterIds": list(chapter_ids)})
    return paths


def evidence_day(markdown, kind):
    fields = METADATA_DAY[kind].findall(markdown.partition("\n## ")[0][:8192])
    if len(fields) > 1:
        raise ValueError("Conflicting book editorial dates")
    day = fields[0] if fields else None
    valid_day(day)
    return day


def chapter_content(markdown):
    header, separator, body = markdown.partition("\n## ")
    for field in METADATA_DAY.values():
        header = field.sub("", header)
    return header.strip() + separator + body


def event(kind, subject, commit, path, day=None, timestamp=None):
    return dict(eventId=event_id(kind, subject, commit), kind=kind, subjectId=subject,
                sourceCommit=commit, sourcePath=path, occurredOn=day, occurredAt=timestamp)


def edition_from_release(source, release, head):
    tag = release["tag_name"]
    if (not matches(tag, r"livro-[0-9a-f]{40}") or release.get("draft") is not False
            or release.get("prerelease") is not False or source.tag_commit(tag) != tag[6:]
            or not source.ancestor(tag[6:], head)):
        raise ValueError("Invalid book release provenance")
    official = {item["name"]: item for item in release["assets"]}
    expected = {"SHA256SUMS", *(f"{BOOK_ID}.{fmt}{suffix}" for fmt in ("pdf", "epub")
                               for suffix in ("", ".sigstore.json"))}
    if len(official) != len(release["assets"]) or set(official) != expected:
        raise ValueError("Incomplete or ambiguous book release assets")
    for name, item in official.items():
        if (item.get("state") != "uploaded" or item.get("browser_download_url") != asset_url(tag, name)
                or type(item.get("size")) is not int or not 0 < item["size"] <= MAX_ASSET_BYTES):
            raise ValueError("Invalid official book asset metadata")
        if ".sigstore.json" in name and item["size"] > 256 * 1024 or name == "SHA256SUMS" and item["size"] > 4096:
            raise ValueError("Excessive book release verification metadata")
    assets = {}
    for ext in ("pdf", "epub"):
        name = f"{BOOK_ID}.{ext}"
        item = official[name]
        digest = item.get("digest") or ""
        if not digest.startswith("sha256:") or not matches(digest[7:], DIGEST):
            raise ValueError("Official PDF and EPUB require public SHA-256 digests")
        assets[ext] = dict(name=name, sizeBytes=item["size"], sha256=digest[7:])
    return dict(tag=tag, sourceCommit=tag[6:], publishedAt=release["published_at"], status="available", assets=assets), official


def reconcile_chapters(snapshot, source, head, tree, events, withdrawals):
    before_sha = snapshot["catalog"]["sourceCommit"]
    before = {chapter["id"]: chapter for chapter in snapshot["chapters"]}
    areas, upstream = catalog_entries(source, head, tree)
    missing = {cid for cid, chapter in before.items() if chapter["status"] == "published" and cid not in upstream}
    if missing != withdrawals:
        raise ValueError("Chapter disappearance requires an explicit matching withdrawal")
    before_tree = tree if before_sha == head else source.tree(before_sha)
    chapters = []
    for cid in sorted(before.keys() | upstream.keys()):
        old, current = before.get(cid), upstream.get(cid)
        if current is None:
            if cid in missing:
                events.append(event("chapter-withdrawn", cid, head, "docs/indice.md"))
                old = {**old, "status": "withdrawn"}
            chapters.append(old)
            continue
        if old and old["status"] != "published":
            raise ValueError("A withdrawn chapter ID reappeared and requires editorial review")
        if old and all(old[key] == value for key, value in current.items()) and before_tree.get(old["path"]) == tree[current["path"]]:
            chapters.append(old)
            continue
        path = current["path"]
        markdown = source.markdown(head, path)
        if not markdown.startswith(f"# {cid} — "):
            raise ValueError("Chapter document does not declare its indexed ID")
        published = old["publishedOn"] if old else evidence_day(markdown, "publication")
        revised = old["revisedOn"] if old else None
        if old is None:
            events.append(event("chapter-published", cid, head, path, published))
        else:
            previous_markdown = source.markdown(before_sha, old["path"])
            recorded = evidence_day(markdown, "revision")
            previous = evidence_day(previous_markdown, "revision")
            if recorded and recorded > max(previous or "", revised or ""):
                revised = recorded
                events.append(event("chapter-revised", cid, head, path, recorded))
            elif chapter_content(markdown) != chapter_content(previous_markdown) or any(
                    old[key] != value for key, value in current.items()):
                events.append(event("chapter-revised", cid, head, path))
        chapters.append({**current, "revisionCommit": head, "status": "published", "publishedOn": published,
                         "revisedOn": revised, "withdrawnOn": None})
    paths = study_paths(source.markdown(head, ROADMAP_PATH), upstream)
    if (areas != snapshot["catalog"]["areas"] or chapters != snapshot["chapters"]
            or paths != snapshot["catalog"].get("studyPaths")):
        snapshot["catalog"] = {"sourceCommit": head, "indexPath": "docs/indice.md", "areas": areas,
                               "studyPaths": paths}
        snapshot["licenses"]["code"] = blob_url(head, "LICENSE-CODE")
    snapshot["chapters"] = chapters


def reconcile_editions(snapshot, source, head, events, withdrawals, releases):
    before = {edition["tag"]: edition for edition in snapshot["editions"]}
    found = {}
    inventories = {}
    verified = set()
    for release in releases:
        edition, official = edition_from_release(source, release, head)
        tag = edition["tag"]
        old = before.get(tag)
        if tag in found or (old and any(old[field] != value for field, value in edition.items())):
            raise ValueError("Previously verified edition changed or is duplicated")
        notes = extract_notes(release.get("body"))
        old_notes = old["notesMarkdown"] if old else None
        # Preserve the approved source when whitespace or Markdown spelling renders identically.
        if old_notes and notes and old_notes != notes and render_notes(old_notes) == render_notes(notes):
            notes = old_notes
        if old is None or notes != old_notes:
            source.verify(edition, official)
            verified.add(tag)
        edition["notesMarkdown"] = notes
        found[tag] = edition
        inventories[tag] = official
    missing = {tag for tag, edition in before.items() if edition["status"] == "available" and tag not in found}
    if missing != withdrawals:
        raise ValueError("Edition disappearance requires an explicit matching withdrawal")
    for tag in missing:
        old = before[tag]
        before[tag] = {**old, "status": "withdrawn"}
        events.append(event("edition-withdrawn", tag, old["sourceCommit"], f"releases/tag/{tag}"))
    for tag, edition in found.items():
        timestamp = edition["publishedAt"]
        events.append(event("edition-published", tag, edition["sourceCommit"], f"releases/tag/{tag}", timestamp[:10], timestamp))
    ordered = sorted((before | found).values(), key=lambda item: (item["publishedAt"], item["tag"]), reverse=True)
    reference = snapshot["referenceEditionTag"]
    candidate = next((edition for edition in ordered if edition["tag"] not in before), None)
    if candidate and (reference is None or candidate["publishedAt"] > before[reference]["publishedAt"]):
        reference = candidate["tag"]
    elif reference in missing:
        reference = None
    snapshot["editions"] = ordered
    snapshot["referenceEditionTag"] = reference
    if reference in found and reference not in verified:
        return found[reference], inventories[reference]
    return None


def reconcile(previous, source, chapter_withdrawals=frozenset(), edition_withdrawals=frozenset(), *,
              releases=None, reverify_unchanged_reference=True):
    baseline = upgrade_snapshot(previous)
    snapshot = deepcopy(baseline)
    head = source.head()
    if not matches(head, SHA) or not source.ancestor(snapshot["catalog"]["sourceCommit"], head):
        raise ValueError("Book main history changed relative to the approved snapshot")
    events = list(snapshot["events"])
    reconcile_chapters(snapshot, source, head, source.tree(head), events, chapter_withdrawals)
    reference = reconcile_editions(snapshot, source, head, events, edition_withdrawals,
                                   source.tags() if releases is None else releases)
    snapshot["events"] = sort_events({item["eventId"]: item for item in events}.values())
    # Downloading the book to attest it changes the very counters being observed.
    if reference and (reverify_unchanged_reference or snapshot != baseline):
        source.verify(*reference)
    return validate_snapshot(snapshot), head


def write_candidate(output, snapshot):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        candidate = Path(directory) / output.name
        candidate.write_bytes(serialized(snapshot))
        os.replace(candidate, output)


def prepare(previous, source, output, chapter_withdrawals=frozenset(), edition_withdrawals=frozenset(), *,
            downloads_output=None, previous_downloads=None, observed_at=None):
    if output.exists() or (downloads_output and (downloads_output == output or downloads_output.exists())):
        raise ValueError("Candidate output already exists or conflicts. Use an empty candidate directory")
    releases = list(source.tags()) if downloads_output else None
    snapshot, head = reconcile(previous, source, chapter_withdrawals, edition_withdrawals, releases=releases,
                               reverify_unchanged_reference=downloads_output is None)
    editorial_changed = snapshot != upgrade_snapshot(previous)
    if editorial_changed:
        write_candidate(output, snapshot)
    if downloads_output:
        try:
            observed_at = observed_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            downloads = book_downloads.collect(previous_downloads, snapshot, releases, observed_at)
        except (ValueError, KeyError, TypeError):
            print("Book downloads observation rejected. The approved download snapshot was preserved.")
        else:
            if downloads != previous_downloads:
                write_candidate(downloads_output, downloads)
                return f"Candidate prepared from {head}"
    return f"Candidate prepared from {head}" if editorial_changed else f"No editorial changes at {head}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--downloads-output", type=Path)
    parser.add_argument("--withdraw-chapter", action="append", default=[])
    parser.add_argument("--withdraw-edition", action="append", default=[])
    args = parser.parse_args()
    output = args.output.resolve()
    downloads_output = args.downloads_output.resolve() if args.downloads_output else None
    if output.is_relative_to(ROOT) or (downloads_output and downloads_output.is_relative_to(ROOT)):
        parser.error("Candidate output must be outside the checkout")
    try:
        print(prepare(load_snapshot(), GitHubSource(), output, set(args.withdraw_chapter), set(args.withdraw_edition),
                      downloads_output=downloads_output,
                      previous_downloads=book_downloads.load_snapshot() if downloads_output else None))
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        message = str(error) if type(error) is ValueError else "unexpected source or verification failure"
        raise SystemExit(f"Book synchronization stopped. The approved snapshot was preserved. {message}") from None


if __name__ == "__main__":
    main()
