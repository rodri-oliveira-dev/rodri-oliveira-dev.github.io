"""Generate the independent RSS feed for verified Engenharia .NET events."""

import argparse
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

from book_catalog import EVENT_LABELS, ROOT, ROUTES, RSS_ROUTE, SITE_ORIGIN, load_snapshot, release_url
from book_release_notes import render_notes
from rss_feed import DC, create_feed, serialize_feed, synchronize_feed


def build_feed(snapshot):
    landing = SITE_ORIGIN + ROUTES["pt-BR"]
    description = "Publicações, revisões e edições oficiais do livro Engenharia .NET."
    rss, channel = create_feed(ROOT, title=snapshot["title"], description=description,
                               language=snapshot["bookLanguage"], link=landing, feed_url=SITE_ORIGIN + RSS_ROUTE)
    channel.find("copyright").text = "Rodrigo de Oliveira · CC BY-NC 4.0"
    chapters = {chapter["id"]: chapter["title"] for chapter in snapshot["chapters"]}
    editions = {edition["tag"]: edition for edition in snapshot["editions"] if edition["status"] == "available"}
    for event in snapshot["events"]:
        item = ET.SubElement(channel, "item")
        subject = event["subjectId"]
        label = EVENT_LABELS[event["kind"]][0]
        if event["kind"] == "edition-published" and subject == snapshot["referenceEditionTag"]:
            title = "Edição atual"
        elif event["kind"].startswith("edition-"):
            day = event["occurredOn"]
            title = f"{label} · {datetime.fromisoformat(day):%d/%m/%Y}" if day else label
        else:
            title = f"{label} · {subject} · {chapters[subject]}"
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = f'{landing}#{event["eventId"]}'
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = "urn:rodrioliveira:book:" + event["eventId"]
        if event["occurredAt"]:
            ET.SubElement(item, "pubDate").text = format_datetime(datetime.fromisoformat(event["occurredAt"]), usegmt=True)
        if event["kind"] == "edition-published" and (notes := editions.get(subject, {}).get("notesMarkdown")):
            ET.SubElement(item, "description").text = (
                render_notes(notes) + f'<p><a href="{release_url(subject)}">Ler as notas completas da edição</a></p>'
            )
        ET.SubElement(item, f"{{{DC}}}creator").text = snapshot["author"]["name"]
    return serialize_feed(rss)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    feed = build_feed(load_snapshot(args.root))
    synchronize_feed(args.root / RSS_ROUTE.lstrip("/"), feed, args.check)


if __name__ == "__main__":
    main()
