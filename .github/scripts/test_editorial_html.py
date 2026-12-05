"""Article count used by the import validators must survive article attributes."""

import importlib.util
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location("editorial_html", Path(__file__).with_name("editorial_html.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class EditorialHtmlTests(unittest.TestCase):
    def test_counts_article_elements_with_or_without_attributes(self):
        markup = '<article class="editorial-entry" lang="en"></article><article></article>'
        self.assertEqual(module.count_articles(markup), 2)

    def test_rejects_empty_article_block_by_count(self):
        self.assertEqual(module.count_articles('<p>No cards</p>'), 0)


if __name__ == "__main__":
    unittest.main()
