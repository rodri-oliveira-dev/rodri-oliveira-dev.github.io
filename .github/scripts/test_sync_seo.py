"""Regression coverage for deterministic sitemap lastmod generation."""

import base64
import importlib.util
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from site_domain import load_domain_config
from webmcp_origin_trial import CHARSET, REGISTER_SCRIPT, load_trial, synchronize_meta


SCRIPT = Path(__file__).with_name("sync-seo.py")
SPEC = importlib.util.spec_from_file_location("sync_seo", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)


class WebMCPMarkup(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.language = None
        self.in_head = False
        self.scripts = []
        self.tokens = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html":
            self.language = attributes.get("lang")
        if tag == "head":
            self.in_head = True
        if tag == "script" and attributes.get("src") == "/assets/js/webmcp.js":
            self.scripts.append(self.getpos())
        if tag == "meta" and (attributes.get("http-equiv") or "").lower() == "origin-trial":
            self.tokens.append((attributes.get("content"), self.in_head, self.getpos()))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


class WebMCPOriginTrialTests(unittest.TestCase):
    def test_every_registration_page_uses_the_same_active_token_before_the_script(self):
        token, expiry = load_trial()
        if token:
            self.assertGreater(expiry, datetime.now(timezone.utc), "Renew or remove the expired WebMCP token")
        paths = subprocess.check_output(["git", "ls-files", "-z", "--", "*.html"], cwd=sync.ROOT).split(b"\0")
        languages = set()
        for name in filter(None, paths):
            path = sync.ROOT / name.decode("utf-8")
            page = WebMCPMarkup(path.read_text(encoding="utf-8"))
            with self.subTest(page=path.relative_to(sync.ROOT)):
                if not page.scripts or not token:
                    self.assertEqual(len(page.tokens), 0)
                else:
                    self.assertEqual(len(page.tokens), 1)
                    actual_token, in_head, position = page.tokens[0]
                    self.assertTrue(actual_token == token, "Origin Trial token differs from the versioned configuration")
                    self.assertTrue(in_head)
                    self.assertLess(position, page.scripts[0])
                    languages.add(page.language)
        if token:
            self.assertEqual(languages, {"pt-BR", "en", "es-419"})

    def test_token_payload_must_match_origin_feature_and_expiry(self):
        payload = {"origin": load_domain_config()["canonicalOrigin"] + ":443",
                   "feature": "WebMCP", "expiry": 1_800_000_000}
        expected = "2027-01-15T08:00:00Z"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "origin-trial.json"
            for changes, error in (
                ({"origin": "https://other.example:443"}, "canonical origin"),
                ({"isThirdParty": True}, "canonical origin"),
                ({"isSubdomain": True}, "canonical origin"),
                ({"feature": "OtherFeature"}, "must enable WebMCP"),
                ({"expiry": 1_800_000_001}, "expiry differs"),
                ({"expiry": False}, "invalid expiry"),
            ):
                with self.subTest(changes=changes):
                    body = json.dumps(payload | changes).encode("utf-8")
                    fixture = base64.b64encode(b"\x02" + bytes(64) + len(body).to_bytes(4, "big") + body).decode()
                    path.write_text(json.dumps({"token": fixture, "expiresAt": expected}), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, error):
                        load_trial(path)
            path.write_text('{"token":"truncated", "expiresAt":"2027-01-15T08:00:00Z"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Malformed"):
                load_trial(path)
            path.write_text('{"token":null, "expiresAt":null}', encoding="utf-8")
            self.assertEqual(load_trial(path), (None, None))

    def test_rotation_and_removal_only_change_the_generated_meta(self):
        html = f"<head>\n{CHARSET}</head>\n<body>{REGISTER_SCRIPT}</body>"
        old = '  <meta http-equiv="origin-trial" content="old">\n'
        new = old.replace('"old"', '"new"')
        active = synchronize_meta(html, old)
        self.assertEqual(active, html.replace(CHARSET, CHARSET + old))
        self.assertEqual(synchronize_meta(active.replace(old, old * 2), new), html.replace(CHARSET, CHARSET + new))
        self.assertEqual(synchronize_meta(active, ""), html)
        self.assertEqual(synchronize_meta(active.replace(REGISTER_SCRIPT, ""), new), html.replace(REGISTER_SCRIPT, ""))


class SeoWriterTests(unittest.TestCase):
    def test_writer_uses_lf_and_preserves_unchanged_file_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "page.html"
            sync.write_utf8_lf_if_changed(path, "café\r\nnext\r\n")
            self.assertEqual(path.read_bytes(), "café\nnext\n".encode("utf-8"))
            timestamp = path.stat().st_mtime_ns
            sync.write_utf8_lf_if_changed(path, "café\r\nnext\r\n")
            self.assertEqual(path.stat().st_mtime_ns, timestamp)

    @patch.object(sync, "file_was_dirty")
    def test_authorial_sitemap_excludes_drafts_and_tracks_published_page_changes(self, dirty):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for route in ("artigos", "en/articles", "es/articulos", "artigos/primeiro", "en/articles/first"):
                page = root / route / "index.html"
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_text("generated fixture", encoding="utf-8")
            for language, identity, slug, state in (
                ("pt-BR", "primeiro-pt", "primeiro", "published"),
                ("en", "first-en", "first", "published"),
                ("es-419", "primero-es", "primero", "draft"),
            ):
                source = root / "content/articles" / language / f"{identity}.md"
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text(f'''---
id: {identity}
translation_id: first
title: "Fixture {identity}"
description: "Fixture description"
language: {language}
slug: {slug}
author: "Rodrigo de Oliveira"
tags:
  - arquitetura
published_at: 2026-12-01
status: {state}
---

Fixture body.
''', encoding="utf-8")
            catalogs = {root / "artigos/index.html", root / "en/articles/index.html"}
            dirty.side_effect = catalogs.__contains__
            existing = {"https://rodrioliveira.com/artigos/primeiro/": "2026-12-04"}
            blocks = sync.authorial_sitemap_blocks("2026-12-13", existing, root)
            self.assertEqual(blocks.count("<loc>"), 4)
            self.assertIn("https://rodrioliveira.com/en/articles/first/", blocks)
            self.assertNotIn("<loc>https://rodrioliveira.com/es/articulos/</loc>", blocks)
            self.assertNotIn("/es/articulos/primero/", blocks)
            portuguese_article = blocks.split("<loc>https://rodrioliveira.com/artigos/primeiro/</loc>")[1].split("</url>")[0]
            self.assertIn('hreflang="en" href="https://rodrioliveira.com/en/articles/first/"', portuguese_article)
            self.assertNotIn('hreflang="es"', portuguese_article)
            self.assertIn("<lastmod>2026-12-04</lastmod>", portuguese_article)
            self.assertEqual(blocks.count("<lastmod>2026-12-13</lastmod>"), 2)
            self.assertEqual(blocks.count("<lastmod>2026-12-01</lastmod>"), 1)

            dirty.side_effect = (catalogs | {root / "artigos/primeiro/index.html"}).__contains__
            updated = sync.authorial_sitemap_blocks("2026-12-13", existing, root)
            self.assertEqual(updated, blocks.replace("<lastmod>2026-12-04</lastmod>",
                                                     "<lastmod>2026-12-13</lastmod>"))


class SitemapLastModifiedTests(unittest.TestCase):
    def setUp(self):
        self.path = Path("case-studies/example/index.html")
        self.url = load_domain_config()["canonicalOrigin"] + "/case-studies/example/"
        self.existing = {self.url: "2026-10-21"}

    @patch.object(sync, "git_last_modified", return_value="2026-10-22")
    @patch.object(sync, "file_was_dirty", return_value=False)
    def test_clean_page_preserves_committed_lastmod_across_days(
        self,
        _dirty,
        _git_last_modified,
    ):
        result = sync.page_lastmod(
            self.url,
            self.path,
            "2026-10-22",
            self.existing,
        )

        self.assertEqual(result, "2026-10-21")

    @patch.object(sync, "git_last_modified", return_value="2026-10-20")
    @patch.object(sync, "file_was_dirty", return_value=True)
    def test_dirty_page_uses_generation_date(self, _dirty, _git_last_modified):
        result = sync.page_lastmod(
            self.url,
            self.path,
            "2026-10-22",
            self.existing,
        )

        self.assertEqual(result, "2026-10-22")

    @patch.object(sync, "git_last_modified", return_value="2026-10-20")
    @patch.object(sync, "file_was_dirty", return_value=False)
    def test_new_clean_page_falls_back_to_git_date(
        self,
        _dirty,
        _git_last_modified,
    ):
        result = sync.page_lastmod(
            self.url,
            self.path,
            "2026-10-22",
            {},
        )

        self.assertEqual(result, "2026-10-20")


class ArticleLanguageSeoTests(unittest.TestCase):
    def test_home_structured_data_uses_only_articles_in_the_home_language(self):
        with tempfile.TemporaryDirectory() as directory:
            pt_catalog = Path(directory) / "newsletter.json"
            pt_catalog.write_text(json.dumps([
                {"title": "Português", "url": "https://www.linkedin.com/pulse/pt", "publishedAt": "2026-11-01", "language": "pt-BR"},
                {"title": "English", "url": "https://www.linkedin.com/pulse/en", "publishedAt": "2026-11-02", "language": "en"},
            ]), encoding="utf-8")
            with patch.object(sync, "DATA_PATH", pt_catalog):
                self.assertEqual([item["title"] for item in sync.load_articles()], ["Português"])


class SpanishInfrastructureTests(unittest.TestCase):
    def test_person_uses_official_senior_role_in_every_language(self):
        senior_terms = {
            "pt-BR": "Sênior",
            "en": "Senior",
            "es-419": "Senior",
        }
        for language, senior_term in senior_terms.items():
            person = sync.person_node(language)

            self.assertEqual(person["jobTitle"], "Senior Software Architect")
            self.assertIn(senior_term, person["description"])

    def test_person_exposes_visible_architecture_competencies_in_every_language(self):
        expected_topics = {
            "pt-BR": {
                "Integração de Sistemas e APIs",
                "Modernização de Sistemas Legados",
                "Cloud Computing",
                "Segurança de Software",
                "Manutenibilidade",
                "Engenharia de Software Assistida por IA", "Agentic Engineering",
                "Governança Arquitetural", "Infraestrutura como Código", "Terraform",
            },
            "en": {
                "Systems Integration and APIs",
                "Legacy System Modernization",
                "Cloud Computing",
                "Software Security",
                "Maintainability",
                "AI-Assisted Software Engineering", "Agentic Engineering",
                "Architecture Governance", "Infrastructure as Code", "Terraform",
            },
            "es-419": {
                "Integración de Sistemas y APIs",
                "Modernización de Sistemas Legados",
                "Cloud Computing",
                "Seguridad de Software",
                "Mantenibilidad",
                "Ingeniería de Software Asistida por IA", "Agentic Engineering",
                "Gobernanza Arquitectónica", "Infraestructura como Código", "Terraform",
            },
        }
        for language, topics in expected_topics.items():
            person = sync.person_node(language)
            self.assertTrue(topics.issubset(set(person["knowsAbout"])))

    def test_spanish_uses_latin_american_html_language_and_seo_hreflang(self):
        variant = sync.LANGUAGE_VARIANTS["es-419"]
        payload = sync.structured_data(
            "es-419",
            [],
            ("pt-BR", "en", "es-419"),
        )
        profile = next(node for node in payload["@graph"] if node["@type"] == "ProfilePage")

        self.assertEqual(variant["html"], "es-419")
        self.assertEqual(variant["hreflang"], "es")
        self.assertEqual(profile["inLanguage"], "es-419")
        self.assertEqual(profile["url"], sync.ES_URL)

    def test_authorial_rss_and_schema_follow_the_same_published_highlights(self):
        articles = []
        for language, route in (("en", "/en/articles/"), ("es-419", "/es/articulos/")):
            for day in (2, 5, 4, 1, 3, 6):
                articles.append({
                    "title": f"Article {day}",
                    "url": f"{route}article-{day}/",
                    "published_at": f"2026-12-0{day}",
                    "description": "Description",
                    "language": language,
                    "status": "draft" if day == 6 else "published",
                })
        for language, route in (("en", "/en/articles/"), ("es-419", "/es/articulos/")):
            with self.subTest(language=language):
                graph = sync.structured_data(language, articles)["@graph"]
                profile = next(node for node in graph if node["@type"] == "ProfilePage")
                nodes = [node for node in graph if node["@type"] == "Article"]
                urls = [sync.SITE_URL.rstrip("/") + route + f"article-{day}/" for day in (5, 4, 3, 2)]
                self.assertEqual([node["url"] for node in nodes], urls)
                self.assertEqual(profile["hasPart"], [{"@id": url + "#article"} for url in urls])
                self.assertEqual({node["inLanguage"] for node in nodes}, {language})
                self.assertIn(f'href="{sync.SITE_URL.rstrip("/")}{route}feed.xml"', sync.rss_discovery(language))
                self.assertIn(f'href="{sync.PT_FEED_URL}"', sync.rss_discovery(language))
                person = next(node for node in graph if node["@type"] == "Person")
                self.assertEqual(person["sameAs"], sync.PERSON_PROFILES)
                empty = sync.structured_data(language, [])["@graph"]
                self.assertFalse(any(node["@type"] == "Article" or "hasPart" in node for node in empty))

    def test_localized_resumes_share_the_homepage_person_and_keep_the_profile_page(self):
        for language, resume in sync.RESUME_PAGES.items():
            with self.subTest(language=language):
                original = resume.read_text(encoding="utf-8")
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "index.html"
                    path.write_text(original, encoding="utf-8")
                    sync.synchronize_resume_identity(path)
                    once = path.read_bytes()
                    sync.synchronize_resume_identity(path)
                    self.assertEqual(path.read_bytes(), once)
                graph = json.loads(sync.JSON_LD_PATTERN.search(once.decode()).group("payload"))["@graph"]
                person = next(node for node in graph if node["@type"] == "Person")
                profile = next(node for node in graph if node["@type"] == "ProfilePage")
                expected = sync.person_node(language)
                self.assertEqual({key: person[key] for key in sync.person_identity()},
                                 {key: expected[key] for key in sync.person_identity()})
                self.assertEqual(profile["url"], sync.RESUME_URLS[language])
                self.assertEqual(profile["isPartOf"], {"@id": sync.WEBSITE_ID})

    def test_published_full_person_nodes_share_the_same_verified_identity(self):
        # Independent expected values protect the public identity from accidental drift.
        expected = {
            "@id": f"{sync.SITE_URL}#person",
            "name": "Rodrigo de Oliveira",
            "url": sync.SITE_URL,
            "alternateName": ["rodri-oliveira-dev", "rodri.oliveira.dev", "rodrigodotnet", "rodrioliveirait", "RodriOliveira"],
            "sameAs": [
                "https://github.com/rodri-oliveira-dev",
                "https://www.linkedin.com/in/rodri-oliveira-dev",
                "https://dev.to/rodri-oliveira-dev",
                "https://medium.com/@rodrigodotnet",
                "https://www.nuget.org/profiles/rodri-oliveira-dev",
                "https://hashnode.com/@rodri-oliveira-dev",
                "https://linktr.ee/rodri.oliveira.dev",
                "https://threads.net/@rodri.oliveira.dev",
                "https://x.com/rodrioliveirait",
                "https://www.reddit.com/user/RodriOliveira/",
                "https://www.youtube.com/@rodrigodotnet",
                "https://hub.docker.com/u/rodrigodotnet",
            ],
            "image": [f"{sync.SITE_URL}assets/profile/{filename}" for filename in (
                "rodrigo-about.webp", "rodrigo-about-1x1.webp",
                "rodrigo-about-4x3.webp", "rodrigo-about-16x9.webp",
            )],
            "worksFor": {"@type": "Organization", "name": "CI&T"},
            "hasOccupation": {"@type": "Occupation", "name": "Software Architect"},
            "alumniOf": [
                {"@type": "CollegeOrUniversity", "name": "UNIP"},
                {"@type": "CollegeOrUniversity", "name": "UNINTER"},
            ],
        }
        self.assertEqual(sync.person_identity(), expected)
        for language, variant in sync.LANGUAGE_VARIANTS.items():
            for path in (variant["index"], sync.RESUME_PAGES[language]):
                with self.subTest(language=language, path=path):
                    html = path.read_text(encoding="utf-8")
                    graph = json.loads(sync.JSON_LD_PATTERN.search(html).group("payload"))["@graph"]
                    people = [node for node in graph if node["@type"] == "Person"]
                    self.assertEqual(len(people), 1)
                    self.assertEqual({key: people[0][key] for key in expected}, expected)
                    profile = next(node for node in graph if node["@type"] == "ProfilePage")
                    self.assertEqual(profile["mainEntity"], {"@id": sync.PERSON_ID})
                    self.assertEqual(profile["isPartOf"], {"@id": sync.WEBSITE_ID})

    def test_portuguese_home_discovers_distinct_authorial_and_newsletter_feeds(self):
        discovery = sync.rss_discovery("pt-BR")
        self.assertIn(f'title="Artigos RSS" href="{sync.SITE_URL}artigos/feed.xml"', discovery)
        self.assertIn(f'title="Café com código — RSS" href="{sync.PT_FEED_URL}"', discovery)
        self.assertEqual(discovery.count('hreflang="pt-BR"'), 2)

    def test_authorial_title_cannot_terminate_json_ld_script(self):
        title = "Arquitectura </script><script>alert(1)</script>"
        articles = [{
            "title": title,
            "url": "/es/articulos/arquitectura-segura/",
            "published_at": "2026-10-26",
            "description": "Contenido original en español.",
            "language": "es-419",
            "status": "published",
        }]
        block = sync.structured_block("es-419", articles)
        json_text = block.split('<script type="application/ld+json">\n', 1)[1].rsplit(
            "\n  </script>", 1
        )[0]
        article = next(node for node in json.loads(json_text)["@graph"] if node["@type"] == "Article")
        self.assertNotIn("</script>", json_text.lower())
        self.assertIn("\\u003c/script>", json_text)
        self.assertEqual(article["headline"], title)

    def test_hreflang_never_references_an_absent_spanish_page(self):
        html = """<head>
  <link rel="alternate" hreflang="pt-BR" href="https://example.test/">
  <link rel="alternate" hreflang="en" href="https://example.test/en/">
  <link rel="alternate" hreflang="x-default" href="https://example.test/">
</head>"""

        updated = sync.synchronize_hreflang(
            html,
            {"pt-BR": "https://example.test/", "en": "https://example.test/en/"},
        )

        self.assertNotIn('hreflang="es"', updated)
        self.assertNotIn("/es/", updated)

    @patch.object(sync, "git_last_modified", return_value="2026-10-20")
    @patch.object(sync, "file_was_dirty", return_value=False)
    def test_case_study_sitemap_is_deterministic_and_progressive(
        self,
        _dirty,
        _git_last_modified,
    ):
        paths = {
            "pt-BR": Path("case-studies/example/index.html"),
            "en": Path("en/case-studies/example/index.html"),
            "es-419": Path("es/case-studies/example/index.html"),
        }

        first = sync.case_study_sitemap_block("example", paths, "2026-10-22", {})
        second = sync.case_study_sitemap_block("example", paths, "2026-10-22", {})

        self.assertEqual(first, second)
        self.assertEqual(first.count('hreflang="es"'), 3)
        self.assertIn("/es/case-studies/example/", first)

    def test_partial_spanish_coverage_requires_explicit_migration_mode(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            variants = {}
            for language, relative in (
                ("pt-BR", "case-studies"),
                ("en", "en/case-studies"),
                ("es-419", "es/case-studies"),
            ):
                variants[language] = dict(sync.LANGUAGE_VARIANTS[language])
                variants[language]["case_root"] = root / relative

            for language in ("pt-BR", "en"):
                for slug in ("translated", "pending"):
                    page = variants[language]["case_root"] / slug / "index.html"
                    page.parent.mkdir(parents=True, exist_ok=True)
                    page.touch()
            spanish_page = variants["es-419"]["case_root"] / "translated/index.html"
            spanish_page.parent.mkdir(parents=True, exist_ok=True)
            spanish_page.touch()

            with patch.object(sync, "LANGUAGE_VARIANTS", variants):
                discovered = sync.discover_case_studies(require_complete_spanish=False)

            by_slug = dict(discovered)
            self.assertIn("es-419", by_slug["translated"])
            self.assertNotIn("es-419", by_slug["pending"])

    def test_strict_spanish_coverage_is_available_for_final_validation(self):
        with patch.object(sync, "ES_INDEX", Path("missing-es-index.html")):
            with self.assertRaisesRegex(SystemExit, "Spanish coverage is incomplete"):
                sync.discover_case_studies(require_complete_spanish=True)

    def test_home_navigation_exposes_all_languages_and_marks_current_page(self):
        for relative_path in ("index.html", "en/index.html", "es/index.html"):
            html = (sync.ROOT / relative_path).read_text(encoding="utf-8")
            self.assertIn('class="language-switcher"', html)
            self.assertIn('aria-current="page"', html)
            for href in ('href="/"', 'href="/en/"', 'href="/es/"'):
                self.assertIn(href, html)


class CaseStudyStructuredDataTests(unittest.TestCase):
    def test_case_study_schema_stays_with_content_and_social_image_has_fallback(self):
        for slug, paths in sync.discover_case_studies():
            for language, path in paths.items():
                html = path.read_text(encoding="utf-8")
                match = sync.JSON_LD_PATTERN.search(html)
                self.assertIsNotNone(match, (slug, language))
                self.assertGreater(match.start(), html.index("</head>"), (slug, language))
                self.assertLess(match.end(), html.index("</main>"), (slug, language))
                payload = json.loads(match.group("payload"))
                self.assertIn(
                    f'<meta property="og:image" content="{payload["image"]}">',
                    html,
                    (slug, language),
                )
                self.assertNotIn('name="twitter:image"', html, (slug, language))

    def test_case_study_reuses_canonical_author_and_website_entities(self):
        page_url = f"{sync.SITE_URL}case-studies/example/"
        repository = "https://github.com/rodri-oliveira-dev/example"
        payload = {
            "@context": "https://schema.org",
            "@type": ["Article", "TechArticle"],
            "headline": "Example",
            "url": page_url,
            "author": {"@type": "Person", "name": "Rodrigo de Oliveira"},
            "about": {
                "@type": "SoftwareSourceCode",
                "name": "Example",
                "codeRepository": repository,
            },
        }

        result = sync.normalize_case_study_structured_data(payload)

        self.assertEqual(result["@id"], f"{page_url}#article")
        self.assertEqual(result["author"]["@id"], sync.PERSON_ID)
        self.assertEqual(result["author"]["url"], sync.SITE_URL)
        self.assertEqual(result["isPartOf"]["@id"], sync.WEBSITE_ID)
        self.assertEqual(result["mainEntityOfPage"]["@id"], page_url)
        self.assertEqual(
            result["about"]["@id"],
            f"{repository}#software-source-code",
        )

    def test_project_roles_and_book_are_canonical_and_evidence_backed(self):
        for slug, paths in sync.discover_case_studies():
            for language, path in paths.items():
                payload = json.loads(sync.JSON_LD_PATTERN.search(path.read_text(encoding="utf-8")).group("payload"))
                about = payload.get("about")
                if slug in sync.TOPICAL_CASE_PROJECTS:
                    self.assertIsInstance(about, list)
                    source = payload["mentions"]
                    self.assertEqual(source["@type"], "SoftwareSourceCode")
                    self.assertEqual(source["maintainer"], {"@id": sync.PERSON_ID})
                    self.assertEqual(source["@id"], source["codeRepository"] + "#software-source-code")
                    self.assertNotIn("creator", source)
                    continue
                self.assertIsInstance(about, dict)
                repository = about.get("codeRepository")
                roles = sync.PROJECT_ROLES.get(repository, ())
                for role in roles:
                    self.assertEqual(about[role], {"@id": sync.PERSON_ID}, (slug, language))
                if slug == "dapper-fluentmap":
                    self.assertNotIn("creator", about)
                    self.assertNotIn("author", about)
                if slug == "engenharia-dotnet":
                    book = payload["mentions"]
                    self.assertEqual(book["@id"], f"{sync.SITE_URL}case-studies/engenharia-dotnet/#book")
                    self.assertEqual(book["@type"], "Book")
                    self.assertEqual(book["author"], {"@id": sync.PERSON_ID})
                    self.assertEqual(book["inLanguage"], "pt-BR")
                    self.assertEqual(book["license"], "https://creativecommons.org/licenses/by-nc/4.0/deed.pt")
                    self.assertTrue(book["isAccessibleForFree"])
                    self.assertEqual(book["url"], f"{sync.SITE_URL}livros/engenharia-dotnet/")
                else:
                    self.assertNotIn("mentions", payload)

    def test_book_landing_graph_matches_study_and_represents_the_official_edition(self):
        from book_catalog import COVER, ROUTES, SOCIAL_IMAGE, load_snapshot

        snapshot = load_snapshot()
        reference = next((item for item in snapshot["editions"] if item["tag"] == snapshot["referenceEditionTag"]), None)
        self.assertTrue((sync.ROOT / COVER.lstrip("/")).is_file())
        self.assertTrue((sync.ROOT / SOCIAL_IMAGE.lstrip("/")).is_file())
        for language, route in ROUTES.items():
            with self.subTest(language=language):
                html = (sync.ROOT / route.strip("/") / "index.html").read_text(encoding="utf-8")
                payload = json.loads(sync.JSON_LD_PATTERN.search(html).group("payload"))
                page, book = payload["@graph"]
                self.assertEqual(page["inLanguage"], language)
                self.assertEqual(page["mainEntity"], {"@id": book["@id"]})
                self.assertEqual(page["url"], sync.SITE_URL.rstrip("/") + route)
                self.assertEqual(book["@id"], sync.book_entity()["@id"])
                self.assertEqual(book["inLanguage"], "pt-BR")
                self.assertEqual(book["author"], {"@id": sync.PERSON_ID})
                self.assertNotIn("datePublished", book)
                if reference:
                    self.assertEqual(book["workExample"]["datePublished"], reference["publishedAt"][:10])
                    self.assertEqual({item["encodingFormat"] for item in book["workExample"]["encoding"]},
                                     {"application/pdf", "application/epub+zip"})
                else:
                    self.assertNotIn("workExample", book)
                self.assertIn(f'<meta property="og:image" content="{sync.SITE_URL.rstrip("/")}{SOCIAL_IMAGE}">', html)

    def test_profile_discovery_images_exist(self):
        for filename in sync.PERSON_IMAGE_FILES:
            self.assertTrue((sync.ROOT / "assets/profile" / filename).is_file(), filename)

    def test_case_study_rejects_urls_outside_the_portfolio(self):
        with self.assertRaisesRegex(SystemExit, "invalid URL"):
            sync.normalize_case_study_structured_data({
                "url": "https://example.com/case-study/",
            })

    def test_case_study_preserves_topic_list_when_no_source_entity_exists(self):
        topics = ["Software Architecture", "Distributed Systems"]
        payload = {
            "url": f"{sync.SITE_URL}case-studies/example/",
            "about": topics,
        }

        result = sync.normalize_case_study_structured_data(payload)

        self.assertEqual(result["about"], topics)



class ServicePageSeoTests(unittest.TestCase):
    def sample_html(self, language: str) -> str:
        """Provide minimal service-page markup for localized SEO assertions."""
        url = sync.SERVICE_URLS[language]
        return f'''<!doctype html>
<html lang="{language}">
<head>
  <title>Software Architecture Consulting</title>
  <meta name="description" content="Technical reviews and modernization">
  <link rel="canonical" href="{url}">
</head>
<body>
  <h1>Architecture for evolving systems</h1>
  <article class="services-card"><h3>Architecture review</h3></article>
  <article class="services-card"><h3>.NET modernization</h3></article>
  <article class="services-card"><h3>APIs</h3></article>
  <article class="services-card"><h3>Engineering guidance</h3></article>
</body>
</html>'''

    def test_schema_reuses_person_and_site_without_unverified_offers(self):
        """Verify service schema uses canonical identities and no fabricated offers."""
        for language in sync.SERVICE_PAGES:
            payload = sync.service_structured_data(language, self.sample_html(language))
            graph = {node["@type"]: node for node in payload["@graph"]}
            self.assertEqual(set(graph), {"WebPage", "Service", "BreadcrumbList"})
            self.assertEqual(graph["WebPage"]["inLanguage"], language)
            self.assertEqual(graph["WebPage"]["isPartOf"]["@id"], sync.WEBSITE_ID)
            self.assertEqual(graph["Service"]["provider"]["@id"], sync.PERSON_ID)
            self.assertEqual(len(graph["Service"]["serviceType"]), 4)
            self.assertNotIn("offers", graph["Service"])

    def test_hreflang_is_reciprocal_and_generation_is_idempotent(self):
        """Ensure all locale links are reciprocal and serialization is stable."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            for language in sync.SERVICE_PAGES:
                page = Path(temporary_directory) / language / "index.html"
                page.parent.mkdir(parents=True)
                page.write_text(self.sample_html(language), encoding="utf-8")
                sync.synchronize_service_page(language, page)
                generated = page.read_text(encoding="utf-8")
                sync.synchronize_service_page(language, page)
                self.assertEqual(page.read_text(encoding="utf-8"), generated)
                for code, url in sync.SERVICE_URLS.items():
                    hreflang = sync.LANGUAGE_VARIANTS[code]["hreflang"]
                    self.assertIn(
                        f'<link rel="alternate" hreflang="{hreflang}" href="{url}">',
                        generated,
                    )
                self.assertIn('hreflang="x-default"', generated)
                self.assertEqual(generated.count("SEO_SERVICES_STRUCTURED_DATA:START"), 1)

    @patch.object(sync, "git_last_modified", return_value="2026-11-11")
    @patch.object(sync, "page_lastmod", return_value="2026-11-11")
    def test_sitemap_contains_three_reciprocal_urls(self, _lastmod, _git):
        """Check sitemap entry count and language alternates for all services."""
        result = sync.service_sitemap_blocks(sync.SERVICE_PAGES, "2026-11-11", {})
        self.assertEqual(result.count("<url>"), 3)
        self.assertEqual(result.count('hreflang="es"'), 3)
        self.assertEqual(result.count('hreflang="x-default"'), 3)
        for url in sync.SERVICE_URLS.values():
            self.assertIn(f"<loc>{url}</loc>", result)

    @patch.object(sync, "git_last_modified", return_value="2026-11-12")
    @patch.object(sync, "file_was_dirty", return_value=False)
    def test_service_lastmod_advances_after_committed_page_change(self, _dirty, _git):
        """Use the latest committed page date when sitemap entries are older."""
        lastmods = {url: "2026-11-10" for url in sync.SERVICE_URLS.values()}

        result = sync.service_sitemap_blocks(sync.SERVICE_PAGES, "2026-11-13", lastmods)

        self.assertEqual(result.count("<lastmod>2026-11-12</lastmod>"), 3)

    @patch.object(sync, "git_last_modified", return_value="2026-11-09")
    @patch.object(sync, "file_was_dirty", return_value=False)
    def test_service_lastmod_preserves_newer_sitemap_date(self, _dirty, _git):
        """Avoid regressing lastmod if the stored sitemap date is already newer."""
        lastmods = {url: "2026-11-11" for url in sync.SERVICE_URLS.values()}

        result = sync.service_sitemap_blocks(sync.SERVICE_PAGES, "2026-11-13", lastmods)

        self.assertEqual(result.count("<lastmod>2026-11-11</lastmod>"), 3)

    @patch.object(sync, "git_last_modified", return_value="2026-11-10")
    @patch.object(sync, "file_was_dirty", return_value=True)
    def test_service_lastmod_uses_today_for_local_changes(self, _dirty, _git):
        """Use the generation date when service pages have uncommitted edits."""
        lastmods = {url: "2026-11-09" for url in sync.SERVICE_URLS.values()}

        result = sync.service_sitemap_blocks(sync.SERVICE_PAGES, "2026-11-13", lastmods)

        self.assertEqual(result.count("<lastmod>2026-11-13</lastmod>"), 3)

    def test_incomplete_translations_are_rejected(self):
        """Reject any missing service translation rather than indexing partial pages."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            pt = Path(temporary_directory) / "servicos/index.html"
            pt.parent.mkdir(parents=True)
            pt.touch()
            pages = {"pt-BR": pt, "en": Path(temporary_directory) / "missing-en",
                     "es-419": Path(temporary_directory) / "missing-es"}
            with patch.object(sync, "SERVICE_PAGES", pages):
                with self.assertRaisesRegex(SystemExit, "incomplete"):
                    sync.existing_service_variants()


class ResumeSeoTests(unittest.TestCase):
    @patch.object(sync, "git_last_modified", return_value="2026-11-13")
    @patch.object(sync, "page_lastmod", return_value="2026-11-13")
    def test_sitemap_contains_three_reciprocal_resume_urls(self, _lastmod, _git):
        result = sync.resume_sitemap_blocks(sync.RESUME_PAGES, "2026-11-13", {})
        self.assertEqual(result.count("<url>"), 3)
        self.assertEqual(result.count('hreflang="pt-BR"'), 3)
        self.assertEqual(result.count('hreflang="en"'), 3)
        self.assertEqual(result.count('hreflang="es"'), 3)
        self.assertEqual(result.count('hreflang="x-default"'), 3)
        for url in sync.RESUME_URLS.values():
            self.assertIn(f"<loc>{url}</loc>", result)

    def test_incomplete_resume_translations_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            pt = Path(temporary_directory) / "curriculo/index.html"
            pt.parent.mkdir(parents=True)
            pt.touch()
            pages = {"pt-BR": pt, "en": Path(temporary_directory) / "missing-en",
                     "es-419": Path(temporary_directory) / "missing-es"}
            with patch.object(sync, "RESUME_PAGES", pages):
                with self.assertRaisesRegex(SystemExit, "incomplete"):
                    sync.existing_resume_variants()


if __name__ == "__main__":
    unittest.main()
