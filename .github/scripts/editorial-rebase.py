"""Regenerate shared site files from the newest checked-out main and selected catalogs."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SHARED = ("index.html", "en/index.html", "es/index.html", "publicacoes/index.html",
          "sitemap.xml", "newsletter/feed.xml", "sw.js")


def main(source, *, seo_runner=None):
    if source != "newsletter":
        raise RuntimeError("Unsupported editorial source")
    articles = json.loads(Path("assets/data/newsletter-articles.json").read_text(encoding="utf-8"))
    if not isinstance(articles, list) or not articles:
        raise RuntimeError("Invalid newsletter catalog")
    subprocess.run(["git", "restore", "--source=HEAD", "--", *SHARED], check=True)
    subprocess.run([sys.executable, ".github/scripts/render-newsletter.py"], check=True)
    subprocess.run([sys.executable, ".github/scripts/generate-newsletter-feed.py"], check=True)
    subprocess.run([sys.executable, ".github/scripts/render-editorial-library.py"], check=True)
    if seo_runner is None:
        subprocess.run([sys.executable, ".github/scripts/sync-seo.py"], check=True)
    else:
        seo_runner()
    subprocess.run([sys.executable, ".github/scripts/pwa_revision.py", "--write"], check=True)
    subprocess.run([sys.executable, ".github/scripts/pwa_revision.py"], check=True)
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
