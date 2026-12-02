#!/usr/bin/env python3
"""Drive only versioned, read-only public inventory through the ZAP proxy."""

import argparse
import json
import sys

from zap_dast import backend_allowed_origins, backend_inventory, backend_origin, frontend_inventory, frontend_origin, guarded_fetch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["frontend", "backend"])
    parser.add_argument("--site-role", choices=["canonical", "legacy", "destination"], default="canonical")
    parser.add_argument("--backend-second-role", choices=["none", "legacy", "destination"], default="none")
    args = parser.parse_args()
    origin = frontend_origin(args.site_role) if args.target == "frontend" else backend_origin()
    allowed_origins = backend_allowed_origins(args.backend_second_role) if args.target == "backend" else None
    inventory = frontend_inventory(origin) if args.target == "frontend" else backend_inventory(allowed_origins)
    records = []
    try:
        for request in inventory:
            records.append(guarded_fetch(request, origin, "http://dast-zap:8080", args.target, len(records), allowed_origins))
    except Exception:
        print(json.dumps({"records": records, "complete": False}))
        return 1
    print(json.dumps({"records": records, "complete": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
