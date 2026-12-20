"""Plan and submit canonical URLs only after durable publication evidence."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit

from release_http import NoRedirect, TRANSIENT_STATUS, transport_failure

ORIGIN = "https://rodrioliveira.com"
FEED = ORIGIN + "/newsletter/feed.xml"
ENDPOINT = "https://api.indexnow.org/indexnow"
USER_AGENT = "Portfolio-IndexNow/1.0"
SHA = re.compile(r"[0-9a-f]{40}")
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
CATALOGS = {"assets/data/newsletter-articles.json": "pt-BR", "assets/data/devto-articles.json": "en",
            "assets/data/hashnode-articles.json": "es-419"}
PAGES = {"pt-BR": ("/", "/publicacoes/"), "en": ("/en/",), "es-419": ("/es/",)}


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


routing = load("editorial-routing")


def git(*args):
    return subprocess.check_output(["git", *args])


def read_at(sha, path):
    return git("show", f"{sha}:{path}").decode("utf-8")


def canonical(url):
    if not isinstance(url, str) or not url.startswith(ORIGIN + "/"):
        raise ValueError("URL outside canonical origin")
    path = urlsplit(url).path
    if (url != ORIGIN + path or not re.fullmatch(r"/[A-Za-z0-9._/-]*", path)
            or "//" in path or any(part in {".", ".."} for part in path.split("/"))):
        raise ValueError("Noncanonical URL path")
    return url


def xml(source):
    if re.search(r"<!DOCTYPE|<!ENTITY", source, re.I):
        raise ValueError("Unsupported XML declaration")
    return ET.fromstring(source)


def fingerprint(node):
    return (node.tag, tuple(sorted(node.attrib.items())), (node.text or "").strip(),
            tuple(fingerprint(child) for child in node))


def sitemap(source):
    root = xml(source)
    result = {}
    if root.tag != NS + "urlset":
        raise ValueError("Invalid sitemap root")
    for entry in root:
        locations = entry.findall(NS + "loc")
        if entry.tag != NS + "url" or len(locations) != 1:
            raise ValueError("Invalid sitemap entry")
        url = canonical(locations[0].text)
        if url in result:
            raise ValueError("Duplicate sitemap URL")
        result[url] = fingerprint(entry)
    if not result:
        raise ValueError("Empty sitemap")
    return result


def rows(source):
    result = {}
    value = json.loads(source)
    if not isinstance(value, list):
        raise ValueError("Invalid catalog")
    for row in value:
        if (not isinstance(row, dict) or not isinstance(row.get("url"), str) or not row["url"]
                or row["url"] in result or row.get("language") not in (*PAGES, "und")):
            raise ValueError("Invalid catalog row")
        result[row["url"]] = row
    return result


def select(base, head, changes, reader, worker_verified, fallback=False):
    old, new = (sitemap(reader(sha, "sitemap.xml")) for sha in (base, head))
    all_urls = old.keys() | new.keys()
    selected = {url for url in all_urls if old.get(url) != new.get(url)}
    for sha in (base, head):
        feed = xml(reader(sha, "newsletter/feed.xml"))
        if feed.tag != "rss" or feed.find("channel") is None:
            raise ValueError("Invalid newsletter feed")
    routes = {url.removeprefix(ORIGIN + "/") + "index.html": url for url in all_urls if url.endswith("/")}
    unknown = []
    for path in sorted(changes):
        if path == "sitemap.xml":
            continue
        if path == "newsletter/feed.xml":
            selected.add(FEED)
        elif path in routes:
            selected.add(routes[path])
        elif path in CATALOGS:
            before, after = (rows(reader(sha, path)) for sha in (base, head))
            for key in before.keys() | after.keys():
                if before.get(key) == after.get(key):
                    continue
                for row in (before.get(key), after.get(key)):
                    if row and row["language"] in PAGES:
                        # Library follows actual language; homepage follows source and language.
                        language = row["language"]
                        selected.update(ORIGIN + route for route in PAGES[language][1:])
                        if language == CATALOGS[path]:
                            selected.add(ORIGIN + PAGES[language][0])
        elif path == "sw.js" and worker_verified():
            continue
        elif path in {"README.md", "README.en.md", "README.es.md", "AGENTS.md", "ACCESSIBILITY.md", "LICENSE"}:
            continue
        else:
            unknown.append(path)
    if not selected <= all_urls | {FEED}:
        raise ValueError("Mapped URL missing from both sitemaps")
    if unknown:
        if not fallback:
            raise ValueError("Unmapped impact; explicit full fallback required")
        return "full-fallback", sorted(all_urls | {FEED})
    return "incremental" if selected else "no-change", sorted(selected)


def publication(repo, head, tag, base, previous_id, api_module):
    current, status, release = api_module.resolve_publication(repo, head, tag or None)
    deployments = api_module.api(repo, "deployments?environment=github-pages&per_page=100")
    if not isinstance(deployments, list) or not deployments:
        raise ValueError("Missing deployment inventory")
    ids = [item["id"] for item in deployments]
    if any(type(i) is not int or i <= 0 for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Ambiguous deployment inventory")
    ordered = sorted(deployments, key=lambda item: item["id"], reverse=True)
    if ordered[0]["id"] != current["id"] or status.get("state") != "success":
        raise ValueError("Publication superseded or unsettled")
    def positive_id(item):
        value = item["id"]
        if type(value) is not int or value <= 0:
            raise ValueError("Invalid publication evidence identity")
        return value

    def instant(item):
        value = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00"))
        if value.tzinfo is None or value.utcoffset() != timezone.utc.utcoffset(value):
            raise ValueError("Invalid publication status timestamp")
        return value

    proof = {"head": head, "deployment": current["id"], "status": positive_id(status),
             "release": positive_id(release), "tag": release["tag_name"]}
    if base:
        if not SHA.fullmatch(base) or not re.fullmatch(r"[1-9][0-9]*", previous_id):
            raise ValueError("Previous deployment missing or not adjacent")
        previous_rows = [row for row in ordered[1:] if row["id"] >= int(previous_id)]
        if (not previous_rows or previous_rows[-1]["id"] != int(previous_id)
                or routing.without_unpublished(api_module.api, repo, previous_rows[:-1])):
            raise ValueError("Previous deployment missing or not adjacent")
        prior = previous_rows[-1]
        if (prior.get("sha") != base or prior.get("ref") != "main" or prior.get("task") != "deploy"
                or prior.get("environment") != "github-pages"):
            raise ValueError("Previous deployment identity mismatch")
        statuses = api_module.api(repo, f"deployments/{previous_id}/statuses?per_page=100")
        if (not isinstance(statuses, list) or not statuses or len(statuses) >= 100
                or statuses[0].get("state") not in {"success", "inactive"}
                or not any(s.get("state") == "success" for s in statuses)):
            raise ValueError("Previous successful deployment not proven")
        success = next(s for s in statuses if s.get("state") == "success")
        if instant(success) > instant(status):
            raise ValueError("Previous deployment succeeded after current publication")
        old_release = api_module.published_release_for(repo, base)
        git("merge-base", "--is-ancestor", base, head)
        proof.update(base=base, previous_deployment=int(previous_id), previous_status=positive_id(success),
                     previous_release=positive_id(old_release), previous_tag=old_release["tag_name"])
    return proof


class NotSubmitted(RuntimeError):
    """Retry requires a fresh authorization, but the provider has not accepted a POST."""


def record_safe_failure():
    if path := os.environ.get("GITHUB_OUTPUT"):
        with Path(path).open("a", encoding="utf-8") as out:
            out.write("safe_to_retry=true\n")


@contextmanager
def before_submission():
    """Record failures only where every previous POST was declined or absent."""
    try:
        yield
    except Exception:
        record_safe_failure()
        raise


def request(url, body=None):
    headers = {"User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=10) as response:
        return response.status, response.read(4096) if body is None else b""


def submission_payload(urls, key, http, sleep):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key) or len(urls) > 10000 or len(set(urls)) != len(urls):
        raise ValueError("Invalid IndexNow payload")
    for url in urls:
        canonical(url)
    key_url = ORIGIN + "/" + key + ".txt"
    for attempt in range(6):
        transient = False
        try:
            status, body = http(key_url)
            if status == 200 and body in (key.encode(), key.encode() + b"\n"):
                break
            reason = "content-mismatch" if status == 200 else f"HTTP {status}"
            transient = status in TRANSIENT_STATUS or status == 404
        except urllib.error.HTTPError as exc:
            reason = f"HTTP {exc.code}"
            transient = exc.code in TRANSIENT_STATUS or exc.code == 404
            exc.close()
        except (OSError, HTTPException) as exc:
            failure = transport_failure(exc, None, None)
            reason, transient = str(failure), failure.transient
        print(f"IndexNow ownership attempt {attempt + 1}/6: {reason}", flush=True)
        if not transient:
            raise RuntimeError("Definitive IndexNow ownership failure; verify the published key")
        if attempt == 5:
            raise RuntimeError("Transient IndexNow ownership failure exhausted; no POST submitted")
        sleep(5 * 2 ** attempt)
    return json.dumps({"host": urlsplit(ORIGIN).hostname, "key": key, "keyLocation": key_url,
                       "urlList": sorted(urls)}, sort_keys=True).encode()


def notify(urls, key, recheck, http=request, sleep=time.sleep):
    if not urls:
        return "no-change"
    with before_submission():
        payload = submission_payload(urls, key, http, sleep)
    for attempt in range(3):
        with before_submission():
            recheck()
        retry_after = None
        try:
            status, _ = http(ENDPOINT, payload)
        except urllib.error.HTTPError as exc:
            status = exc.code
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            exc.close()
        except (OSError, HTTPException):
            raise RuntimeError("Ambiguous IndexNow submission after transport failure; verify acceptance before retrying") from None
        print(f"IndexNow submission attempt {attempt + 1}/3: HTTP {status}", flush=True)
        if status in (200, 202):
            return f"accepted-http-{status}"
        if status in (400, 403, 422):
            raise NotSubmitted(f"Definitive IndexNow rejection (HTTP {status}); correct the configuration")
        if status != 429:
            raise RuntimeError(f"Ambiguous IndexNow submission (HTTP {status}); verify acceptance before retrying")
        if retry_after is not None and (not re.fullmatch(r"[0-9]{1,2}", retry_after) or int(retry_after) > 30):
            raise NotSubmitted("IndexNow throttled the submission; retry after the provider's delay via a new dispatch")
        if attempt == 2:
            raise NotSubmitted("IndexNow throttling retries exhausted (HTTP 429); no POST accepted")
        with before_submission():
            sleep(max(2 ** attempt, int(retry_after or 0)))


def plan(env):
    head, base, previous_id = env["RELEASE_SHA"], env.get("BASE_SHA", ""), env.get("BASE_DEPLOYMENT_ID", "")
    scope, fallback = env["INDEXNOW_SCOPE"], env["INDEXNOW_FALLBACK"]
    workflow_sha = env["GITHUB_SHA"]
    repo = env["GITHUB_REPOSITORY"]
    historical = workflow_sha != head
    if (env["INDEXNOW_MODE"] != "submit" or env["GITHUB_REF"] != "refs/heads/main"
            or env.get("GITHUB_REF_PROTECTED") != "true"
            or env["GITHUB_EVENT_NAME"] != "workflow_dispatch"
            or not SHA.fullmatch(head) or git("rev-parse", "HEAD").decode().strip() != head
            or git("status", "--porcelain") or scope not in {"full", "incremental"}
            or fallback not in {"block", "full"} or (scope == "incremental") != bool(base and previous_id)
            or (scope == "full" and (base or previous_id or fallback != "block"))):
        raise ValueError("Invalid IndexNow execution context")
    if historical:
        if (scope != "full" or not SHA.fullmatch(workflow_sha) or env.get("GITHUB_RUN_ATTEMPT") != "1"
                or env.get("GITHUB_WORKFLOW_REF") != f"{repo}/.github/workflows/recover-release.yml@refs/heads/main"):
            raise ValueError("Historical IndexNow requires an authorized metadata recovery on protected main")
        git("merge-base", "--is-ancestor", head, workflow_sha)
    domain = load("site_domain").load_domain_config(Path(".github/site-domain.json"),
                                                    Path(".github/site-domain.schema.json"))
    if domain["canonicalOrigin"] != ORIGIN:
        raise ValueError("Invalid canonical origin")
    key = env["INDEXNOW_KEY"]
    if (not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key)
            or read_at(head, key + ".txt") not in (key, key + "\n")):
        raise ValueError("Invalid versioned ownership key")
    api_module = load("web-push-release")
    args = (repo, head, env.get("RELEASE_TAG", ""), base, previous_id, api_module)
    proof = publication(*args)
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
        out.write("## Evidência durável IndexNow\n\n")
        out.write("```json\n" + json.dumps(proof, sort_keys=True, indent=2) + "\n```\n")

    def recheck():
        if historical and api_module.api(repo, "git/ref/heads/main").get("object", {}).get("sha") != workflow_sha:
            raise RuntimeError("Main advanced after IndexNow recovery approval")
        if publication(*args) != proof:
            raise RuntimeError("Publication changed before submission")
    if scope == "full":
        feed = xml(read_at(head, "newsletter/feed.xml"))
        if feed.tag != "rss" or feed.find("channel") is None:
            raise ValueError("Invalid newsletter feed")
        mode, urls = "full", sorted(sitemap(read_at(head, "sitemap.xml")).keys() | {FEED})
    else:
        if json.loads(read_at(base, ".github/site-domain.json"))["canonicalOrigin"] != ORIGIN:
            raise ValueError("Previous canonical origin differs")
        changes = set(git("diff", "--name-only", "--no-renames", "-z", base, head).decode().strip("\0").split("\0")) - {""}
        def worker_verified():
            revision = load("pwa_revision")
            if revision.worker_template(read_at(base, "sw.js")) != revision.worker_template(read_at(head, "sw.js")):
                return False
            revision.verify(Path.cwd())
            return True
        mode, urls = select(base, head, changes, read_at, worker_verified, fallback == "full")
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
        out.write(f"## IndexNow pós-publicação\n\n- Publicação confirmada: `{head}` / deployment `{proof['deployment']}`\n- Escopo: `{mode}`\n- Base: `{base or 'não aplicável'}`\n- URLs planejadas: {len(urls)}\n")
        for url in urls:
            out.write(f"- {url}\n")
    return urls, key, recheck


def main():
    env = os.environ
    with before_submission():
        urls, key, recheck = plan(env)
        recheck()
        summary = Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8")
    with summary as out:
        try:
            result = notify(urls, key, recheck)
        except NotSubmitted:
            record_safe_failure()
            out.write("- Resultado: nenhuma submissão aceita. Consulte a categoria no log.\n")
            raise
        except Exception:
            out.write("- Resultado: falha pós-publicação; publicação não desfeita.\n")
            raise
        out.write(f"- Resultado: `{result}`\n- URLs aceitas pelo endpoint: {len(urls)}\n")


if __name__ == "__main__":
    main()
