"""Generate and validate static agent-discovery manifests deterministically."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from book_catalog import ROUTES as BOOK_ROUTES
from site_domain import load_domain_config
from editorial_content import load_articles as load_authorial_articles

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / ".github" / "agent-readiness.json"
WELL_KNOWN = ROOT / ".well-known"
SKILLS_ROOT = WELL_KNOWN / "agent-skills"
GENERATED_PATHS = (
    SKILLS_ROOT / "index.json",
    WELL_KNOWN / "ard.json",
    WELL_KNOWN / "poppy.json",
    WELL_KNOWN / "ai-catalog.json",
    ROOT / "llms.txt",
)
NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) < 4 or lines[0] != "---":
        raise ValueError(f"Missing YAML frontmatter: {path}")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise ValueError(f"Unclosed YAML frontmatter: {path}") from error
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        if not separator or not value.strip():
            raise ValueError(f"Unsupported frontmatter line in {path}: {line}")
        fields[key.strip()] = value.strip()
    return fields


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def validate_config(config: dict) -> None:
    if "canonical_origin" in config or "planned_origin" in config:
        raise ValueError("Domain origins belong in site-domain.json")
    if "domain" in config["identity"]:
        raise ValueError("Identity domain belongs in site-domain.json")
    load_domain_config()
    names = [skill["name"] for skill in config["skills"]]
    if not names or len(set(names)) != len(names):
        raise ValueError("Public skills must have unique names")
    if any(not NAME_PATTERN.fullmatch(name) for name in names):
        raise ValueError("Public skill names must follow the Agent Skills naming rules")


def build_llms(config: dict, origin: str, articles: list[dict] | None = None) -> bytes:
    """Project the existing public skill links into a lightweight Markdown index."""
    lines = [
        f"# {config['identity']['name']}",
        "",
        "> Public professional portfolio: software architecture, services, open-source projects, "
        "case studies, technical articles and resume. Available in Brazilian Portuguese "
        "(pt-BR), English (en) and Latin American Spanish (es-419).",
        "",
        "Use the localized public pages as the source of truth. Project and case-study claims "
        "describe published evidence, not undisclosed client outcomes.",
        "",
    ]
    lines.extend([
        "## Professional identity",
        "",
        "The same Rodrigo de Oliveira, Senior Software Architect, is described across the "
        "three localized profiles. Resolve public identifiers and public external profile "
        "references using the canonical Person JSON-LD on these pages.",
        "",
        f"- [Perfil profissional (pt-BR)]({origin}/#about)",
        f"- [Professional profile (en)]({origin}/en/#about)",
        f"- [Perfil profesional (es-419)]({origin}/es/#about)",
        "",
    ])
    for skill in sorted(config["skills"], key=lambda item: item["name"] != "discover-book"):
        text = (SKILLS_ROOT / skill["name"] / "SKILL.md").read_text(encoding="utf-8")
        links = re.findall(r"^- (pt-BR|en|es-419): \[([^\]]+)\]\((/[^)\s]*)\)$", text, re.MULTILINE)
        if [language for language, _, _ in links] != ["pt-BR", "en", "es-419"]:
            raise ValueError(f"Invalid localized public links: {skill['name']}")
        if skill["name"] == "discover-book":
            if {language: path for language, _, path in links} != BOOK_ROUTES:
                raise ValueError("The book skill must reference the canonical book pages")
            lines.extend([
                "## Engenharia .NET",
                "",
                "A free book in Brazilian Portuguese. The localized book pages list chapters, study paths and verified PDF and EPUB editions.",
                "",
            ])
        else:
            lines.extend([f"## {skill['display_name']}", ""])
        for language, label, path in links:
            parsed = urlparse(path)
            page = ROOT / parsed.path.lstrip("/") / "index.html"
            if parsed.netloc or parsed.query or not page.is_file() or not page.resolve().is_relative_to(ROOT):
                raise ValueError(f"Invalid public page reference: {path}")
            if parsed.fragment and f'id="{parsed.fragment}"' not in page.read_text(encoding="utf-8"):
                raise ValueError(f"Missing public page fragment: {path}")
            lines.append(f"- [{label} ({language})]({origin}{path})")
        if skill["name"] == "discover-book":
            lines.extend([
                f"- [Technical case study (pt-BR)]({origin}/case-studies/engenharia-dotnet/)",
                f"- [Book discovery skill]({origin}/.well-known/agent-skills/discover-book/SKILL.md)",
            ])
        lines.append("")
        if skill["name"] == "discover-articles":
            lines.extend([
                f"- [Café com código on LinkedIn (pt-BR)]({origin}/#writing): "
                "External newsletter, separate from the site's original articles.",
                "",
            ])
        if skill["name"] == "discover-services":
            lines.extend([
                "On these services pages, compatible browsers expose `generateContactDraft` via WebMCP. "
                "It prepares a local professional email draft for review and manual sending. "
                "The page does not send messages or change external state.",
                "",
            ])
    published = [item for item in (load_authorial_articles() if articles is None else articles)
                 if item["status"] == "published"]
    if published:
        lines.extend(["## Authorial articles", ""])
        for article in sorted(published, key=lambda item: (item["published_at"], item["url"]), reverse=True):
            title = " ".join(article["title"].split()).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            lines.append(f"- [{title} ({article['language']})]({origin}{article['url']})")
        lines.append("")
    lines.extend([
        "## Optional",
        "",
        f"- [Sitemap]({origin}/sitemap.xml): Complete inventory of indexable pages, including localized case studies.",
        f"- [Agent Skills index]({origin}/.well-known/agent-skills/index.json): Public read-only discovery skills.",
        f"- [AI Catalog]({origin}/.well-known/ai-catalog.json): Preferred public resource discovery manifest.",
        f"- [Agentic Resource Discovery]({origin}/.well-known/ard.json): Compatible discovery manifest.",
        "",
    ])
    return "\n".join(lines).encode("utf-8")


def build_outputs() -> dict[Path, bytes]:
    config = load_config()
    validate_config(config)
    origin = load_domain_config()["canonicalOrigin"]
    publisher = urlparse(origin).hostname
    index_skills = []
    ard_entries = []

    for skill in config["skills"]:
        name = skill["name"]
        artifact = SKILLS_ROOT / name / "SKILL.md"
        frontmatter = parse_frontmatter(artifact)
        if frontmatter.get("name") != name:
            raise ValueError(f"Skill name mismatch: {artifact}")
        description = frontmatter.get("description", "")
        if not 1 <= len(description) <= 1024:
            raise ValueError(f"Invalid skill description: {artifact}")
        artifact_bytes = artifact.read_bytes()
        path = f"/.well-known/agent-skills/{name}/SKILL.md"
        index_skills.append(
            {
                "name": name,
                "type": "skill-md",
                "description": description,
                "url": path,
                "digest": f"sha256:{hashlib.sha256(artifact_bytes).hexdigest()}",
            }
        )
        ard_entries.append(
            {
                "@context": "https://agenticresourcediscovery.org/context/v1",
                "identifier": f"urn:air:{publisher}:skill:{name}",
                "displayName": skill["display_name"],
                "type": "application/agent-skills+md",
                "url": f"{origin}{path}",
                "description": description,
                "representativeQueries": skill["representative_queries"],
                "capabilities": skill["capabilities"],
            }
        )

    identity = config["identity"]
    outputs = {
        GENERATED_PATHS[0]: json_bytes(
            {"$schema": config["agent_skills_schema"], "skills": index_skills}
        ),
        GENERATED_PATHS[1]: json_bytes({"entries": ard_entries}),
        GENERATED_PATHS[2]: json_bytes(
            {
                "protocol_version": "1.0",
                "organization": {
                    "name": identity["name"],
                    "domain": publisher,
                    "logo_uri": f"{origin}{identity['logo_path']}",
                },
                "web": {},
            }
        ),
    }
    # The preferred AI Catalog uses the base ARD context implicitly.
    # Keep the historical explicit context and entries-only envelope at ard.json.
    outputs[GENERATED_PATHS[3]] = json_bytes(
        {
            "specVersion": "1.0",
            "host": {
                "displayName": identity["name"],
                "logoUrl": f"{origin}{identity['logo_path']}",
            },
            "entries": [
                {key: value for key, value in entry.items() if key != "@context"}
                for entry in ard_entries
            ],
        }
    )
    outputs[GENERATED_PATHS[4]] = build_llms(config, origin)
    return outputs


def synchronize(check: bool) -> None:
    drift = []
    for path, expected in build_outputs().items():
        actual = path.read_bytes() if path.exists() else None
        if actual == expected:
            continue
        if check:
            drift.append(path.relative_to(ROOT).as_posix())
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(expected)
    if drift:
        raise SystemExit("Agent-readiness artifacts are out of sync: " + ", ".join(drift))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail instead of writing on drift")
    args = parser.parse_args()
    synchronize(args.check)


if __name__ == "__main__":
    main()
