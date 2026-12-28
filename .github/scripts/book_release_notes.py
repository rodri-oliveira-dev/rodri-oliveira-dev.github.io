"""Extract and render the small Markdown contract used by book release notes."""

from html import escape, unescape
import re
import unicodedata
from urllib.parse import unquote, urlsplit


MAX_BODY_BYTES = 128 * 1024
MAX_NOTES_BYTES = 8 * 1024
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HTML_START = re.compile(r"^ {0,3}<(?:[a-z][a-z0-9-]*(?=[\s/>])|/[a-z]|[!?])", re.I | re.ASCII)
HTML_BLOCK = re.compile(r"^ {0,3}<(script|style|pre|textarea)(?=[\s>])", re.I | re.ASCII)
TITLE = "Novidades desta edição"
LIST_ITEM = re.compile(r"^(?:([-+*])|([1-9][0-9]{0,2})\.) +(.+)$")
INLINE = re.compile(
    r"(?P<link>\[(?P<label>[^\[\]\n]+)\]\((?P<url>[^()\s]+)\))"
    r"|`(?P<code>[^`\n]+)`|\*\*(?P<strong>[^*\n]+)\*\*|\*(?P<em>[^*\n]+)\*"
)
DNS_NAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", re.I | re.ASCII)


def extract_notes(body):
    if body is None:
        return None
    if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise ValueError("Invalid or excessive book release body")

    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    start = end = None
    fence = None
    html_end = None
    for index, line in enumerate(lines):
        if fence:
            match = FENCE.fullmatch(line)
            if match and match[1][0] == fence[0] and len(match[1]) >= len(fence) and not match[2].strip():
                fence = None
            continue
        if html_end and not html_end.search(line):
            continue
        if html_end:
            html_end = None
            continue
        if HTML_START.match(line):
            end_marker = r"^\s*$"
            if line.lstrip().startswith("<!--"):
                end_marker = "-->"
            elif match := HTML_BLOCK.match(line):
                end_marker = f"</{match[1]}>"
            pattern = re.compile(end_marker, re.I)
            if not pattern.search(line):
                html_end = pattern
            continue
        if match := FENCE.fullmatch(line):
            fence = match[1]
            continue
        heading = HEADING.fullmatch(line)
        if heading and len(heading[1]) <= 2:
            if heading.groups() == ("##", TITLE):
                if start is not None:
                    raise ValueError("Duplicate book release notes section")
                start = index + 1
            elif start is not None and end is None:
                end = index

    if start is None:
        return None
    notes = "\n".join(line.rstrip(" \t") for line in lines[start:end]).strip("\n")
    if notes:
        render_notes(notes)
    return notes or None


def public_https(url):
    if (len(url) > 1024 or re.search(r"[^\x21-\x7e]|[<>\"'\\]|%(?![0-9a-fA-F]{2})", url)
            or re.search(r"[\x00-\x1f\x7f\\]", unquote(url)) or unescape(url) != url):
        raise ValueError("Invalid link in book release notes")
    try:
        parsed = urlsplit(url)
    except ValueError:
        raise ValueError("Invalid link in book release notes") from None
    if parsed.scheme != "https" or not parsed.hostname or not DNS_NAME.fullmatch(parsed.hostname):
        raise ValueError("Book release notes require absolute HTTPS links")
    if parsed.netloc.lower() not in {parsed.hostname, f"{parsed.hostname}:443"}:
        raise ValueError("Invalid link authority in book release notes")
    return escape(url, quote=True)


def plain_text(text):
    text = unescape(text)
    if re.search(r"[\[\]`*<>]|\\", text) or any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError("Unsupported Markdown in book release notes")
    return escape(text)


def render_inline(text, link_attributes):
    parts = []
    start = 0
    for match in INLINE.finditer(text):
        prefix = text[start:match.start()]
        if match["link"] and prefix.endswith("!"):
            raise ValueError("Images are unsupported in book release notes")
        parts.append(plain_text(prefix))
        if match["link"]:
            if not match["label"].strip():
                raise ValueError("Empty link label in book release notes")
            url = match["url"]
            parts.append(f'<a href="{public_https(url)}"{link_attributes(url)}>{plain_text(match["label"])}</a>')
        elif match["code"]:
            parts.append(f'<code>{escape(match["code"])}</code>')
        else:
            tag = "strong" if match["strong"] else "em"
            parts.append(f'<{tag}>{plain_text(match[tag])}</{tag}>')
        start = match.end()
    parts.append(plain_text(text[start:]))
    return "".join(parts)


def render_notes(markdown, *, link_attributes=lambda url: ""):
    if (not isinstance(markdown, str) or not markdown.strip() or len(markdown.encode("utf-8")) > MAX_NOTES_BYTES
            or markdown.count("\n") >= 80 or any(
                c != "\n" and unicodedata.category(c).startswith("C") for c in markdown)):
        raise ValueError("Invalid or excessive Markdown in book release notes")
    parts = []
    block_type = None
    paragraph = []
    for line in markdown.split("\n") + [""]:
        item = LIST_ITEM.fullmatch(line)
        kind = ("ol" if item[2] else "ul") if item else "p" if line else None
        if kind != block_type:
            if block_type == "p":
                parts.append(f'<p>{render_inline(" ".join(paragraph), link_attributes)}</p>')
                paragraph.clear()
            elif block_type:
                parts.append(f"</{block_type}>")
            if kind in {"ol", "ul"}:
                start = f' start="{item[2]}"' if kind == "ol" and item[2] != "1" else ""
                parts.append(f"<{kind}{start}>")
            block_type = kind
        if item:
            parts.append(f"<li>{render_inline(item[3], link_attributes)}</li>")
        elif line:
            if line[0].isspace() or re.match(r"[#>|~]|(?:[-=_]\s*){3,}$|[-+]$|\d+\.$", line):
                raise ValueError("Unsupported block in book release notes")
            paragraph.append(line)
    return "".join(parts)
