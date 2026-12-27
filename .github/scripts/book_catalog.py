"""Shared public routes and snapshot for the Engenharia .NET book."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SITE_ORIGIN = "https://rodrioliveira.com"
REPOSITORY = "rodri-oliveira-dev/engenharia-dotnet"
UPSTREAM = f"https://github.com/{REPOSITORY}"
SNAPSHOT = Path("assets/data/engenharia-dotnet.v1.json")
COVER = "/assets/books/engenharia-dotnet-cover.webp"
ROUTES = {
    "pt-BR": "/livros/engenharia-dotnet/",
    "en": "/en/books/engenharia-dotnet/",
    "es-419": "/es/libros/engenharia-dotnet/",
}
HOMES = {"pt-BR": "/", "en": "/en/", "es-419": "/es/"}
HREFLANG = {"pt-BR": "pt-BR", "en": "en", "es-419": "es"}


def load_snapshot(root=ROOT):
    return json.loads((root / SNAPSHOT).read_text(encoding="utf-8"))


def blob_url(commit, path):
    return f"{UPSTREAM}/blob/{commit}/{path}"


def asset_url(tag, name):
    return f"{UPSTREAM}/releases/download/{tag}/{name}"
