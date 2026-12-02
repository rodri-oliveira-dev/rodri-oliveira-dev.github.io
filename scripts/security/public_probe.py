#!/usr/bin/env python3
"""Drive only versioned, read-only public inventory through the ZAP proxy."""

import argparse
import json
import sys

from zap_dast import FRONTEND_ORIGIN, backend_inventory, backend_origin, frontend_inventory, guarded_fetch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["frontend", "backend"])
    args = parser.parse_args()
    origin = FRONTEND_ORIGIN if args.target == "frontend" else backend_origin()
    inventory = frontend_inventory() if args.target == "frontend" else backend_inventory()
    records = []
    try:
        for request in inventory:
            records.append(guarded_fetch(request, origin, "http://dast-zap:8080", args.target, len(records)))
    except Exception:
        print(json.dumps({"records": records, "complete": False}))
        return 1
    print(json.dumps({"records": records, "complete": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
