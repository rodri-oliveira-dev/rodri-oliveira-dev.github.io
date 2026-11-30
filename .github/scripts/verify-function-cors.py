"""Read back Flex config/web CORS after Terraform apply; emit no ARM body."""

from __future__ import annotations

import argparse
import json
import re
import subprocess

from web_push_origins import expected_origins


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resource-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[a-zA-Z0-9_.()-]+/providers/Microsoft.Web/sites/[a-z0-9-]+", args.resource_id):
        raise SystemExit("Invalid Function App resource ID")
    try:
        expected = expected_origins()
        completed = subprocess.run(
            ["az", "rest", "--method", "get", "--url", f"https://management.azure.com{args.resource_id}/config/web?api-version=2024-11-01", "--output", "json"],
            check=True, capture_output=True, text=True, timeout=30,
        )
        cors = json.loads(completed.stdout)["properties"]["cors"]
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise SystemExit("Could not verify persisted native CORS configuration; response withheld.") from None
    actual = cors.get("allowedOrigins")
    if (not isinstance(actual, list) or any(not isinstance(item, str) for item in actual)
            or len(actual) != len(set(actual)) or set(actual) != set(expected)
            or cors.get("supportCredentials") is not False):
        raise SystemExit("Native CORS differs from the approved origin list; response withheld.")
    print("Persisted native CORS matches terraform-dev origins without credentials.")


if __name__ == "__main__":
    main()
