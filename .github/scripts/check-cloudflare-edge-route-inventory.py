#!/usr/bin/env python3
"""Validate a private Cloudflare Route inventory without printing route details."""

import json
import sys
from pathlib import Path


def inventory_is_clear(payload: object) -> bool:
    if not isinstance(payload, dict) or payload.get("success") is not True:
        return False
    routes = payload.get("result")
    if not isinstance(routes, list):
        return False
    # Wildcard Routes can overlap /api/*. Require private reconciliation for any Route.
    return len(routes) == 0


def main() -> int:
    if len(sys.argv) != 2:
        return 1
    try:
        payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        clear = inventory_is_clear(payload)
    except (OSError, UnicodeError, ValueError):
        clear = False
    if not clear:
        print("Route inventory requires private review; raw response withheld.", file=sys.stderr)
        return 1
    print("Cloudflare zone Route inventory is empty; no pattern or identifier was published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
