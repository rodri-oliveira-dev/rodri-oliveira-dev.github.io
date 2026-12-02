#!/usr/bin/env python3
"""Read the versioned public-domain contract without environment fallbacks."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / ".github/site-domain.json"
SCHEMA_PATH = ROOT / ".github/site-domain.schema.json"
ROLES = frozenset(
    {"canonicalOrigin", "legacyOrigin", "hostingOrigin", "migrationTargetOrigin"}
)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key in site-domain JSON")
        result[key] = value
    return result


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid site-domain JSON") from error
    if not isinstance(value, dict):
        raise ValueError("Site-domain JSON must be an object")
    return value


def _is_exact_origin(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(hostname)
        and hostname.isascii()
        and port is None
        and parsed.username is None
        and parsed.password is None
        and not parsed.path
        and not parsed.query
        and not parsed.fragment
        and value == "https://" + hostname
    )


def validate_domain_config(config: dict, schema: dict) -> dict[str, str]:
    """Validate the intentionally small schema subset used by this repository."""
    if set(config) != ROLES:
        raise ValueError("Site-domain roles are missing or unexpected")
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        raise ValueError("Invalid site-domain schema")
    if set(schema.get("required", [])) != ROLES:
        raise ValueError("Invalid site-domain schema")
    properties = schema.get("properties")
    if not isinstance(properties, dict) or set(properties) != ROLES:
        raise ValueError("Invalid site-domain schema")
    for role in ROLES:
        rule = properties[role]
        if (
            not isinstance(rule, dict)
            or rule.get("type") != "string"
            or not _is_exact_origin(rule.get("const"))
            or config[role] != rule["const"]
        ):
            raise ValueError("Invalid site-domain origin")
    return config


def load_domain_config(
    config_path: Path = CONFIG_PATH, schema_path: Path = SCHEMA_PATH
) -> dict[str, str]:
    return validate_domain_config(_read_json(config_path), _read_json(schema_path))


if __name__ == "__main__":
    try:
        load_domain_config()
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Site-domain configuration valid")
