"""Seal and verify the single framework-dependent orchestration build and no-work proof."""
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
HASH = re.compile(r"[0-9a-f]{64}")
REQUIRED = {"Notifications.Orchestration.dll", "Notifications.Orchestration.deps.json",
            "Notifications.Orchestration.runtimeconfig.json", "Notifications.Functions.dll"}


def context(env):
    result = {key: env[key] for key in ("GITHUB_REPOSITORY", "GITHUB_SHA", "REVISION", "GITHUB_RUN_ID",
                                       "GITHUB_RUN_ATTEMPT", "RUNNER_OS", "RUNNER_ARCH")}
    if (not SHA.fullmatch(result["GITHUB_SHA"]) or not SHA.fullmatch(result["REVISION"])
            or not all(re.fullmatch(r"[1-9][0-9]*", result[key]) for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))):
        raise ValueError("Invalid build context")
    return result


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid build directory")
    files = {}
    for path in sorted(root.rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError("Non-regular build artifact")
        relative = path.relative_to(root).as_posix()
        if any(ord(ch) < 32 or ch == "\\" for ch in relative):
            raise ValueError("Invalid build path")
        files[relative] = {"size": path.stat().st_size, "sha256": digest(path)}
    if not REQUIRED <= files.keys() or any(files[name]["size"] == 0 for name in REQUIRED):
        raise ValueError("Incomplete orchestration build")
    return files


def seal(root, env, sdk):
    if not re.fullmatch(r"10\.0\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?", sdk):
        raise ValueError("Expected .NET 10 SDK")
    manifest = {"schema": 1, "context": context(env), "sdk": sdk, "files": inventory(root / "payload")}
    path = root / "manifest.json"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    return digest(path)


def verify(root, env, expected):
    path = root / "manifest.json"
    if (root.is_symlink() or set(item.name for item in root.iterdir()) != {"manifest.json", "payload"}
            or path.is_symlink() or not path.is_file() or not HASH.fullmatch(expected) or digest(path) != expected):
        raise ValueError("Build manifest missing, stale or modified")
    value = json.loads(path.read_text(encoding="utf-8"))
    if (set(value) != {"schema", "context", "sdk", "files"} or value["schema"] != 1
            or value["context"] != context(env) or not isinstance(value["sdk"], str)
            or not re.fullmatch(r"10\.0\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?", value["sdk"])
            or value["files"] != inventory(root / "payload")):
        raise ValueError("Build provenance or payload integrity mismatch")


def no_work(summary, manifest):
    if not isinstance(summary, dict) or not isinstance(manifest, list) or summary.get("manifest") != manifest:
        raise ValueError("Prepare manifest mismatch")
    for key in ("eligibleCampaigns", "pendingCampaigns", "claimedCampaigns"):
        if type(summary.get(key)) is not int or summary[key] < 0:
            raise ValueError("Invalid reconciliation counters")
    if summary["claimedCampaigns"] != len(manifest) or len(manifest) > 25:
        raise ValueError("Invalid claim count")
    # Older published revisions lack the durable no-work proof. Preserve the
    # original enqueue/complete path in that case, even for an empty manifest.
    if "noWork" not in summary:
        return False
    if type(summary["noWork"]) is not bool:
        raise ValueError("Invalid no-work proof")
    if summary["noWork"] and (manifest or any(summary[key] for key in
            ("eligibleCampaigns", "pendingCampaigns", "claimedCampaigns"))
            or summary.get("processingLimitReached") is not False):
        raise ValueError("Contradictory no-work proof")
    return summary["noWork"]


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        stream.write(f"{key}={value}\n")


def main():
    command, *args = sys.argv[1:]
    if command == "seal" and len(args) == 2:
        output("manifest_sha256", seal(Path(args[0]), os.environ, args[1]))
    elif command == "verify" and len(args) == 1:
        verify(Path(args[0]), os.environ, os.environ["EXPECTED_MANIFEST_SHA256"])
        print("Verified immutable orchestration build")
    elif command == "no-work" and len(args) == 2:
        summary, manifest = (json.loads(Path(path).read_text(encoding="utf-8")) for path in args)
        output("no_work", str(no_work(summary, manifest)).lower())
    else:
        raise ValueError("Invalid build verification command")


if __name__ == "__main__":
    main()
