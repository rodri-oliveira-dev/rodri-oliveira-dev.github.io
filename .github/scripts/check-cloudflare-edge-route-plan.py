#!/usr/bin/env python3
"""Fail closed unless a private Terraform plan creates only the approved Route."""

import json
import re
import sys
from pathlib import Path


ROUTE_ADDRESS = "cloudflare_workers_route.web_push_api[0]"
ROUTE_PATTERN = "https://rodrioliveira.com/api/*"
ROUTE_SCRIPT = "portfolio-web-push-gateway-production"
OUTPUT_NAMES = {"route_pattern", "route_active_in_configuration"}


def route_plan_is_safe(plan: object, zone_id: str) -> bool:
    if not re.fullmatch(r"[0-9a-f]{32}", zone_id) or not isinstance(plan, dict):
        return False
    if plan.get("complete") is not True or plan.get("errored") is not False or plan.get("applyable") is not True:
        return False
    changes = plan.get("resource_changes")
    if not isinstance(changes, list) or len(changes) != 1:
        return False
    resource = changes[0]
    if not isinstance(resource, dict) or resource.get("address") != ROUTE_ADDRESS:
        return False
    if resource.get("mode") != "managed" or resource.get("type") != "cloudflare_workers_route":
        return False
    if resource.get("previous_address") is not None:
        return False
    change = resource.get("change")
    if not isinstance(change, dict) or change.get("actions") != ["create"] or change.get("importing") is not None:
        return False
    after = change.get("after")
    if not isinstance(after, dict) or after.get("pattern") != ROUTE_PATTERN:
        return False
    if after.get("script") != ROUTE_SCRIPT or after.get("zone_id") != zone_id:
        return False
    if plan.get("resource_drift") not in (None, []):
        return False
    outputs = plan.get("output_changes")
    if not isinstance(outputs, dict) or set(outputs) != OUTPUT_NAMES:
        return False
    for output in outputs.values():
        if not isinstance(output, dict) or output.get("actions") not in (["create"], ["no-op"]):
            return False
    return True


def main() -> int:
    if len(sys.argv) != 3:
        return 1
    try:
        plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        safe = route_plan_is_safe(plan, sys.argv[2])
    except (OSError, UnicodeError, ValueError):
        safe = False
    if not safe:
        print("Cloudflare Route plan rejected; private plan details withheld.", file=sys.stderr)
        return 1
    print("Cloudflare Route plan contains only the expected single create action.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
