"""Validate durable Pages publication evidence and fail-closed Web Push gates."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

from editorial_content import SOURCE, load_articles
from release_http import ProbeError, github_json, probe, response_details
from site_domain import CONFIG_PATH, SCHEMA_PATH, load_domain_config

SHA = re.compile(r"[0-9a-f]{40}")
AUTHORIAL_CATALOG = "assets/data/authorial-articles.json"
PUBLIC_PROOF_LIMIT = 1_048_576
PUBLIC_PROOF_ATTEMPTS = 7
PUBLIC_PROOF_TIMEOUT = 100
CATALOGS = {
    "linkedInPtBrJson": ("assets/data/newsletter-articles.json", "pt-BR"),
    "devCommunityEnglishJson": ("assets/data/devto-articles.json", "en"),
    "hashnodeSpanishJson": ("assets/data/hashnode-articles.json", "es-419"),
}


def api(repo: str, endpoint: str):
    return github_json(f"repos/{repo}/{endpoint}")


def latest_successful_pages_deployment(repo: str) -> tuple[dict, dict]:
    deployments = api(repo, "deployments?environment=github-pages&per_page=100")
    if not isinstance(deployments, list):
        raise RuntimeError("Resposta inválida ao consultar deployments do Pages")
    for deployment in sorted(deployments, key=lambda item: int(item["id"]), reverse=True):
        statuses = api(repo, f"deployments/{deployment['id']}/statuses?per_page=1")
        if statuses and statuses[0].get("state") == "success":
            return deployment, statuses[0]
    raise RuntimeError("Nenhuma publicação bem-sucedida do GitHub Pages foi encontrada")


def tag_sha(repo: str, tag: str) -> str:
    reference = api(repo, f"git/ref/tags/{quote(tag, safe='')}")
    target = reference.get("object", {})
    if target.get("type") == "tag":
        target = api(repo, f"git/tags/{target.get('sha', '')}").get("object", {})
    sha = target.get("sha", "")
    if target.get("type") != "commit" or not SHA.fullmatch(sha):
        raise RuntimeError("A tag da release não resolve para um commit válido")
    return sha


def published_release_for(repo: str, sha: str, expected_tag: str | None = None) -> dict:
    if expected_tag is not None:
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", expected_tag):
            raise RuntimeError("Tag esperada inválida para a publicação")
        release = api(repo, f"releases/tags/{quote(expected_tag, safe='')}")
        if (release.get("tag_name") != expected_tag or release.get("draft")
                or release.get("prerelease") or tag_sha(repo, expected_tag) != sha):
            raise RuntimeError("GitHub Release da tag esperada não corresponde ao SHA publicado")
        return release
    releases = api(repo, "releases?per_page=100")
    if not isinstance(releases, list):
        raise RuntimeError("Resposta inválida ao consultar GitHub Releases")
    invalid_tags = 0
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name", "")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", tag):
            continue
        try:
            if tag_sha(repo, tag) == sha:
                return release
        except ProbeError:
            raise
        except RuntimeError:
            invalid_tags += 1
    raise RuntimeError(f"O SHA publicado ainda não possui GitHub Release válida; {invalid_tags} tag(s) não resolveram para commit")


def read_catalogs(root: Path) -> tuple[dict[str, str], dict[str, int]]:
    contents: dict[str, str] = {}
    counts: dict[str, int] = {}
    for field, (relative, locale) in CATALOGS.items():
        raw = (root / relative).read_text(encoding="utf-8")
        value = json.loads(raw)
        if not isinstance(value, list):
            raise RuntimeError(f"Catálogo {relative} não é uma lista")
        contents[field] = raw
        counts[locale] = len(value)
    return contents, counts


def tracked_bytes(root: Path, sha: str, path: str) -> bytes:
    expected = subprocess.check_output(["git", "show", f"{sha}:{path}"], cwd=root, stderr=subprocess.DEVNULL)
    if (root / path).read_bytes() != expected:
        raise RuntimeError(f"Checkout diverge do SHA publicado: {path}")
    return expected


def require_public_bytes(url: str, expected: bytes, media_types: set[str]) -> None:
    require_public_digest(url, len(expected), hashlib.sha256(expected).hexdigest(), media_types)


def require_public_digest(url: str, size: int, expected: str, media_types: set[str]) -> None:
    artifact = urlsplit(url).path
    if size > PUBLIC_PROOF_LIMIT:
        raise RuntimeError(f"Artefato excede o limite da prova pública: {artifact}")

    def inspect(response):
        headers = response.headers
        if len(headers.get_all("Content-Type", [])) != 1 or headers.get_content_type() not in media_types:
            raise ProbeError("Content-Type inesperado", status=200, headers=headers)
        if "text/html" in media_types:
            policies = headers.get_all("Content-Security-Policy", [])
            if len(policies) != 1:
                raise ProbeError("Content-Security-Policy ausente ou duplicado", status=200, headers=headers)
            policy = policies[0]
            directives = {part.strip() for part in policy.split(";")}
            if (not {"frame-ancestors 'none'", "require-trusted-types-for 'script'",
                     "script-src 'self'", "style-src 'self'"} <= directives or
                    "'unsafe-inline'" in policy or "'unsafe-eval'" in policy):
                raise ProbeError("Content-Security-Policy inválido", status=200, headers=headers)
        actual = response.read(PUBLIC_PROOF_LIMIT + 1)
        observed = hashlib.sha256(actual).hexdigest()
        if len(actual) > PUBLIC_PROOF_LIMIT or len(actual) != size or observed != expected:
            age = headers.get("Age", "")
            cache = headers.get("CF-Cache-Status", "")
            diagnostics = [f"SHA-256 esperado={expected}", f"observado={observed}", f"bytes lidos={len(actual)}"]
            if age.isdecimal() and len(age) <= 10:
                diagnostics.append(f"Age={age}")
            if cache in {"HIT", "MISS", "EXPIRED", "BYPASS", "REVALIDATED", "DYNAMIC", "STALE", "UPDATING"}:
                diagnostics.append(f"CF-Cache-Status={cache}")
            raise ProbeError("Bytes servidos divergem do SHA publicado (" + ", ".join(diagnostics) + ")",
                             status=200, headers=headers, transient=True)
        if artifact == "/sw.js":
            print(f"Artefato público {artifact}: SHA-256 verificado {observed}", flush=True)

    try:
        probe(url, inspect, headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"},
              attempts=PUBLIC_PROOF_ATTEMPTS, total_timeout=PUBLIC_PROOF_TIMEOUT, artifact=artifact, jitter=0.25)
    except ProbeError as error:
        raise ProbeError(f"Artefato público {artifact}: {error}") from None


def canonical_origin(root: Path) -> str:
    return load_domain_config(root / ".github" / CONFIG_PATH.name, root / ".github" / SCHEMA_PATH.name)["canonicalOrigin"]


def verify_worker(root: Path, sha: str, origin: str) -> None:
    require_public_bytes(origin + "/sw.js", tracked_bytes(root, sha, "sw.js"),
                         {"application/javascript", "text/javascript"})


def verify_catalogs_and_worker(root: Path, sha: str) -> None:
    origin = canonical_origin(root)
    for path, _ in CATALOGS.values():
        require_public_bytes(f"{origin}/{path}", tracked_bytes(root, sha, path), {"application/json"})
    if (root / AUTHORIAL_CATALOG).is_file():
        require_public_bytes(f"{origin}/{AUTHORIAL_CATALOG}", tracked_bytes(root, sha, AUTHORIAL_CATALOG),
                             {"application/json"})
    verify_worker(root, sha, origin)


def require_authorial_gateway(origin: str, *, enabled: bool = True) -> None:
    def inspect(response):
        headers = response.headers
        if len(headers.get_all("Content-Type", [])) != 1 or headers.get_content_type() != "application/json":
            raise ProbeError("Content-Type inesperado na configuração autoral", status=200, headers=headers)
        values = headers.get_all("X-Web-Push-Authorial-Click", [])
        if values != (["1"] if enabled else []):
            detail = "ausente" if not values else "duplicado" if len(values) > 1 else "inválido"
            raise ProbeError(f"X-Web-Push-Authorial-Click {detail}", status=200, headers=headers)
        return response_details(response.status, headers)

    details = probe(origin + "/api/web-push/config", inspect,
                    headers={"Accept": "application/json", "Cache-Control": "no-cache"})
    print(f"Configuração pública de Web Push verificada ({details}).", flush=True)


def authorial_catalog(root: Path, sha: str, published_at: datetime, verify_public: bool) -> list[dict]:
    articles = load_articles(root)
    if not articles and not (root / AUTHORIAL_CATALOG).is_file():
        return []
    origin = canonical_origin(root)
    catalog = tracked_bytes(root, sha, AUTHORIAL_CATALOG)
    rows = json.loads(catalog)
    manifest = {row["url"]: row for row in rows}
    if len(manifest) != len(rows) or set(manifest) != {item["url"] for item in articles}:
        raise RuntimeError("Catálogo público diverge das fontes autorais")
    result = []
    public_pages = []
    for article in articles:
        path = article["url"]
        language = article["language"]
        tracked_bytes(root, sha, (SOURCE / language / (article["id"] + ".md")).as_posix())
        page = tracked_bytes(root, sha, path.lstrip("/") + "index.html")
        if manifest[path]["sha256"] != hashlib.sha256(page).hexdigest():
            raise RuntimeError("O hash editorial não corresponde ao HTML publicado")
        day = article["published_at"]
        if day > published_at.date().isoformat():
            continue
        result.append({
            "translationId": article["translation_id"], "locale": language, "slug": article["slug"],
            "canonicalUrl": origin + path, "title": article["title"], "description": article["description"],
            "status": "published", "publishedAt": day, "originalUrl": article.get("original_url"),
        })
        if language == "pt-BR":
            public_pages.append((origin + path, page))
    if verify_public:
        for url, page in public_pages:
            require_public_bytes(url, page, {"text/html"})
    return result


def build_evidence(repo: str, root: Path, expected_sha: str | None,
                   expected_tag: str | None = None, *, verify_authorial: bool = False,
                   verify_assets: bool = False) -> tuple[dict, dict[str, int], dict]:
    deployment, status, release = resolve_publication(repo, expected_sha, expected_tag)
    sha = deployment["sha"]
    published_at = datetime.fromisoformat(status["created_at"].replace("Z", "+00:00"))
    catalogs, counts = read_catalogs(root)
    if verify_assets:
        verify_catalogs_and_worker(root, sha)
    authorial = authorial_catalog(root, sha, published_at, verify_authorial)
    if verify_authorial and any(row["locale"] == "pt-BR" for row in authorial):
        origin = canonical_origin(root)
        if not verify_assets:
            verify_worker(root, sha, origin)
        require_authorial_gateway(origin)
    catalogs["authorialJson"] = json.dumps(authorial, ensure_ascii=False, separators=(",", ":"))
    for row in authorial:
        counts[row["locale"]] += 1
    evidence = {
        "sha": sha,
        "sequence": int(deployment["id"]),
        "publishedAtUtc": published_at.isoformat().replace("+00:00", "Z"),
        "sourceRef": "refs/heads/main",
        "conclusion": "succeeded",
        "isLatestSuccessfulDeployment": True,
        "authorialDestinationsVerified": verify_authorial,
        "catalogs": catalogs,
    }
    return evidence, counts, release


def resolve_publication(repo: str, expected_sha: str | None,
                        expected_tag: str | None = None) -> tuple[dict, dict, dict]:
    deployment, status = latest_successful_pages_deployment(repo)
    sha = deployment.get("sha", "")
    if not SHA.fullmatch(sha):
        raise RuntimeError("Deployment do Pages não contém SHA completo válido")
    if expected_sha and sha != expected_sha:
        raise RuntimeError("O SHA solicitado foi superado ou não corresponde à publicação efetiva")
    if deployment.get("environment") != "github-pages":
        raise RuntimeError("Deployment não pertence ao Environment github-pages")
    if deployment.get("ref") != "main" or deployment.get("task") != "deploy":
        raise RuntimeError("Deployment do Pages não foi produzido pela publicação da main")
    release = published_release_for(repo, sha, expected_tag)
    published_at = datetime.fromisoformat(status["created_at"].replace("Z", "+00:00"))
    if published_at.tzinfo is None or published_at.utcoffset() != timezone.utc.utcoffset(published_at):
        raise RuntimeError("Status de publicação não possui instante UTC válido")
    return deployment, status, release


def write_summary(path: Path, evidence: dict, counts: dict[str, int], release: dict, mode: str) -> None:
    path.write_text(
        "# Web Push pós-release\n\n"
        f"- **Modo:** `{mode}`\n"
        f"- **SHA publicado:** `{evidence['sha']}`\n"
        f"- **Deployment Pages:** `{evidence['sequence']}`\n"
        f"- **GitHub Release:** `{release['tag_name']}`\n"
        f"- **Artigos detectados:** PT-BR `{counts['pt-BR']}`, EN `{counts['en']}`, ES-419 `{counts['es-419']}`\n"
        + ("- **Efeitos Azure:** nenhum; dry-run não autentica nem escreve na Azure.\n"
           if mode == "dry-run" else
           "- **Efeitos Azure:** condicionados aos gates de privacidade, kill switches e OIDC segregado.\n"),
        encoding="utf-8",
    )


def real_processing_gate(repo: str, enabled: str, sender_enabled: str, public_enabled: str) -> None:
    if enabled != "true" or sender_enabled != "true" or public_enabled != "true":
        raise RuntimeError("Processamento real bloqueado por kill switches fail-closed")


def output(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with Path(target).open("a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    evidence_parser = subparsers.add_parser("evidence")
    evidence_parser.add_argument("--repo", required=True)
    evidence_parser.add_argument("--root", type=Path, default=Path.cwd())
    evidence_parser.add_argument("--expected-sha")
    evidence_parser.add_argument("--expected-tag")
    evidence_parser.add_argument("--output", type=Path, required=True)
    evidence_parser.add_argument("--summary", type=Path, required=True)
    evidence_parser.add_argument("--mode", choices=("dry-run", "enqueue"), default="dry-run")
    evidence_parser.add_argument("--completion", action="store_true",
                                 help="Revalidate existing gates while persisting already accepted enqueue outcomes")
    gate_parser = subparsers.add_parser("gate")
    gate_parser.add_argument("--repo", required=True)
    resolve_parser = subparsers.add_parser("resolve")
    resolve_parser.add_argument("--repo", required=True)
    gateway_parser = subparsers.add_parser("verify-authorial-gateway")
    gateway_parser.add_argument("--expected", choices=("true", "false"), required=True)
    public_parser = subparsers.add_parser("verify-public-assets")
    public_parser.add_argument("--expected-sha", required=True)
    args = parser.parse_args()

    if args.command == "verify-public-assets":
        if not SHA.fullmatch(args.expected_sha):
            raise RuntimeError("SHA esperado inválido")
        root = Path.cwd()
        verify_catalogs_and_worker(root, args.expected_sha)
        authorial_catalog(root, args.expected_sha, datetime.now(timezone.utc), verify_public=True)
        print(f"Service Worker, catálogos e páginas autorais elegíveis verificados para {args.expected_sha}.")
        return

    if args.command == "verify-authorial-gateway":
        require_authorial_gateway(load_domain_config()["canonicalOrigin"], enabled=args.expected == "true")
        return

    if args.command == "gate":
        real_processing_gate(
            args.repo,
            os.environ.get("WEB_PUSH_REAL_PROCESSING_ENABLED", "false"),
            os.environ.get("WEB_PUSH_SENDER_ENABLED", "false"),
            os.environ.get("WEB_PUSH_PUBLIC_ENABLED", "false"),
        )
        return

    if args.command == "resolve":
        deployment, _, _ = resolve_publication(args.repo, None)
        output("sha", deployment["sha"])
        output("sequence", str(deployment["id"]))
        print(f"Publicação efetiva resolvida: {deployment['sha']} (deployment {deployment['id']}).")
        return

    if args.expected_sha and not SHA.fullmatch(args.expected_sha):
        raise RuntimeError("SHA esperado inválido")
    if args.completion and (args.mode != "enqueue" or not args.expected_sha):
        parser.error("--completion requires enqueue mode and an exact expected SHA")
    evidence, counts, release = build_evidence(
        args.repo, args.root, args.expected_sha, args.expected_tag,
        verify_authorial=args.mode == "enqueue" and os.environ.get("WEB_PUSH_AUTHORIAL_DESTINATIONS_ENABLED") == "true",
        verify_assets=args.mode == "enqueue" and not args.completion,
    )
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_summary(args.summary, evidence, counts, release, args.mode)
    output("sha", evidence["sha"])
    output("sequence", str(evidence["sequence"]))


if __name__ == "__main__":
    try:
        main()
    except ProbeError as error:
        raise SystemExit(str(error)) from None
