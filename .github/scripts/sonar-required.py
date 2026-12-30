"""Verify the provenance of an editorial dispatch or a completed SonarCloud scan."""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

SHA = re.compile(r"[0-9a-f]{40}")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
EDITORIAL_BRANCH = re.compile(r"automation/(?:sync-newsletter-articles|import-newsletter-article-[1-9][0-9]*)")
PROJECT = "rodri-oliveira-dev_rodri-oliveira-dev.github.io"


def git(*args):
    return subprocess.check_output(["git", *args])


def github(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def write_outputs(**outputs):
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")


def verify_editorial_pr(pr, repo, branch, head, main):
    if (not EDITORIAL_BRANCH.fullmatch(branch) or not SHA.fullmatch(head) or not SHA.fullmatch(main)
            or head == main or pr.get("state") != "open"
            or (pr.get("user") or {}).get("id") != 41898282
            or pr.get("base", {}).get("ref") != "main" or pr.get("base", {}).get("sha") != main
            or (pr.get("base", {}).get("repo") or {}).get("full_name") != repo
            or pr.get("head", {}).get("ref") != branch or pr.get("head", {}).get("sha") != head
            or (pr.get("head", {}).get("repo") or {}).get("full_name") != repo):
        raise ValueError("The dispatch does not match a current internal editorial PR")


def editorial_delta(old, new, allowed):
    changes = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
    if (not changes or not changes <= allowed
            or any(not snapshot.get(p, "").startswith("100644 blob ")
                   for snapshot in (old, new) for p in changes)):
        raise ValueError("Editorial dispatch changed files outside the generated scope")
    return changes


def editorial():
    repo, branch, head, number = (os.environ[name] for name in (
        "GITHUB_REPOSITORY", "GITHUB_REF_NAME", "GITHUB_SHA", "EDITORIAL_PR"))
    if (os.environ["GITHUB_EVENT_NAME"] != "workflow_dispatch" or os.environ["GITHUB_ACTOR_ID"] != "41898282"
            or not re.fullmatch(r"[1-9][0-9]*", number)):
        raise ValueError("Unsupported editorial validation request")
    pr = github(f"repos/{repo}/pulls/{number}")
    main = github(f"repos/{repo}/git/ref/heads/main")["object"]["sha"]
    verify_editorial_pr(pr, repo, branch, head, main)
    subprocess.run(["git", "merge-base", "--is-ancestor", main, head], check=True)

    spec = importlib.util.spec_from_file_location("editorial_validation", Path(__file__).with_name("editorial-validation.py"))
    validation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validation)
    # Compare the entire tracked tree before executing any editorial generator.
    changes = editorial_delta(validation.tree(main), validation.tree(head), validation.EDITORIAL)
    if changes & validation.CATALOGS.keys():
        validation.prove_scope(main, head)
    else:
        # The manual newsletter sync can regenerate output without a catalog change.
        validation.validate_generated()
        validation.verify_generated_boundaries(main, head)
    write_outputs(scanner_args=f"-Dsonar.pullrequest.key={number} -Dsonar.pullrequest.branch={branch} -Dsonar.pullrequest.base=main")


def task_id(report):
    fields = {}
    for line in report.splitlines():
        key, sep, value = line.partition("=")
        if not sep or key in fields:
            raise ValueError("Invalid scanner task report")
        fields[key] = value
    if (fields.get("projectKey") != PROJECT or fields.get("serverUrl") != "https://sonarcloud.io"
            or not IDENTIFIER.fullmatch(fields.get("ceTaskId", ""))):
        raise ValueError("Scanner task report does not identify the expected project")
    return fields["ceTaskId"]


def verify_analysis(report, sha, api):
    identifier = task_id(report)
    task = api("/api/ce/task", id=identifier)["task"]
    analysis_id = task.get("analysisId", "")
    if (task.get("id") != identifier or task.get("componentKey") != PROJECT or task.get("type") != "REPORT"
            or task.get("status") != "SUCCESS" or not IDENTIFIER.fullmatch(analysis_id)
            or task.get("revision", sha) != sha):
        raise ValueError("Compute Engine did not confirm the submitted analysis")
    gate = api("/api/qualitygates/project_status", analysisId=analysis_id)
    if gate["projectStatus"]["status"] != "OK":
        raise ValueError("The submitted analysis has no passing Quality Gate")


def analysis():
    sha = os.environ["CANDIDATE_SHA"]
    if not SHA.fullmatch(sha) or git("rev-parse", "HEAD").decode().strip() != sha:
        raise ValueError("Scanner checkout does not match the candidate SHA")

    def api(path, **query):
        # curl does not follow redirects by default. Keep the host independent of the report.
        return json.loads(subprocess.check_output([
            "curl", "--fail", "--silent", "--show-error", "--max-time", "30",
            "--config", "-", "https://sonarcloud.io" + path + "?" + urlencode(query),
        ], input=f'header = "Authorization: Bearer {os.environ["SONAR_TOKEN"]}"\n'.encode()))

    verify_analysis(Path(".scannerwork/report-task.txt").read_text(encoding="utf-8"), sha, api)
    write_outputs(sha=sha, attempt=os.environ["GITHUB_RUN_ATTEMPT"], quality_gate="OK")


if __name__ == "__main__":
    try:
        {"analysis": analysis, "editorial": editorial}[sys.argv[1]]()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError):
        sys.exit("Sonar evidence unavailable or invalid for the candidate. Check the dispatch scope, scanner and API.")
