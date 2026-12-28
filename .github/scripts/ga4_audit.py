"""Local, read-only GA4 and GTM audit. Print only projected evidence."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
ADMIN = "https://analyticsadmin.googleapis.com"
DATA = "https://analyticsdata.googleapis.com/v1beta"
GTM = "https://tagmanager.googleapis.com/tagmanager/v2"
TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = frozenset({"https://www.googleapis.com/auth/analytics.readonly",
                    "https://www.googleapis.com/auth/tagmanager.readonly"})
CANONICAL = "https://rodrioliveira.com"
MEASUREMENT = "G-2FV9XXP4RE"
CONTAINER = "GTM-N7BRSN67"
EVENTS = ("page_view", "file_download", "book_download_intent", "professional_link_click",
          "user_engagement", "session_start", "first_visit")
PARAMETERS = {
    "page_language": ("page_view", {"pt-BR", "en", "es-419"}),
    "visit_context": ("page_view", {"browser", "pwa"}),
    "content_type": ("page_view", {"page", "resume", "article"}),
    "destination": ("professional_link_click", {"github", "linkedin", "nuget", "hashnode", "medium"}),
    "resume_language": ("file_download", {"pt-BR", "en", "es-419"}),
}
REDACTION_KEYS = {"q", "search", "email", "name", "phone", "token", "access_token", "subscriptionid", "code"}
SHARING_FIELDS = ("sharingWithGoogleSupportEnabled", "sharingWithGoogleAssignedSalesEnabled",
                  "sharingWithGoogleProductsEnabled", "sharingWithOthersEnabled")
ENHANCED_FEATURES = ("scrollsEnabled", "outboundClicksEnabled", "siteSearchEnabled", "videoEngagementEnabled",
                     "fileDownloadsEnabled", "pageChangesEnabled", "formInteractionsEnabled")


class AuditError(Exception):
    """An error with a constant sanitized reason and optional HTTP status."""

    def __init__(self, reason, status=None):
        super().__init__(reason)
        self.reason = reason
        self.status = status


def saved_user(token_path):
    path = token_path.resolve()
    if path.is_relative_to(ROOT):
        raise AuditError("credential_must_be_outside_checkout")
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise AuditError("credential_unavailable") from None
    if not isinstance(info, dict) or info.get("type", "authorized_user") != "authorized_user":
        raise AuditError("expected_existing_user_oauth")
    scopes = info.get("scopes")
    if isinstance(scopes, str):
        scopes = scopes.split()
    if not isinstance(scopes, list) or any(not isinstance(scope, str) for scope in scopes) or set(scopes) != SCOPES:
        raise AuditError("saved_oauth_scopes_must_match_readonly_allowlist")
    if info.get("token_uri", TOKEN_URI) != TOKEN_URI:
        raise AuditError("unexpected_oauth_endpoint")
    return info


class GoogleReadOnly:
    def __init__(self, token_path):
        from google.auth.exceptions import GoogleAuthError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        import requests

        info = saved_user(token_path)
        self.session = requests.Session()
        self.session.trust_env = False
        self.request_error = requests.RequestException
        try:
            self.credentials = Credentials.from_authorized_user_info(info, scopes=sorted(SCOPES))
            # Use a fresh access token scoped by this request, without rewriting the local file.
            self.session.max_redirects = 0
            self.credentials.refresh(Request(self.session))
        except (GoogleAuthError, requests.RequestException, ValueError):
            self.session.close()
            raise AuditError("oauth_refresh_failed") from None
        granted = self.credentials.granted_scopes
        if granted is not None and set(granted) != SCOPES:
            self.session.close()
            raise AuditError("returned_oauth_scopes_must_match_readonly_allowlist")

    def close(self):
        self.session.close()

    def read(self, url, *, params=None, report=None):
        permitted_get = url.startswith((ADMIN + "/v1beta/", ADMIN + "/v1alpha/", GTM + "/", DATA + "/"))
        permitted_report = re.fullmatch(re.escape(DATA) + r"/properties/[0-9]+:run(?:Realtime)?Report", url)
        if not permitted_get or (report is not None and not permitted_report):
            raise AuditError("endpoint_outside_read_policy")
        headers = {"Accept": "application/json"}
        self.credentials.apply(headers)
        for delay in (2, 4, 8, None):
            try:
                with self.session.request("GET" if report is None else "POST", url, params=params,
                                          json=report, headers=headers, timeout=(10, 30),
                                          allow_redirects=False) as response:
                    status = response.status_code
                    if status == 200:
                        value = response.json()
                        if not isinstance(value, dict):
                            raise AuditError("unexpected_response_shape", status)
                        return value
            except (self.request_error, ValueError):
                raise AuditError("response_or_transport_error") from None
            if status not in (429, 500, 502, 503, 504) or delay is None:
                raise AuditError("read_request_unavailable", status)
            time.sleep(delay)


def pages(api, url, field):
    items, seen = [], set()
    params = {}
    while True:
        doc = api.read(url, params=params)
        page = doc.get(field, [])
        if not isinstance(page, list) or any(not isinstance(item, dict) for item in page):
            raise AuditError("invalid_page_shape")
        items.extend(page)
        next_page = doc.get("nextPageToken")
        if not next_page:
            return items
        if not isinstance(next_page, str) or next_page in seen or len(seen) >= 100:
            raise AuditError("pagination_incomplete")
        seen.add(next_page)
        params = {"pageToken": next_page}


def expected(value, target):
    return value == target if type(value) is type(target) else None


def all_known(values):
    values = tuple(values)
    if False in values:
        return False
    return None if None in values else True


class Evidence:
    def __init__(self):
        self.results = {}

    def check(self, name, priority, result):
        self.results[name] = {"status": {True: "PASS", False: "FAIL", None: "PENDENTE"}[result],
                              "priority": priority}
        return self.results[name]

    def collect(self, name, priority, source, project):
        try:
            valid, facts = project(source())
            self.check(name, priority, valid).update(facts)
        except AuditError as error:
            row = self.check(name, priority, None)
            row["reason"] = error.reason
            if error.status is not None:
                row["http"] = error.status
        except (AttributeError, KeyError, TypeError, ValueError):
            self.check(name, priority, None)["reason"] = "unexpected_response_shape"


def flag_set(doc, fields, target):
    values = [expected(doc.get(field), target) for field in fields]
    return all_known(values), {"confirmed": values.count(True), "divergent": values.count(False),
                               "unreported": values.count(None)}


def proto_flags(doc, resource, fields):
    # These fields are plain bool in the API's proto3 resources. A named resource
    # omits false defaults in ProtoJSON. Other absent/unrecognized fields stay unknown.
    if doc.get("name") != resource:
        raise AuditError("expected_named_resource")
    return {field: doc.get(field, False) for field in fields}


def retention(doc, resource):
    flags = proto_flags(doc, resource, ("resetUserDataOnNewActivity",))
    matches = {"events_two_months": expected(doc.get("eventDataRetention"), "TWO_MONTHS"),
               "users_two_months": expected(doc.get("userDataRetention"), "TWO_MONTHS"),
               "no_activity_reset": expected(flags["resetUserDataOnNewActivity"], False)}
    return all_known(matches.values()), matches


def enhanced_measurement(doc, resource):
    flags = proto_flags(doc, resource, ("streamEnabled", *ENHANCED_FEATURES))
    disabled = expected(flags["streamEnabled"], False)
    return disabled, {
        "stream_enabled": None if disabled is None else not disabled,
        "underlying_options_enabled": sum(flags[field] is True for field in ENHANCED_FEATURES),
    }


def redaction(doc):
    keys = doc.get("queryParameterKeys", [])
    if not isinstance(keys, list) or any(not isinstance(key, str) for key in keys):
        raise AuditError("unexpected_response_shape")
    covered = len(REDACTION_KEYS.intersection(key.lower() for key in keys))
    matches = {"email_enabled": expected(doc.get("emailRedactionEnabled"), True),
               "query_enabled": expected(doc.get("queryParameterRedactionEnabled"), True)}
    return all_known([*matches.values(), covered == len(REDACTION_KEYS)]), {**matches, "keys_covered": covered}


def key_events(items):
    names = {item.get("eventName") for item in items if isinstance(item.get("eventName"), str)}
    # Key events are a separate reporting classification. The frontend does not require any.
    return True, {"count": len(items), "contract_events_marked": sorted(names.intersection(EVENTS)),
                  "purchase_present": "purchase" in names,
                  "other_count": len(items) - sum(item.get("eventName") in EVENTS for item in items)}


def count(items):
    return True, {"count": len(items)}


def expected_empty(items):
    return not items, {"count": len(items)}


def enum(doc, field, options):
    value = doc.get(field)
    return value if value in options else None


def property_links(api, beta, alpha, evidence):
    links = {"googleAdsLinks": beta, "adSenseLinks": alpha, "displayVideo360AdvertiserLinks": alpha,
             "searchAds360Links": alpha, "firebaseLinks": beta, "bigQueryLinks": alpha,
             "displayVideo360AdvertiserLinkProposals": alpha}
    for key, base in links.items():
        evidence.collect(key, "alta", lambda: pages(api, f"{base}/{key}", key), expected_empty)


def stream_identity(doc, resource):
    web = doc.get("webStreamData", {})
    checks = {"web": doc.get("type") == "WEB_DATA_STREAM",
              "canonical": web.get("defaultUri") in (CANONICAL, CANONICAL + "/"),
              "measurement_matches": web.get("measurementId") == MEASUREMENT}
    return doc.get("name") == resource and all(checks.values()), checks


def audit_analytics(api, property_id, stream_id, evidence):
    resource = f"properties/{property_id}"
    beta, alpha = (f"{ADMIN}/{version}/{resource}" for version in ("v1beta", "v1alpha"))
    stream_resource = f"{resource}/dataStreams/{stream_id}"
    stream = f"{alpha}/dataStreams/{stream_id}"
    prop = {}

    def property_identity(doc):
        valid = all_known((expected(doc.get("name"), resource), not doc.get("deleteTime")))
        if valid:
            prop.update(doc)
        kind = enum(doc, "propertyType", ("PROPERTY_TYPE_ORDINARY", "PROPERTY_TYPE_SUBPROPERTY", "PROPERTY_TYPE_ROLLUP"))
        service = enum(doc, "serviceLevel", ("GOOGLE_ANALYTICS_STANDARD", "GOOGLE_ANALYTICS_360"))
        checks = {"ordinary": expected(kind, "PROPERTY_TYPE_ORDINARY"),
                  "standard": expected(service, "GOOGLE_ANALYTICS_STANDARD")}
        return all_known((valid, *checks.values())), checks

    def dimensions(items):
        matched = {item.get("parameterName") for item in items if item.get("scope") == "EVENT"
                   and item.get("parameterName") in PARAMETERS}
        return matched == PARAMETERS.keys(), {"expected_event_scope": len(matched), "total": len(items)}

    def reporting_dimensions(doc):
        registered = {item.get("apiName") for item in doc.get("dimensions", [])}
        available = sum(f"customEvent:{name}" in registered for name in PARAMETERS)
        return available == len(PARAMETERS), {"available": available}

    evidence.collect("property", "critica", lambda: api.read(beta), property_identity)
    evidence.collect("stream", "critica", lambda: api.read(f"{beta}/dataStreams/{stream_id}"),
                     lambda doc: stream_identity(doc, stream_resource))
    evidence.collect("exclusive_stream", "alta", lambda: pages(api, f"{beta}/dataStreams", "dataStreams"),
                     lambda items: (len(items) == 1 and items[0].get("name") == stream_resource, {"count": len(items)}))
    evidence.collect("retention", "alta", lambda: api.read(f"{beta}/dataRetentionSettings"),
                     lambda doc: retention(doc, resource + "/dataRetentionSettings"))
    evidence.collect("enhanced_measurement", "critica", lambda: api.read(f"{stream}/enhancedMeasurementSettings"),
                     lambda doc: enhanced_measurement(doc, stream_resource + "/enhancedMeasurementSettings"))
    evidence.collect("redaction", "alta", lambda: api.read(f"{stream}/dataRedactionSettings"), redaction)
    evidence.collect("signals", "alta", lambda: api.read(f"{alpha}/googleSignalsSettings"),
                     lambda doc: enum_comparison(doc, "state", "GOOGLE_SIGNALS_DISABLED", "GOOGLE_SIGNALS_ENABLED"))
    provided_fields = ("userProvidedDataCollectionEnabled", "automaticallyDetectedDataCollectionEnabled")
    evidence.collect("user_provided_data", "critica", lambda: api.read(f"{alpha}/userProvidedDataSettings"),
                     lambda doc: flag_set(proto_flags(doc, resource + "/userProvidedDataSettings", provided_fields),
                                          provided_fields, False))
    account = prop.get("account")
    if isinstance(account, str) and re.fullmatch(r"accounts/[0-9]+", account):
        evidence.collect("account_sharing", "alta", lambda: api.read(f"{ADMIN}/v1beta/{account}/dataSharingSettings"),
                         lambda doc: flag_set(proto_flags(doc, account + "/dataSharingSettings", SHARING_FIELDS),
                                              SHARING_FIELDS, False))
    else:
        evidence.check("account_sharing", "alta", None)["reason"] = "account_not_verified"

    for key, base, project, priority in (
        ("customDimensions", beta, dimensions, "alta"), ("customMetrics", beta, count, "informativa"),
        ("keyEvents", beta, key_events, "informativa"), ("eventCreateRules", stream, expected_empty, "alta"),
        ("eventEditRules", stream, expected_empty, "alta"), ("audiences", alpha, count, "informativa"),
        ("channelGroups", alpha, count, "informativa"), ("calculatedMetrics", alpha, count, "informativa"),
        ("reportingDataAnnotations", alpha, count, "informativa"),
    ):
        evidence.collect(key, priority, lambda: pages(api, f"{base}/{key}", key), project)
    property_links(api, beta, alpha, evidence)
    evidence.collect("reporting_identity", "informativa", lambda: api.read(f"{alpha}/reportingIdentitySettings"),
                     lambda doc: enum_info(doc, "reportingIdentity", ("BLENDED", "OBSERVED", "DEVICE_BASED")))
    evidence.collect("attribution", "informativa", lambda: api.read(f"{alpha}/attributionSettings"),
                     lambda doc: enum_info(doc, "reportingAttributionModel", ("PAID_AND_ORGANIC_CHANNELS_DATA_DRIVEN",
                                 "PAID_AND_ORGANIC_CHANNELS_LAST_CLICK", "GOOGLE_PAID_CHANNELS_LAST_CLICK")))
    evidence.collect("reporting_dimensions", "alta", lambda: api.read(f"{DATA}/{resource}/metadata"), reporting_dimensions)


def enum_comparison(doc, field, target, alternative):
    value = enum(doc, field, (target, alternative))
    return expected(value, target), {"state": value}


def enum_info(doc, field, options):
    value = enum(doc, field, options)
    return (None if value is None else True), {"configuration_read": value is not None}


def tag_parameters(configs, kind):
    matching = [item for item in configs if item.get("type") == kind]
    if len(matching) != 1:
        raise AuditError("published_configuration_missing_or_ambiguous")
    parameters = matching[0].get("parameter", [])
    values = {item["key"]: item.get("value") for item in parameters}
    if len(values) != len(parameters):
        raise AuditError("published_configuration_missing_or_ambiguous")
    return values


def cookie_override(fields):
    expires = fields.get("gaCookieExpiration")
    duration = {"7776000": "exactly_90_days_if_seconds", "7884000": "nominal_three_months_if_seconds"}.get(expires)
    enabled = expected(fields.get("isEnabled"), "true")
    no_update = expected(fields.get("gaCookieUpdate"), "false")
    return all_known([enabled, no_update, True if duration == "exactly_90_days_if_seconds" else None]), {
        "override_enabled": enabled, "no_cookie_update": no_update, "duration_interpretation": duration,
        "requires_runtime_confirmation": True,
    }


def version_controls(live, evidence):
    checks = (
        ("gtm_automatic_events", "alta", "ogt_auto_events", {
            "enableOutboundClick": "false", "enableScroll": "false", "enableDownload": "false",
            "enableHistoryEvents": "false", "enableForm": "false", "enableVideo": "false"}),
        ("gtm_user_provided_data", "critica", "ogt_1p_data_v2", {"isEnabled": "false"}),
        ("gtm_consent_override", "critica", "ogt_dma", {"delegationMode": "OFF", "dmaDefault": "DENIED"}),
        ("gtm_transmission", "critica", "ogt_dtc", {"level": "noAdvertising", "preventAnalytics": "true",
                                                  "restrictAdvertisingTransmission": "true", "preventAllConsent": "true"}),
    )

    def compare(flags, contract):
        matches = [expected(flags.get(key), value) for key, value in contract.items()]
        return all_known(matches), {"confirmed": matches.count(True), "divergent": matches.count(False),
                                    "unreported": matches.count(None)}

    configs = live.get("gtagConfig", [])
    for key, priority, kind, contract in checks:
        evidence.collect(key, priority, lambda: tag_parameters(configs, kind), lambda values: compare(values, contract))
    evidence.collect("gtm_cookies", "alta", lambda: tag_parameters(configs, "ogt_cookie_settings"), cookie_override)


def audit_gtm(api, evidence, *, preflight=False):
    lookup = f"{GTM}/accounts/containers:lookup"
    container, live = {}, {}

    def match(doc):
        resource = doc.get("path", "")
        valid = doc.get("publicId") == CONTAINER and re.fullmatch(r"accounts/[0-9]+/containers/[0-9]+", resource)
        if valid:
            container.update(doc)
        return bool(valid), {"web_context": "web" in doc.get("usageContext", [])}

    def version(doc):
        number = doc.get("containerVersionId")
        inventory = {key: len(doc.get(key, [])) for key in
                     ("tag", "trigger", "variable", "gtagConfig", "customTemplate", "client", "transformation", "zone")}
        valid = isinstance(number, str) and number.isdigit() and doc.get("container", {}).get("publicId") == CONTAINER
        if valid:
            live.update(doc)
            evidence.check("gtm_published_tag_inventory", "alta", inventory["tag"] == 1 and not any(
                inventory[key] for key in ("customTemplate", "client", "transformation", "zone")))
        return (True if number == "3" else None) if valid else False, {
            "matches_reviewed_version_number": number == "3", "inventory": inventory}

    def destinations(items):
        covered = sum(item.get("destinationId") == MEASUREMENT for item in items)
        return len(items) == 1 and covered == 1, {"count": len(items), "expected_destination": covered == 1}

    evidence.collect("gtm_container", "alta", lambda: api.read(lookup, params={"tagId": CONTAINER}), match)
    if not container:
        if preflight:
            return
        for key in ("gtm_live_version", "gtm_destinations", "gtm_destination_lookup", "gtm_version_headers",
                    "gtm_environments", "gtm_workspaces"):
            evidence.check(key, "alta", None)["reason"] = "container_not_verified"
        version_controls(live, evidence)
        return
    base = f"{GTM}/{container['path']}"
    evidence.collect("gtm_live_version", "alta", lambda: api.read(f"{base}/versions:live"), version)
    evidence.collect("gtm_destinations", "alta", lambda: pages(api, f"{base}/destinations", "destination"), destinations)
    if preflight:
        return
    version_controls(live, evidence)
    evidence.collect("gtm_destination_lookup", "alta", lambda: api.read(lookup, params={"destinationId": MEASUREMENT}),
                     lambda doc: (doc.get("path") == container["path"], {}))
    for label, path, key in (("gtm_version_headers", "version_headers", "containerVersionHeader"),
                             ("gtm_environments", "environments", "environment"), ("gtm_workspaces", "workspaces", "workspace")):
        evidence.collect(label, "informativa", lambda: pages(api, f"{base}/{path}", key), count)


def audit(api, property_id, stream_id):
    evidence = Evidence()
    local = (ROOT / "assets/js/analytics.mjs").read_text(encoding="utf-8")
    config = re.search(r'measurementId: "([^"]*)",\s*enabled: (true|false),\s*'
                       r'approvedBrowser: "([^"]*)",\s*approvedInstalled: false,', local)
    evidence.check("candidate_config", "critica", bool(config and config.groups() in (
        ("", "false", ""), (MEASUREMENT, "true", "159"))))
    audit_analytics(api, property_id, stream_id, evidence)
    audit_gtm(api, evidence)
    return evidence.results


def preflight(api, property_id, stream_id):
    evidence = Evidence()
    stream = f"properties/{property_id}/dataStreams/{stream_id}"
    evidence.collect("stream", "critica", lambda: api.read(f"{ADMIN}/v1beta/{stream}"),
                     lambda doc: stream_identity(doc, stream))
    audit_gtm(api, evidence, preflight=True)
    return evidence.results


def dimension_filter(name, value):
    return {"filter": {"fieldName": name, "stringFilter": {"matchType": "EXACT", "value": value, "caseSensitive": True}}}


def report_rows(api, url, body, page_size):
    rows = []
    for offset in range(0, 100_000, page_size):
        if offset and url.endswith(":runRealtimeReport"):
            raise AuditError("realtime_report_truncated")
        request = {**body, "limit": str(page_size)}
        if offset:
            request["offset"] = str(offset)
        doc = api.read(url, report=request)
        batch = doc.get("rows", [])
        metadata = doc.get("metadata", {})
        if any(metadata.get(field) for field in ("subjectToThresholding", "dataLossFromOtherRow", "samplingMetadatas",
                                                  "dataTruncationReasons")):
            raise AuditError("report_metadata_indicates_partial_results")
        try:
            rows.extend((row["dimensionValues"][0]["value"], int(row["metricValues"][0]["value"])) for row in batch)
        except (IndexError, KeyError, TypeError, ValueError):
            raise AuditError("unexpected_response_shape") from None
        total = doc.get("rowCount", len(batch))
        if len(rows) >= total:
            return rows
        if len(batch) != page_size:
            raise AuditError("report_truncated")
    raise AuditError("pagination_incomplete")


def realtime(api, property_id, stream_id, minutes):
    url = f"{DATA}/properties/{property_id}:runRealtimeReport"
    rows = report_rows(api, url, {"dimensions": [{"name": "eventName"}], "metrics": [{"name": "eventCount"}],
                                 "dimensionFilter": dimension_filter("streamId", stream_id),
                                 "minuteRanges": [{"startMinutesAgo": minutes - 1, "endMinutesAgo": 0}]}, 10_000)
    counts = {name: 0 for name in EVENTS}
    for name, value in rows:
        if name in counts:
            counts[name] += value
    return {"minutes": minutes, "events": counts, "other_events": sum(value for name, value in rows if name not in counts)}


def dimensions_report(api, property_id, stream_id, day):
    evidence = Evidence()
    url = f"{DATA}/properties/{property_id}:runReport"
    for name, (event, allowed) in PARAMETERS.items():
        body = {"dimensions": [{"name": f"customEvent:{name}"}], "metrics": [{"name": "eventCount"}],
                "dimensionFilter": {"andGroup": {"expressions": [dimension_filter("streamId", stream_id),
                                                                 dimension_filter("eventName", event)]}},
                "dateRanges": [{"startDate": day.isoformat(), "endDate": day.isoformat()}]}

        def project(rows):
            present = sum(value for key, value in rows if key in allowed)
            missing = sum(value for key, value in rows if key in ("", "(not set)"))
            other = sum(value for key, value in rows if key not in allowed and key not in ("", "(not set)"))
            return (not (missing or other) if rows else None), {"expected": present, "unset": missing, "other": other}

        evidence.collect(name, "alta", lambda: report_rows(api, url, body, 1000), project)
    return evidence.results


def numeric_id(value):
    if not re.fullmatch(r"[0-9]+", value):
        raise argparse.ArgumentTypeError("expected a numeric ID")
    return value


def event_expectation(value):
    name, separator, total = value.partition("=")
    if name not in (*EVENTS, "other") or not separator or not re.fullmatch(r"[0-9]{1,12}", total):
        raise argparse.ArgumentTypeError("expected a known event or other followed by =COUNT")
    return name, int(total)


def compare_counts(report, expectations):
    counts = {**report["events"], "other": report["other_events"]}
    return {name: {"status": "PASS" if counts[name] == total else "FAIL", "expected": total,
                   "observed": counts[name]} for name, total in expectations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_token = Path(os.environ["LOCALAPPDATA"]) / "portfolio-analytics/token.json" if "LOCALAPPDATA" in os.environ else None
    parser.add_argument("--token-file", type=Path, default=default_token)
    parser.add_argument("--property", required=True, type=numeric_id)
    parser.add_argument("--stream", required=True, type=numeric_id)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("audit")
    commands.add_parser("preflight", help="Reconfirm only the authorized stream, live GTM version and destination")
    live = commands.add_parser("realtime")
    live.add_argument("--minutes", type=int, choices=range(1, 31), default=10, metavar="1..30")
    live.add_argument("--expect", action="append", type=event_expectation, default=[], metavar="EVENT=COUNT")
    historical = commands.add_parser("dimensions")
    historical.add_argument("--date", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    if args.token_file is None:
        parser.error("--token-file is required outside Windows")
    if args.command == "realtime" and len(dict(args.expect)) != len(args.expect):
        parser.error("each realtime expectation must be unique")
    api = None
    try:
        api = GoogleReadOnly(args.token_file)
        if args.command == "audit":
            output = audit(api, args.property, args.stream)
        elif args.command == "preflight":
            output = preflight(api, args.property, args.stream)
        elif args.command == "realtime":
            output = realtime(api, args.property, args.stream, args.minutes)
            if args.expect:
                output["comparison"] = compare_counts(output, args.expect)
        else:
            output = dimensions_report(api, args.property, args.stream, args.date)
        print(json.dumps(output, ensure_ascii=True, indent=2, sort_keys=True))
    except AuditError as error:
        print(json.dumps({"error": error.reason, "http": error.status}), file=sys.stderr)
        return 1
    except Exception:
        # Library errors can contain raw response bodies, URLs or credential paths.
        print('{"error":"audit_execution_failed"}', file=sys.stderr)
        return 1
    finally:
        if api is not None:
            api.close()
    checked = output.get("comparison", {}) if args.command == "realtime" else output
    statuses = {row["status"] for row in checked.values()}
    return 4 if "FAIL" in statuses else 3 if "PENDENTE" in statuses else 0


if __name__ == "__main__":
    sys.exit(main())
