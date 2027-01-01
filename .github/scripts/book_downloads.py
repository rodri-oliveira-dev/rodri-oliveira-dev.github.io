"""Collect public GitHub Releases counters for the verified book editions."""

import json
from pathlib import Path

from book_catalog import BOOK_ID, ROOT, asset_url, fields, matches, require, unique_object, valid_timestamp


SNAPSHOT = Path("assets/data/engenharia-dotnet-downloads.v1.json")
FORMATS = ("pdf", "epub")
COUNTERS = (*FORMATS, "total")
TAG = r"livro-[0-9a-f]{40}"
MAX_INTEGER = (1 << 53) - 1


def integer(value, minimum=0):
    return type(value) is int and minimum <= value <= MAX_INTEGER


def totals(editions):
    result = {fmt: sum(row[fmt]["count"] for row in editions.values()) for fmt in FORMATS}
    return {**result, "total": sum(result.values())}


def asset_positions(editions):
    positions = {}
    for tag, row in editions.items():
        for fmt, asset in row.items():
            require(asset["id"] not in positions, "duplicate book download asset ID")
            positions[asset["id"]] = (tag, fmt)
    return positions


def validate(snapshot):
    fields(snapshot, "schemaVersion observedAt pdf epub total editions")
    require(type(snapshot["schemaVersion"]) is int and snapshot["schemaVersion"] == 1,
            "book downloads schema")
    valid_timestamp(snapshot["observedAt"])
    editions = snapshot["editions"]
    require(isinstance(editions, dict), "book download editions")
    for tag, row in editions.items():
        require(matches(tag, TAG), "book download edition tag")
        fields(row, "pdf epub")
        for asset in row.values():
            fields(asset, "id count")
            require(integer(asset["id"], 1) and integer(asset["count"]), "book download count or ID")
    asset_positions(editions)
    expected = totals(editions)
    require(all(integer(snapshot[key]) and snapshot[key] == expected[key] for key in COUNTERS),
            "book download totals")
    return snapshot


def load_snapshot(root=ROOT):
    path = root / SNAPSHOT
    if not path.exists():
        return None
    require(path.stat().st_size <= 2 * 1024 * 1024, "book downloads size limit")
    return validate(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object))


def collect(previous, catalog, releases, observed_at):
    available = {row["tag"]: row["assets"] for row in catalog["editions"] if row["status"] == "available"}
    withdrawn = {row["tag"] for row in catalog["editions"] if row["status"] == "withdrawn"}
    previous_editions = previous["editions"] if previous else {}
    editions = {}
    for release in releases:
        tag = release["tag_name"]
        if not tag.startswith("livro-") or release["draft"] or release["prerelease"]:
            continue
        require(tag in available and tag not in editions, "unconfirmed or repeated book download edition")
        row = {}
        for fmt in FORMATS:
            expected = available[tag][fmt]
            name = f"{BOOK_ID}.{fmt}"
            items = [item for item in release["assets"] if item["name"] == name]
            require(len(items) == 1, "missing or ambiguous book download asset")
            item = items[0]
            require(item.get("state") == "uploaded" and type(item.get("size")) is int
                    and item["size"] == expected["sizeBytes"] and item.get("digest") == "sha256:" + expected["sha256"]
                    and item.get("browser_download_url") == asset_url(tag, name), "unconfirmed book download asset")
            asset_id, count = item.get("id"), item.get("download_count")
            require(integer(asset_id, 1) and integer(count), "invalid public book download count or ID")
            old = previous_editions.get(tag, {}).get(fmt)
            require(old is None or asset_id != old["id"] or count >= old["count"],
                    "book download count decreased for the same asset")
            row[fmt] = {"id": asset_id, "count": count}
        editions[tag] = row
    require(editions.keys() == available.keys() and previous_editions.keys() - editions.keys() <= withdrawn,
            "incomplete book download inventory")
    previous_positions = asset_positions(previous_editions)
    for asset_id, position in asset_positions(editions).items():
        require(previous_positions.get(asset_id, position) == position, "book download asset ID changed position")
    if not editions and previous is None:
        return None
    numbers = totals(editions)
    if previous and all(previous[key] == numbers[key] for key in COUNTERS):
        return previous
    valid_timestamp(observed_at)
    if previous:
        require(observed_at > previous["observedAt"], "book downloads observation did not advance")
    return validate({"schemaVersion": 1, "observedAt": observed_at, **numbers,
                     "editions": dict(sorted(editions.items()))})
