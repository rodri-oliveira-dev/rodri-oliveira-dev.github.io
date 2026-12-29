#!/usr/bin/env python3
"""Select an ephemeral provider download cache for proven site-only PRs."""

import os
from pathlib import Path
import re
import subprocess


SHA = re.compile(r"[0-9a-f]{40}")
REGULAR_MODIFICATION = re.compile(rb":100644 100644 [0-9a-f]+ [0-9a-f]+ M")
STATIC_INPUTS = re.compile(
    r"(?:index\.html|(?:en|es)/index\.html"
    r"|(?:artigos|biblioteca-offline|case-studies|curriculo|en|es|livros|notificacoes|"
    r"privacidade-web-push|servicos)(?:/[a-z0-9-]+)*/index\.html"
    r"|assets/(?:css|js|images|fonts|data)/(?:[a-zA-Z0-9_.-]+/)*[a-zA-Z0-9_.-]+"
    r"\.(?:css|js|mjs|json|svg|webp|avif|png|jpe?g|woff2?)"
    r"|docs/specs/[A-Za-z0-9_.-]+\.md)"
)


def git(*args, root):
    return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.DEVNULL, timeout=30)


def scope(env, root=Path.cwd()):
    head = env.get("GITHUB_SHA", "")
    base = env.get("BASE_SHA", "")
    source = env.get("HEAD_SHA", "")
    if env.get("GITHUB_EVENT_NAME") != "pull_request" or env.get("GITHUB_RUN_ATTEMPT") != "1":
        return "full", "Event or attempt requires ordinary initialization", 0
    if not all(SHA.fullmatch(value) for value in (head, base, source)) or len({head, base, source}) != 3:
        return "full", "Invalid merge comparison", 0
    try:
        checkout = git("rev-parse", "HEAD", root=root).strip().decode("ascii")
        parents = git("show", "-s", "--format=%P", head, root=root).decode("ascii").split()
        if checkout != head or parents != [base, source] or git("status", "--porcelain", root=root):
            return "full", "Checkout is not the clean event merge", 0
        raw = git("diff", "--raw", "--no-ext-diff", "--no-renames", "-z", base, head, "--", root=root)
        fields = raw.split(b"\0")
        if not raw or fields[-1] or len(fields) % 2 != 1:
            return "full", "Missing or ambiguous changes", 0
        changes = list(zip(fields[0:-1:2], fields[1:-1:2]))
        for status, path in changes:
            filename = path.decode("utf-8")
            if not REGULAR_MODIFICATION.fullmatch(status) or not STATIC_INPUTS.fullmatch(filename):
                return "full", "Terraform, indirect or unclassified inputs may have changed", len(changes)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return "full", "Git comparison unavailable", 0
    return "isolated-cache", "Only reviewed existing site or maintenance files changed", len(changes)


def main():
    mode, reason, changes = scope(os.environ)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"mode={mode}\n")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(
            f"## Terraform initialization\n\nMode: {mode}\n\n{reason}. Changes examined: {changes}.\n\n"
            "Formatting, signed locks, validation and tests use their ordinary checks.\n"
        )
    print(f"{mode}: {reason}")


if __name__ == "__main__":
    main()
