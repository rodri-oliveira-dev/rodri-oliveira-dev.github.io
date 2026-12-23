"""Verify the public analytics control without changing Cloudflare or sending analytics."""

import argparse
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from uuid import UUID

from release_http import CF_RAY, NoRedirect, USER_AGENT, single_matching_header
from site_domain import load_domain_config


STATE = "/api/analytics/state"
PROBE = "/api/analytics/probe"
ALLOW = "portfolio-analytics-v1"
POLICY_HEADER = "X-Portfolio-Analytics-Policy"
ALLOW_HEADER = "X-Portfolio-Analytics"
PWA_HEADER = "X-Portfolio-Analytics-PWA"
WORKER = Path(__file__).resolve().parents[2] / "edge/cloudflare-worker/wrangler.jsonc"


def read_state(opener, origin, path, method, headers):
    request = Request(origin + path, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache", **headers},
                      method=method)
    try:
        response = opener.open(request, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        return response.status, response.headers


def matches(status, headers, expected, policy, denied_status=404, pwa=False):
    status_code = 204 if expected else denied_status
    return (status == status_code
            and headers.get_all("Cache-Control", []) == ["no-store"]
            and headers.get_all(POLICY_HEADER, []) == (["v1"] if policy else [])
            and headers.get_all(ALLOW_HEADER, []) == ([ALLOW] if expected else [])
            and headers.get_all(PWA_HEADER, []) == (["allow-v1"] if pwa else [])
            and not any(headers.get_all(name) for name in ("Location", "Set-Cookie"))
            and headers.get("CF-Cache-Status", "").upper() not in {"HIT", "STALE", "UPDATING", "REVALIDATED"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", choices=("baseline", "deny", "allow"),
                        help="baseline expects the legacy 404 with no policy marker")
    parser.add_argument("--pwa", action="store_true", help="also require the independently authorized PWA rollout")
    parser.add_argument("--wait-seconds", type=int, choices=range(0, 121), default=0, metavar="0..120")
    args = parser.parse_args()
    if args.pwa and args.state != "allow":
        parser.error("--pwa requires allow")
    headers = {}
    override = os.environ.get("PORTFOLIO_ANALYTICS_VERSION_OVERRIDE")
    if override:
        try:
            version = str(UUID(override))
        except ValueError:
            parser.error("version override must be a UUID")
        worker_name = json.loads(WORKER.read_text(encoding="utf-8"))["name"]
        if not re.fullmatch(r"[a-z0-9-]+", worker_name):
            parser.error("unexpected Worker name")
        headers["Cloudflare-Workers-Version-Overrides"] = f'{worker_name}="{version}"'

    origin = load_domain_config()["canonicalOrigin"]
    opener = build_opener(NoRedirect())
    expects_policy = args.state != "baseline"
    started = time.monotonic()
    locations = set()
    consecutive = 0
    reads = 0
    check = "state"
    try:
        while True:
            status, response = read_state(opener, origin, STATE, "GET", headers)
            reads += 1
            ray = single_matching_header(response, "CF-Ray", CF_RAY)
            if ray:
                locations.add(ray.rsplit("-", 1)[-1])
            if ray and matches(status, response, args.state == "allow", expects_policy, pwa=args.pwa):
                consecutive += 1
            else:
                consecutive = 0
            if consecutive >= (2 if args.wait_seconds else 1):
                break
            if time.monotonic() - started + 5 > args.wait_seconds:
                raise ValueError("state did not converge")
            time.sleep(5)
        for check, path, method, extra, policy in (
            ("cookie", STATE, "GET", {"Cookie": "portfolio_fixture=1"}, expects_policy),
            ("query", STATE + "?fixture=1", "GET", {}, expects_policy),
            ("probe", PROBE, "POST", {}, False),
        ):
            status, response = read_state(opener, origin, path, method, headers | extra)
            legacy_query = args.state == "baseline" and check == "query"
            if not matches(status, response, expected=False, policy=policy, denied_status=400 if legacy_query else 404):
                raise ValueError("negative control failed")
    except (OSError, URLError, ValueError):
        print(json.dumps({"result": "FAIL", "phase": args.state, "check": check, "state_reads": reads,
                          "edge_locations": len(locations)}))
        return 1
    print(json.dumps({"result": "PASS", "phase": args.state, "state_reads": reads, "edge_locations": len(locations),
                      "elapsed_seconds": round(time.monotonic() - started, 2)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
