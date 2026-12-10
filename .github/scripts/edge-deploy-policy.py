"""Fail-closed authorization for a manual, environment-protected Worker deployment."""

import json
import os
import re
import sys
from pathlib import Path

POLICY = Path(__file__).resolve().parents[2] / "edge/cloudflare-worker/deployment-policy.json"
REPOSITORY = "rodri-oliveira-dev/rodri-oliveira-dev.github.io"
APPROVAL = re.compile(
    r"https://github\.com/rodri-oliveira-dev/rodri-oliveira-dev\.github\.io/"
    r"issues/\d+#issuecomment-\d+\Z"
)


def validate(policy, environ):
    target = environ.get("EDGE_TARGET", "")
    sha = environ.get("EDGE_EXPECTED_SHA", "")
    if environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        raise ValueError("Worker publication requires an explicit manual dispatch")
    if (environ.get("GITHUB_REPOSITORY") != REPOSITORY or
            environ.get("GITHUB_REF") != "refs/heads/main" or
            environ.get("GITHUB_REF_PROTECTED") != "true"):
        raise ValueError("Worker publication requires the protected main branch")
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or sha != environ.get("GITHUB_SHA"):
        raise ValueError("Expected SHA must equal the current protected main revision")
    if target not in {"dev", "staging", "production"}:
        raise ValueError("Unknown Worker environment")
    if policy.get("enabled") is not True or policy.get("environments", {}).get(target) is not True:
        raise ValueError("Worker publication is disabled by the versioned policy")
    if not isinstance(policy.get("approval_reference"), str) or not APPROVAL.fullmatch(policy["approval_reference"]):
        raise ValueError("A versioned human approval reference is required")
    return target


def main():
    try:
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        target = validate(policy, os.environ)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Worker publication denied: {exc}", file=sys.stderr)
        return 1
    print(f"Worker publication policy passed for {target}; GitHub Environment review is still required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
