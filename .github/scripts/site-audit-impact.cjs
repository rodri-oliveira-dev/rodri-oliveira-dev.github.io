const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const {
  ARTICLE_ROOTS, AUTHORIAL_CATALOG, AUTHORIAL_MODULE, CATALOGS, ORIGIN, articlePage,
  authorialImpact, catalogPages, generatedMetadataOnly, generatedWorkerOnly, internal, sitemapImpact,
} = require("./lighthouse-impact.cjs");

const SHA = /^[0-9a-f]{40}$/;
const GLOBAL_INPUTS = new Set([
  ".github/scripts/pwa_revision.py",
  ".github/pwa-shell-policy.json",
  ".github/scripts/assemble-site.py",
  ".github/scripts/build-authorial-site.py",
  ".github/scripts/editorial_content.py",
  ".github/scripts/render-authorial-articles.py",
  ".github/scripts/generate-authorial-feeds.py",
  ".github/scripts/sync-agent-readiness.py",
  ".github/agent-readiness.json",
  ".github/site-domain.json",
  ".github/scripts/site_domain.py",
  ".github/requirements-editorial.txt",
  "assets/css/site.css", "assets/js/site.js", "favicon.svg",
  "site.webmanifest", "robots.txt", "offline.html", ".nojekyll", "CNAME",
]);
const isGlobalSiteInput = (file) => GLOBAL_INPUTS.has(file);

const FEEDS = new Map([
  ["newsletter/feed.xml", ["index.html"]],
  ...Object.values(ARTICLE_ROOTS).map((root) => [root + "/feed.xml", [root + "/index.html"]]),
]);
const normalize = (file) => file.replaceAll("\\", "/").replace(/^\.\//, "");

function resolveReference(reference, fromFile) {
  const value = reference.trim();
  const local = value.startsWith(ORIGIN + "/") ? value.slice(ORIGIN.length) : value;
  const clean = local.replace(/[?#].*$/, "");
  if (!clean || /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(clean)) return null;
  const decoded = decodeURIComponent(clean);
  const resolved = path.posix.normalize(decoded.startsWith("/")
    ? decoded.slice(1) || "./"
    : path.posix.join(path.posix.dirname(fromFile), decoded));
  return normalize(resolved.endsWith("/") ? resolved + "index.html" : resolved);
}

// These sinks navigate, read a data-cover declared by the document, or
// retrieve a fixed remote resource. New expressions still require analysis.
const BOUNDED_SINKS = new Map([
  ["assets/js/authorial.js", [
    "image.src = thumbnail.dataset.cover;", "link.href = filterUrl(query, tag);", "link.href = from;",
  ]],
  ["assets/js/site.js", [
    "link.href = href;", "articleLink.href = articlePath;", 'helpLink.href = homePath + "#install-help";',
    "link.href = locale === language ? window.location.pathname : entry.home;", "moreOffline.href = paths.offline;",
  ]],
  ["assets/js/offline-availability.js", ["link.href = path;"]],
  ["assets/js/offline-reading.js", [
    'libraryLink.href = lang.startsWith("en") ? "/en/offline-library/" : lang.startsWith("es") ? "/es/biblioteca-offline/" : "/biblioteca-offline/";',
    "link.href = item.path;", "resume.href = item.path + reading.continueHash;",
  ]],
  ["assets/js/not-found.js", [
    'document.querySelector(".brand").href = homeUrl;', "home.href = homeUrl;", "articles.href = translation.articlesUrl;",
  ]],
  ["assets/js/web-push-view.mjs", ["this.privacyLink.href = config.privacyNoticeUrl;", "link.href = objectUrl;"]],
]);

function extractReferences(content, file, document = file) {
  const references = new Set();
  let unresolved = false;
  const add = (value, relativeTo = file) => {
    try {
      const resolved = resolveReference(value, relativeTo);
      if (resolved && !resolved.startsWith("../")) references.add(resolved);
    } catch {
      unresolved = true;
    }
  };

  if (/\.(?:html|svg)$/i.test(file)) {
    for (const [, name, attributes] of content.matchAll(/<([a-z][\w:-]*)((?:[^"'<>]|"[^"]*"|'[^']*')*)>/gi)) {
      const tag = name.toLowerCase();
      const attrs = new Map([...attributes.matchAll(/(?:^|\s)([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/g)]
        .map(([, attr, double, single, bare]) => [attr.toLowerCase(), double ?? single ?? bare]));
      for (const attr of ["src", "poster", "data-cover", "xlink:href"]) {
        if (attrs.has(attr)) add(attrs.get(attr));
      }
      if (tag === "object" && attrs.has("data")) add(attrs.get("data"));
      if (tag === "base") unresolved = true;
      if (attrs.has("href") && tag !== "a" && tag !== "base"
          && !(tag === "link" && /^(?:canonical|alternate)$/.test(attrs.get("rel")))) add(attrs.get("href"));
      for (const attr of ["srcset", "imagesrcset"]) {
        for (const candidate of (attrs.get(attr) ?? "").matchAll(/(?:^|,)\s*(data:\S+|[^,\s]+)/g)) add(candidate[1]);
      }
      if (tag === "meta" && /^(?:og:image(?::(?:url|secure_url))?|twitter:image)$/.test(attrs.get("property") ?? attrs.get("name"))
          && attrs.has("content")) add(attrs.get("content"));
    }
  }
  if (/\.(?:css|html|svg)$/i.test(file)) {
    for (const [, value] of content.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) {
      if (value.startsWith("var(")) unresolved = true;
      else add(value);
    }
    for (const [, value] of content.matchAll(/@import\s+(?:url\()?\s*["']([^"']+)["']/gi)) add(value);
  }
  if (!/\.(?:[cm]?js|html)$/i.test(file)) return { references, unresolved };

  let script = file.endsWith(".html") ? [...content.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
    .filter(([, attrs]) => !/\btype\s*=\s*["']application\/(?:ld\+)?json["']/i.test(attrs))
    .map(([, , body]) => body).join("\n") : content;
  for (const sink of BOUNDED_SINKS.get(file) ?? []) script = script.replaceAll(sink, "");
  if (file === "assets/js/pwa-register.js"
      && script.includes('}).createScriptURL("/sw.js")') && script.includes(': "/sw.js";')) {
    script = script.replace("navigator.serviceWorker.register(workerUrl,", "");
    add("/sw.js");
  }
  if (file === "assets/js/web-push-turnstile.mjs"
      && script.includes('const SCRIPT_URL = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";')) {
    script = script.replace("script.src = this.policy ? this.policy.createScriptURL(SCRIPT_URL) : SCRIPT_URL;", "");
  }
  if (file === "assets/js/web-push-platform.mjs" && script.includes('parsed.pathname !== "/api/"')) {
    for (const [property, endpoint] of [["endpoint", "subscriptions"], ["configurationEndpoint", "web-push/config"]]) {
      if (script.includes('this.' + property + ' = new URL("' + endpoint
          + '", parsed.href.endsWith("/") ? parsed : parsed.href + "/").href;')) {
        script = script.replace("this.fetch(this." + property + ",", "");
      }
    }
  }
  for (const [, value] of script.matchAll(/\b(?:import|export)\s+(?:[^"';]+?\s+from\s+)?["']([^"']+)["']/g)) add(value);
  for (const [, value] of script.matchAll(/\bnew\s+URL\(\s*["']([^"']+)["']\s*,\s*import\.meta\.url/g)) add(value);
  const sinks = /\b(fetch|import|new\s+(?:Worker|SharedWorker)|importScripts|serviceWorker\.register)\s*\(\s*|\.(?:src|srcset|href)\s*=(?!=)\s*|\.setAttribute\(\s*["'](?:src|srcset|href)["']\s*,\s*/gi;
  for (const sink of script.matchAll(sinks)) {
    const argument = script.slice(sink.index + sink[0].length);
    const literal = argument.match(/^(["'])([^"'\\\r\n]*)\1\s*(\+)?/);
    const moduleUrl = argument.match(/^new\s+URL\(\s*(["'])([^"'\\\r\n]*)\1\s*,\s*import\.meta\.url\s*\)/);
    const relativeTo = /^(?:import|importScripts)$/.test(sink[1]) ? file : document;
    if (moduleUrl) add(moduleUrl[2]);
    else if (literal && (!literal[3] || /[?#]/.test(literal[2]))) add(literal[2], relativeTo);
    else unresolved = true;
  }
  return { references, unresolved: unresolved || /\bXMLHttpRequest\b/.test(script) };
}

function workingTreeReader(root) {
  const cache = new Map();
  return (file) => {
    if (!cache.has(file)) {
      try { cache.set(file, fs.readFileSync(path.join(root, file), "utf8").replaceAll("\r\n", "\n")); } catch { cache.set(file, null); }
    }
    return cache.get(file);
  };
}

function gitReader(root, revision) {
  const cache = new Map();
  return (file) => {
    if (!revision) return null;
    if (!cache.has(file)) {
      const result = spawnSync("git", ["show", `${revision}:${file}`], { cwd: root, encoding: "utf8" });
      cache.set(file, result.status === 0 ? result.stdout : null);
    }
    return cache.get(file);
  };
}

function dependencyMap(pages, readFile) {
  const result = new Map();
  const unresolved = new Set();
  for (const page of pages) {
    const seen = new Set();
    const pending = [page.file];
    while (pending.length > 0) {
      const file = pending.pop();
      if (seen.has(file)) continue;
      seen.add(file);
      if (!/\.(?:html|svg|css|[cm]?js)$/i.test(file) || file === "sw.js" || file === AUTHORIAL_MODULE) continue;
      const content = readFile(file);
      if (content === null) continue;
      const document = page.document ?? page.file;
      const impact = extractReferences(content, file === page.file ? document : file, document);
      if (impact.unresolved) unresolved.add(page.file);
      for (const reference of impact.references) {
        if (!seen.has(reference)) pending.push(reference);
      }
    }
    result.set(page.url, seen);
  }
  return { pages: result, unresolved };
}

function fullResult(pages, reason) {
  return { mode: "full", reason, pages };
}

function selectSiteImpact({
  changes, pages, root = process.cwd(), baseRevision = null, headReader, baseReader,
  verifyWorker = () => generatedWorkerOnly(root, baseRevision),
  forceFull = new Set(), isInternal = internal, auditNoindex = false,
}) {
  const changed = new Set(changes.flatMap((change) => change.paths.map(normalize)));
  if (changes.some(({ status }) => /^[TUXB]/.test(status))) {
    return fullResult(pages, "Git reported a file type change or an ambiguous diff");
  }
  if ([...changed].some((file) => isGlobalSiteInput(file) || forceFull.has(file) || /^(?:\.github\/actions\/|\.github\/scripts\/(?:sync-seo|render-editorial-library|editorial-rebase|sync-.*articles))/.test(file))) {
    return fullResult(pages, "Global site inputs or audit tooling changed");
  }
  if ([...changed].every(isInternal)) {
    return { mode: "none", reason: "Only classified internal files changed", pages: [] };
  }

  const readHead = headReader ?? workingTreeReader(root);
  const readBase = baseReader ?? gitReader(root, baseRevision);
  const inventory = new Set(pages.map((page) => page.file));
  const headDependencies = dependencyMap(pages, readHead);
  const baseDependencies = dependencyMap(pages, readBase);
  const unresolved = headDependencies.unresolved.size || baseDependencies.unresolved.size;
  const selected = new Set();
  const addConsumers = (files) => {
    for (const file of files) {
      if (!inventory.has(file)) throw Error("missing site consumer");
      selected.add(file);
    }
  };

  try {
    if (changed.has(AUTHORIAL_CATALOG) || changed.has(AUTHORIAL_MODULE)) {
      addConsumers(authorialImpact(readBase, readHead, inventory, changed));
      if (unresolved) return fullResult(pages, "A runtime loader may also consume changed authorial data");
    }
    for (const file of changed) {
      if (isInternal(file)) continue;
      if (file === "sw.js") {
        if (!verifyWorker()) return fullResult(pages, "Service worker code or revision could not be verified");
        continue;
      }
      if (file === "sitemap.xml") {
        const indexable = auditNoindex
          ? new Set([...inventory].filter((page) => !/<meta name="robots" content="noindex\b/i.test(readHead(page))))
          : inventory;
        addConsumers(sitemapImpact(readBase(file), readHead(file), changed, indexable));
        continue;
      }
      if (Object.hasOwn(CATALOGS, file)) addConsumers(catalogPages(file, readBase(file), readHead(file)));
      if (FEEDS.has(file)) {
        const consumers = FEEDS.get(file).filter((consumer) =>
          inventory.has(consumer) || !articlePage(consumer) || !readHead(consumer)?.includes('<meta name="robots" content="noindex,follow">'));
        addConsumers(consumers);
      }
      const consumers = pages.filter(({ url }) =>
        headDependencies.pages.get(url).has(file) || baseDependencies.pages.get(url).has(file));
      addConsumers(consumers.map((page) => page.file));
      if (inventory.has(file) || Object.hasOwn(CATALOGS, file) || FEEDS.has(file)
          || file === AUTHORIAL_CATALOG || file === AUTHORIAL_MODULE) continue;
      if (generatedMetadataOnly(file, readBase(file), readHead(file))) continue;
      if (articlePage(file) && readBase(file) !== null && readHead(file) === null) continue;
      if (!consumers.length) return fullResult(pages, "Site impact could not be mapped safely");
      if (unresolved) {
        return fullResult(pages, "A runtime loader may also consume a changed resource");
      }
    }
  } catch {
    return fullResult(pages, "Generated sitemap, catalog or feed impact could not be verified");
  }

  const affected = pages.filter((page) => selected.has(page.file));
  return affected.length > 0
    ? { mode: "incremental", reason: "Mapped changed files to dependent pages", pages: affected }
    : { mode: "none", reason: "No published page is affected", pages: [] };
}

function parseNameStatus(buffer) {
  const raw = buffer.toString("utf8");
  if (!raw) return [];
  if (!raw.endsWith("\0")) throw new Error("Incomplete Git diff");
  const fields = raw.slice(0, -1).split("\0");
  const changes = [];
  for (let index = 0; index < fields.length;) {
    const status = fields[index++];
    if (!/^(?:[AMDTUXB]|[RC]\d{1,3})$/.test(status)) throw new Error("Unexpected Git diff status");
    const count = /^[RC]/.test(status) ? 2 : 1;
    if (index + count > fields.length) throw new Error("Incomplete Git diff record");
    changes.push({ status, paths: fields.slice(index, index + count) });
    index += count;
  }
  return changes;
}

function git(root, args) {
  return spawnSync("git", args, { cwd: root, encoding: "utf8" });
}


function compareRevisions(root, base, head) {
  if (!SHA.test(base) || !SHA.test(head) || git(root, ["merge-base", "--is-ancestor", base, head]).status !== 0) {
    throw new Error("Comparison base is not an ancestor");
  }
  const diff = git(root, ["diff", "--no-ext-diff", "--name-status", "-z", "--find-renames", base, head, "--"]);
  if (diff.status !== 0) throw new Error("Git comparison failed; complete audit required");
  return { baseSha: base, headSha: head, changes: parseNameStatus(diff.stdout) };
}

function assertCleanCheckout(root) {
  const dirty = git(root, ["status", "--porcelain", "--untracked-files=normal"]);
  if (dirty.status !== 0 || dirty.stdout.trim()) throw new Error("Checkout is not clean");
}

function comparePullRequest(root, base, head, eventSha) {
  assertCleanCheckout(root);
  if (!SHA.test(base ?? "") || !SHA.test(head ?? "") || base === head) {
    throw new Error("Comparison SHAs are missing, equal or invalid");
  }
  const checkout = git(root, ["rev-parse", "HEAD"]);
  const actual = checkout.stdout.trim();
  if (checkout.status !== 0 || (eventSha && eventSha !== actual)
      || [base, head].some((sha) => git(root, ["merge-base", "--is-ancestor", sha, actual]).status !== 0)) {
    throw new Error("PR checkout differs from event comparison");
  }
  return compareRevisions(root, base, actual);
}

module.exports = { SHA, git, parseNameStatus, assertCleanCheckout, comparePullRequest, compareRevisions, isGlobalSiteInput, selectSiteImpact };
