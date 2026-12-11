#!/usr/bin/env python3
"""Accept only a resource-free Cloudflare Edge baseline JSON plan stream."""

import json
import sys
from pathlib import Path


EXPECTED_OUTPUTS = {"route_pattern", "route_active_in_configuration"}


def baseline_is_safe(messages: list[dict], exit_status: int) -> bool:
    if exit_status not in (0, 2):
        return False

    versions = [message for message in messages if message.get("type") == "version"]
    if len(versions) != 1 or not str(versions[0].get("ui", "")).startswith("1."):
        return False

    if any(
        message.get("type") in {"planned_change", "resource_drift", "planned_action_invocation"}
        or message.get("@level") == "error"
        for message in messages
    ):
        return False

    summaries = [message for message in messages if message.get("type") == "change_summary"]
    if len(summaries) != 1:
        return False
    changes = summaries[0].get("changes", {})
    if changes != {
        "add": 0,
        "change": 0,
        "import": 0,
        "remove": 0,
        "action_invocation": 0,
        "action_fail": 0,
        "operation": "plan",
    }:
        return False

    output_messages = [message for message in messages if message.get("type") == "outputs"]
    if len(output_messages) != 1:
        return False
    outputs = output_messages[0].get("outputs")
    if not isinstance(outputs, dict) or set(outputs) != EXPECTED_OUTPUTS:
        return False
    actions = [output.get("action") for output in outputs.values() if isinstance(output, dict)]
    if len(actions) != len(EXPECTED_OUTPUTS) or not set(actions) <= {"create", "noop"}:
        return False
    return ("create" in actions) == (exit_status == 2)


def main() -> int:
    if len(sys.argv) != 3:
        return 1
    try:
        exit_status = int(sys.argv[2])
        with Path(sys.argv[1]).open(encoding="utf-8") as stream:
            messages = [json.loads(line) for line in stream if line.strip()]
        safe = bool(messages) and all(isinstance(message, dict) for message in messages)
        safe = safe and baseline_is_safe(messages, exit_status)
    except (OSError, UnicodeError, ValueError, TypeError):
        safe = False
    if not safe:
        print("Baseline plan did not meet the resource-free gate.", file=sys.stderr)
        return 1
    print("Baseline plan contains zero managed-resource changes and only expected outputs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
