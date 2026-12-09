const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");
const { CATALOGS, catalogPages, sitemapMetadataOnly, generatedWorkerOnly, internal } = require("./lighthouse-impact.cjs");
const SHA = /^[0-9a-f]{40}$/;

const FORCE_FULL = new Set([
  ".github/workflows/lighthouse.yml",
  ".github/scripts/lighthouse-pages.cjs",
  ".github/scripts/select-lighthouse-pages.cjs",
  ".github/scripts/summarize-lighthouse.mjs",
  ".github/scripts/test-select-lighthouse-pages.mjs",
  "lighthouserc.cjs",
  ".github/scripts/lighthouse-impact.cjs",
  ".github/scripts/lighthouse-baseline.py",
  ".github/scripts/test_lighthouse_baseline.py",
  ".github/scripts/pwa_revision.py",
  ".github/pwa-shell-policy.json",
  ".github/scripts/assemble-site.py",
  "site.webmanifest", "robots.txt", "offline.html", ".nojekyll", "CNAME",
]);

const normalize = (file) => file.replaceAll("\\", "/").replace(/^\.\//, "");

function resolveReference(reference, fromFile) {
  const clean = reference.trim().replace(/[?#].*$/, "");
  if (!clean || /^(?:[a-z]+:|#|\/\/)/i.test(clean)) return null;
  const decoded = decodeURIComponent(clean);
  const resolved = decoded.startsWith("/")
    ? decoded.slice(1)
    : path.posix.normalize(path.posix.join(path.posix.dirname(fromFile), decoded));
  return normalize(resolved.endsWith("/") ? `${resolved}index.html` : resolved);
}

function extractReferences(content, file) {
  const references = new Set();
  const add = (value) => {
    try {
      const resolved = resolveReference(value, file);
      if (resolved && !resolved.startsWith("../")) references.add(resolved);
    } catch {
      // An invalid URL in a changed site resource is handled conservatively later.
    }
  };

  if (file.endsWith(".html")) {
    for (const match of content.matchAll(/<(?!a\b)[^>]+\b(?:src|href)\s*=\s*["']([^"']+)["']/gi)) add(match[1]);
    for (const match of content.matchAll(/\bsrcset=["']([^"']+)["']/gi)) {
      for (const candidate of match[1].split(",")) add(candidate.trim().split(/\s+/)[0]);
    }
  }
  if (/\.(?:css|html)$/i.test(file)) {
    for (const match of content.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) add(match[1]);
    for (const match of content.matchAll(/@import\s+(?:url\()?\s*["']([^"']+)["']/gi)) add(match[1]);
  }
  if (/\.(?:[cm]?js|html)$/i.test(file)) {
    for (const match of content.matchAll(/(?:import|export)\s+(?:[^"']+?\s+from\s+)?["']([^"']+)["']/g)) add(match[1]);
    for (const match of content.matchAll(/\b(?:fetch|new\s+Worker|import)\(\s*["']([^"']+)["']/g)) add(match[1]);
    for (const match of content.matchAll(/\bnew\s+URL\(\s*["']([^"']+)["']\s*,\s*import\.meta\.url/g)) add(match[1]);
  }
  return references;
}

function workingTreeReader(root) {
  const cache = new Map();
  return (file) => {
    if (!cache.has(file)) {
      try { cache.set(file, fs.readFileSync(path.join(root, file), "utf8")); } catch { cache.set(file, null); }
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

function hasDynamicResources(content, file) {
  if (!/\.(?:[cm]?js|html|css)$/i.test(file)) return false;
  // A literal graph cannot establish all consumers of a runtime-computed
  // resource. Widen shared-resource changes if any page has such a consumer.
  return /\b(?:fetch|import|new\s+Worker|new\s+SharedWorker|new\s+URL)\s*\(\s*(?!\s*["'])\S/i.test(content)
    || /\.(?:src|srcset|href)\s*=\s*(?!\s*["'])\S/i.test(content)
    || /\.setAttribute\(\s*["'](?:src|srcset|href)["']\s*,\s*(?!\s*["'])\S/i.test(content)
    || /\bXMLHttpRequest\b|url\(\s*var\(/i.test(content);
}

function dependencyMap(pages, readFile) {
  const result = new Map();
  const dynamic = new Set();
  for (const page of pages) {
    const seen = new Set();
    const pending = [page.file];
    while (pending.length > 0) {
      const file = pending.pop();
      if (seen.has(file)) continue;
      seen.add(file);
      const content = readFile(file);
      if (content === null) continue;
      if (hasDynamicResources(content, file)) dynamic.add(page.file);
      for (const reference of extractReferences(content, file)) {
        if (!seen.has(reference)) pending.push(reference);
      }
    }
    result.set(page.file, seen);
  }
  result.dynamic = dynamic;
  return result;
}

function fullResult(pages, reason, runs = 2) {
  return { mode: "full", reason, runs, pages };
}

function selectAffectedPages({ changes, root = process.cwd(), baseRevision = null, pages = discoverLighthousePages(root), headReader, baseReader, verifyWorker = () => generatedWorkerOnly(root, baseRevision) }) {
  const normalizedChanges = changes.map((change) => ({
    status: change.status,
    paths: change.paths.map(normalize),
  }));
  if (normalizedChanges.some((change) => change.paths.some((file) => FORCE_FULL.has(file) || /^(?:\.github\/actions\/|\.github\/scripts\/(?:sync-seo|render-editorial-library|editorial-rebase|sync-.*articles))/.test(file)))) {
    return fullResult(pages, "Lighthouse configuration or tooling changed");
  }

  const readHead = headReader ?? workingTreeReader(root);
  const readBase = baseReader ?? gitReader(root, baseRevision);
  const headDependencies = dependencyMap(pages, readHead);
  const baseDependencies = dependencyMap(pages, readBase);
  const selected = new Set();
  let uncertain = false;

  for (const change of normalizedChanges) {
    for (const changedFile of change.paths) {
      let matched = false;
      if (changedFile === "sw.js") {
        if (!verifyWorker()) return fullResult(pages, "Service worker code or revision could not be verified");
        // Ignore only the generated revision itself. Actual changed inputs are
        // still processed below; an explicit direct dependency is retained.
        matched = true;
      }
      if (changedFile === "sitemap.xml") {
        if (!sitemapMetadataOnly(readBase(changedFile), readHead(changedFile))) {
          return fullResult(pages, "Sitemap inventory or structure changed");
        }
        matched = true;
      }
      if (Object.hasOwn(CATALOGS, changedFile)) {
        try {
          for (const file of catalogPages(changedFile, readBase(changedFile), readHead(changedFile))) {
            if (!pages.some((page) => page.file === file)) return fullResult(pages, "Catalog consumer is missing from audit inventory");
            selected.add(file);
          }
          matched = true;
        } catch {
          return fullResult(pages, "Catalog impact could not be verified");
        }
      }
      if (changedFile === "newsletter/feed.xml") {
        // Feed is generated from PT-BR, but any actual HTML changes are also selected.
        for (const file of ["index.html", "publicacoes/index.html"]) {
          if (!pages.some((page) => page.file === file)) return fullResult(pages, "Feed consumer missing");
          selected.add(file);
        }
        matched = true;
      }
      for (const page of pages) {
        if (headDependencies.get(page.file)?.has(changedFile) || baseDependencies.get(page.file)?.has(changedFile)) {
          selected.add(page.file);
          matched = true;
        }
      }
      const editorial = Object.hasOwn(CATALOGS, changedFile)
        || ["newsletter/feed.xml", "sitemap.xml", "sw.js"].includes(changedFile);
      const sharedResource = !editorial && !pages.some((page) => page.file === changedFile)
        && !internal(changedFile);
      if (sharedResource && (headDependencies.dynamic.size || baseDependencies.dynamic.size)) {
        return fullResult(pages, "Dynamic resource consumers cannot be mapped safely");
      }
      if (!matched && !internal(changedFile)) uncertain = true;
    }
  }

  if (uncertain) return fullResult(pages, "Site impact could not be mapped safely");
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
  const values = {
    run: String(plan.mode !== "none"),
    mode: plan.mode,
    reason: plan.reason,
    runs: String(plan.runs),
    urls: JSON.stringify(plan.pages.map((page) => page.url)),
    page_files: JSON.stringify(plan.pages.map((page) => page.file)),
    base_sha: plan.baseSha ?? "",
    head_sha: plan.headSha ?? "",
  };
  const body = Object.entries(values).map(([key, value]) => `${key}=${value}`).join("\n") + "\n";
  fs.appendFileSync(outputFile, body, "utf8");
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
