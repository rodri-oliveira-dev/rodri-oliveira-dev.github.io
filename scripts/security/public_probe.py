#!/usr/bin/env python3
"""Drive only versioned, read-only public inventory through the ZAP proxy."""

import argparse
import json
import sys
import urllib.parse

from zap_dast import backend_allowed_origins, backend_inventory, backend_gateway, operational_error_code, sanitized_diagnostic, frontend_inventory, frontend_origin, guarded_fetch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["frontend", "backend"])
    parser.add_argument("--site-role", choices=["canonical", "legacy", "destination"], default="canonical")
    parser.add_argument("--backend-second-role", choices=["none", "legacy", "destination"], default="none")
    args = parser.parse_args()
    origin = frontend_origin(args.site_role) if args.target == "frontend" else backend_gateway()
    allowed_origins = backend_allowed_origins(args.backend_second_role) if args.target == "backend" else None
    inventory = frontend_inventory(origin) if args.target == "frontend" else backend_inventory(allowed_origins)
    records = []
    try:
        for request in inventory:
            destination = (urllib.parse.urlsplit(request["url"]).scheme + "://" + urllib.parse.urlsplit(request["url"]).netloc
                           if args.target == "backend" else origin)
            records.append(guarded_fetch(request, destination, "http://dast-zap:8080", args.target, len(records), allowed_origins))
    except Exception as error:
        detail = getattr(error, "detail", None)
        if detail is None and isinstance(error, OSError):
            detail = "PROBE_TRANSPORT"
        metrics = getattr(error, "metrics", None) or {}
        print(json.dumps({"records": records, "complete": False, "reason": operational_error_code(error),
                          **sanitized_diagnostic(detail, {**metrics, "requestIndex": len(records)})}))
        return 1
    print(json.dumps({"records": records, "complete": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
