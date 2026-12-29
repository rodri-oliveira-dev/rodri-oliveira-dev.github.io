#!/usr/bin/env python3
"""Measure public GitHub Actions metadata using authenticated, read-only REST calls."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
import hashlib
import http.client
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time
from urllib.parse import urlencode


PAGE_SIZE = 100
SEARCH_LIMIT = 1000
DAY = timedelta(days=1)
SECOND = timedelta(seconds=1)
DYNAMIC = "[dynamic or historical name]"
OTHER_WORKFLOW = "[dynamic or historical workflow]"
RUNNER = re.compile(
    r"(?:ubuntu|windows|macos)-(?:latest|[0-9]{2}(?:\.[0-9]{2})?)(?:-arm|-[0-9]+-core)?"
)


class CollectionError(Exception):
    pass


class Github:
    def __init__(self, repo):
        result = subprocess.run(
            ["gh", "auth", "token", "--hostname", "github.com"],
            capture_output=True, text=True, check=False, timeout=30,
        )
        token = result.stdout.strip()
        if result.returncode or not token:
            raise CollectionError("Authentication unavailable from gh for github.com")
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "measure-workflows",
        }
        self.connection = http.client.HTTPSConnection("api.github.com", timeout=30)
        self.prefix = f"/repos/{repo}/actions"
        self.requests = 0

    def get(self, path, **params):
        url = f"{self.prefix}/{path}?{urlencode(params)}"
        for retry in range(4):
            self.requests += 1
            try:
                self.connection.request("GET", url, headers=self.headers)
                response = self.connection.getresponse()
                body = response.read()
            except (OSError, http.client.HTTPException):
                self.connection.close()
                time.sleep(2 ** (retry + 1))
                continue
            if response.status == 200:
                return json.loads(body)
            limited = response.status in {403, 429} and (
                response.status == 429 or response.getheader("retry-after")
                or response.getheader("x-ratelimit-remaining") == "0"
                or b"secondary rate limit" in body.lower()
            )
            if not limited and response.status not in {500, 502, 503, 504}:
                raise CollectionError(f"GitHub returned HTTP {response.status} collecting {path.split('/')[-1]}")
            delay = 2 ** (retry + 1)
            if limited:
                if response.getheader("retry-after"):
                    delay = int(response.getheader("retry-after"))
                elif response.getheader("x-ratelimit-remaining") == "0":
                    delay = max(1, math.ceil(int(response.getheader("x-ratelimit-reset")) - time.time()) + 1)
                else:
                    delay = 60
                if delay > 60:
                    raise CollectionError(f"GitHub rate limit: retry after at least {delay} seconds")
            if retry < 3:
                time.sleep(delay)
        raise CollectionError("GitHub API retries exhausted")


def pages(get, path, key, params, first=None):
    first = first if first is not None else get(path, **params, per_page=PAGE_SIZE, page=1)
    total = first["total_count"]
    records = list(first[key])
    for page in range(2, math.ceil(total / PAGE_SIZE) + 1):
        data = get(path, **params, per_page=PAGE_SIZE, page=page)
        if data["total_count"] != total:
            raise CollectionError("API count changed while paging")
        records.extend(data[key])
    if len(records) != total or len({record["id"] for record in records}) != total:
        raise CollectionError("API pagination incomplete or duplicate")
    return records


def run_window(get, start, end, path, params):
    # GitHub's search interval is inclusive at both ends, at second precision.
    window = {**params, "created": f"{start.isoformat()}..{(end - SECOND).isoformat()}"}
    first = get(path, **window, per_page=PAGE_SIZE, page=1)
    if first["total_count"] <= SEARCH_LIMIT:
        return pages(get, path, "workflow_runs", window, first)
    seconds = int((end - start).total_seconds())
    if seconds < 2:
        raise CollectionError("Filtered API limit reached in a one-second interval")
    middle = start + timedelta(seconds=seconds // 2)
    return [
        *run_window(get, start, middle, path, params),
        *run_window(get, middle, end, path, params),
    ]


def collect_runs(get, start, end, workflow, sha, event):
    path = f"workflows/{workflow}/runs" if workflow else "runs"
    params = {key: value for key, value in {"head_sha": sha, "event": event}.items() if value}
    seen = {}
    while start < end:
        stop = min(start + DAY, end)
        for run in run_window(get, start, stop, path, params):
            created = timestamp(run.get("created_at"))
            if run["id"] in seen or not created or not start <= created < stop:
                raise CollectionError("Run duplicated or outside the requested time window")
            seen[run["id"]] = run
        start = stop
    return list(seen.values())


def timestamp(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.year > 1 and parsed.utcoffset() is not None else None


def elapsed(start, end):
    start, end = timestamp(start), timestamp(end)
    return (end - start).total_seconds() if start and end and end >= start else None


def stats(values):
    usable = sorted(value for value in values if value is not None)
    n = len(usable)
    return {
        "n": n, "missing": len(values) - n,
        "sum_s": sum(usable) if n else None,
        "min_s": usable[0] if n else None,
        "p50_s": statistics.median(usable) if n else None,
        "p95_s": usable[math.ceil(n * .95) - 1] if n else None,
        "max_s": usable[-1] if n else None,
    }


def timed(record, endpoint):
    if record.get("status") != "completed" or record.get("conclusion") == "skipped":
        return None
    return elapsed(record.get("started_at"), record.get(endpoint))


def name_inventory(root):
    workflows = list((root / ".github/workflows").glob("*.y*ml"))
    actions = list((root / ".github/actions").glob("*/action.y*ml"))
    names = {"Set up job", "Complete job", "Initialize containers", "Stop containers"}
    for path in workflows + actions:
        for raw_name in re.findall(r"^\s*(?:-\s+)?name:\s*(.+)$", path.read_text(encoding="utf-8"), re.M):
            value = raw_name.strip().strip("\"'")
            if re.fullmatch(r"[A-Za-z0-9 ()/_.,:+&'\-]+", value):
                names.update({value, f"Post {value}"})
    return {path.name for path in workflows}, names


def safe_name(name, names):
    if name in names or re.fullmatch(r"Lighthouse batch [0-9]+|Offline scenarios \((chromium|firefox|webkit)\)", name):
        return name
    parts = name.split(" / ")
    return name if all(part in names for part in parts) else DYNAMIC


def job_details(job, names):
    labels = sorted({label for label in job.get("labels", []) if RUNNER.fullmatch(label)})
    runner = ", ".join(labels) or "[unclassified or unavailable]"
    duration = timed(job, "completed_at")
    # Skipped jobs never use a runner. Cancellation without timestamps remains unknown.
    if job.get("conclusion") == "skipped":
        runner_time = 0
    else:
        runner_time = duration
    steps = []
    for step in job.get("steps", []):
        steps.append({
            "name": safe_name(step["name"], names),
            "outcome": step.get("conclusion") or step.get("status") or "unknown",
            "duration": timed(step, "completed_at"),
        })
    return {
        "name": safe_name(job["name"], names), "runner": runner,
        "outcome": job.get("conclusion") or job.get("status") or "unknown",
        "runner_time": runner_time,
        "queue": elapsed(job.get("created_at"), job.get("started_at"))
        if job.get("conclusion") != "skipped" else None,
        "steps": steps,
    }


def job_execution(job):
    started = timestamp(job.get("started_at"))
    finished = timestamp(job.get("completed_at"))
    if started and finished and finished >= started and job.get("conclusion") != "skipped":
        return job["name"], started, finished, job.get("conclusion")
    return None


def get_attempts(get, run, names):
    latest = run["run_attempt"]
    result = []
    prior_ids = set()
    prior_executions = set()
    for number in range(1, latest + 1):
        path = f"runs/{run['id']}/attempts/{number}"
        attempt = get(path) if number < latest else run
        if attempt["run_attempt"] != number or attempt["status"] != "completed":
            raise CollectionError("Inconsistent run attempt; collect again after completion")
        jobs = pages(get, f"{path}/jobs", "jobs", {})
        attempt_start = timestamp(attempt.get("run_started_at"))
        executions = [(job, job_execution(job)) for job in jobs]
        current = []
        for job, execution in executions:
            # Partial reruns can give a carried job a new ID while preserving
            # its execution interval. Uncertain zero-second records stay visible.
            if job["id"] in prior_ids:
                continue
            if execution in prior_executions:
                _, started, finished, _ = execution
                if started < finished or (attempt_start and finished < attempt_start):
                    continue
            current.append(job)
        prior_ids.update(job["id"] for job in jobs)
        prior_executions.update(execution for _, execution in executions if execution is not None)
        result.append({
            "elapsed": elapsed(attempt.get("run_started_at"), attempt.get("updated_at")),
            "outcome": attempt.get("conclusion") or "unknown",
            "carried_jobs": len(jobs) - len(current),
            "jobs": [job_details(job, names) for job in current],
        })
    return result


def outcomes(records):
    return dict(Counter(record["outcome"] for record in records))


def aggregate_details(records, field, summarize):
    groups = defaultdict(list)
    for record in records:
        groups[record[field]].append(record)
    return {name: summarize(items) for name, items in sorted(groups.items())}


def step_summary(steps):
    return {"outcomes": outcomes(steps), "elapsed": stats([row["duration"] for row in steps])}


def job_summary(jobs, include_steps=False):
    result = {
        "outcomes": outcomes(jobs),
        "runner_elapsed": stats([row["runner_time"] for row in jobs]),
        "queue": stats([row["queue"] for row in jobs]),
    }
    if include_steps:
        steps = [step for job in jobs for step in job["steps"]]
        result["steps"] = aggregate_details(steps, "name", step_summary)
    return result


def summarize_stratum(runs, sample):
    completed = [run for run in runs if run["status"] == "completed"]
    attempts = [attempt for _, run_attempts in sample for attempt in run_attempts]
    jobs = [job for attempt in attempts for job in attempt["jobs"]]
    run_totals = defaultdict(list)
    for outcome, run_attempts in sample:
        durations = [job["runner_time"] for attempt in run_attempts for job in attempt["jobs"]]
        run_totals[outcome].append(None if None in durations else sum(durations))
    population = Counter(run.get("conclusion") or "unknown" for run in completed)
    by_outcome = {}
    for outcome, count in sorted(population.items()):
        totals = run_totals[outcome]
        estimate = sum(totals) * count / len(totals) if totals and None not in totals else None
        by_outcome[outcome] = {
            "completed": count, "sampled": len(totals),
            "runner_elapsed_per_run": stats(totals), "runner_estimated_s": estimate,
        }
    projected = [row["runner_estimated_s"] for row in by_outcome.values() if row["runner_estimated_s"] is not None]
    unprojected = sum(row["completed"] for row in by_outcome.values() if row["runner_estimated_s"] is None)
    return {
        "runs": len(runs), "completed": len(completed), "sampled": len(sample),
        "outcomes": dict(Counter(row.get("conclusion") or row["status"] for row in runs)),
        "wall_lifecycle": stats([elapsed(row.get("created_at"), row.get("updated_at")) for row in completed]),
        "initial_queue": stats([
            elapsed(row.get("created_at"), row.get("run_started_at")) if row["run_attempt"] == 1 else None
            for row in completed
        ]),
        "attempt_elapsed": stats([attempt["elapsed"] for attempt in attempts]),
        "attempt_outcomes": outcomes(attempts),
        "carried_jobs": sum(attempt.get("carried_jobs", 0) for attempt in attempts),
        "known_attempts_completed_runs": sum(row["run_attempt"] for row in completed),
        "runner_elapsed_per_run": stats([value for totals in run_totals.values() for value in totals]),
        "runner_observed_s": sum(job["runner_time"] for job in jobs if job["runner_time"] is not None)
        if any(job["runner_time"] is not None for job in jobs) else None,
        "runner_estimated_s": sum(projected) if projected and not unprojected else None,
        "runner_projected_covered_s": sum(projected) if projected else None,
        "runner_unprojected_runs": unprojected, "runner_sample_by_outcome": by_outcome,
        "jobs": aggregate_details(jobs, "name", lambda rows: job_summary(rows, True)),
        "runners": aggregate_details(jobs, "runner", job_summary),
    }


def sample_key(run):
    return hashlib.sha256(f"workflow-baseline-v1:{run['id']}".encode()).digest()


def measure(get, runs, workflows, names, sample_size):
    groups = defaultdict(list)
    for run in runs:
        path = run["path"].split("@", 1)[0]
        filename = path.removeprefix(".github/workflows/")
        workflow = filename if filename in workflows else OTHER_WORKFLOW
        groups[(workflow, run["event"])].append(run)
    report = defaultdict(dict)
    for (workflow, event), stratum in sorted(groups.items()):
        completed_by_outcome = defaultdict(list)
        for run in stratum:
            if run["status"] == "completed":
                completed_by_outcome[run.get("conclusion") or "unknown"].append(run)
        # Job metadata from one attempt is never counted again on a later attempt.
        sample = []
        for outcome, completed in sorted(completed_by_outcome.items()):
            ordered = sorted(completed, key=sample_key)
            selected = ordered[:sample_size] if sample_size else ordered
            sample.extend((outcome, get_attempts(get, run, names)) for run in selected)
        report[workflow][event] = summarize_stratum(stratum, sample)
    return dict(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="public GitHub repository (owner/name)")
    parser.add_argument("--start", required=True, type=datetime.fromisoformat)
    parser.add_argument("--end", required=True, type=datetime.fromisoformat, help="exclusive UTC boundary")
    parser.add_argument("--workflow", help="workflow YAML filename")
    parser.add_argument("--sha", help="restrict to an exact 40-character head SHA")
    parser.add_argument("--event", help="restrict to one GitHub event")
    parser.add_argument(
        "--sample-per-stratum", type=int, default=5,
        help="limit by workflow, event and final conclusion (0 measures all completed runs)",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        parser.error("repository must be owner/name")
    if args.workflow and not re.fullmatch(r"[A-Za-z0-9_.-]+\.ya?ml", args.workflow):
        parser.error("workflow must be a YAML filename")
    if args.sha and not re.fullmatch(r"[0-9a-f]{40}", args.sha):
        parser.error("invalid full SHA")
    if any(mark.utcoffset() != timedelta(0) or mark.microsecond for mark in (args.start, args.end)):
        parser.error("boundaries must be UTC with second precision")
    if args.start >= args.end or args.sample_per_stratum < 0:
        parser.error("invalid period or sampling limit")
    workflows, names = name_inventory(Path(__file__).resolve().parents[2])
    try:
        api = Github(args.repo)
        runs = collect_runs(api.get, args.start, args.end, args.workflow, args.sha, args.event)
        strata = measure(api.get, runs, workflows, names, args.sample_per_stratum)
    except (CollectionError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
        sys.exit(str(error) if isinstance(error, CollectionError) else "GitHub collection or local inventory failed")
    print(json.dumps({
        "schema": 1, "repository": args.repo, "start": args.start.isoformat(), "end": args.end.isoformat(),
        "collected_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "filters": {"workflow": args.workflow, "sha": args.sha, "event": args.event},
        "sample_per_stratum": args.sample_per_stratum, "requests": api.requests,
        "runs": len(runs), "completed": sum(run["status"] == "completed" for run in runs),
        "workflows": strata,
    }, indent=2))


if __name__ == "__main__":
    main()
