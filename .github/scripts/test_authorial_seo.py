"""End-to-end authorial SEO and discovery checks using isolated fixtures."""

import importlib.util
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from editorial_content import ContentError, load_articles
from rss_feed import CHANNEL_IMAGE, COPYRIGHT_YEAR, DC, MEDIA
from test_render_authorial_articles import renderer, source


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


feeds = load_script("generate-authorial-feeds.py")
newsletter = load_script("generate-newsletter-feed.py")
seo = load_script("validate-authorial-seo.py")
sitemap = load_script("sync-seo.py")
agents = load_script("sync-agent-readiness.py")
COVER = renderer.ROOT / "assets/images/articles/domain-events/cover.webp"


class AuthorialSeoTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        privacy_fragment = '<section id="analytics-privacy"></section>'
        for route in (*renderer.HOME.values(), *renderer.RESUME.values(),
                      *renderer.SERVICES.values()):
            page = self.root / route.lstrip("/") / "index.html"
            page.parent.mkdir(parents=True, exist_ok=True)
            privacy = privacy_fragment if route in renderer.HOME.values() else ""
            page.write_text(f'<html><body id="main">{privacy}</body></html>', encoding="utf-8")
        for route in renderer.OFFLINE_LIBRARIES.values():
            page = renderer.output_path(self.root, route)
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text('<ul data-pwa-saved></ul>'
                            '<!-- AUTHORIAL_PERSONAL:START --><!-- AUTHORIAL_PERSONAL:END -->'
                            '<!-- PERSISTENCE:START --><!-- PERSISTENCE:END -->', encoding="utf-8")
        for folder, language in (("en", "en"), ("es", "es-419")):
            (self.root / folder / "index.html").write_text(
                f'<html><head>{sitemap.rss_discovery(language)}\n{sitemap.structured_block(language, [])}</head>'
                '<body id="main">'
                '<!-- AUTHORIAL_HIGHLIGHTS:START --><!-- AUTHORIAL_HIGHLIGHTS:END -->'
                f'{privacy_fragment}</body></html>',
                encoding="utf-8",
            )
        for image in renderer.SOCIAL.values():
            file = self.root / "assets/social" / image
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"image fixture")
        brand = self.root / CHANNEL_IMAGE.lstrip("/")
        brand.parent.mkdir(parents=True, exist_ok=True)
        brand.write_bytes((renderer.ROOT / CHANNEL_IMAGE.lstrip("/")).read_bytes())

    def write_article(self, identity, language, slug, translation, **kwargs):
        file = self.root / "content/articles" / language / (identity + ".md")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source(identity, language, slug, translation, **kwargs), encoding="utf-8")
        return file

    def generate(self):
        renderer.render(self.root)
        feeds.generate(self.root)
        with patch.object(sitemap, "page_lastmod", return_value="2026-12-13"):
            blocks = sitemap.authorial_sitemap_blocks("2026-12-13", {}, self.root)
        (self.root / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + blocks + '\n</urlset>\n', encoding="utf-8")
        published = load_articles(self.root)
        for folder, language in (("en", "en"), ("es", "es-419")):
            home = self.root / folder / "index.html"
            source = home.read_text(encoding="utf-8")
            home.write_text(sitemap.replace_structured_data(source, language, published), encoding="utf-8")
        (self.root / "llms.txt").write_text(
            "\n".join(seo.ORIGIN + item["url"] for item in published), encoding="utf-8")

    def test_empty_feeds_and_noindex_indices_are_valid_and_excluded_from_sitemap(self):
        self.generate()
        seo.validate(self.root)
        feeds.generate(self.root, check=True)
        renderer.render(self.root, check=True)
        self.assertEqual(ET.parse(self.root / "sitemap.xml").getroot().findall(f"{{{seo.SM}}}url"), [])
        for language, route in renderer.ROUTES.items():
            page = (self.root / route.lstrip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn('<meta name="robots" content="noindex,follow">', page)
            self.assertEqual(seo.Page(page).alternates, {})
            self.assertEqual(len(ET.parse(feeds.feed_path(self.root, language)).findall("./channel/item")), 0)

    def test_homepage_feed_and_structured_data_drift_fail_validation(self):
        self.write_article("first-en", "en", "first", "first")
        self.generate()
        seo.validate(self.root)
        path = self.root / "en/index.html"
        source = path.read_text(encoding="utf-8")
        for original, invalid, expected in [
            (f'href="{seo.ORIGIN}/en/articles/feed.xml"', f'href="{seo.ORIGIN}/newsletter/feed.xml"', "RSS drift"),
            ('hreflang="en" title="Articles RSS"', 'hreflang="es" title="Articles RSS"', "RSS drift"),
            ('"headline":"Título first-en"', '"headline":"Stale title"', "JSON-LD drift"),
        ]:
            path.write_text(source.replace(original, invalid), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, expected):
                seo.validate(self.root)

    def test_published_partial_translations_have_canonicals_jsonld_sitemap_rss_and_llms(self):
        self.write_article("first-pt", "pt-BR", "primeiro", "first", extra="modified_at: 2026-12-02\n")
        self.write_article("first-en", "en", "first", "first", extra='seo_title: "Short & distinct?"\n')
        self.write_article("solo-es", "es-419", "solo", "solo")
        self.write_article("draft-pt", "pt-BR", "oculto", "draft", status="draft")
        self.generate()
        seo.validate(self.root)
        portuguese = (self.root / "artigos/primeiro/index.html").read_text(encoding="utf-8")
        english = (self.root / "en/articles/first/index.html").read_text(encoding="utf-8")
        spanish = (self.root / "es/articulos/solo/index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://rodrioliveira.com/artigos/primeiro/">', portuguese)
        self.assertIn('<link rel="canonical" href="https://rodrioliveira.com/en/articles/first/">', english)
        self.assertIn('<title>Short &amp; distinct?</title>', english)
        self.assertIn('<h1 id="continue-reading">Título first-en</h1>', english)
        self.assertIn('"headline":"Título first-en"', english)
        self.assertNotIn('hreflang="es"', portuguese)
        self.assertNotIn('hreflang="x-default"', spanish)
        self.assertIn('"@type":"BlogPosting"', portuguese)
        self.assertIn('"@type":"BreadcrumbList"', portuguese)
        self.assertIn('"@id":"https://rodrioliveira.com/#person"', portuguese)
        self.assertIn('article:modified_time" content="2026-12-02"', portuguese)
        self.assertNotIn("/artigos/oculto/", (self.root / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertFalse((self.root / "artigos/oculto/index.html").exists())
        self.assertEqual(ET.parse(self.root / "artigos/feed.xml").findtext("./channel/item/guid"),
                         "urn:rodrioliveira:article:first-pt")
        self.assertIn("https://rodrioliveira.com/artigos/primeiro/", (self.root / "llms.txt").read_text(encoding="utf-8"))
        article_block = (self.root / "sitemap.xml").read_text(encoding="utf-8").split(
            '<loc>https://rodrioliveira.com/artigos/primeiro/</loc>')[1].split("</url>")[0]
        self.assertIn("<lastmod>2026-12-02</lastmod>", article_block)

    def test_complete_translation_lifecycle_stays_consistent_across_public_artifacts(self):
        cover = self.root / "assets/images/editorial-cover.webp"
        cover.parent.mkdir(parents=True)
        cover.write_bytes(COVER.read_bytes())
        body = ('## Section\n\n![Diagram](/assets/images/editorial-cover.webp)\n\n'
                '```python\nprint("safe")\n```\n\n<script>alert(1)</script>')
        variants = (
            ("pt-BR", "primeiro-artigo", "first-pt"),
            ("en", "first-article", "first-en"),
            ("es-419", "primer-articulo", "first-es"),
        )
        for language, slug, identity in variants:
            self.write_article(identity, language, slug, "first", body=body,
                               extra='cover_image: "/assets/images/editorial-cover.webp"\n'
                                     'cover_alt: "Diagram"\n')
        self.write_article("private-pt", "pt-BR", "private", "private", status="draft")
        self.generate()
        seo.validate(self.root)
        renderer.render(self.root, check=True)
        feeds.generate(self.root, check=True)

        sitemap_xml = (self.root / "sitemap.xml").read_text(encoding="utf-8")
        llms = (self.root / "llms.txt").read_text(encoding="utf-8")
        webmcp = (self.root / "assets/js/webmcp-articles-data.mjs").read_text(encoding="utf-8")
        for language, slug, identity in variants:
            route = renderer.ROUTES[language] + slug + "/"
            page = (self.root / route.lstrip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'<html lang="{language}" class="authorial-page">', page)
            self.assertIn(f'<link rel="canonical" href="{seo.ORIGIN}{route}">', page)
            self.assertIn("<code", page)
            self.assertIn('src="/assets/images/editorial-cover.webp"', page)
            self.assertNotIn("<script>alert(1)</script>", page)
            self.assertIn(seo.ORIGIN + route, sitemap_xml)
            self.assertIn(seo.ORIGIN + route, llms)
            self.assertIn(f'"url":"{route}"', webmcp)
            feed = ET.parse(feeds.feed_path(self.root, language))
            self.assertEqual(feed.findtext("./channel/item/guid"), f"urn:rodrioliveira:article:{identity}")
            thumbnail = feed.find(f"./channel/item/{{{MEDIA}}}thumbnail")
            self.assertEqual(thumbnail.attrib, {"url": seo.ORIGIN + "/assets/images/editorial-cover.webp",
                                               "width": "1200", "height": "630"})
            self.assertEqual(feed.findtext("./channel/image/width"), "76")
            self.assertEqual(len(feed.findall("./channel/item")), 1)
        self.assertNotIn("/private/", sitemap_xml + llms + webmcp)
        self.assertFalse((self.root / "artigos/private/index.html").exists())

        self.write_article("first-pt", "pt-BR", "primeiro-artigo", "first", body=body + "\n\nUpdated.",
                           extra='modified_at: 2026-12-03\n'
                                 'cover_image: "/assets/images/editorial-cover.webp"\n'
                                 'cover_alt: "Diagram"\n')
        self.generate()
        seo.validate(self.root)
        updated = (self.root / "artigos/primeiro-artigo/index.html").read_text(encoding="utf-8")
        self.assertIn('article:modified_time" content="2026-12-03"', updated)
        article_block = (self.root / "sitemap.xml").read_text(encoding="utf-8").split(
            '<loc>https://rodrioliveira.com/artigos/primeiro-artigo/</loc>')[1].split("</url>")[0]
        self.assertIn("<lastmod>2026-12-03</lastmod>", article_block)

    def test_index_with_only_english_content_omits_portuguese_x_default(self):
        self.write_article("first-en", "en", "first", "first")
        self.generate()
        seo.validate(self.root)
        english = (self.root / "en/articles/index.html").read_text(encoding="utf-8")
        portuguese = (self.root / "artigos/index.html").read_text(encoding="utf-8")
        self.assertNotIn('hreflang="x-default"', english)
        self.assertNotIn("pt-BR", seo.Page(english).alternates)
        self.assertIn('<meta name="robots" content="noindex,follow">', portuguese)
        self.assertEqual(len(ET.parse(self.root / "sitemap.xml").getroot().findall(f"{{{seo.SM}}}url")), 2)

    def test_generated_resume_pdfs_are_explicitly_allowed_but_other_missing_files_fail(self):
        for href in ("/curriculo/rodrigo-de-oliveira.pdf",
                     "/en/resume/rodrigo-de-oliveira.pdf",
                     "/es/curriculo/rodrigo-de-oliveira.pdf"):
            with self.subTest(href=href):
                seo.validate_links(self.root, seo.ORIGIN + "/artigos/exemplo/",
                                   seo.Page(f'<a href="{href}">Currículo</a>'))
        with self.assertRaisesRegex(ValueError, "Broken internal link"):
            seo.validate_links(self.root, seo.ORIGIN + "/artigos/exemplo/",
                               seo.Page('<a href="/curriculo/outro.pdf">Outro</a>'))

    def test_relative_local_links_remain_safe_and_are_checked(self):
        self.write_article("first-pt", "pt-BR", "primeiro", "first",
                           body="## Primeira seção\n\n[Próximo](../segundo/)")
        self.write_article("second-pt", "pt-BR", "segundo", "second")
        self.generate()
        seo.validate(self.root)
        page = (self.root / "artigos/primeiro/index.html").read_text(encoding="utf-8")
        self.assertIn('href="../segundo/"', page)
        self.assertNotIn("javascript:", page)

    def test_drift_and_broken_links_fail_the_quality_gate(self):
        self.write_article("first-pt", "pt-BR", "primeiro", "first",
                           body="## Seção\n\n[Inexistente](/artigos/ausente/)")
        self.generate()
        with self.assertRaisesRegex(ValueError, "Broken internal link"):
            seo.validate(self.root)
        self.write_article("first-pt", "pt-BR", "primeiro", "first")
        self.generate()
        page = self.root / "artigos/primeiro/index.html"
        original = page.read_text(encoding="utf-8")
        for changed, message in (
            (original.replace('<link rel="canonical" href="https://rodrioliveira.com/artigos/primeiro/">', ""), "canonical"),
            (original.replace('hreflang="pt-BR"', 'hreflang="en"'), "hreflang"),
            (original.replace('"@type":"BlogPosting"', '"@type":"Thing"'), "BlogPosting"),
            (original.replace('"@type":"BlogPosting"', '"@type":invalid'), "Expecting"),
            (original.replace('<meta name="author" content="Rodrigo de Oliveira">', ""), "author"),
        ):
            with self.subTest(message=message):
                page.write_text(changed, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    seo.validate(self.root)
        page.write_text(original, encoding="utf-8")
        feed = self.root / "artigos/feed.xml"
        feed.write_text(feed.read_text(encoding="utf-8").replace("/artigos/primeiro/", "/artigos/errado/"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "RSS"):
            seo.validate(self.root)
        with self.assertRaisesRegex(ValueError, "out of sync"):
            feeds.generate(self.root, check=True)
        feeds.generate(self.root)
        feed.write_text(feed.read_text(encoding="utf-8").replace("01 Dec 2026", "99 Dec 2026"), encoding="utf-8")
        with self.assertRaises(ValueError):
            seo.validate(self.root)

    def test_duplicate_slugs_and_draft_sitemap_leaks_fail(self):
        self.write_article("first-pt", "pt-BR", "primeiro", "first")
        self.generate()
        xml = self.root / "sitemap.xml"
        contents = xml.read_text(encoding="utf-8")
        xml.write_text(contents.replace("</urlset>",
                    '<url><loc>https://rodrioliveira.com/artigos/rascunho/</loc><lastmod>2026-12-01</lastmod></url></urlset>'),
                    encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Sitemap disagrees"):
            seo.validate(self.root)
        self.write_article("second-pt", "pt-BR", "primeiro", "second")
        with self.assertRaisesRegex(ContentError, "duplicate"):
            renderer.render(self.root)

    def test_cover_becomes_absolute_social_and_structured_image(self):
        cover = self.root / "assets/images/cover.webp"
        cover.parent.mkdir(parents=True)
        cover.write_bytes(COVER.read_bytes())
        self.write_article("first-pt", "pt-BR", "primeiro", "first",
                           extra='cover_image: "/assets/images/cover.webp"\ncover_alt: "Diagrama"\n')
        self.generate()
        seo.validate(self.root)
        page = (self.root / "artigos/primeiro/index.html").read_text(encoding="utf-8")
        self.assertIn('property="og:image" content="https://rodrioliveira.com/assets/images/cover.webp"', page)
        self.assertIn('name="twitter:image" content="https://rodrioliveira.com/assets/images/cover.webp"', page)
        self.assertIn('"image":"https://rodrioliveira.com/assets/images/cover.webp"', page)

    def test_newsletter_feed_preserves_publication_identity_without_article_media(self):
        articles = newsletter.load_articles(renderer.ROOT)
        result = newsletter.build_feed(self.root, articles)
        self.assertEqual(result, newsletter.build_feed(self.root, articles))
        self.assertTrue(result.startswith(b'<?xml version="1.0" encoding="utf-8"?>'))
        rss = ET.fromstring(result)
        self.assertEqual(rss.attrib, {"version": "2.0"})
        channel = rss.find("channel")
        self.assertEqual(channel.findtext("language"), "pt-BR")
        self.assertEqual(channel.findtext("link"), newsletter.NEWSLETTER_URL)
        self.assertEqual(channel.findtext("image/link"), channel.findtext("link"))
        self.assertEqual(channel.findtext("image/title"), channel.findtext("title"))
        self.assertEqual(channel.find(f"{{{seo.ATOM}}}link").get("href"), newsletter.FEED_URL)
        self.assertIn("Todos os direitos reservados", channel.findtext("copyright"))
        for item, article in zip(channel.findall("item"), articles, strict=True):
            self.assertEqual(item.findtext("guid"), article.get("finalUrl") or article["url"])
            self.assertEqual(item.findtext("link"), item.findtext("guid"))
            self.assertEqual(item.find("guid").attrib, {"isPermaLink": "true"})
            self.assertEqual(item.findtext("pubDate"), newsletter.rss_date(article["publishedAt"]))
            self.assertEqual(item.findtext(f"{{{DC}}}creator"), "Rodrigo de Oliveira")
            self.assertIsNone(item.find(f"{{{MEDIA}}}thumbnail"))
            self.assertIsNone(item.find("category"))
        with self.assertRaisesRegex(ValueError, "GUIDs must be present and unique"):
            newsletter.build_feed(self.root, [articles[0], articles[0]])

    def test_utc_year_rollover_keeps_all_public_feeds_deterministic(self):
        authorial = load_articles(renderer.ROOT)
        editions = newsletter.load_articles(renderer.ROOT)

        def build_all():
            return [
                *(feeds.build_feed(renderer.ROOT, language, authorial) for language in renderer.LANG_ORDER),
                newsletter.build_feed(renderer.ROOT, editions),
            ]

        with patch("rss_feed.datetime", wraps=datetime) as clock:
            builds = []
            for instant in (datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
                            datetime(2027, 1, 1, tzinfo=timezone.utc),
                            datetime(2028, 1, 1, tzinfo=timezone.utc)):
                clock.now.return_value = instant
                builds.append(build_all())
            clock.now.assert_not_called()
        self.assertEqual(builds[0], builds[1])
        self.assertEqual(builds[1], builds[2])

        with patch("rss_feed.COPYRIGHT_YEAR", COPYRIGHT_YEAR + 1):
            updated = build_all()
        for before, after in zip(builds[0], updated, strict=True):
            with self.subTest(feed=ET.fromstring(after).findtext("channel/link")):
                self.assertIn(f" {COPYRIGHT_YEAR} Rodrigo".encode(), before)
                self.assertEqual(
                    before.replace(f" {COPYRIGHT_YEAR} Rodrigo".encode(),
                                   f" {COPYRIGHT_YEAR + 1} Rodrigo".encode(), 1),
                    after,
                )

    def test_article_index_links_to_its_own_feed_and_offline_library(self):
        self.generate()
        for language, route in renderer.ROUTES.items():
            with self.subTest(language=language):
                page = renderer.output_path(self.root, route).read_text(encoding="utf-8")
                actions = page.split('<div class="authorial-catalog-actions">', 1)[1].split('</div>', 1)[0]
                self.assertIn(f'href="{renderer.OFFLINE_LIBRARIES[language]}"', actions)
                self.assertIn(f'href="{route}rss/"', actions)
                utility = renderer.output_path(self.root, renderer.RSS_ROUTES[language]).read_text(encoding="utf-8")
                head, body = utility.split("</head>", 1)
                for feed in (route + "feed.xml", "/newsletter/feed.xml"):
                    self.assertRegex(head, rf'<link rel="alternate" type="application/rss\+xml" [^>]+href="{seo.ORIGIN}{feed}"')
                    self.assertIn(f'value="{seo.ORIGIN}{feed}" readonly', body)
                self.assertNotRegex(body, r'<a\b[^>]+href="[^"]*feed\.xml"')
                self.assertIn('name="robots" content="noindex,follow"', utility)
                self.assertNotIn('/assets/js/offline-reading.js', utility)
                self.assertIn(renderer.RSS_LABEL[language], actions)

    def test_llms_projection_never_includes_drafts(self):
        config = agents.load_config()
        records = [
            {"id": "first-pt", "language": "pt-BR", "title": "Primeiro", "url": "/artigos/primeiro/",
             "published_at": "2026-12-01", "status": "published"},
            {"id": "draft-pt", "language": "pt-BR", "title": "Oculto", "url": "/artigos/oculto/",
             "published_at": "2026-12-02", "status": "draft"},
        ]
        content = agents.build_llms(config, seo.ORIGIN, records).decode("utf-8")
        self.assertIn("/artigos/primeiro/", content)
        self.assertNotIn("/artigos/oculto/", content)


if __name__ == "__main__":
    unittest.main()
