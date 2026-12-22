"""Offline contracts for local OAuth audit and reporting."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import ga4_audit as ga


PROPERTY = "10001"
STREAM = "10002"
CONTAINER_PATH = "accounts/10003/containers/10004"
PRIVATE = "synthetic-private@example.invalid"


def row(name, count):
    return {"dimensionValues": [{"value": name}], "metricValues": [{"value": str(count)}]}


class AuditTests(unittest.TestCase):
    def test_preflight_reuses_the_reviewed_version_with_four_targeted_reads(self):
        api = Mock()
        api.read.side_effect = [
            {"name": f"properties/{PROPERTY}/dataStreams/{STREAM}", "type": "WEB_DATA_STREAM",
             "webStreamData": {"measurementId": ga.MEASUREMENT, "defaultUri": ga.CANONICAL}},
            {"path": CONTAINER_PATH, "publicId": ga.CONTAINER, "usageContext": ["web"]},
            {"containerVersionId": "3", "container": {"publicId": ga.CONTAINER}, "tag": [{}]},
            {"destination": [{"destinationId": ga.MEASUREMENT}]},
        ]
        result = ga.preflight(api, PROPERTY, STREAM)
        self.assertEqual(api.read.call_count, 4)
        self.assertEqual({row["status"] for row in result.values()}, {"PASS"})
        self.assertNotIn(CONTAINER_PATH, json.dumps(result))

    def test_saved_oauth_requires_the_two_scopes_and_stays_outside_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            fixture = {"type": "authorized_user", "scopes": sorted(ga.SCOPES), "token_uri": ga.TOKEN_URI}
            path.write_text(json.dumps(fixture), encoding="utf-8")
            self.assertEqual(ga.saved_user(path), fixture)
            for change in ({"scopes": []}, {"scopes": [*ga.SCOPES, "https://www.googleapis.com/auth/analytics.edit"]},
                           {"token_uri": "https://fixture.invalid/token"}, {"type": "service_account"}):
                with self.subTest(fields=tuple(change)):
                    path.write_text(json.dumps(fixture | change), encoding="utf-8")
                    with self.assertRaises(ga.AuditError):
                        ga.saved_user(path)
        with self.assertRaisesRegex(ga.AuditError, "outside_checkout"):
            ga.saved_user(ga.ROOT / "fixture.json")

    def test_read_rejects_nonreport_post_and_unknown_hosts_before_authentication(self):
        api = object.__new__(ga.GoogleReadOnly)
        with self.assertRaisesRegex(ga.AuditError, "outside_read_policy"):
            api.read(ga.ADMIN + "/v1beta/properties/123:runRealtimeReport", report={})
        with self.assertRaisesRegex(ga.AuditError, "outside_read_policy"):
            api.read("https://analyticsadmin.googleapis.com.fixture.invalid/v1beta/properties/123")

    def test_read_suppresses_redirects_and_sanitizes_link_markers(self):
        api = object.__new__(ga.GoogleReadOnly)
        api.credentials = Mock()
        api.session = MagicMock()
        api.request_error = OSError
        response = api.session.request.return_value.__enter__.return_value
        response.status_code = 302
        with self.assertRaises(ga.AuditError) as caught:
            api.read(ga.ADMIN + "/v1beta/properties/123")
        self.assertEqual(caught.exception.status, 302)
        self.assertEqual(api.session.request.call_args.args[0], "GET")
        self.assertFalse(api.session.request.call_args.kwargs["allow_redirects"])
        response.json.assert_not_called()

    def test_pagination_does_not_report_partially_read_collections(self):
        api = Mock()
        api.read.side_effect = [{"result": [{}], "nextPageToken": PRIVATE}, {"result": [{}]}]
        self.assertEqual(len(ga.pages(api, "fixture", "result")), 2)
        self.assertEqual(api.read.call_args.kwargs["params"], {"pageToken": PRIVATE})
        api.read.side_effect = [{"result": [], "nextPageToken": PRIVATE}] * 2
        evidence = ga.Evidence()
        evidence.collect("test", "alta", lambda: ga.pages(api, "fixture", "result"), ga.expected_empty)
        self.assertEqual(evidence.results["test"], {"status": "PENDENTE", "priority": "alta",
                                                     "reason": "pagination_incomplete"})
        self.assertNotIn(PRIVATE, json.dumps(evidence.results))

    def test_missing_default_requires_a_named_proto_resource(self):
        resource = "properties/10001/dataRetentionSettings"
        data = {"name": resource, "eventDataRetention": "TWO_MONTHS", "userDataRetention": "TWO_MONTHS"}
        self.assertTrue(ga.retention(data, resource)[0])
        self.assertFalse(ga.retention(data | {"resetUserDataOnNewActivity": True}, resource)[0])
        with self.assertRaisesRegex(ga.AuditError, "expected_named_resource"):
            ga.retention({}, resource)
        self.assertEqual(ga.enhanced_measurement({"name": resource, "scrollsEnabled": True}, resource),
                         (True, {"stream_enabled": False, "underlying_options_enabled": 1}))

    def test_admin_audit_compares_scoped_resources_and_projects_known_fields(self):
        resource = f"properties/{PROPERTY}"
        account = "accounts/10003"
        stream_resource = f"{resource}/dataStreams/{STREAM}"

        def read(url, **_):
            name = url.split("/", 4)[4]
            if name == resource:
                return {"name": resource, "account": account, "displayName": PRIVATE,
                        "propertyType": "PROPERTY_TYPE_ORDINARY", "serviceLevel": "GOOGLE_ANALYTICS_STANDARD"}
            if name == stream_resource:
                return {"name": stream_resource, "type": "WEB_DATA_STREAM", "webStreamData": {
                    "defaultUri": ga.CANONICAL + "/", "measurementId": ga.MEASUREMENT}}
            if name.endswith("/dataStreams"):
                return {"dataStreams": [{"name": stream_resource}]}
            if name.endswith("/dataRedactionSettings"):
                return {"emailRedactionEnabled": True, "queryParameterRedactionEnabled": True,
                        "queryParameterKeys": [*ga.REDACTION_KEYS, PRIVATE]}
            if name.endswith("/keyEvents"):
                return {"keyEvents": [{"eventName": "purchase"}, {"eventName": PRIVATE}]}
            if name.endswith("/customDimensions"):
                return {"customDimensions": [{"parameterName": k, "scope": "EVENT"} for k in ga.PARAMETERS]}
            if name.endswith("/metadata"):
                return {"dimensions": [{"apiName": f"customEvent:{k}"} for k in ga.PARAMETERS]}
            if name.endswith("/eventEditRules"):
                raise ga.AuditError("read_request_unavailable", 403)
            return {"name": name}

        evidence = ga.Evidence()
        ga.audit_analytics(Mock(read=read), PROPERTY, STREAM, evidence)
        rows = evidence.results
        for key in ("stream", "property", "exclusive_stream", "redaction", "customDimensions", "reporting_dimensions"):
            self.assertEqual(rows[key]["status"], "PASS", key)
        self.assertEqual(rows["eventEditRules"]["status"], "PENDENTE")
        self.assertEqual(rows["eventEditRules"]["http"], 403)
        self.assertEqual(rows["keyEvents"]["other_count"], 2)
        self.assertNotIn(PRIVATE, json.dumps(rows))

    def test_property_status_requires_ordinary_type_and_standard_service(self):
        name = f"properties/{PROPERTY}"
        valid = {"name": name, "propertyType": "PROPERTY_TYPE_ORDINARY", "serviceLevel": "GOOGLE_ANALYTICS_STANDARD"}
        for change, status in (({"serviceLevel": "GOOGLE_ANALYTICS_360"}, "FAIL"),
                               ({"propertyType": "PROPERTY_TYPE_ROLLUP"}, "FAIL"),
                               ({"serviceLevel": "SERVICE_LEVEL_UNSPECIFIED"}, "PENDENTE"),
                               ({"serviceLevel": None}, "PENDENTE"),
                               ({"deleteTime": "2026-12-21T00:00:00Z"}, "FAIL")):
            with self.subTest(change=change):
                api = Mock(read=Mock(side_effect=lambda url, **_: valid | change if url.endswith(name) else {}))
                evidence = ga.Evidence()
                ga.audit_analytics(api, PROPERTY, STREAM, evidence)
                self.assertEqual(evidence.results["property"]["status"], status)

    def test_tag_manager_checks_the_published_version_and_a_single_destination(self):
        container = {"path": CONTAINER_PATH, "publicId": ga.CONTAINER, "usageContext": ["web"], "name": PRIVATE}
        config = {"type": "ogt_cookie_settings", "parameter": [
            {"key": "isEnabled", "value": "true"}, {"key": "gaCookieUpdate", "value": "false"},
            {"key": "gaCookieExpiration", "value": "7884000"},
        ]}

        def read(url, **kwargs):
            if url.endswith(":lookup"):
                self.assertEqual(len(kwargs["params"]), 1)
                return container
            if url.endswith(":live"):
                return {"container": container, "containerVersionId": "3", "gtagConfig": [config],
                        "tag": [{"name": PRIVATE}]}
            if url.endswith("/destinations"):
                return {"destination": [{"destinationId": ga.MEASUREMENT, "name": PRIVATE}]}
            return {}

        evidence = ga.Evidence()
        ga.audit_gtm(Mock(read=read), evidence)
        rows = evidence.results
        self.assertEqual(rows["gtm_live_version"]["status"], "PASS")
        self.assertEqual(rows["gtm_destinations"]["status"], "PASS")
        self.assertEqual(rows["gtm_cookies"]["status"], "PENDENTE")
        self.assertTrue(rows["gtm_cookies"]["no_cookie_update"])
        self.assertNotIn(PRIVATE, json.dumps(rows))

    def test_published_controls_flag_divergence_and_do_not_guess_absent_values(self):
        config = {"type": "ogt_1p_data_v2", "parameter": [{"key": "isEnabled", "value": "true"}]}
        evidence = ga.Evidence()
        ga.version_controls({"gtagConfig": [config]}, evidence)
        self.assertEqual(evidence.results["gtm_user_provided_data"]["status"], "FAIL")
        self.assertEqual(evidence.results["gtm_transmission"]["status"], "PENDENTE")
        with self.assertRaisesRegex(ga.AuditError, "missing_or_ambiguous"):
            ga.tag_parameters([config, config], config["type"])

    def test_reports_filter_the_stream_and_do_not_echo_unknown_names_or_values(self):
        api = Mock()
        api.read.return_value = {"rows": [row("page_view", 2), row(PRIVATE, 3)], "rowCount": 2}
        live = ga.realtime(api, PROPERTY, STREAM, 15)
        self.assertEqual(live["events"]["page_view"], 2)
        self.assertEqual(live["other_events"], 3)
        params = api.read.call_args.kwargs["report"]
        self.assertEqual(params["dimensionFilter"], ga.dimension_filter("streamId", STREAM))
        self.assertEqual(params["minuteRanges"][0]["startMinutesAgo"], 14)
        self.assertNotIn(PRIVATE, json.dumps(live))
        api.read.return_value = {"rows": [row("pt-BR", 2), row(PRIVATE, 1), row("(not set)", 1)], "rowCount": 3}
        result = ga.dimensions_report(api, PROPERTY, STREAM, date(2026, 12, 21))
        self.assertEqual(result["page_language"], {"status": "FAIL", "priority": "alta",
                                                  "expected": 2, "unset": 1, "other": 1})
        self.assertNotIn(PRIVATE, json.dumps(result))

    def test_empty_and_thresholded_reports_cannot_confirm_dimensions(self):
        api = Mock()
        api.read.return_value = {}
        day = date(2026, 12, 21)
        self.assertEqual(ga.dimensions_report(api, PROPERTY, STREAM, day)["page_language"]["status"], "PENDENTE")
        api.read.return_value = {"metadata": {"subjectToThresholding": True}}
        evidence = ga.dimensions_report(api, PROPERTY, STREAM, day)
        self.assertEqual(evidence["page_language"]["reason"], "report_metadata_indicates_partial_results")
        api.read.return_value = {"rows": [row("pt-BR", 1)], "metadata": {"dataTruncationReasons": [{}]}}
        evidence = ga.dimensions_report(api, PROPERTY, STREAM, day)
        self.assertEqual(evidence["page_language"]["status"], "PENDENTE")

    def test_realtime_comparison_requires_an_explicit_allowlisted_event_and_count(self):
        expected = [ga.event_expectation("page_view=1"), ga.event_expectation("other=0")]
        report = {"events": {"page_view": 1}, "other_events": 2}
        self.assertEqual(ga.compare_counts(report, expected), {
            "page_view": {"status": "PASS", "expected": 1, "observed": 1},
            "other": {"status": "FAIL", "expected": 0, "observed": 2},
        })
        for invalid in ("page_view=-1", "page_view", f"{PRIVATE}=1"):
            with self.subTest():
                with self.assertRaises(ga.argparse.ArgumentTypeError):
                    ga.event_expectation(invalid)

    def test_cli_separates_invalid_arguments_from_confirmed_divergence(self):
        args = ["ga4_audit.py", "--token-file", "fixture.json", "--property", PROPERTY, "--stream", STREAM]
        fake = Mock()
        with patch.object(ga.sys, "argv", [*args, "realtime", "--expect", "unknown=0"]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as invalid:
                ga.main()
        self.assertEqual(invalid.exception.code, 2)
        with (patch.object(ga.sys, "argv", [*args, "audit"]), patch.object(ga, "GoogleReadOnly", return_value=fake),
              patch.object(ga, "audit", return_value={"property": {"status": "FAIL"}}), redirect_stdout(io.StringIO())):
            self.assertEqual(ga.main(), 4)
        fake.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
