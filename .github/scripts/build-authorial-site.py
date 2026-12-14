#!/usr/bin/env python3
"""Build or verify committed static artifacts from authorial Markdown."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
SCRIPTS = Path(".github/scripts")


def run(name: str, *arguments: str) -> None:
    subprocess.run([sys.executable, "-B", str(SCRIPTS / name), *arguments], cwd=ROOT, check=True)


def build(check: bool) -> None:
    run("editorial_content.py")
    run("render-authorial-articles.py", *(("--check",) if check else ()))
    run("generate-authorial-feeds.py", *(("--check",) if check else ()))
    if not check:
        run("sync-seo.py")
    run("sync-agent-readiness.py", *(("--check",) if check else ()))
    run("pwa_revision.py", *(("--write",) if not check else ()))
    run("validate-authorial-seo.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    build(parser.parse_args().check)
