"""Validate the public origins supplied by terraform-dev without defaults."""

from __future__ import annotations

import json
import os
import re
import argparse
from pathlib import Path

ORIGIN = re.compile(r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\Z")
TRANSITION_ORIGINS = frozenset({"https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"})


def expected_origins() -> list[str]:
    primary = os.environ.get("SITE_PUBLIC_ORIGIN", "")
    additional_json = os.environ.get("SITE_ADDITIONAL_ORIGINS", "")
    try:
        additional = json.loads(additional_json)
    except json.JSONDecodeError as error:
        raise ValueError("SITE_ADDITIONAL_ORIGINS must be a JSON array") from error
    if not isinstance(additional, list) or any(not isinstance(item, str) for item in additional):
        raise ValueError("SITE_ADDITIONAL_ORIGINS must be a JSON string array")
    values = [primary, *additional]
    if any(not ORIGIN.fullmatch(value.lower()) or value.lower() not in TRANSITION_ORIGINS for value in values):
        raise ValueError("Public origins must be exact reviewed transition origins")
    return list(dict.fromkeys([primary.lower(), *sorted(value.lower() for value in additional)]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--github-output", required=True)
    arguments = parser.parse_args()
    origins = expected_origins()
    with Path(arguments.github_output).open("a", encoding="utf-8") as output:
        output.write(f"site_public_origin={origins[0]}\n")
        output.write(f"site_additional_origins={json.dumps(origins[1:], separators=(',', ':'))}\n")
