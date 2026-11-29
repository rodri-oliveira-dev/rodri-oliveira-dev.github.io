"""Verify deployed Easy Auth without emitting identifiers or configuration values."""

from __future__ import annotations

import argparse
import json
import os
import subprocess


def required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value or value == "disabled":
        raise ValueError(f"Missing required configuration: {name}")
    return value


def validate(document: dict, client_id: str, issuer: str, audience: str) -> None:
    properties = document.get("properties")
    if not isinstance(properties, dict):
        raise ValueError("Easy Auth properties are absent")
    aad = properties.get("identityProviders", {}).get("azureActiveDirectory", {})
    registration = aad.get("registration", {})
    validation = aad.get("validation", {})
    if (
        properties.get("platform", {}).get("enabled") is not True
        or properties.get("platform", {}).get("runtimeVersion") != "~1"
        or properties.get("globalValidation", {}).get("requireAuthentication") is not False
        or properties.get("globalValidation", {}).get("unauthenticatedClientAction") != "AllowAnonymous"
        or aad.get("enabled") is not True
        or registration.get("clientId") != client_id
        or registration.get("openIdIssuer") != issuer
        or validation.get("allowedAudiences") != [audience]
        or properties.get("login", {}).get("tokenStore", {}).get("enabled") is not False
    ):
        raise ValueError("Deployed Easy Auth does not match the approved contract")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resource-id", required=True)
    args = parser.parse_args()
    resource_id = args.resource_id.rstrip("/")
    if "/providers/Microsoft.Web/sites/" not in resource_id:
        raise SystemExit("Invalid Function App resource ID")
    try:
        completed = subprocess.run(
            ["az", "rest", "--method", "get", "--url",
             resource_id + "/config/authsettingsV2?api-version=2024-11-01", "--output", "json"],
            check=True, capture_output=True, text=True, timeout=60,
        )
        validate(
            json.loads(completed.stdout),
            required("EXPECTED_EASY_AUTH_CLIENT_ID"),
            required("EXPECTED_EASY_AUTH_ISSUER"),
            required("EXPECTED_EASY_AUTH_AUDIENCE"),
        )
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError, ValueError):
        raise SystemExit("Easy Auth verification failed; response and expected values withheld.") from None
    print("Easy Auth enabled with the approved anonymous-route and Entra validation contract; values withheld.")


if __name__ == "__main__":
    main()
