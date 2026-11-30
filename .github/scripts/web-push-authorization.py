"""Verify versioned operational GO evidence; issue closure alone is insufficient."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path


REPOSITORY = "rodri-oliveira-dev/rodri-oliveira-dev.github.io"
FILE = Path(__file__).resolve().parents[2] / "docs/privacy/web-push/operational-go.json"


def api(path: str) -> dict:
    return json.loads(subprocess.check_output(["gh", "api", path], text=True))


def verify() -> None:
    if os.environ.get("GITHUB_REPOSITORY") != REPOSITORY:
        raise RuntimeError("Operational GO is restricted to the portfolio repository")
    evidence = json.loads(FILE.read_text(encoding="utf-8"))
    if evidence.get("authorized") is not True or evidence.get("issue") != 167:
        raise RuntimeError("Persistent Web Push operational GO is absent")
    comment_id = evidence.get("go_comment_id")
    if not isinstance(comment_id, int) or comment_id <= 0:
        raise RuntimeError("Missing operational GO comment")
    refs = evidence.get("evidence")
    if not isinstance(refs, list) or len(refs) != 3:
        raise RuntimeError("Operational GO requires evidence for #155, #156 and #167")
    for number, ref in zip((155, 156, 167), refs):
        prefix = f"https://github.com/{REPOSITORY}/issues/{number}#issuecomment-"
        if not isinstance(ref, str) or not ref.startswith(prefix):
            raise RuntimeError(f"Missing evidence comment for #{number}")
        evidence_id = ref.removeprefix(prefix)
        if not evidence_id.isdecimal():
            raise RuntimeError("Invalid evidence comment identifier")
        if int(evidence_id) == comment_id:
            raise RuntimeError("Operational GO must cite separate evidence")
        recorded = api(f"repos/{REPOSITORY}/issues/comments/{evidence_id}")
        if (recorded.get("html_url") != ref
                or recorded.get("user", {}).get("login") != "rodri-oliveira-dev"
                or recorded.get("created_at") != recorded.get("updated_at")
                or not recorded.get("body")):
            raise RuntimeError(f"Evidence comment for #{number} is missing or edited")
    comment = api(f"repos/{REPOSITORY}/issues/comments/{comment_id}")
    if (comment.get("user", {}).get("login") != "rodri-oliveira-dev"
            or comment.get("created_at") != comment.get("updated_at")
            or f"/issues/167#issuecomment-{comment_id}" not in comment.get("html_url", "")
            or "PRE-LAUNCH-VALIDATIONS-CONFIRMED" not in comment.get("body", "")
            or not re.search(r"\bGO\b", comment.get("body", ""))):
        raise RuntimeError("Operational GO comment is missing, edited or incompatible")
    if any(ref not in comment["body"] for ref in refs):
        raise RuntimeError("Operational GO comment does not cite all evidence")
    for number in (155, 156, 167):
        issue = api(f"repos/{REPOSITORY}/issues/{number}")
        if issue.get("state") != "closed" or issue.get("state_reason") != "completed":
            raise RuntimeError(f"Issue #{number} is not completed")


if __name__ == "__main__":
    verify()
