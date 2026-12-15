#!/usr/bin/env python3
"""Exact-key cache for the complete, validated resume PDF set."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMA = "resume-pdfs-v1"
PLAYWRIGHT = "1.65.0"
CHROMIUM = "158.0.8127.18"
CHROMIUM_REVISION = "1254"
HTML = ("curriculo/index.html", "en/resume/index.html", "es/curriculo/index.html")
PDFS = {language + ".pdf": str(Path(page).with_name("rodrigo-de-oliveira.pdf"))
        for language, page in zip(("pt-BR", "en", "es-419"), HTML)}
TOOLS = (".github/scripts/generate-resume-pdf.mjs",
         ".github/scripts/test_resume_pdf_order.py",
         ".github/scripts/resume-pdf-cache.py",
         ".github/actions/resume-pdfs/action.yml")
MAX_PDF = 20_000_000
HEX = re.compile(r"[0-9a-f]{64}")
ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".ico",
                  ".woff", ".woff2", ".ttf", ".otf"}
KNOWN_TAGS = set("""html head meta link title script body a div span nav svg path main
header p h1 address ul li circle rect section h2 article h3 time h4 aside dl dt dd
strong footer img picture source br em b i ol figure figcaption style h5 h6""".split())
KNOWN_ATTRIBUTES = set("""lang charset http-equiv content name rel href hreflang type property
media src class aria-hidden aria-label aria-current download viewbox fill stroke stroke-width
stroke-linecap stroke-linejoin focusable d id cx cy r x y width height rx aria-labelledby
datetime defer async alt sizes loading decoding fetchpriority crossorigin integrity
referrerpolicy role tabindex hidden title xmlns preserveaspectratio""".split())


class Uncertain(ValueError):
    """Cannot prove dependency closure; generate without using cache."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


def safe_file(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise Uncertain("Unsafe relative path")
    for parent in (path, *path.parents):
        if parent == root:
            break
        if parent.is_symlink():
            raise Uncertain("Symbolic link in input or output")
    if not path.is_file() or path.stat().st_nlink != 1:
        raise Uncertain("Missing or nonregular file")
    return path


def resolve_resource(root, owner, value):
    """file:// resolves absolute paths against the runner filesystem, not site root."""
    if not value or value.startswith("#"):
        return None, False
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or parsed.query or "%" in value or "\\" in value:
        raise Uncertain("External or ambiguous render resource")
    path = unquote(parsed.path)
    if not path or any(ord(c) < 32 for c in path) or "\\" in path:
        raise Uncertain("Ambiguous resource path")
    if path.startswith("/"):
        # Only audited root-relative site references are inactive in file mode.
        absolute = Path(path)
        if any(p.exists() or p.is_symlink() for p in (absolute, *absolute.parents) if p != Path("/")):
            raise Uncertain("Absolute file URL could resolve on the runner")
        relative = path.lstrip("/")
        safe_file(root, relative)
        return relative, False
    full = (root / owner).parent / path
    relative = os.path.relpath(full, root)
    safe_file(root, relative)
    return relative, True


class Dependencies(HTMLParser):
    def __init__(self, add, css):
        super().__init__(convert_charrefs=True)
        self.add, self.css = add, css
        self.style = False
        self.script = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if (tag not in KNOWN_TAGS or len(values) != len(attrs)
                or any(k not in KNOWN_ATTRIBUTES for k in values)):
            raise Uncertain("Unsupported HTML tag or attribute")
        # The HTTPS Origin Trial cannot activate in the PDF renderer's file:// document.
        if tag == "meta" and (values.get("http-equiv") or "").lower() not in (
            "", "content-security-policy", "origin-trial"
        ):
            raise Uncertain("Active metadata")
        if tag == "script":
            if "src" in values:
                self.add(values["src"], "script")
            elif values.get("type") != "application/ld+json":
                raise Uncertain("Executable inline script")
            self.script = True
        if tag == "style":
            self.style = True
        if tag == "link":
            rel = (values.get("rel") or "").lower()
            if rel in {"canonical", "alternate"}:
                return
            if rel not in {"stylesheet", "icon", "manifest", "apple-touch-startup-image"}:
                raise Uncertain("Unknown link relation")
            self.add(values.get("href"), rel)
        if tag in {"img", "source"}:
            self.add(values.get("src"), "image")
        if "href" in values and tag not in {"a", "link"}:
            raise Uncertain("Unknown href consumer")
        for field in ("fill", "stroke"):
            if "url(" in (values.get(field) or "").lower():
                raise Uncertain("Dynamic SVG paint reference")

    def handle_endtag(self, tag):
        if tag == "style":
            self.style = False
        if tag == "script":
            self.script = False

    def handle_data(self, data):
        if self.style:
            self.css(data)


def css_resources(source):
    """Support literal imports and URL tokens; reject escaped/dynamic syntax."""
    if "\\" in source:
        raise Uncertain("Escaped CSS requires dependency review")
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    if re.search(r"(?i)\b(?:image-set|paint|src|attr|image|element)\s*\(", source):
        raise Uncertain("Dynamic CSS resource")
    imports = re.compile(r"""@import\s+(?:url\(\s*(['"]?)([^'"\s)]+)\1\s*\)|(['"])([^'"]+)\3)""", re.I)
    references = [(m.group(2) or m.group(4), "stylesheet") for m in imports.finditer(source)]
    source = imports.sub("", source)
    if re.search(r"@import\b", source, re.I):
        raise Uncertain("Unknown CSS import")
    urls = re.compile(r"""url\(\s*(?:(['"])(.*?)\1|([^'"\s)]+))\s*\)""", re.I)
    references.extend((m.group(2) if m.group(1) else m.group(3), "image") for m in urls.finditer(source))
    if re.search(r"\burl\s*\(", urls.sub("", source), re.I):
        raise Uncertain("Unknown CSS URL")
    return references


def dependency_hashes(root):
    root = root.resolve()
    files = {}
    visited = set()

    def visit(relative, kind, active=True):
        path = safe_file(root, relative)
        data = path.read_bytes()
        files[relative] = digest(data)
        if not active or (relative, kind) in visited:
            return
        visited.add((relative, kind))

        def add(value, role):
            target, loaded = resolve_resource(root, relative, value)
            if target:
                visit(target, role, loaded)

        def css(source):
            for value, role in css_resources(source):
                add(value, role)

        if kind == "html":
            parser = Dependencies(add, css)
            parser.feed(data.decode("utf-8"))
            parser.close()
        elif kind == "stylesheet":
            css(data.decode("utf-8"))
        elif kind in {"image", "icon"}:
            if path.suffix.lower() == ".svg":
                # SVG can embed CSS, scripts or external resources; review before reuse.
                if re.search(br"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet", data, re.I):
                    raise Uncertain("External SVG declaration")
                import xml.etree.ElementTree as ET
                try:
                    svg = ET.fromstring(data)
                except ET.ParseError as exc:
                    raise Uncertain("Invalid SVG") from exc
                for element in svg.iter():
                    tag = element.tag.split("}")[-1]
                    if tag not in {"svg", "title", "desc", "g", "path", "rect", "circle",
                                   "ellipse", "line", "polyline", "polygon", "defs",
                                   "linearGradient", "radialGradient", "stop"}:
                        raise Uncertain("Unsupported SVG resource")
                    for name, value in element.attrib.items():
                        attribute = name.split("}")[-1].lower()
                        if attribute in {"href", "src", "style", "base"} or attribute.startswith("on"):
                            raise Uncertain("Active SVG dependency")
                        if "url(" in value.lower() and not (
                                attribute in {"fill", "stroke"} and
                                re.fullmatch(r"url\(#[A-Za-z_][\w.-]*\)", value)):
                            raise Uncertain("Nonlocal SVG paint dependency")
            elif path.suffix.lower() not in ASSET_SUFFIXES:
                raise Uncertain("Unknown asset format")
        else:
            # Active JavaScript, manifests or unknown consumers may load arbitrary resources.
            raise Uncertain("Active resource requires dependency review")

    for page in HTML:
        visit(page, "html")
    # Always include the shared CSS and build/validation implementation.
    visit("curriculo/curriculo.css", "stylesheet")
    for relative in TOOLS:
        files[relative] = digest(safe_file(root, relative).read_bytes())
    return files


def command(*args):
    return subprocess.check_output(args, stderr=subprocess.STDOUT, text=True).strip()


def environment():
    # A self-hosted or unidentified image is not an equivalent rendering environment.
    image = os.environ.get("ImageVersion")
    image_os = os.environ.get("ImageOS")
    if not image or not image_os or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise Uncertain("Runner image identity unavailable")
    if platform.system() != "Linux":
        raise Uncertain("Unreviewed runner operating system")
    if any(os.environ.get(name) for name in ("FONTCONFIG_FILE", "FONTCONFIG_PATH", "FONTCONFIG_SYSROOT")):
        raise Uncertain("Custom font configuration is not reviewed")
    config_files = {}
    for path in sorted(Path("/etc/fonts").rglob("*")):
        if path.is_file():
            config_files[str(path.relative_to("/etc/fonts"))] = digest(path.read_bytes())
    if not config_files:
        raise Uncertain("Font configuration unavailable")
    fonts = {}
    for name in sorted(set(command("fc-list", "--format", "%{file}\n").splitlines())):
        path = Path(name)
        if not path.is_file():
            raise Uncertain("Font file unavailable")
        fonts[name] = digest(path.read_bytes())
    if not fonts:
        raise Uncertain("Font inventory unavailable")
    # Package versions cover native libraries and Poppler; compare again after setup.
    packages = sorted(command("dpkg-query", "-W", "-f=${Package}\t${Version}\n").splitlines())
    return {"image": image, "image_os": image_os, "arch": platform.machine(),
            "os": digest(Path("/etc/os-release").read_bytes()),
            "node": command("node", "--version"), "npm": command("npm", "--version"),
            "python": platform.python_version(), "playwright": PLAYWRIGHT,
            "chromium": CHROMIUM, "chromium_revision": CHROMIUM_REVISION,
            "pdftotext": command("pdftotext", "-v"), "pdfinfo": command("pdfinfo", "-v"),
            "fonts": digest(canonical(fonts)), "font_config": digest(canonical(config_files)),
            "packages": digest(canonical(packages)),
            "locale": {name: os.environ.get(name, "") for name in ("LANG", "LC_ALL", "LC_CTYPE")},
            "timezone": os.environ.get("TZ", ""), "localtime": digest(Path("/etc/localtime").read_bytes())}


def fingerprint(root, env):
    return digest(canonical({"schema": SCHEMA, "environment": env,
                             "files": dependency_hashes(root)}))


def outputs(**values):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        for key, value in values.items():
            out.write(f"{key}={value}\n")


def cache_dir():
    return Path(os.environ["RUNNER_TEMP"]) / "resume-pdf-cache"


def clear_cache(directory):
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        directory.unlink()
    elif directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(mode=0o700)


def pdf_bytes(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Invalid PDF file type")
    if not 10_000 <= path.stat().st_size <= MAX_PDF:
        raise ValueError("Invalid PDF size")
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature")
    return data


def inspect_cache(directory, expected):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Invalid cache directory")
    if {p.name for p in directory.iterdir()} != {*PDFS, "manifest.json"}:
        raise ValueError("Unexpected cache entries")
    manifest_path = directory / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_nlink != 1 or manifest_path.stat().st_size > 8192:
        raise ValueError("Invalid cache manifest")
    manifest = json.loads(manifest_path.read_bytes())
    if (not isinstance(manifest, dict) or set(manifest) != {"schema", "fingerprint", "playwright", "chromium", "pdfs"}
            or manifest["schema"] != SCHEMA or manifest["fingerprint"] != expected
            or manifest["playwright"] != PLAYWRIGHT or manifest["chromium"] != CHROMIUM):
        raise ValueError("Cache identity mismatch")
    payload = {name: pdf_bytes(directory / name) for name in PDFS}
    if manifest["pdfs"] != {name: digest(data) for name, data in payload.items()}:
        raise ValueError("Cache content hash mismatch")
    return payload


def output_path(root, relative):
    path = root / relative
    for parent in (path, *path.parents):
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError("Unsafe PDF destination")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Unsafe PDF destination")
    return path


def clear_outputs(root):
    for relative in PDFS.values():
        output_path(root, relative).unlink(missing_ok=True)


def semantic_check(root):
    subprocess.run([sys.executable, ".github/scripts/test_resume_pdf_order.py"], cwd=root, check=True)


def restore(root, directory, expected):
    payload = inspect_cache(directory, expected)
    try:
        for name, data in payload.items():
            output_path(root, PDFS[name]).write_bytes(data)
        semantic_check(root)
    except BaseException:
        clear_outputs(root)
        raise


def stage(root, directory, expected, chromium):
    clear_cache(directory)
    payload = {name: pdf_bytes(output_path(root, relative)) for name, relative in PDFS.items()}
    for name, data in payload.items():
        (directory / name).write_bytes(data)
    manifest = {"schema": SCHEMA, "fingerprint": expected, "playwright": PLAYWRIGHT,
                "chromium": chromium, "pdfs": {name: digest(data) for name, data in payload.items()}}
    (directory / "manifest.json").write_bytes(canonical(manifest))
    inspect_cache(directory, expected)


def plan(root):
    clear_outputs(root)
    trusted = (os.environ.get("GITHUB_REF") == "refs/heads/main"
               and os.environ.get("GITHUB_REF_PROTECTED") == "true"
               and (os.environ.get("GITHUB_EVENT_NAME") in {"push", "workflow_dispatch"}
                    or (os.environ.get("CACHE_PROBE_ONLY") == "true"
                        and os.environ.get("GITHUB_EVENT_NAME") == "schedule"))
               and command("git", "rev-parse", "HEAD") == os.environ.get("GITHUB_SHA"))
    try:
        clear_cache(cache_dir())
        value = fingerprint(root, environment())
    except (Uncertain, OSError, ValueError, subprocess.SubprocessError):
        outputs(eligible="false", fingerprint="", key="")
        print("PDF cache bypass: dependency/environment closure not proven")
        return
    outputs(eligible=str(trusted).lower(), fingerprint=value, key=f"{SCHEMA}-{value}")
    print(f"PDF fingerprint: {value[:12]}; trusted cache context: {trusted}")


def try_restore(root):
    start = time.monotonic()
    exact = os.environ.get("CACHE_HIT") == "true" and os.environ.get("CACHE_OUTCOME") == "success"
    valid = False
    if exact:
        try:
            restore(root, cache_dir(), os.environ["FINGERPRINT"])
            valid = True
        except (ValueError, OSError, subprocess.SubprocessError):
            print("::warning::PDF cache rejected; exact cache required" if os.environ.get("CACHE_ONLY") == "true"
                  else "::warning::PDF cache rejected; regenerating complete set")
    if not valid:
        clear_outputs(root)
        try:
            clear_cache(cache_dir())
        except OSError:
            print("::warning::PDF cache directory unavailable; exact cache required" if os.environ.get("CACHE_ONLY") == "true"
                  else "::warning::PDF cache directory unavailable; generating without reuse")
    outputs(valid=str(valid).lower(), validation_seconds=f"{time.monotonic()-start:.3f}")


def stage_generated(root):
    # Generation and semantic validation are mandatory, cache persistence is optional.
    for relative in PDFS.values():
        pdf_bytes(output_path(root, relative))
    expected = os.environ.get("FINGERPRINT", "")
    if os.environ.get("CACHE_ELIGIBLE") != "true" or not HEX.fullmatch(expected):
        outputs(save="false")
        return
    try:
        if fingerprint(root, environment()) != expected:
            raise Uncertain("Environment changed during browser installation")
        metadata = json.loads((Path(os.environ["RUNNER_TEMP"]) / "resume-browser.json").read_bytes())
        if (metadata["playwright"] != PLAYWRIGHT or metadata["chromium"] != CHROMIUM
                or metadata["revision"] != CHROMIUM_REVISION):
            raise Uncertain("Browser toolchain version changed")
        stage(root, cache_dir(), expected, metadata["chromium"])
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError):
        print("::warning::PDF cache not saved; generation remains valid")
        outputs(save="false")
        return
    outputs(save="true")


def main():
    root = Path.cwd().resolve()
    {"plan": plan, "restore": try_restore, "stage": stage_generated}[sys.argv[1]](root)


if __name__ == "__main__":
    main()
