import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


spec = importlib.util.spec_from_file_location(
    "measure_workflows", Path(__file__).with_name("measure-workflows.py")
)
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)
START = datetime(2026, 12, 22, tzinfo=UTC)


def mark(seconds):
    return (START + timedelta(seconds=seconds)).isoformat()


def run(attempt=1, conclusion="success"):
    return {
        "id": 123, "path": ".github/workflows/example.yml", "event": "pull_request",
        "run_attempt": attempt, "status": "completed", "conclusion": conclusion,
        "created_at": mark(0), "run_started_at": mark(5), "updated_at": mark(55),
    }


def job(identifier, start, end, conclusion="success"):
    return {
        "id": identifier, "name": "job", "status": "completed", "conclusion": conclusion,
        "labels": ["ubuntu-24.04", "custom runner"], "created_at": mark(0),
        "started_at": mark(start) if start is not None else None,
        "completed_at": mark(end) if end is not None else None,
        "steps": [{
            "name": "test", "status": "completed", "conclusion": conclusion,
            "started_at": mark(start) if start is not None else None,
            "completed_at": mark(end) if end is not None else None,
        }],
    }


class MeasurementTest(unittest.TestCase):
    def test_parallel_rerun_and_skipped_steps(self):
        current = run(2)
        paths = []

        def get(path, **params):
            paths.append(path)
            if path.endswith("attempts/1"):
                return run(conclusion="failure")
            jobs = (
                [job(1, 5, 30), job(2, 5, 30, "failure")] if "attempts/1" in path else
                [job(3, 30, 55), job(4, 30, 55, "skipped")]
            )
            return {"jobs": jobs, "total_count": len(jobs)}

        report = measure.measure(get, [current], {"example.yml"}, {"job", "test"}, 5)
        result = report["example.yml"]["pull_request"]
        self.assertEqual(result["runner_estimated_s"], 75)
        self.assertEqual(result["wall_lifecycle"]["p50_s"], 55)
        self.assertEqual(result["initial_queue"]["missing"], 1)
        self.assertEqual(result["attempt_outcomes"], {"failure": 1, "success": 1})
        self.assertEqual(result["jobs"]["job"]["steps"]["test"]["elapsed"]["n"], 3)
        self.assertEqual(result["jobs"]["job"]["outcomes"]["skipped"], 1)
        self.assertEqual(result["runners"]["ubuntu-24.04"]["runner_elapsed"]["n"], 4)
        self.assertEqual(paths, [
            "runs/123/attempts/1", "runs/123/attempts/1/jobs", "runs/123/attempts/2/jobs",
        ])

    def test_partial_rerun_does_not_count_carried_jobs_with_new_ids(self):
        current = {**run(2), "run_started_at": mark(30)}
        first = {**job(1, 5, 25), "name": "preserved"}
        failed = job(2, 20, 25, "failure")
        carried_new_id = {**first, "id": 3}
        carried_same_id = {**job(5, 25, 25, "skipped"), "name": "unused"}
        fresh = job(4, 30, 40)

        def get(path, **params):
            if path.endswith("attempts/1"):
                return run(conclusion="failure")
            rows = (
                [first, failed, carried_same_id] if "attempts/1" in path else
                [carried_new_id, carried_same_id, fresh]
            )
            return {"total_count": len(rows), "jobs": rows}

        report = measure.measure(get, [current], {"example.yml"}, {"job", "test", "preserved"}, 5)
        metrics = report["example.yml"]["pull_request"]
        self.assertEqual(metrics["runner_estimated_s"], 35)
        self.assertEqual(metrics["carried_jobs"], 2)
        self.assertEqual(metrics["jobs"]["preserved"]["steps"]["test"]["elapsed"]["n"], 1)
        self.assertEqual(metrics["jobs"]["job"]["runner_elapsed"]["n"], 2)

    def test_cancellation_with_unavailable_end_does_not_project_zero(self):
        current = run(conclusion="cancelled")
        jobs = [job(1, 5, 10, "cancelled"), job(2, 5, None, "cancelled")]
        parsed = [measure.job_details(row, {"job", "test"}) for row in jobs]
        report = measure.summarize_stratum(
            [current], [("cancelled", [{"elapsed": 10, "outcome": "cancelled", "jobs": parsed}])]
        )
        self.assertEqual(report["outcomes"], {"cancelled": 1})
        self.assertIsNone(report["runner_estimated_s"])
        self.assertEqual(report["runner_observed_s"], 5)
        self.assertEqual(report["runner_elapsed_per_run"]["missing"], 1)
        self.assertIsNone(measure.elapsed(mark(1), mark(0)))
        self.assertIsNone(measure.elapsed("0001-01-01T00:00:00Z", mark(1)))

    def test_zero_and_missing_percentiles(self):
        result = measure.stats([None, 0, 10, 50, 100])
        self.assertEqual(result["n"], 4)
        self.assertEqual(result["missing"], 1)
        self.assertEqual(result["sum_s"], 160)
        self.assertEqual(result["p50_s"], 30)
        self.assertEqual(result["p95_s"], 100)
        self.assertIsNone(measure.stats([None])["sum_s"])
        self.assertEqual(measure.stats([0])["sum_s"], 0)

    def test_sample_is_reproducible_and_event_stratified(self):
        runs = [{**run(), "id": i, "event": event} for i, event in enumerate(
            ["pull_request"] * 8 + ["schedule"] * 2
        )]
        with patch.object(measure, "get_attempts", return_value=[]) as fetch:
            a = measure.measure(None, runs, {"example.yml"}, set(), 3)
            first_selection = [call.args[1]["id"] for call in fetch.call_args_list]
            fetch.reset_mock()
            b = measure.measure(None, reversed(runs), {"example.yml"}, set(), 3)
            self.assertEqual(first_selection, [call.args[1]["id"] for call in fetch.call_args_list])
        self.assertEqual(a, b)
        self.assertEqual(a["example.yml"]["pull_request"]["sampled"], 3)
        self.assertEqual(a["example.yml"]["schedule"]["sampled"], 2)

    def test_projection_weights_success_and_cancellation_separately(self):
        successful = [run() for _ in range(10)]
        cancelled = [run(conclusion="cancelled") for _ in range(3)]
        s = {"elapsed": 90, "outcome": "success", "jobs": [measure.job_details(job(1, 0, 80), set())]}
        c = {"elapsed": 10, "outcome": "cancelled", "jobs": [measure.job_details(job(2, 0, 5), set())]}
        result = measure.summarize_stratum(successful + cancelled, [("success", [s]), ("cancelled", [c])])
        self.assertEqual(result["runner_estimated_s"], 815)
        self.assertEqual(result["runner_sample_by_outcome"]["cancelled"]["completed"], 3)

    def test_pagination_and_duplicate_detection(self):
        def get(path, page, per_page):
            return {"total_count": 3, "jobs": [{"id": i} for i in ({1: [1, 2], 2: [3]}[page])]}

        with patch.object(measure, "PAGE_SIZE", 2):
            self.assertEqual(len(measure.pages(get, "jobs", "jobs", {})), 3)
            with self.assertRaises(measure.CollectionError):
                measure.pages(
                    lambda path, **params: {"total_count": 3, "jobs": [{"id": 1}]},
                    "jobs", "jobs", {},
                )

    def test_search_windows_split_without_boundary_overlap(self):
        def get(path, created, **params):
            start, end = (datetime.fromisoformat(value) for value in created.split(".."))
            valid = [
                {**run(), "id": i, "created_at": mark(i)}
                for i in range(4) if start <= datetime.fromisoformat(mark(i)) <= end
            ]
            return {"total_count": len(valid), "workflow_runs": valid}

        with patch.object(measure, "SEARCH_LIMIT", 2):
            rows = measure.collect_runs(get, START, START + timedelta(seconds=4), None, None, None)
        self.assertEqual([row["id"] for row in rows], [0, 1, 2, 3])

    def test_unfamiliar_job_and_step_names_are_not_exported(self):
        record = job(1, 0, 4)
        parsed = measure.job_details(record, set())
        self.assertEqual(parsed["name"], measure.DYNAMIC)
        self.assertEqual(parsed["steps"][0]["name"], measure.DYNAMIC)
        self.assertEqual(parsed["runner"], "ubuntu-24.04")

    @patch.object(measure.time, "sleep")
    @patch.object(measure.http.client, "HTTPSConnection")
    @patch.object(measure.subprocess, "run")
    def test_rate_limit_respects_retry_after_and_keeps_auth_out_of_url(self, cli, connection, sleep):
        cli.return_value = Mock(returncode=0, stdout="local-fixture-auth")
        limited = Mock(status=429)
        limited.getheader.side_effect = {"retry-after": "7"}.get
        good = Mock(status=200)
        good.read.return_value = b'{"total_count": 0, "jobs": []}'
        connection.return_value.getresponse.side_effect = [limited, good]
        api = measure.Github("example/project")
        self.assertEqual(api.get("runs/123/attempts/1/jobs")["jobs"], [])
        sleep.assert_called_once_with(7)
        request = connection.return_value.request.call_args
        self.assertEqual(request.args[0], "GET")
        self.assertNotIn("local-fixture-auth", request.args[1])
        self.assertEqual(api.requests, 2)


if __name__ == "__main__":
    unittest.main()
