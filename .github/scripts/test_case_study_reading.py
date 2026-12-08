"""Case study reading metadata and offline integration regression checks."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("render-case-study-reading.py")
SPEC = importlib.util.spec_from_file_location("render_case_study_reading", SCRIPT)
reading = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reading)


class CaseStudyReadingTests(unittest.TestCase):
    def test_index_and_reading_time_are_idempotent(self):
        source = ('<html><head></head><body><main><section class="case-study-hero"><h1>Title</h1></section>'
                  '<section id="decisions"><h2>Decisions</h2><p>One two three.</p></section>'
                  '<section id="evidence"><h2>Evidence</h2><pre>large code omitted</pre></section></main>'
                  '<nav class="nav"><a href="#decisions">Decisions</a><a href="#evidence">Evidence</a></nav></body></html>')
        first, minutes = reading.render(source, "en")
        second, _ = reading.render(first, "en")
        self.assertEqual(minutes, 1)
        self.assertEqual(first, second)
        self.assertIn('href="#evidence"', first)
        self.assertIn("Estimated reading time: 1 min", first)

    def test_all_published_studies_keep_offline_action_and_stable_index(self):
        for prefix, locale in (("", "pt-BR"), ("en/", "en"), ("es/", "es-419")):
            pages = sorted((reading.ROOT / prefix / "case-studies").glob("*/index.html"))
            self.assertEqual(len(pages), 7)
            for page in pages:
                source = page.read_text(encoding="utf-8")
                with self.subTest(page=page):
                    self.assertIn('class="case-study-toc container"', source)
                    self.assertIn('class="case-study-reading-time"', source)
                    self.assertIn('/assets/js/offline-reading.js', source)
                    self.assertEqual(reading.render(source, locale)[0], source)


if __name__ == "__main__":
    unittest.main()
