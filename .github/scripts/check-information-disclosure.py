#!/usr/bin/env python3
"""Reject high-confidence disclosure patterns without printing matched values."""

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]

# Keep the pattern fragments separate so the scanner does not match its source.
RULES = (
    ("private-key", re.compile(r"-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:ghp_" + r"[A-Za-z0-9]{36}|github_pat_" + r"[A-Za-z0-9_]{50,})\b")),
    ("azure-account-key", re.compile(r"\bAccountKey=" + r"[A-Za-z0-9+/]{20,}={0,2}")),
    ("azure-sas", re.compile(r"[?&]sv=" + r"[^\s\"']{5,}&[^\s\"']*?\bsig=[^\s&\"']{12,}")),
)

INTERNAL_RULES = (
    ("cloud-resource", re.compile(
        r"\b(?:rg-portfolio-push[a-z0-9-]*|strotfstate[a-z0-9]*|"
        r"func-portpush[a-z0-9-]*|app-portfolio-push[a-z0-9-]*|"
        r"cos-portpush[a-z0-9-]*|stportpushdev[a-z0-9]*|"
        r"log-portfolio-push[a-z0-9-]*|kv-push-dev-[a-z0-9-]+)\b", re.I)),
    ("azure-scope", re.compile(r"/subscriptions/" + r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.I)),
    ("actual-cost", re.compile(r"\bActualCost\b[^\n]{0,100}(?:BRL|R\$)\s*\d", re.I)),
)

# Concrete edge identities belong in a private inventory, not public architecture documents.
# Executable contracts and operational instructions are reviewed separately.
DOCS_INTERNAL_RULES = (
    ("edge-operational-id", re.compile(
        r"\b(?:portfolio-web-push-(?:gateway-)?production|"
        r"app-portfolio-cloudflare-edge-state-prod|"
        r"(?:tfplans|tfstate)-cloudflare-edge|"
        r"cloudflare-edge-(?:route|state)-production|"
        r"edge-worker-production)\b", re.I)),
)

SKILLS_PREFIX = ".agents/skills/"
# Exempt only the upstream skill directories reviewed at import in docs/agent-skills.md.
IMPORTED_SKILL_PREFIXES = tuple(SKILLS_PREFIX + name + "/" for name in (
    "azure-cosmos-db",
    "azure-cost-management",
    "azure-functions",
    "azure-key-vault",
    "azure-monitor",
    "azure-queue-storage",
    "azure-verified-modules",
    "entra-app-registration",
    "terraform-style-guide",
    "terraform-test",
))
DOC_PREFIXES = ("docs/", "infra/terraform/", "backend/", ".github/", SKILLS_PREFIX)


def is_public_prose(path):
    return path.endswith(".md") and (
        path.startswith(DOC_PREFIXES) or path in {"README.md", "README.en.md", "README.es.md", "AGENTS.md"}
    )


def findings(path, content):
    if path.startswith(IMPORTED_SKILL_PREFIXES):
        return []
    patterns = RULES + (INTERNAL_RULES if is_public_prose(path) else ())
    if path.startswith("docs/") and path.endswith(".md"):
        patterns += DOCS_INTERNAL_RULES
    result = []
    for number, line in enumerate(content.splitlines(), 1):
        for name, pattern in patterns:
            if pattern.search(line):
                result.append((path, number, name))
    return result


def tracked_files():
    output = subprocess.check_output(["git", "ls-files", "--cached", "-z"], cwd=ROOT)
    return [name.decode("utf-8") for name in output.split(b"\0") if name]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    paths = args.paths or tracked_files()
    all_findings = []
    for path in paths:
        file = ROOT / path
        if not file.is_file() or file.is_symlink():
            continue
        try:
            content = file.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        all_findings.extend(findings(path.replace("\\", "/"), content))
    for path, number, rule in all_findings:
        print(f"{path}:{number}: information disclosure rule {rule}", file=sys.stderr)
    if all_findings:
        print(f"Information disclosure gate: {len(all_findings)} finding(s). Values suppressed.", file=sys.stderr)
        return 1
    print("Information disclosure gate: passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
