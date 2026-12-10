"""Allow automatic backend rollback only to a source revision with gateway guards."""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


SHA = re.compile(r"[0-9a-f]{40}\Z")
SOURCE = "backend/notifications-functions/src/Notifications.Functions/Subscriptions/"


def source_at(revision: str, name: str) -> str:
    result = subprocess.run(["git", "show", f"{revision}:{SOURCE}{name}"],
                            capture_output=True, text=True, check=False)
    return result.stdout if result.returncode == 0 else ""


def authenticated_rollback(revision: str) -> bool:
    if not SHA.fullmatch(revision):
        raise ValueError("Invalid rollback revision")
    subscriptions = source_at(revision, "SubscriptionFunctions.cs")
    configuration = source_at(revision, "PublicWebPushConfigurationFunction.cs")
    return all((
        '[HttpTrigger(AuthorizationLevel.Function, "post", Route = "subscriptions")]' in subscriptions,
        '[HttpTrigger(AuthorizationLevel.Function, "delete", Route = "subscriptions")]' in subscriptions,
        "_gatewayIdentity.IsAuthorized(request)" in subscriptions,
        '[HttpTrigger(AuthorizationLevel.Function, "get", Route = "web-push/config")]' in configuration,
        "gatewayIdentity.IsAuthorized(request)" in configuration,
    ))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    safe = authenticated_rollback(args.revision)
    with args.output.open("a", encoding="utf-8") as stream:
        stream.write(f"authenticated_rollback={str(safe).lower()}\n")


if __name__ == "__main__":
    main()
