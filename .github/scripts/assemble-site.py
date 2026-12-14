"""Build the Pages artifact from an explicit public allowlist."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

PUBLIC_PATHS = (
    ".well-known",
    ".nojekyll",
    "1e7dfc65bd806e29edef5985f15cdb79.txt",
    "404.html",
    "BingSiteAuth.xml",
    "assets",
    "artigos",
    "biblioteca-offline",
    "case-studies",
    "curriculo",
    "en",
    "es",
    "favicon.svg",
    "google03f812d1021f07e7.html",
    "index.html",
    "llms.txt",
    "newsletter",
    "notificacoes",
    "offline.html",
    "pt-br",
    "privacidade-web-push",
    "publicacoes",
    "robots.txt",
    "servicos",
    "site.webmanifest",
    "sitemap.xml",
    "sw.js",
)
PUBLIC_DOCS = (
    "accessibility-audit.md",
    "pwa.md",
    "webmcp-services-contract.md",
    "webmcp.en.md",
    "webmcp.es-419.md",
    "webmcp.pt-BR.md",
    "contracts/webmcp-services.v1.json",
)


def reject_symlinks(path: Path, root: Path) -> None:
    relative = path.relative_to(root)
    current = root
    for component in relative.parts:
        current /= component
        if current.is_symlink():
            raise RuntimeError(f"Public artifact cannot contain symlinks: {path}")

    candidates = [path] if path.is_symlink() else path.rglob("*") if path.is_dir() else []
    if any(candidate.is_symlink() for candidate in candidates):
        raise RuntimeError(f"Public artifact cannot contain symlinks: {path}")


def copy_path(source: Path, destination: Path, root: Path) -> None:
    if not source.exists():
        raise FileNotFoundError(source)
    reject_symlinks(source, root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        shutil.copy2(source, destination)


def assemble(source: Path, destination: Path) -> None:
    source, destination = source.resolve(), destination.resolve()
    if destination == source or source in destination.parents:
        raise RuntimeError("Destination must be outside the source tree")
    if destination.exists():
        raise RuntimeError("Destination must not already exist")
    destination.mkdir(parents=True)
    for relative in PUBLIC_PATHS:
        copy_path(source / relative, destination / relative, source)
    for relative in PUBLIC_DOCS:
        copy_path(source / "docs" / relative, destination / "docs" / relative, source)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    # Both sides of the copy must agree with the content-addressed shell.
    # The reusable assemble() function stays fixture-friendly for unit tests.
    from pwa_revision import verify
    verify(args.source)
    assemble(args.source, args.destination)
    verify(args.destination, policy_root=args.source)


if __name__ == "__main__":
    main()
