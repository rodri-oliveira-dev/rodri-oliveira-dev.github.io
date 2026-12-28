"""Resolve explicit, non-secret operational policy for a manual release."""

from __future__ import annotations

import os
import sys
from pathlib import Path


NAMES = (
    "WEB_PUSH_PUBLIC_ENABLED",
    "WEB_PUSH_REAL_PROCESSING_ENABLED",
    "WEB_PUSH_SENDER_ENABLED",
    "MANUAL_WEB_PUSH_TEST_ENABLED",
)
AUTHORIAL_APP = "WEB_PUSH_AUTHORIAL_APP_ENABLED"
BOOK_APP = "WEB_PUSH_BOOK_APP_ENABLED"


def resolve(values: dict[str, str]) -> dict[str, bool]:
    result = {}
    for name in NAMES:
        value = values.get(name, "")
        if value not in ("true", "false"):
            raise ValueError(f"{name} must be explicitly configured as true or false")
        result[name] = value == "true"
    if result["MANUAL_WEB_PUSH_TEST_ENABLED"]:
        raise ValueError("Manual Web Push testing requires the separate administrative workflow")
    authorial = values.get(AUTHORIAL_APP, "") or "false"
    if authorial not in ("true", "false"):
        raise ValueError(f"{AUTHORIAL_APP} must be true or false")
    if authorial == "true" and not result["WEB_PUSH_PUBLIC_ENABLED"]:
        raise ValueError("Authorial destinations require public Web Push")
    result[AUTHORIAL_APP] = authorial == "true"
    book = values.get(BOOK_APP, "") or "false"
    if book not in ("true", "false"):
        raise ValueError(f"{BOOK_APP} must be true or false")
    if book == "true" and not result["WEB_PUSH_PUBLIC_ENABLED"]:
        raise ValueError("Book editions require public Web Push")
    result[BOOK_APP] = book == "true"
    return result


def main(action: str = "resolve") -> None:
    config = resolve(os.environ)
    mode = os.environ.get("WEB_PUSH_MODE", "")
    if mode not in ("dry-run", "enqueue"):
        raise ValueError("Invalid Web Push mode")
    if mode == "enqueue" and not all((
        config["WEB_PUSH_PUBLIC_ENABLED"],
        config["WEB_PUSH_REAL_PROCESSING_ENABLED"],
        config["WEB_PUSH_SENDER_ENABLED"],
    )):
        raise ValueError("Enqueue requires public access and both processing kill switches")
    if action == "resolve":
        output = Path(os.environ["GITHUB_OUTPUT"])
        with output.open("a", encoding="utf-8") as stream:
            for name, value in config.items():
                stream.write(f"{name.lower()}={str(value).lower()}\n")
        summary = Path(os.environ["GITHUB_STEP_SUMMARY"])
        with summary.open("a", encoding="utf-8") as stream:
            stream.write("## Estado operacional solicitado\n\n")
            stream.write(f"- Web Push pós-release: `{mode}`\n")
            for name, value in config.items():
                stream.write(f"- `{name}`: `{str(value).lower()}`\n")
    elif action != "verify":
        raise ValueError("Expected resolve or verify")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "resolve")
