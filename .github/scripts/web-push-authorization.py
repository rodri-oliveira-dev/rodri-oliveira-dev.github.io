"""Validate the versioned owner decision before public Web Push processing."""

from __future__ import annotations

import json
import os
from pathlib import Path


REPOSITORY = "rodri-oliveira-dev/rodri-oliveira-dev.github.io"
ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "docs/privacy/web-push/operational-go.json"
DECISION = "owner-authorized-production-with-residual-risks"
ADR = "docs/adr/0025-harmonizar-releases-e-autorizacao-operacional.md"


def verify() -> None:
    if os.environ.get("GITHUB_REPOSITORY") != REPOSITORY:
        raise RuntimeError("Operational GO is restricted to the portfolio repository")
    record = json.loads(FILE.read_text(encoding="utf-8"))
    if (record.get("authorized") is not True
            or record.get("issue") != 167
            or record.get("decision") != DECISION
            or record.get("adr") != ADR):
        raise RuntimeError("Versioned Web Push operational authorization is absent")
    adr = ROOT / ADR
    if not adr.is_file() or DECISION not in adr.read_text(encoding="utf-8"):
        raise RuntimeError("The versioned owner decision is absent from ADR 0025")


if __name__ == "__main__":
    verify()
