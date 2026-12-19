"""Versioned proof of recovery for the Web Push portion of a published release."""

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan(routing, api, env, *, require_current_main=True):
    repo, source, sha, tag = (env[key] for key in ("GITHUB_REPOSITORY", "SOURCE_RUN_ID",
                                                 "PUBLISHED_SHA", "PUBLISHED_TAG"))
    run_id, revision = env["GITHUB_RUN_ID"], env["GITHUB_SHA"]
    routing.require(env.get("GITHUB_RUN_ATTEMPT") == "1",
                    "Recovery authorization requires a fresh workflow dispatch and human approval")
    routing.require(env.get("MODE") == "enqueue"
                    and re.fullmatch(routing.RECOVERY_ID, source) and re.fullmatch(routing.RECOVERY_ID, run_id)
                    and int(source) < int(run_id) and routing.SHA.fullmatch(sha) and re.fullmatch(routing.RECOVERY_TAG, tag)
                    and routing.SHA.fullmatch(revision)
                    and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
                    and env.get("GITHUB_REF") == "refs/heads/main" and env.get("GITHUB_REF_PROTECTED") == "true",
                    "Scoped recovery requires exact source, SHA and tag in enqueue on protected main")
    recovery = api(repo, f"actions/runs/{run_id}")
    routing.require(recovery.get("id") == int(run_id) and recovery.get("head_sha") == revision
                    and recovery.get("run_attempt") == 1 and recovery.get("head_branch") == "main"
                    and recovery.get("event") == "workflow_dispatch"
                    and recovery.get("path", "").split("@", 1)[0] == ".github/workflows/" + routing.WEB_PUSH_RECOVERY
                    and (recovery.get("repository") or {}).get("full_name") == repo,
                    "Unexpected recovery run identity")
    routing.require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == revision,
                    "Recovery workflow checkout mismatch")
    if require_current_main:
        routing.require(api(repo, "git/ref/heads/main").get("object", {}).get("sha") == revision,
                        "main advanced before Web Push recovery")
    subprocess.run(["git", "merge-base", "--is-ancestor", sha, revision], check=True)
    original = api(repo, f"actions/runs/{source}")
    workflow = original.get("path", "").split("@", 1)[0].removeprefix(".github/workflows/")
    routing.require(original.get("id") == int(source) and original.get("head_sha") == sha,
                    "Original publication identity mismatch")
    jobs, failed_at = routing.original_web_push_evidence(api, repo, workflow, original)
    routing.require(routing.recovery_time(recovery.get("created_at")) >= failed_at, "Recovery precedes original failure")
    return routing.web_push_recovery_marker(api, repo, workflow, original, recovery, tag, jobs), workflow, original


def main():
    command = sys.argv[1:]
    if command not in (["plan"], ["before-cloud"], ["verify"]):
        raise RuntimeError("Unknown Web Push recovery operation")
    routing = load("editorial-routing")
    api = load("web-push-release").api
    value, workflow, original = plan(routing, api, os.environ, require_current_main=command != ["verify"])
    repo = os.environ["GITHUB_REPOSITORY"]
    if command == ["plan"]:
        routing.require(not routing.web_push_recovered(api, repo, workflow, original),
                        "Original release already has a successful Web Push recovery")
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write(f"marker={value}\nsha={original['head_sha']}\ntag={os.environ['PUBLISHED_TAG']}\n")
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write(f"## Web Push recovery\n\n- Published SHA: {original['head_sha']}\n"
                      f"- Source workflow: {workflow}\n"
                      f"- Validated source attempts: 1–{original['run_attempt']}\n"
                      f"- Evidence: {value}\n"
                      "- Publication is effective. The Web Push recovery requires approval in release-dev.\n")
    else:
        routing.require(value == os.environ["EXPECTED_MARKER"], "Approved recovery proof changed")
        load("release-authorization").verify(original["head_sha"])


if __name__ == "__main__":
    main()
