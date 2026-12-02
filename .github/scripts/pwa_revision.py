"""Deterministic PWA shell revision and release integrity check."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

SHELL_PATTERN = re.compile(r"const APP_SHELL = (\[[\s\S]*?\]);")
HASHES_PATTERN = re.compile(r"const APP_SHELL_HASHES = \{[\s\S]*?\};")
VERSION_PATTERN = re.compile(r'const CACHE_VERSION = "[^"]+";')
TEXT_SUFFIXES = {".css", ".html", ".js", ".mjs", ".webmanifest"}


def shell_paths(source: str) -> list[str]:
    match = SHELL_PATTERN.search(source)
    if not match:
        raise ValueError("Missing APP_SHELL")
    paths = json.loads(match.group(1))
    if not isinstance(paths, list) or len(paths) != len(set(paths)):
        raise ValueError("APP_SHELL must contain unique paths")
    for path in paths:
        if not isinstance(path, str) or not path.startswith("/") or "?" in path or "#" in path or ".." in path:
            raise ValueError("Unsafe APP_SHELL path")
    return paths


def public_file(root: Path, url_path: str) -> Path:
    relative = url_path.lstrip("/")
    if not relative or relative.endswith("/"):
        relative += "index.html"
    candidate = root / relative
    if not candidate.is_file() or candidate.is_symlink():
        raise FileNotFoundError(f"Missing public shell resource: {url_path}")
    return candidate


def normalize_shell_line_endings(root: Path) -> None:
    """Match Git's LF checkout before calculating bytes served by Pages."""
    source = (root / "sw.js").read_text(encoding="utf-8")
    for url_path in shell_paths(source):
        path = public_file(root, url_path)
        if path.suffix not in TEXT_SUFFIXES:
            continue
        original = path.read_bytes()
        normalized = original.replace(b"\r\n", b"\n")
        if normalized != original:
            path.write_bytes(normalized)


def worker_template(source: str) -> str:
    """Keep executable worker code while ignoring only generated revision data."""
    if len(HASHES_PATTERN.findall(source)) != 1 or len(VERSION_PATTERN.findall(source)) != 1:
        raise ValueError("Worker revision markers are missing or duplicated")
    without_hashes = HASHES_PATTERN.sub("const APP_SHELL_HASHES = __GENERATED__;", source)
    return VERSION_PATTERN.sub('const CACHE_VERSION = "__GENERATED__";', without_hashes)


def expected_source(root: Path) -> str:
    source = (root / "sw.js").read_text(encoding="utf-8")
    paths = shell_paths(source)
    digests = {
        path: hashlib.sha256(public_file(root, path).read_bytes()).hexdigest()
        for path in paths
    }
    hash_block = "const APP_SHELL_HASHES = " + json.dumps(digests, indent=2, ensure_ascii=False) + ";"
    if not HASHES_PATTERN.search(source):
        raise ValueError("Missing APP_SHELL_HASHES block")
    source = HASHES_PATTERN.sub(lambda _: hash_block, source, count=1)
    if not VERSION_PATTERN.search(source):
        raise ValueError("Missing CACHE_VERSION")
    normalized = VERSION_PATTERN.sub('const CACHE_VERSION = "__REVISION__";', source, count=1)
    revision = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return VERSION_PATTERN.sub(f'const CACHE_VERSION = "sha256-{revision}";', source, count=1)


def verify(root: Path) -> None:
    actual = (root / "sw.js").read_text(encoding="utf-8")
    for url_path in shell_paths(actual):
        path = public_file(root, url_path)
        if path.suffix in TEXT_SUFFIXES and b"\r\n" in path.read_bytes():
            raise ValueError("PWA shell text uses CRLF; run pwa_revision.py --write")
    if actual != expected_source(root):
        raise ValueError("PWA shell revision is stale; run pwa_revision.py --write")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.write:
        normalize_shell_line_endings(root)
        (root / "sw.js").write_text(expected_source(root), encoding="utf-8")
    else:
        verify(root)


if __name__ == "__main__":
    main()
