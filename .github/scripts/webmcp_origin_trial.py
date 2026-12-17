"""Render the public, first-party Chrome WebMCP token into static HTML."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from site_domain import ROOT, load_domain_config

CONFIG = ROOT / ".github/webmcp-origin-trial.json"
CHARSET = '  <meta charset="utf-8">\n'
REGISTER_SCRIPT = '<script type="module" src="/assets/js/webmcp.js"></script>'
GENERATED_META = re.compile(r'(?m)^  <meta http-equiv="origin-trial" content="[^"\r\n]*">\n')


def load_trial(path: Path = CONFIG) -> tuple[str | None, datetime | None]:
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or set(config) != {"token", "expiresAt"}:
        raise ValueError("Invalid WebMCP Origin Trial configuration")
    token, expected_expiry = config["token"], config["expiresAt"]
    if token is None and expected_expiry is None:
        return None, None
    if not isinstance(token, str) or not isinstance(expected_expiry, str):
        raise ValueError("WebMCP Origin Trial token and expiry must be set together")

    # Chromium tokens encode a version byte, 64-byte signature, 4-byte payload
    # size and UTF-8 JSON. Chrome validates the signature at navigation time.
    try:
        raw = base64.b64decode(token, validate=True)
        if len(raw) <= 69 or raw[0] not in (2, 3) or int.from_bytes(raw[65:69], "big") != len(raw) - 69:
            raise ValueError("Invalid token envelope")
        payload = json.loads(raw[69:].decode("utf-8"))
    except ValueError as error:
        raise ValueError("Malformed Chrome Origin Trial token") from error
    if not isinstance(payload, dict) or payload.get("feature") != "WebMCP":
        raise ValueError("Chrome Origin Trial token must enable WebMCP")
    canonical_origin = load_domain_config()["canonicalOrigin"] + ":443"
    if (payload.get("origin") != canonical_origin or payload.get("isThirdParty", False) is not False
            or payload.get("isSubdomain", False) is not False):
        raise ValueError("WebMCP Origin Trial token must target the exact first-party canonical origin")
    expiry = payload.get("expiry")
    if type(expiry) is not int or not 0 < expiry <= 253_402_300_799:
        raise ValueError("WebMCP Origin Trial token has an invalid expiry")
    expires_at = datetime.fromtimestamp(expiry, timezone.utc)
    if expires_at.isoformat().replace("+00:00", "Z") != expected_expiry:
        raise ValueError("WebMCP Origin Trial token expiry differs from the configuration")
    return token, expires_at


def meta_line() -> str:
    token, _ = load_trial()
    return f'  <meta http-equiv="origin-trial" content="{token}">\n' if token else ""


def synchronize_meta(source: str, meta: str) -> str:
    source = GENERATED_META.sub("", source)
    if not meta or REGISTER_SCRIPT not in source:
        return source
    if CHARSET not in source:
        raise ValueError("Missing charset before the WebMCP registration script")
    return source.replace(CHARSET, CHARSET + meta, 1)
