"""Shared RSS 2.0 metadata and serialization for the public feeds."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path
from struct import unpack

from site_domain import load_domain_config

ORIGIN = load_domain_config()["canonicalOrigin"]
ATOM = "http://www.w3.org/2005/Atom"
DC = "http://purl.org/dc/elements/1.1/"
MEDIA = "http://search.yahoo.com/mrss/"
FEED_TYPE = "application/rss+xml"
CHANNEL_IMAGE = "/assets/brand/apple-touch-icon-ipad-76x76.png"
# Year is versioned metadata; updating it is an explicit editorial change.
# Never derive it from the build clock: the same revision must generate identical RSS.
COPYRIGHT_YEAR = 2027
RIGHTS_RESERVED = {
    "pt-BR": "Todos os direitos reservados.",
    "en": "All rights reserved.",
    "es-419": "Todos los derechos reservados.",
}

for prefix, namespace in (("atom", ATOM), ("dc", DC), ("media", MEDIA)):
    ET.register_namespace(prefix, namespace)


def rss_date(value: str) -> str:
    instant = datetime.combine(date.fromisoformat(value), time.min, tzinfo=timezone.utc)
    return format_datetime(instant, usegmt=True)


def copyright_notice(language: str) -> str:
    return f"Copyright © {COPYRIGHT_YEAR} Rodrigo de Oliveira. {RIGHTS_RESERVED[language]}"


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    # The frame header follows the metadata segments, before image scan data.
    index = 2
    while index + 8 < len(data) and data[index] == 0xFF:
        index += 1
        if data[index] == 0xFF:
            continue
        marker = data[index]
        length = int.from_bytes(data[index + 1:index + 3], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = unpack(">HH", data[index + 4:index + 8])
            return width, height
        if marker in (0xDA, 0xD9) or length < 2:
            break
        index += length + 1
    return 0, 0


def image_dimensions(root: Path, url_path: str) -> tuple[int, int]:
    path = root / url_path.lstrip("/")
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Unsafe RSS image: {url_path}")
    data = path.read_bytes()
    width, height = 0, 0
    if path.suffix == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and len(data) >= 24:
        width, height = unpack(">II", data[16:24])
    elif path.suffix == ".webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X":
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
        elif chunk == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
            width, height = (value & 0x3FFF for value in unpack("<HH", data[26:30]))
        elif chunk == b"VP8L" and data[20] == 0x2F:
            bits = int.from_bytes(data[21:25], "little")
            width, height = 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
    elif path.suffix in (".jpg", ".jpeg") and data.startswith(b"\xff\xd8"):
        width, height = jpeg_dimensions(data)
    if not width or not height:
        raise ValueError(f"Invalid or unsupported RSS image: {url_path}")
    return width, height


def create_feed(root: Path, *, title: str, description: str, language: str,
                link: str, feed_url: str) -> tuple[ET.Element, ET.Element]:
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = link
    ET.SubElement(channel, "description").text = description
    ET.SubElement(channel, "language").text = language
    ET.SubElement(channel, "copyright").text = copyright_notice(language)
    ET.SubElement(channel, f"{{{ATOM}}}link", {"href": feed_url, "rel": "self", "type": FEED_TYPE})
    image = ET.SubElement(channel, "image")
    ET.SubElement(image, "url").text = ORIGIN + CHANNEL_IMAGE
    ET.SubElement(image, "title").text = title
    ET.SubElement(image, "link").text = link
    width, height = image_dimensions(root, CHANNEL_IMAGE)
    if width > 144 or height > 400:
        raise ValueError("RSS channel image exceeds the RSS 2.0 size limits")
    ET.SubElement(image, "width").text = str(width)
    ET.SubElement(image, "height").text = str(height)
    return rss, channel


def serialize_feed(rss: ET.Element) -> bytes:
    guids = [item.findtext("guid") for item in rss.findall("./channel/item")]
    if None in guids or "" in guids or len(guids) != len(set(guids)):
        raise ValueError("RSS item GUIDs must be present and unique within a channel")
    ET.indent(rss, space="  ")
    return b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding="utf-8") + b"\n"


def synchronize_feed(path: Path, expected: bytes, check: bool) -> None:
    # Catch invalid XML characters in source data before writing an artifact.
    ET.fromstring(expected)
    if path.is_file() and path.read_bytes() == expected:
        return
    if check:
        raise ValueError(f"RSS is out of sync: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(expected)
