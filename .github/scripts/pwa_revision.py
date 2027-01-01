"""Deterministic PWA shell revision and release integrity check."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from book_catalog import ROUTES as BOOK_ROUTES

SHELL_PATTERN = re.compile(r"const APP_SHELL = (\[[\s\S]*?\]);")
POLICY = Path(".github/pwa-shell-policy.json")
MAX_SHELL_BYTES = 5 * 1024 * 1024
MAX_SHELL_RESOURCE_BYTES = 2 * 1024 * 1024
HASHES_PATTERN = re.compile(r"const APP_SHELL_HASHES = \{[\s\S]*?\};")
VERSION_PATTERN = re.compile(r'const CACHE_VERSION = "[^"]+";')
TEXT_SUFFIXES = {".css", ".html", ".js", ".mjs", ".webmanifest"}
ARTICLE_CATALOGS = {"/artigos/", "/en/articles/", "/es/articulos/"}
RSS_PAGES = {route + "rss/" for route in ARTICLE_CATALOGS}
ARTICLE_MANIFEST = "/assets/data/authorial-articles.json"
OPTIONAL_SEARCH = {f"/assets/js/authorial-search-{lang}.mjs" for lang in ("pt-br", "en", "es-419")}
OPTIONAL_SEARCH_IMPORTERS = {"/assets/js/authorial.js", "/assets/js/webmcp-tools.mjs"}


def shell_paths(source: str) -> list[str]:
    match = SHELL_PATTERN.search(source)
    if not match:
        raise ValueError("Missing APP_SHELL")
    paths = json.loads(match.group(1))
    if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
        raise ValueError("APP_SHELL must contain string paths")
    if len(paths) != len(set(paths)):
        raise ValueError("APP_SHELL must contain unique paths")
    for path in paths:
        if not safe_path(path):
            raise ValueError("Unsafe APP_SHELL path")
    return paths


def safe_path(path: str) -> bool:
    return (isinstance(path, str) and path.startswith("/") and not path.startswith("//")
            and not any(char in path for char in ("?", "#", "\\", "%", ":"))
            and (path == "/" or not any(part in (".", "..", "") for part in path[1:].rstrip("/").split("/")))
            and re.fullmatch(r"/[A-Za-z0-9_./-]*", path) is not None)


def policy_paths(root: Path, policy_root: Path | None = None) -> list[str]:
    policy = json.loads(((policy_root or root) / POLICY).read_text(encoding="utf-8"))
    if set(policy) != {"schema_version", "institutional", "fallbacks", "excluded_redirects", "assets"} or policy["schema_version"] != 1:
        raise ValueError("Invalid PWA policy categories")
    groups = policy["institutional"]
    expected_groups = {"home", "resume", "services", "library", "article_catalog", "rss", "web_push"}
    if any((root / route.strip("/") / "index.html").is_file() for route in BOOK_ROUTES.values()):
        expected_groups.add("book")
    if set(groups) != expected_groups:
        raise ValueError("Invalid institutional page groups")
    if any(not isinstance(value, list) for value in [*groups.values(), policy["fallbacks"],
                                                       policy["excluded_redirects"], policy["assets"]]):
        raise ValueError("PWA policy categories must be lists")
    paths = [path for group in groups.values() for path in group]
    paths += policy["fallbacks"] + policy["assets"]
    if any(not safe_path(path) for path in paths + policy["excluded_redirects"]):
        raise ValueError("Unsafe PWA policy path")
    if len(paths) != len(set(paths)) or len(policy["excluded_redirects"]) != len(set(policy["excluded_redirects"])):
        raise ValueError("Duplicate PWA policy path")
    if set(groups["article_catalog"]) != ARTICLE_CATALOGS:
        raise ValueError("Authorial catalog routes differ from PWA policy")
    if set(groups["rss"]) != RSS_PAGES:
        raise ValueError("RSS routes differ from PWA policy")
    if "book" in groups and set(groups["book"]) != set(BOOK_ROUTES.values()):
        raise ValueError("Book routes differ from PWA policy")
    if set(paths) & set(policy["excluded_redirects"]):
        raise ValueError("Excluded redirect is in shell")
    if any(not path.endswith("/") for path in [item for group in groups.values() for item in group]):
        raise ValueError("Institutional routes must end in /")
    if any(not path.endswith(".html") for path in policy["fallbacks"]):
        raise ValueError("Fallbacks must be HTML files")
    institutional_routes = [route for group in groups.values() for route in group]
    if any(not (path.startswith("/assets/") or path in {"/favicon.svg", "/site.webmanifest"} or
                (path.endswith(".css") and any(path.startswith(route) for route in institutional_routes))) or
           path.endswith((".pdf", ".epub", ".vcf")) for path in policy["assets"]):
        raise ValueError("Nonessential or forbidden PWA shell asset")
    if any("/case-studies/" in path or "/newsletter/" in path or "/api/" in path or
           any(path.startswith(route) for route in ARTICLE_CATALOGS)
           for path in paths if path not in ARTICLE_CATALOGS | RSS_PAGES):
        raise ValueError("Editorial or API resource in PWA shell")
    discovered = {"/" if file == root / "index.html" else
                  "/" + file.parent.relative_to(root).as_posix() + "/"
                  for file in root.rglob("index.html")
                  if not any(part in {"node_modules", "case-studies", "newsletter", ".git"}
                             for part in file.relative_to(root).parts)
                  and file.relative_to(root).parts[0] != "artigos"
                  and file.relative_to(root).parts[:2] not in {("en", "articles"), ("es", "articulos")}}
    if discovered != (set(institutional_routes) - ARTICLE_CATALOGS - RSS_PAGES) | set(policy["excluded_redirects"]):
        raise ValueError("Institutional page inventory differs from PWA policy")
    for path in policy["excluded_redirects"]:
        markup = public_file(root, path).read_text(encoding="utf-8")
        if '<meta name="robots" content="noindex,follow">' not in markup or not re.search(
                r'<meta http-equiv="refresh" content="0; url=/(?!/)[^"]*">', markup):
            raise ValueError(f"Excluded PWA page must redirect within the site: {path}")
    for path in paths:
        size = public_file(root, path).stat().st_size
        if size > MAX_SHELL_RESOURCE_BYTES:
            raise ValueError(f"PWA shell resource exceeds 2 MiB: {path}")
    if sum(public_file(root, path).stat().st_size for path in paths) > MAX_SHELL_BYTES:
        raise ValueError("PWA shell exceeds 5 MiB")
    verify_dependencies(root, paths, groups, policy["fallbacks"])
    return paths


def local_dependency(base: str, value: str) -> str | None:
    """Resolve a literal local resource reference against its published URL."""
    if not value or value.startswith("#"):
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return None
    if parsed.query or parsed.fragment:
        raise ValueError(f"Query or fragment on PWA shell dependency: {value}")
    path = urlsplit(urljoin("https://pwa.local" + base, value)).path
    if not safe_path(path):
        raise ValueError(f"Unsafe PWA shell dependency: {value}")
    return path


class Dependencies(HTMLParser):
    def __init__(self, page: str) -> None:
        super().__init__()
        self.page = page
        self.paths: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        values = []
        if tag in {"img", "script", "source"}:
            values.append(attributes.get("src"))
            values += [item.strip().split()[0] for item in
                       (attributes.get("srcset") or "").split(",") if item.strip()]
        if tag == "link" and attributes.get("rel") in {
            "stylesheet", "icon", "apple-touch-icon", "manifest", "preload"
        }:
            values.append(attributes.get("href"))
        self.paths.update(path for value in values if value
                          if (path := local_dependency(self.page, value)) is not None)


def verify_dependencies(root: Path, paths: list[str], groups: dict, fallbacks: list[str]) -> None:
    shell = set(paths)
    required = {ARTICLE_MANIFEST}  # The worker uses this list to verify saved editions offline.
    for page in [path for group in groups.values() for path in group] + fallbacks:
        parser = Dependencies(page)
        parser.feed(public_file(root, page).read_text(encoding="utf-8"))
        required.update(parser.paths)
    # Saved case studies keep their own HTML and images. Their shared
    # stylesheets come from the shell when the reader is offline.
    for directory in ("case-studies", "en/case-studies", "es/case-studies"):
        for page in (root / directory).glob("*/index.html"):
            route = "/" + page.parent.relative_to(root).as_posix() + "/"
            source = public_file(root, route).read_text(encoding="utf-8")
            styles = re.findall(r'<link\s+rel="stylesheet"\s+href="([^"]+)"', source)
            required.update(path for style in styles if (path := local_dependency(route, style)) is not None)
    for path in paths:
        if path.endswith(".css"):
            source = public_file(root, path).read_text(encoding="utf-8")
            values = re.findall(r'url\(\s*["\']?([^\s)"\']+)', source)
            values += re.findall(r'@import\s+["\']([^"\']+)', source)
            required.update(dependency for value in values
                            if (dependency := local_dependency(path, value)) is not None)
        if path.endswith((".js", ".mjs")):
            source = public_file(root, path).read_text(encoding="utf-8")
            modules = re.findall(r'\b(?:from|import)\s*["\']([^"\']+)', source)
            required.update(dependency for module in modules
                            if (dependency := local_dependency(path, module)) is not None)
            lazy_modules = re.findall(r'\bimport\(\s*["\']([^"\']+)["\']\s*\)', source)
            optional = OPTIONAL_SEARCH if path in OPTIONAL_SEARCH_IMPORTERS else set()
            if optional:
                # A single reconnect retry uses another module identity at the same HTTP URL.
                lazy_modules = [module.removesuffix("#retry")
                                if urljoin(path, module.removesuffix("#retry")) in optional else module
                                for module in lazy_modules]
            required.update(dependency for module in lazy_modules
                            if (dependency := local_dependency(path, module)) is not None and dependency not in optional)
    manifest = json.loads((root / "site.webmanifest").read_text(encoding="utf-8"))
    required.update(icon["src"] for icon in manifest.get("icons", []) if icon.get("src", "").startswith("/"))
    for shortcut in manifest.get("shortcuts", []):
        required.update(icon["src"] for icon in shortcut.get("icons", [])
                        if icon.get("src", "").startswith("/"))
    missing = required - shell
    if missing:
        raise ValueError(f"Essential dependency absent from PWA shell: {sorted(missing)}")
    extra = set(paths) - required - {path for group in groups.values() for path in group} - set(fallbacks)
    if extra:
        raise ValueError(f"Unreferenced resource in PWA shell: {sorted(extra)}")


def public_file(root: Path, url_path: str) -> Path:
    relative = url_path.lstrip("/")
    if not relative or relative.endswith("/"):
        relative += "index.html"
    candidate = root / relative
    if (not candidate.resolve().is_relative_to(root.resolve()) or
            any(part.is_symlink() for part in [candidate, *candidate.parents] if part != root.parent) or
            not candidate.is_file()):
        raise FileNotFoundError(f"Missing public shell resource: {url_path}")
    return candidate


def normalize_shell_line_endings(root: Path) -> None:
    """Match Git's LF checkout before calculating bytes served by Pages."""
    for url_path in policy_paths(root):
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


def expected_source(root: Path, policy_root: Path | None = None) -> str:
    source = (root / "sw.js").read_text(encoding="utf-8")
    paths = policy_paths(root, policy_root)
    if len(SHELL_PATTERN.findall(source)) != 1:
        raise ValueError("Worker shell marker is missing or duplicated")
    source = SHELL_PATTERN.sub(lambda _: "const APP_SHELL = " + json.dumps(paths, indent=2) + ";", source)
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


def verify(root: Path, policy_root: Path | None = None) -> None:
    actual = (root / "sw.js").read_text(encoding="utf-8")
    shell_paths(actual)
    policy_paths(root, policy_root)
    for url_path in shell_paths(actual):
        path = public_file(root, url_path)
        if path.suffix in TEXT_SUFFIXES and b"\r\n" in path.read_bytes():
            raise ValueError("PWA shell text uses CRLF; run pwa_revision.py --write")
    if actual != expected_source(root, policy_root):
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
