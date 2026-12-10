"""Fail closed on missing gateway IAM identifiers in a protected Full release."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
from pathlib import Path


UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z")
NAMES = ("TF_VAR_gateway_client_id", "TF_VAR_gateway_caller_object_id")


def digest(values: dict[str, str]) -> str:
    identifiers = []
    for name in NAMES:
        value = values.get(name, "")
        if not UUID.fullmatch(value) or int(value.replace("-", ""), 16) == 0:
            raise ValueError("Gateway Entra identifiers must both be configured as nonzero UUIDs")
        identifiers.append(value.lower())
    return hashlib.sha256(("\n".join(identifiers) + "\n").encode()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expected-digest")
    args = parser.parse_args()
    actual = digest(os.environ)
    if args.expected_digest is not None and actual != args.expected_digest:
        raise ValueError("Gateway Entra identifiers changed after the reviewed Terraform plan")
    if args.output is not None:
        with args.output.open("a", encoding="utf-8") as stream:
            stream.write(f"gateway_ids_digest={actual}\n")


if __name__ == "__main__":
    main()
