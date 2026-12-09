"""Regenerate shared site files from the newest checked-out main and selected catalogs."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

CATALOG = {
    "newsletter": Path("assets/data/newsletter-articles.json"),
    "devto": Path("assets/data/devto-articles.json"),
    "hashnode": Path("assets/data/hashnode-articles.json"),
}
SHARED = ("index.html", "en/index.html", "es/index.html", "publicacoes/index.html",
          "en/publications/index.html", "es/publicaciones/index.html", "sitemap.xml", "newsletter/feed.xml", "sw.js")


def sibling(filename):
    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(source, rss_sources=(), *, seo_runner=None):
    selected = tuple(rss_sources) if source == "rss" else (source,)
    if not selected or len(set(selected)) != len(selected) or (
            source == "rss" and not set(selected).issubset({"devto", "hashnode"})):
        raise RuntimeError("Invalid editorial sources")
    catalogs = {}
    for name in selected:
        articles = json.loads(CATALOG[name].read_text(encoding="utf-8"))
        if not isinstance(articles, list) or not articles:
            raise RuntimeError(f"Invalid {name} catalog")
        catalogs[name] = articles
    subprocess.run(["git", "restore", "--source=HEAD", "--", *SHARED], check=True)
    if source == "newsletter":
        subprocess.run(["python3", ".github/scripts/render-newsletter.py"], check=True)
        subprocess.run(["python3", ".github/scripts/generate-newsletter-feed.py"], check=True)
    else:
        if "devto" in catalogs:
            sibling("sync-devto-articles.py").synchronize_homepage(
                [item for item in catalogs["devto"] if item.get("language") == "en"])
        if "hashnode" in catalogs:
            page = sibling("sync-hashnode-articles.py").render_homepage(
                [item for item in catalogs["hashnode"] if item.get("language") == "es-419"])
            Path("es/index.html").write_text(page, encoding="utf-8")
    subprocess.run(["python3", ".github/scripts/render-editorial-library.py"], check=True)
    if seo_runner is None:
        subprocess.run(["python3", ".github/scripts/sync-seo.py"], check=True)
    else:
        seo_runner()
    subprocess.run(["python3", ".github/scripts/pwa_revision.py", "--write"], check=True)
    subprocess.run(["python3", ".github/scripts/pwa_revision.py"], check=True)
    subprocess.run(["git", "diff", "--check"], check=True)


def verify_main():
    parent = subprocess.check_output(["git", "rev-parse", "HEAD^"], text=True).strip()
    remote = subprocess.check_output(
        ["git", "ls-remote", "origin", "refs/heads/main"], text=True
    ).split()[0]
    if parent != remote:
        raise RuntimeError("main advanced after rendering; do not publish a stale shared-page PR")


if __name__ == "__main__":
    verify_main() if sys.argv[1] == "verify-main" else main(sys.argv[1])
