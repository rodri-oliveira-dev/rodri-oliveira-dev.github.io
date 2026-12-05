"""Small HTML checks shared by editorial import workflows."""

from html.parser import HTMLParser


class _ArticleCounter(HTMLParser):
    def __init__(self):
        super().__init__()
        self.count = 0

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.count += 1


def count_articles(markup: str) -> int:
    parser = _ArticleCounter()
    parser.feed(markup)
    return parser.count
