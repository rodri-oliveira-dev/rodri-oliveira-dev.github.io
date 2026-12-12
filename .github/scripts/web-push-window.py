#!/usr/bin/env python3
"""Operate the bounded administrative window without logging app-setting values."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys

APP = "func-portpush-dev-1350159615"
GROUP = "rg-portfolio-push-workload-dev"
ENABLED = "Notifications__ManualTestEnabled"
CLOSES = "Notifications__ManualTestWindowClosesAtUtc"
QUEUE = "AzureWebJobs.ProcessWebPushCampaign.Disabled"
REGISTER = "AzureWebJobs.RegisterSubscription.Disabled"
REVOKE = "AzureWebJobs.RevokeSubscription.Disabled"
PUBLIC = "Notifications__PublicLaunchEnabled"
EPOCH = "1970-01-01T00:00:00Z"
OLD_NAMES = ("AzureWebJobs.register-subscription.Disabled", "AzureWebJobs.revoke-subscription.Disabled")


def az(*args: str) -> str:
    result = subprocess.run(
        ["az", "functionapp", "config", "appsettings", *args, "--name", APP, "--resource-group", GROUP],
        capture_output=True, text=True, check=False,
    )
    if result.returncode:
        raise RuntimeError("Azure app-setting operation failed; inspect restricted Azure diagnostics privately.")
    return result.stdout


def settings() -> dict[str, str]:
    values = json.loads(az("list", "--output", "json"))
    if not isinstance(values, list) or not all(isinstance(item, dict) and "name" in item for item in values):
        raise RuntimeError("Azure returned an invalid app-setting inventory.")
    result = {item["name"]: item.get("value", "") for item in values}
    if any(name in result for name in OLD_NAMES):
        raise RuntimeError("Obsolete Linux-incompatible Function settings remain; complete the approved name migration first.")
    if not all(name in result for name in (ENABLED, CLOSES, QUEUE, REGISTER, REVOKE, PUBLIC)):
        raise RuntimeError("Required app settings are missing; complete the approved backend migration first.")
    if not all(isinstance(result[name], str) for name in (ENABLED, CLOSES, QUEUE, REGISTER, REVOKE, PUBLIC)):
        raise RuntimeError("Required app-setting values are invalid.")
    return result


def closes_at(values: dict[str, str]) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(values[CLOSES].replace("Z", "+00:00"))
        if parsed.utcoffset() != dt.timedelta(0):
            raise ValueError("Expiry must be UTC")
        return parsed
    except ValueError as error:
        raise RuntimeError("Administrative window expiry is invalid.") from error


def is_open(values: dict[str, str], now: dt.datetime) -> bool:
    return values[ENABLED].lower() == "true" and now < closes_at(values) <= now + dt.timedelta(hours=1)


def update(changes: dict[str, str]) -> None:
    az("set", "--settings", *(f"{name}={value}" for name, value in changes.items()), "--output", "none")


def operate(action: str, confirmation: str = "", minutes: int = 15) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    current = settings()
    expected_closed_queue = "false" if current[PUBLIC].lower() == "true" else "true"
    if action == "status":
        if is_open(current, now):
            if current[QUEUE].lower() != "false":
                raise RuntimeError("Window is enabled but processing is disabled; close and reconcile before testing.")
            return "open"
        if current[ENABLED].lower() != "false" or current[CLOSES] != EPOCH or current[QUEUE].lower() != expected_closed_queue:
            raise RuntimeError("Administrative window is not reconciled; run the approved close operation.")
        return "closed"
    if action == "open":
        if confirmation != "OPEN-WEB-PUSH-WINDOW" or not 1 <= minutes <= 30:
            raise ValueError("Opening requires exact confirmation and a duration of 1–30 minutes.")
        if is_open(current, now) or current[ENABLED].lower() != "false" or current[CLOSES] != EPOCH or current[QUEUE].lower() != expected_closed_queue:
            raise RuntimeError("Window is already enabled or inconsistent; close and reconcile first.")
        expiry = (now + dt.timedelta(minutes=minutes)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        update({CLOSES: expiry, QUEUE: "false", ENABLED: "true"})
        expected = "open"
    elif action == "close":
        if confirmation != "CLOSE-WEB-PUSH-WINDOW":
            raise ValueError("Closing requires exact confirmation.")
        queue_disabled = expected_closed_queue
        update({ENABLED: "false", CLOSES: EPOCH, QUEUE: queue_disabled})
        expected = "closed"
    else:
        raise ValueError("Expected status, open, or close.")
    observed = settings()
    if ("open" if is_open(observed, dt.datetime.now(dt.timezone.utc)) else "closed") != expected or (action == "open" and observed[QUEUE].lower() != "false"):
        raise RuntimeError("Window state did not reconcile; run approved close operation.")
    if action == "close" and (observed[ENABLED].lower() != "false" or observed[QUEUE].lower() != queue_disabled):
        raise RuntimeError("Window closure did not reconcile; escalate to an approved operator.")
    return expected


if __name__ == "__main__":
    try:
        mode = sys.argv[1]
        duration = int(os.getenv("WINDOW_MINUTES", "15"))
        state = operate(mode, os.getenv("WINDOW_CONFIRMATION", ""), duration)
        print(f"Administrative diagnostic window: {state}.")
    except (IndexError, ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
