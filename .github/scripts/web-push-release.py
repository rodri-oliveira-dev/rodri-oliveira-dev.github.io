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

from book_catalog import BOOK_ID, LEGACY_SNAPSHOT, ROUTES, SNAPSHOT, load_snapshot, validate_snapshot
from editorial_content import SOURCE, load_articles
from release_http import ProbeError, github_json, probe, response_details, tag_commit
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
    sha = tag_commit(reference.get("object", {}), lambda oid: api(repo, f"git/tags/{oid}"))
    if sha is None:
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


def require_click_gateway(origin: str, header: str, *, enabled: bool) -> None:
    def inspect(response):
        headers = response.headers
        if len(headers.get_all("Content-Type", [])) != 1 or headers.get_content_type() != "application/json":
            raise ProbeError("Content-Type inesperado na configuração Web Push", status=200, headers=headers)
        values = headers.get_all(header, [])
        if values != (["1"] if enabled else []):
            detail = "ausente" if not values else "duplicado" if len(values) > 1 else "inválido"
            raise ProbeError(f"{header} {detail}", status=200, headers=headers)
        return response_details(response.status, headers)

    details = probe(origin + "/api/web-push/config", inspect,
                    headers={"Accept": "application/json", "Cache-Control": "no-cache"})
    print(f"Configuração pública de Web Push verificada ({details}).", flush=True)


def require_authorial_gateway(origin: str, *, enabled: bool = True) -> None:
    require_click_gateway(origin, "X-Web-Push-Authorial-Click", enabled=enabled)


def book_cutoff(values) -> str | None:
    enabled = values.get("WEB_PUSH_BOOK_DESTINATIONS_ENABLED") or "false"
    cutoff = values.get("WEB_PUSH_BOOK_ELIGIBLE_AFTER_UTC") or ""
    if enabled == "false" and not cutoff:
        return None
    if enabled != "true" or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", cutoff):
        raise RuntimeError("A política de Web Push do livro exige configuração explícita e limite UTC coerente")
    datetime.fromisoformat(cutoff)
    return cutoff


def book_evidence(root: Path, sha: str, published_at: datetime, *, cutoff: str | None = None,
                  verify_public: bool = False) -> dict | None:
    snapshot_path = SNAPSHOT if (root / SNAPSHOT).is_file() else LEGACY_SNAPSHOT
    if not (root / snapshot_path).is_file():
        if cutoff or (root / ROUTES["pt-BR"].lstrip("/") / "index.html").is_file():
            raise RuntimeError("Snapshot oficial do livro ausente")
        return None
    source = tracked_bytes(root, sha, snapshot_path.as_posix())
    snapshot = load_snapshot(root)
    validate_snapshot(snapshot)
    published_tags = {event["subjectId"] for event in snapshot["events"] if event["kind"] == "edition-published"}
    if published_tags != {edition["tag"] for edition in snapshot["editions"]}:
        raise RuntimeError("O histórico não comprova a publicação de todas as edições do snapshot")
    route = ROUTES["pt-BR"]
    page = tracked_bytes(root, sha, route.lstrip("/") + "index.html")
    if verify_public or cutoff:
        origin = canonical_origin(root)
        require_public_bytes(f"{origin}/{snapshot_path.as_posix()}", source, {"application/json"})
        require_public_bytes(origin + route, page, {"text/html"})
        if cutoff:
            worker = tracked_bytes(root, sha, "sw.js")
            if b"WEB_PUSH_BOOK_CLICK_VERSION" not in worker or (origin + route).encode("ascii") not in worker:
                raise RuntimeError("O Service Worker do SHA publicado não declara o destino do livro")
            if not verify_public:
                verify_worker(root, sha, origin)
            require_click_gateway(origin, "X-Web-Push-Book-Click", enabled=True)
            require_click_gateway(origin, "X-Web-Push-Book-Preferences", enabled=True)
    editions = []
    for edition in snapshot["editions"]:
        if datetime.fromisoformat(edition["publishedAt"].replace("Z", "+00:00")) > published_at:
            raise RuntimeError("Uma edição do snapshot é posterior à publicação comprovada")
        editions.append({"tag": edition["tag"], "publishedAtUtc": edition["publishedAt"],
                         "available": edition["status"] == "available"})
    return {"bookId": BOOK_ID, "editions": editions, "eligibleAfterUtc": cutoff}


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
                   verify_assets: bool = False, book_eligible_after: str | None = None) -> tuple[dict, dict[str, int], dict]:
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
    book = book_evidence(root, sha, published_at, cutoff=book_eligible_after, verify_public=verify_assets)
    if book is not None:
        evidence["book"] = book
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
    editions = len(evidence.get("book", {}).get("editions", []))
    path.write_text(
        "# Web Push pós-release\n\n"
        f"- **Modo:** `{mode}`\n"
        f"- **SHA publicado:** `{evidence['sha']}`\n"
        f"- **Deployment Pages:** `{evidence['sequence']}`\n"
        f"- **GitHub Release:** `{release['tag_name']}`\n"
        f"- **Artigos detectados:** PT-BR `{counts['pt-BR']}`, EN `{counts['en']}`, ES-419 `{counts['es-419']}`\n"
        f"- **Edições oficiais no snapshot:** `{editions}`\n"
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
    book_gateway_parser = subparsers.add_parser("verify-book-gateway")
    book_gateway_parser.add_argument("--expected", choices=("true", "false"), required=True)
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

    if args.command == "verify-book-gateway":
        origin = load_domain_config()["canonicalOrigin"]
        require_click_gateway(origin, "X-Web-Push-Book-Click", enabled=args.expected == "true")
        require_click_gateway(origin, "X-Web-Push-Book-Preferences", enabled=True)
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
        book_eligible_after=book_cutoff(os.environ) if args.mode == "enqueue" else None,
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
