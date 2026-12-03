#!/usr/bin/env python3
"""Authorize the exceptional IndexNow suppression for the legacy checkpoint."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from site_domain import load_domain_config

SHA = re.compile(r"[0-9a-f]{40}")
LEGACY = "https://rodri-oliveira-dev.github.io"
TARGET = "https://rodrioliveira.com"
MODES = {"submit", "skip-preparatory"}


def authorize(mode: str, revision: str, *, event: str, ref: str, head: str, config: dict) -> str:
    if mode not in MODES or not SHA.fullmatch(revision) or head != revision:
        raise ValueError("Invalid IndexNow release context")
    if mode == "skip-preparatory":
        if (event != "workflow_dispatch" or ref != "refs/heads/main"
                or config.get("canonicalOrigin") != LEGACY
                or config.get("legacyOrigin") != LEGACY
                or config.get("hostingOrigin") != LEGACY
                or config.get("migrationTargetOrigin") != TARGET):
            raise ValueError("IndexNow suppression is limited to the authorized legacy checkpoint")
    return mode


def main() -> None:
    mode = os.environ.get("INDEXNOW_MODE", "")
    revision = os.environ.get("RELEASE_SHA", "")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    authorize(mode, revision, event=os.environ.get("GITHUB_EVENT_NAME", ""),
              ref=os.environ.get("GITHUB_REF", ""), head=head,
              config=load_domain_config())
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as stream:
            stream.write(f"mode={mode}\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write(f"- **IndexNow:** `{mode}`; SHA `{revision}`.\n")
    print(f"IndexNow mode authorized: {mode}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"IndexNow authorization failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
