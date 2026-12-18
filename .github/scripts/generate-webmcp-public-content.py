#!/usr/bin/env python3
"""Project selected public resume and case-study HTML into a static WebMCP catalog."""

import argparse
from html import unescape
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
RESUME_ROUTES = {"pt-BR": "/curriculo/", "en": "/en/resume/", "es-419": "/es/curriculo/"}
CASE_ROOTS = {"pt-BR": "case-studies", "en": "en/case-studies", "es-419": "es/case-studies"}
EXCERPT_FIELDS = ("context", "challenges", "architecturalDecisions", "results")


def plain(fragment):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def capture(pattern, source):
    match = re.search(pattern, source, re.S)
    if not match:
        raise ValueError(f"Required public content missing: {pattern}")
    return match[1]


def section(source, topic):
    return capture(rf'<section class="section {topic}"[^>]*>(.*?)</section>', source)


def period(source):
    markup = capture(r'<p class="date">(.*?)</p>', source)
    dates = re.findall(r'<time datetime="(\d{4}-\d{2})"', markup)
    if not dates:
        dates = re.findall(r"\b\d{4}\b", plain(markup))
    if len(dates) not in (1, 2):
        raise ValueError("Expected a public resume period with one or two dates")
    start, *end = dates
    return {"start": start, "end": end[0] if end else None}


def experience(source):
    entries = []
    for kind, entry in re.findall(r'<article class="career-entry( compact)?">(.*?)</article>', source, re.S):
        company = plain(capture(r"<h3>(.*?)</h3>", entry))
        item = {"company": company, "period": period(entry), "roles": []}
        if kind:
            item["summary"] = plain(capture(r"<p>(.*?)</p>", entry))
        else:
            roles = re.findall(r'<div class="role-heading">(.*?)</div>\s*<p>(.*?)</p>', entry, re.S)
            if len(roles) != entry.count('class="role"') or not roles:
                raise ValueError(f"Incomplete role data in public resume: {company}")
            item["roles"] = [
                {"title": plain(capture(r"<h4>(.*?)</h4>", heading)),
                 "period": period(heading), "summary": plain(summary)}
                for heading, summary in roles
            ]
        entries.append(item)
    return entries


def resume(source, route):
    education = []
    for entry in re.findall(r"<li>(.*?)</li>", section(source, "education"), re.S):
        degree = plain(capture(r"<strong>(.*?)</strong>", entry))
        institution, year = re.fullmatch(r"—\s*(.+),\s*(\d{4})", plain(entry.split("</strong>", 1)[1])).groups()
        education.append({"degree": degree, "institution": institution, "year": int(year)})
    result = {
        "route": route,
        "experience": experience(section(source, "experience")),
        "education": education,
        "skills": {
            "focusAreas": [plain(item) for item in re.findall(r"<li>(.*?)</li>", section(source, "strengths"), re.S)],
            "technologies": [
                {"category": plain(category), "description": plain(description)}
                for category, description in re.findall(
                    r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", section(source, "technologies"), re.S
                )
            ],
        },
    }
    if not all((result["experience"], education, *result["skills"].values())):
        raise ValueError("Missing public resume sections")
    return result


def case_study(source):
    excerpts = {field: [] for field in EXCERPT_FIELDS}
    for field, markup in re.findall(r'<p\b[^>]*data-webmcp-excerpt="([^"]+)"[^>]*>(.*?)</p>', source, re.S):
        text = plain(markup)
        if field not in excerpts or not text:
            raise ValueError(f"Invalid WebMCP excerpt field: {field}")
        excerpts[field].append(text)
    if len(excerpts["context"]) != 1 or not all(excerpts.values()):
        raise ValueError("Each case study needs one context and at least one excerpt in each remaining field")
    return {**excerpts, "context": excerpts["context"][0]}


def main(check):
    resumes = {
        language: resume((ROOT / route.strip("/") / "index.html").read_text(encoding="utf-8"), route)
        for language, route in RESUME_ROUTES.items()
    }
    studies = {
        language: {path.parent.name: case_study(path.read_text(encoding="utf-8"))
                   for path in sorted((ROOT / directory).glob("*/index.html"))}
        for language, directory in CASE_ROOTS.items()
    }
    if not studies["pt-BR"] or any(group.keys() != studies["pt-BR"].keys() for group in studies.values()):
        raise ValueError("The case studies must have matching IDs across locales")

    output = ROOT / "assets/js/webmcp-public-content.mjs"
    data = json.dumps({"resumes": resumes, "caseStudies": studies}, ensure_ascii=False, separators=(",", ":"))
    # Serve the static JSON as an ES module so connect-src can stay closed.
    literal = json.dumps(data, ensure_ascii=False)
    expected = "// Generated from published resumes and case-study excerpts. Do not edit.\n"
    expected += f"export default Object.freeze(JSON.parse({literal}));\n"
    if check:
        if not output.is_file() or output.read_bytes() != expected.encode("utf-8"):
            raise SystemExit("Run python3 .github/scripts/generate-webmcp-public-content.py to regenerate public WebMCP content")
    else:
        output.write_text(expected, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
