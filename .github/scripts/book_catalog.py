"""Shared public routes and snapshot for the Engenharia .NET book."""

import json
import re
from datetime import date, datetime
from pathlib import Path

from book_release_notes import render_notes


ROOT = Path(__file__).resolve().parents[2]
SITE_ORIGIN = "https://rodrioliveira.com"
REPOSITORY = "rodri-oliveira-dev/engenharia-dotnet"
UPSTREAM = f"https://github.com/{REPOSITORY}"
SNAPSHOT = Path("assets/data/engenharia-dotnet.v2.json")
LEGACY_SNAPSHOT = SNAPSHOT.with_name("engenharia-dotnet.v1.json")
COVER = "/assets/books/engenharia-dotnet-cover.webp"
SOCIAL_IMAGE = "/assets/books/engenharia-dotnet-social.png"
ROUTES = {
    "pt-BR": "/livros/engenharia-dotnet/",
    "en": "/en/books/engenharia-dotnet/",
    "es-419": "/es/libros/engenharia-dotnet/",
}
HOMES = {"pt-BR": "/", "en": "/en/", "es-419": "/es/"}
HREFLANG = {"pt-BR": "pt-BR", "en": "en", "es-419": "es"}
RSS_ROUTE = ROUTES["pt-BR"] + "feed.xml"
ROADMAP_PATH = "docs/roadmap-de-estudos.md"
BOOK_ID = "engenharia-dotnet"
TITLE = "Engenharia .NET: Da linguagem à arquitetura de software"
AUTHOR = {"name": "Rodrigo de Oliveira", "id": SITE_ORIGIN + "/#person"}
EDITORIAL_LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/deed.pt"
BOOK_ENTITY_ID = SITE_ORIGIN + "/case-studies/engenharia-dotnet/#book"
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
ID = r"C[0-9]{2,5}"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
KINDS = {"chapter-published", "chapter-revised", "chapter-withdrawn", "edition-published", "edition-withdrawn"}
EVENT_LABELS = {
    "chapter-published": ("Capítulo publicado", "Chapter published", "Capítulo publicado"),
    "chapter-revised": ("Capítulo revisado", "Chapter revised", "Capítulo revisado"),
    "chapter-withdrawn": ("Capítulo retirado", "Chapter withdrawn", "Capítulo retirado"),
    "edition-published": ("Edição oficial", "Official edition", "Edición oficial"),
    "edition-withdrawn": ("Edição retirada", "Edition withdrawn", "Edición retirada"),
}
MAX_ASSET_BYTES = 25 * 1024 * 1024


def load_snapshot(root=ROOT):
    path = root / SNAPSHOT
    if not path.exists():
        path = root / LEGACY_SNAPSHOT
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Book snapshot exceeds its size limit")
    return upgrade_snapshot(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object))


def blob_url(commit, path):
    return f"{UPSTREAM}/blob/{commit}/{path}"


def asset_url(tag, name):
    return f"{UPSTREAM}/releases/download/{tag}/{name}"


def release_url(tag):
    return f"{UPSTREAM}/releases/tag/{tag}"


def book_entity():
    return {
        "@type": "Book", "@id": BOOK_ENTITY_ID, "name": TITLE, "url": SITE_ORIGIN + ROUTES["pt-BR"],
        "author": {"@id": AUTHOR["id"]}, "inLanguage": "pt-BR", "bookFormat": "https://schema.org/EBook",
        "license": EDITORIAL_LICENSE, "isAccessibleForFree": True,
    }


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in book data")
        result[key] = value
    return result


def serialized(snapshot):
    return (json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def require(condition, label):
    if not condition:
        raise ValueError(f"Invalid book snapshot: {label}")


def fields(value, names):
    require(isinstance(value, dict) and set(value) == set(names.split()), "unexpected or missing fields")


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def safe_title(value):
    return (isinstance(value, str) and 0 < len(value) <= 200 and value == value.strip()
            and value.isprintable() and not any(character in value for character in "<>"))


def valid_day(value):
    if value is not None:
        require(matches(value, r"\d{4}-\d{2}-\d{2}"), "editorial date")
        require(date.fromisoformat(value).isoformat() == value, "editorial date")


def valid_timestamp(value):
    require(matches(value, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"), "UTC timestamp")
    datetime.fromisoformat(value)


def event_id(kind, subject, commit):
    suffix = "" if kind.startswith("edition-") else f"-{commit}"
    return f"{BOOK_ID}-{kind}-{subject.lower()}{suffix}"


def sort_events(events):
    return sorted(events, key=lambda item: (item["occurredOn"] or "", item["eventId"]), reverse=True)


def upgrade_snapshot(snapshot):
    snapshot = validate_snapshot(snapshot)
    if snapshot["schemaVersion"] == 1:
        return {**snapshot, "schemaVersion": 2,
                "editions": [{**edition, "notesMarkdown": None} for edition in snapshot["editions"]]}
    return snapshot


def validate_snapshot(snapshot):
    fields(snapshot, "schemaVersion bookId bookLanguage title author licenses catalog chapters editions referenceEditionTag events")
    version = snapshot["schemaVersion"]
    require(type(version) is int and version in (1, 2), "schema version")
    require((snapshot["bookId"], snapshot["title"], snapshot["bookLanguage"], snapshot["author"]) ==
            (BOOK_ID, TITLE, "pt-BR", AUTHOR), "book identity")
    catalog = snapshot["catalog"]
    fields(catalog, "sourceCommit indexPath areas" + (" studyPaths" if "studyPaths" in catalog else ""))
    require(matches(catalog["sourceCommit"], SHA) and catalog["indexPath"] == "docs/indice.md", "catalog provenance")
    require(snapshot["licenses"] == {"editorial": EDITORIAL_LICENSE,
                                     "code": blob_url(catalog["sourceCommit"], "LICENSE-CODE")}, "licensing URLs")
    require(isinstance(catalog["areas"], list) and 0 < len(catalog["areas"]) <= 40, "areas")
    area_ids = set()
    area_chapters = {}
    for area in catalog["areas"]:
        fields(area, "id title path chapterIds")
        key = area["id"]
        require(matches(key, SLUG) and len(key) <= 80 and key not in area_ids, "area ID")
        area_ids.add(key)
        require(safe_title(area["title"]) and area["path"] == f"docs/{key}/indice.md", "area path/title")
        require(isinstance(area["chapterIds"], list) and area["chapterIds"], "area chapter list")
        for chapter_id in area["chapterIds"]:
            require(matches(chapter_id, ID) and chapter_id not in area_chapters, "duplicate or invalid chapter ID")
            area_chapters[chapter_id] = key
    require(isinstance(snapshot["chapters"], list) and 0 < len(snapshot["chapters"]) <= 500, "chapters")
    seen_chapters = {}
    active = {}
    paths = set()
    for chapter in snapshot["chapters"]:
        fields(chapter, "id areaId title path revisionCommit status publishedOn revisedOn withdrawnOn")
        cid, area, path = (chapter[key] for key in ("id", "areaId", "path"))
        require(matches(cid, ID) and cid not in seen_chapters and matches(area, SLUG), "chapter identity")
        require(matches(path, rf"docs/{re.escape(area)}/{cid.lower()}-{SLUG}\.md") and path not in paths, "chapter path")
        paths.add(path)
        require(safe_title(chapter["title"]) and matches(chapter["revisionCommit"], SHA), "chapter title/provenance")
        dates = [chapter[key] for key in ("publishedOn", "revisedOn", "withdrawnOn")]
        for day in dates:
            valid_day(day)
        known_dates = [day for day in dates if day is not None]
        require(known_dates == sorted(known_dates), "chapter date order")
        require(chapter["status"] in ("published", "withdrawn"), "chapter status")
        if chapter["status"] == "published":
            require(chapter["withdrawnOn"] is None, "active chapter with withdrawal date")
            active[cid] = area
        seen_chapters[cid] = chapter
    require(active == area_chapters, "chapter and area indexes disagree")
    require(list(seen_chapters) == sorted(seen_chapters), "chapter order")
    study_paths = catalog.get("studyPaths", [])
    require(isinstance(study_paths, list) and len(study_paths) <= 40, "study paths")
    path_ids = set()
    for path in study_paths:
        fields(path, "id title chapterIds")
        require(matches(path["id"], r"roadmap-[1-9][0-9]?") and path["id"] not in path_ids
                and safe_title(path["title"]), "study path identity")
        path_ids.add(path["id"])
        ids = path["chapterIds"]
        require(isinstance(ids, list) and ids and len(ids) <= len(active)
                and all(matches(cid, ID) and cid in active for cid in ids)
                and len(ids) == len(set(ids)), "study path chapter references")

    require(isinstance(snapshot["editions"], list) and len(snapshot["editions"]) <= 100, "editions")
    editions = {}
    for edition in snapshot["editions"]:
        fields(edition, "tag sourceCommit publishedAt status assets" + (" notesMarkdown" if version == 2 else ""))
        tag, sha = edition["tag"], edition["sourceCommit"]
        require(matches(sha, SHA) and tag == f"livro-{sha}" and tag not in editions, "edition identity")
        require(edition["status"] in ("available", "withdrawn"), "edition status")
        valid_timestamp(edition["publishedAt"])
        fields(edition["assets"], "pdf epub")
        for fmt, asset in edition["assets"].items():
            fields(asset, "name sizeBytes sha256")
            require(asset["name"] == f"{BOOK_ID}.{fmt}" and matches(asset["sha256"], DIGEST)
                    and type(asset["sizeBytes"]) is int and 0 < asset["sizeBytes"] <= MAX_ASSET_BYTES, "edition asset")
        if version == 2 and edition["notesMarkdown"] is not None:
            render_notes(edition["notesMarkdown"])
        editions[tag] = edition
    require(list(editions.values()) == sorted(editions.values(), key=lambda edition: (edition["publishedAt"], edition["tag"]), reverse=True), "edition order")
    reference = snapshot["referenceEditionTag"]
    require(reference is None or (isinstance(reference, str) and editions.get(reference, {}).get("status") == "available"), "edition reference")

    events = snapshot["events"]
    require(isinstance(events, list) and len(events) <= 2000, "editorial events")
    event_ids = set()
    for event in events:
        fields(event, "eventId kind subjectId sourceCommit sourcePath occurredOn occurredAt")
        kind, subject, commit = (event[key] for key in ("kind", "subjectId", "sourceCommit"))
        require(isinstance(kind, str) and kind in KINDS and isinstance(subject, str) and matches(commit, SHA), "event identity")
        require(event["eventId"] == event_id(kind, subject, commit) and event["eventId"] not in event_ids, "event ID")
        event_ids.add(event["eventId"])
        valid_day(event["occurredOn"])
        if event["occurredAt"] is not None:
            valid_timestamp(event["occurredAt"])
            require(event["occurredAt"][:10] == event["occurredOn"], "event date/time disagree")
        if kind.startswith("edition-"):
            require(subject in editions and event["sourcePath"] == f"releases/tag/{subject}"
                    and commit == editions[subject]["sourceCommit"], "edition event source")
            if kind == "edition-published":
                require(event["occurredAt"] == editions[subject]["publishedAt"], "edition publication date")
        else:
            require(subject in seen_chapters and (event["sourcePath"] == catalog["indexPath"]
                    or matches(event["sourcePath"], rf"docs/{SLUG}/{subject.lower()}-{SLUG}\.md")), "chapter event source")
    require(events == sort_events(events), "event order")
    return snapshot
