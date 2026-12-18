"""Read the analytics CSP contract for generated pages."""

import json
from pathlib import Path

POLICY = json.loads((Path(__file__).resolve().parents[1] / "security-edge-policy.json").read_text(encoding="utf-8"))


def meta_csp(group="institutional"):
    policy = POLICY["htmlClasses"][group]["enforcementCsp"].replace("; frame-ancestors 'none'", "")
    return f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
