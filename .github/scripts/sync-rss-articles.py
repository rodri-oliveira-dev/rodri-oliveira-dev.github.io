#!/usr/bin/env python3
"""Collect both RSS sources; apply only validated changes to the newest main."""
from __future__ import annotations

import http.client
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from editorial_catalog import merge_articles
from editorial_html import count_articles

SOURCES = {
    "devto": "assets/data/devto-articles.json",
    "hashnode": "assets/data/hashnode-articles.json",
}
SHA = re.compile(r"[0-9a-f]{40}")
LANGUAGES = {"pt-BR", "en", "es-419", "und"}


def sibling(filename):
    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def modules():
    return {source: sibling(f"sync-{source}-articles.py") for source in SOURCES}


def identity(module):
    return lambda item: module.normalize_url(item["url"])


def validate_rows(rows, key, *, existing=False):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty or invalid article list")
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Article must be an object")
        for field in ("url", "title", "publishedAt"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"Invalid article {field}")
        url = key(row)
        if url != row["url"] or not url or url in seen:
            raise ValueError("Invalid, noncanonical or duplicate article URL")
        seen.add(url)
        if datetime.fromisoformat(row["publishedAt"].replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Article date lacks timezone")
        if row.get("language", "und") not in LANGUAGES:
            raise ValueError("Invalid article language")
        if "description" in row and not isinstance(row["description"], str):
            raise ValueError("Invalid article description")
        if "tags" in row and (not isinstance(row["tags"], list) or
                              not all(isinstance(tag, str) for tag in row["tags"])):
            raise ValueError("Invalid article tags")
        if not existing and set(row) - {"url", "title", "publishedAt", "language", "description", "tags"}:
            raise ValueError("Unexpected incoming article fields")
    return rows


def collect_sources(adapters):
    """Source failures are isolated; programming errors are not treated as feed outages."""
    result = {}
    for source, adapter in adapters.items():
        try:
            result[source] = {"status": "ok", "articles": adapter()}
        except (SystemExit, TimeoutError, OSError, ValueError, http.client.HTTPException) as exc:
            # Do not echo upstream-controlled XML, URLs or exception text in annotations.
            print(f"::warning::{source} unavailable or invalid ({type(exc).__name__}); prior catalog retained")
            result[source] = {"status": "failed", "articles": []}
    if all(item["status"] == "failed" for item in result.values()):
        raise RuntimeError("Both RSS sources failed; no catalog or PR will be written")
    return result


def fetch_source(source, module):
    key = identity(module)
    rss = validate_rows(module.parse_feed(module.fetch_feed()), key)
    if source == "devto":
        # Keep the existing paginated backfill and explicit API language metadata.
        # RSS-only entries remain und unless an existing or API entry proves language.
        api = merge_articles([], module.fetch_api(), key)
        validate_rows(api, key)
        rss = merge_articles(rss, api, key)
    return validate_rows(rss, key)


def rebase_catalog(base, current, incoming, key):
    """Apply only source changes relative to the fetched base, not a stale snapshot."""
    validate_rows(base, key, existing=True)
    validate_rows(current, key, existing=True)
    validate_rows(incoming, key)
    previous = {key(row): row for row in base}
    latest = {key(row): row for row in current}
    candidate = merge_articles(base, incoming, key)
    updates = []
    for row in candidate:
        url = key(row)
        old = previous.get(url)
        if row == old:
            continue
        live = latest.get(url)
        if live == row:
            continue
        if live != old:
            raise RuntimeError("Concurrent change to the same article; retry from current main")
        updates.append(row)
    if not updates:
        return current
    merged = merge_articles(current, updates, key)
    validate_rows(merged, key, existing=True)
    if not set(latest).issubset({key(row) for row in merged}):
        raise RuntimeError("Catalog history would be lost")
    return merged


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def at_revision(revision, path):
    return json.loads(git("show", f"{revision}:{path}"))


def report(result, changed):
    status = "degraded" if any(item["status"] == "failed" for item in result.values()) else "healthy"
    lines = [f"RSS batch: {status}", *(
        f"{source}: {result[source]['status']}; fetched={len(result[source]['articles'])}"
        for source in SOURCES
    ), f"Changed catalogs: {', '.join(changed) or 'none'}"]
    print("\n".join(lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            out.write("## RSS synchronization\n\n" + "\n".join(f"- {line}" for line in lines) + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f"status={status}\nchanged={'true' if changed else 'false'}\n")


def collect(path):
    adapters = modules()
    base = git("rev-parse", "HEAD")
    if not SHA.fullmatch(base):
        raise RuntimeError("Invalid base SHA")
    results = collect_sources({
        source: lambda source=source: fetch_source(source, adapters[source])
        for source in SOURCES
    })
    changed = []
    for source, catalog in SOURCES.items():
        item = results[source]
        if item["status"] == "ok":
            existing = at_revision(base, catalog)
            if rebase_catalog(existing, existing, item["articles"], identity(adapters[source])) != existing:
                changed.append(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "base": base, "sources": results}, ensure_ascii=False), encoding="utf-8")
    report(results, changed)


def validate_homepage(module, source, rows):
    language = "en" if source == "devto" else "es-419"
    page = (module.EN_INDEX if source == "devto" else module.ES_INDEX).read_text(encoding="utf-8")
    if page.count(module.START) != 1 or page.count(module.END) != 1:
        raise RuntimeError("Missing or duplicate article markers")
    start, end = page.index(module.START), page.index(module.END)
    block = page[start:end]
    expected = min(4, sum(item.get("language") == language for item in rows))
    if end <= start or count_articles(block) != expected or block.count('target="_blank"') != expected:
        raise RuntimeError("Rendered article count or external link mismatch")
    if module.FEED_URL not in page:
        raise RuntimeError("RSS autodiscovery missing")
    if source == "devto" and "Read my articles on Medium" in page:
        raise RuntimeError("Legacy Medium call-to-action detected")


def apply(path):
    batch = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(batch, dict) or set(batch) != {"version", "base", "sources"} or batch["version"] != 1:
        raise ValueError("Invalid RSS batch manifest")
    base, results = batch["base"], batch["sources"]
    if not isinstance(base, str) or not SHA.fullmatch(base) or not isinstance(results, dict) or set(results) != set(SOURCES):
        raise ValueError("Invalid batch provenance")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], check=True)
    adapters = modules()
    changed = {}
    healthy = 0
    for source, catalog in SOURCES.items():
        item = results[source]
        if not isinstance(item, dict) or set(item) != {"status", "articles"}:
            raise ValueError("Invalid source result")
        if item["status"] == "failed" and item["articles"] == []:
            continue
        if item["status"] != "ok":
            raise ValueError("Invalid source status")
        healthy += 1
        current = at_revision("HEAD", catalog)
        merged = rebase_catalog(at_revision(base, catalog), current, item["articles"], identity(adapters[source]))
        if merged != current:
            changed[source] = merged
    if not healthy:
        raise RuntimeError("No healthy RSS source")
    if changed:
        for source, rows in changed.items():
            adapters[source].write_catalog(rows)
        sibling("editorial-rebase.py").main("rss", tuple(changed))
        for source, rows in changed.items():
            validate_homepage(adapters[source], source, rows)
        allowed = {
            *(SOURCES[source] for source in changed),
            "index.html", "en/index.html", "es/index.html", "publicacoes/index.html",
            "en/publications/index.html", "es/publicaciones/index.html", "sitemap.xml", "sw.js",
        }
        actual = set(git("diff", "--name-only", "--no-renames").splitlines())
        if not actual.issubset(allowed):
            raise RuntimeError("RSS batch changed paths outside its editorial scope")
        # Other homepages may change only in deterministic SEO metadata.
        seo = r"<!-- SEO_STRUCTURED_DATA:START -->.*?<!-- SEO_STRUCTURED_DATA:END -->"
        protected = ["index.html"]
        if "devto" not in changed:
            protected.append("en/index.html")
        if "hashnode" not in changed:
            protected.append("es/index.html")
        for filename in protected:
            before = git("show", f"HEAD:{filename}")
            after = Path(filename).read_text(encoding="utf-8").strip()
            if re.sub(seo, "<SEO_BLOCK>", before, flags=re.S) != re.sub(seo, "<SEO_BLOCK>", after, flags=re.S):
                raise RuntimeError("RSS batch modified unrelated homepage content")
    report(results, changed)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"collect", "apply"}:
        raise SystemExit("Usage: sync-rss-articles.py collect|apply <manifest>")
    {"collect": collect, "apply": apply}[sys.argv[1]](Path(sys.argv[2]))
