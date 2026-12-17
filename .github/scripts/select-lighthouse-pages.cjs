const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");
const { planEvidence } = require("./lighthouse-batches.cjs");
const {
  ARTICLE_ROOTS, AUTHORIAL_CATALOG, AUTHORIAL_MODULE, CATALOGS, ORIGIN, articlePage,
  authorialImpact, catalogPages, generatedMetadataOnly, generatedWorkerOnly, internal, sitemapImpact,
} = require("./lighthouse-impact.cjs");
const SHA = /^[0-9a-f]{40}$/;

const FORCE_FULL = new Set([
  ".github/workflows/lighthouse.yml",
  ".github/scripts/lighthouse-pages.cjs",
  ".github/scripts/lighthouse-batches.cjs",
  ".github/scripts/select-lighthouse-pages.cjs",
  ".github/scripts/summarize-lighthouse.mjs",
  "lighthouserc.cjs",
  ".github/scripts/lighthouse-impact.cjs",
  ".github/scripts/lighthouse-baseline.py",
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

const FEEDS = new Map([
  ["newsletter/feed.xml", ["index.html", "publicacoes/index.html"]],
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
      const impact = extractReferences(content, file, page.file);
      if (impact.unresolved) unresolved.add(page.file);
      for (const reference of impact.references) {
        if (!seen.has(reference)) pending.push(reference);
      }
    }
    result.set(page.file, seen);
  }
  return { pages: result, unresolved };
}

function fullResult(pages, reason, runs = 2) {
  return { mode: "full", reason, runs, pages };
}

function selectAffectedPages({ changes, root = process.cwd(), baseRevision = null, pages = discoverLighthousePages(root), headReader, baseReader, verifyWorker = () => generatedWorkerOnly(root, baseRevision) }) {
  const changed = new Set(changes.flatMap((change) => change.paths.map(normalize)));
  if (changes.some(({ status }) => /^[TUXB]/.test(status))) {
    return fullResult(pages, "Git reported a file type change or an ambiguous diff");
  }
  if ([...changed].some((file) => FORCE_FULL.has(file) || /^(?:\.github\/actions\/|\.github\/scripts\/(?:sync-seo|render-editorial-library|editorial-rebase|sync-.*articles))/.test(file))) {
    return fullResult(pages, "Global site inputs or Lighthouse tooling changed");
  }
  if ([...changed].every(internal)) {
    return { mode: "none", reason: "Only classified internal files changed", runs: 0, pages: [] };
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
      if (internal(file)) continue;
      if (file === "sw.js") {
        if (!verifyWorker()) return fullResult(pages, "Service worker code or revision could not be verified");
        continue;
      }
      if (file === "sitemap.xml") {
        addConsumers(sitemapImpact(readBase(file), readHead(file), changed, inventory));
        continue;
      }
      if (Object.hasOwn(CATALOGS, file)) addConsumers(catalogPages(file, readBase(file), readHead(file)));
      if (FEEDS.has(file)) {
        const consumers = FEEDS.get(file).filter((consumer) =>
          !articlePage(consumer) || !readHead(consumer)?.includes('<meta name="robots" content="noindex,follow">'));
        addConsumers(consumers);
      }
      const consumers = pages.filter(({ file: page }) =>
        headDependencies.pages.get(page).has(file) || baseDependencies.pages.get(page).has(file));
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
    ? { mode: "incremental", reason: "Mapped changed files to dependent pages", runs: 2, pages: affected }
    : { mode: "none", reason: "No published page is affected", runs: 0, pages: [] };
}

function parseNameStatus(buffer) {
  const fields = buffer.toString("utf8").split("\0").filter(Boolean);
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

function planForEvent({ eventName, root = process.cwd(), base, head, mode = "full", verifiedBase, eventSha, ref }) {
  const pages = discoverLighthousePages(root);
  if (!pages.length) throw new Error("No Lighthouse pages discovered");
  if (eventName === "schedule" || (eventName === "workflow_dispatch" && mode === "full")) {
    return fullResult(pages, "Scheduled or manual full audit", 3);
  }
  const incremental = eventName === "workflow_dispatch" && mode === "incremental";
  if (eventName === "workflow_dispatch" && !incremental) throw new Error("Invalid Lighthouse mode");
  if (!incremental && eventName !== "pull_request") {
    return fullResult(pages, "Comparison context is unavailable");
  }
  const fallback = (reason) => fullResult(pages, reason, incremental ? 3 : 2);
  const checkout = git(root, ["rev-parse", "HEAD"]);
  if (incremental && (ref !== "refs/heads/main" || !SHA.test(head ?? "")
      || eventSha !== head || checkout.status !== 0 || checkout.stdout.trim() !== head)) {
    throw new Error("Incremental Lighthouse must audit the exact dispatched main SHA");
  }
  // Refuse incremental analysis of a modified checkout, even if HEAD is valid.
  const dirty = git(root, ["status", "--porcelain", "--untracked-files=normal"]);
  if (dirty.status !== 0 || dirty.stdout.trim()) {
    if (incremental) throw new Error("Incremental Lighthouse checkout is not clean");
    return fallback("Checkout is not clean");
  }
  if (!SHA.test(base ?? "") || !SHA.test(head ?? "") || base === head) {
    return fallback("Comparison SHAs are missing, equal or invalid");
  }
  if (incremental && verifiedBase !== base) return fallback("Published baseline could not be verified");
  if (checkout.status !== 0) return fallback("Checkout identity unavailable");
  let comparisonBase = base;
  const actualHead = checkout.stdout.trim();
  if (!incremental) {
    // PR checkout is GitHub's synthetic merge; use its actual content and
    // verify both event commits are ancestors (or fall back to full).
    const containsHead = git(root, ["merge-base", "--is-ancestor", head, actualHead]);
    const containsBase = git(root, ["merge-base", "--is-ancestor", base, actualHead]);
    if (containsHead.status !== 0 || containsBase.status !== 0) return fallback("PR checkout differs from event comparison");
    const mergeBase = git(root, ["merge-base", base, actualHead]);
    if (mergeBase.status !== 0) return fallback("PR merge base unavailable");
    comparisonBase = mergeBase.stdout.trim();
  }
  if (!SHA.test(comparisonBase) || git(root, ["merge-base", "--is-ancestor", comparisonBase, actualHead]).status !== 0) {
    return fallback("Comparison base is not an ancestor");
  }
  const diff = git(root, ["diff", "--name-status", "-z", "--find-renames", comparisonBase, actualHead, "--"]);
  if (diff.status !== 0) return fallback("Git comparison failed; complete audit required");
  try {
    const result = selectAffectedPages({ changes: parseNameStatus(diff.stdout), root, baseRevision: comparisonBase, pages });
    return { ...result, runs: incremental && result.mode === "full" ? 3 : result.runs,
      baseSha: comparisonBase, headSha: actualHead };
  } catch {
    return fallback("Invalid comparison or dependency graph; complete audit required");
  }
}

function writeOutput(plan, outputFile) {
  const evidence = planEvidence(plan, process.env);
  const values = {
    run: String(plan.mode !== "none"),
    mode: plan.mode,
    runs: String(plan.runs),
    matrix: JSON.stringify({ include: evidence.batches }),
  };
  const body = Object.entries(values).map(([key, value]) => `${key}=${value}`).join("\n") + "\n";
  fs.appendFileSync(outputFile, body, "utf8");
  const json = JSON.stringify(evidence, null, 2);
  fs.writeFileSync(path.join(process.env.RUNNER_TEMP, "lighthouse-plan.json"), json, "utf8");
  if (process.env.GITHUB_STEP_SUMMARY) {
    fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, "## Lighthouse plan\n\n```json\n" + json + "\n```\n", "utf8");
  }
}

if (require.main === module) {
  const args = Object.fromEntries(process.argv.slice(2).reduce((pairs, value, index, all) => {
    if (value.startsWith("--")) pairs.push([value.slice(2), all[index + 1]]);
    return pairs;
  }, []));
  const plan = planForEvent({ eventName: args.event, base: args.base, head: args.head,
    mode: args.mode || "full", verifiedBase: args["verified-base"],
    eventSha: process.env.GITHUB_SHA, ref: process.env.GITHUB_REF });
  console.log(`${plan.mode}: ${plan.reason} (${plan.pages.length} page(s), ${plan.runs} run(s) each)`);
  if (!process.env.GITHUB_OUTPUT) throw new Error("GITHUB_OUTPUT is required.");
  writeOutput(plan, process.env.GITHUB_OUTPUT);
}

module.exports = { dependencyMap, extractReferences, parseNameStatus, planForEvent, selectAffectedPages };
