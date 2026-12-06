"""Validate runtime origins and resolve the published orchestration origin without defaults."""

from __future__ import annotations

import json
import os
import re
import argparse
from pathlib import Path

from site_domain import load_domain_config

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


def published_orchestration_origins(root: Path) -> list[str]:
    """Use the published canonical origin only for the CLI campaign link producer."""
    config = load_domain_config(
        root / ".github/site-domain.json", root / ".github/site-domain.schema.json"
    )
    origin = config["canonicalOrigin"]
    if origin not in TRANSITION_ORIGINS or not ORIGIN.fullmatch(origin):
        raise ValueError("Published canonical origin is not an approved Web Push origin")
    return [origin]


def write_orchestration_env(root: Path, github_env: Path) -> None:
    origins = published_orchestration_origins(root)
    with github_env.open("a", encoding="utf-8") as output:
        output.write(f"Notifications__AllowedOriginsJson={json.dumps(origins, separators=(',', ':'))}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--github-output", type=Path)
    destination.add_argument("--github-env", type=Path)
    parser.add_argument("--published-root", type=Path)
    arguments = parser.parse_args()
    if arguments.github_env is not None:
        if arguments.published_root is None:
            parser.error("--github-env requires --published-root")
        write_orchestration_env(arguments.published_root, arguments.github_env)
    else:
        if arguments.published_root is not None:
            parser.error("--published-root requires --github-env")
        origins = expected_origins()
        with arguments.github_output.open("a", encoding="utf-8") as output:
            output.write(f"site_public_origin={origins[0]}\n")
            output.write(f"site_additional_origins={json.dumps(origins[1:], separators=(',', ':'))}\n")
