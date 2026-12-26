const fs = require("node:fs");
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");
const { comparePullRequest, isGlobalSiteInput, selectSiteImpact } = require("./site-audit-impact.cjs");
const { loadSiteDomain } = require("./site-domain.cjs");

const RENDERERS = new Set([
  ".github/scripts/build-authorial-site.py",
  ".github/scripts/render-authorial-articles.py",
  ".github/scripts/render-case-study-reading.py",
  ".github/scripts/render-editorial-library.py",
  ".github/scripts/render-newsletter.py",
  ".github/scripts/sync-seo.py",
]);

function sharedInput(file) {
  return isGlobalSiteInput(file) || RENDERERS.has(file) || /^(?:assets|components|templates)\//.test(file)
    || file === "curriculo/curriculo.css" || file === "sw.js";
}

function reviewCandidates(options) {
  const changes = options.changes.filter(({ paths }) => paths.some(sharedInput));
  return selectSiteImpact({ ...options, changes, forceFull: RENDERERS });
}

function report() {
  const root = process.cwd();
  const pages = discoverLighthousePages(root);
  let result;
  try {
    const { baseSha, changes } = comparePullRequest(root, process.env.PR_BASE, process.env.PR_HEAD, process.env.GITHUB_SHA);
    result = reviewCandidates({ root, pages, changes, baseRevision: baseSha });
  } catch {
    result = { mode: "full", reason: "PR comparison unavailable", pages };
  }
  const { canonicalOrigin } = loadSiteDomain();
  const lines = ["## Sitemap lastmod review", "",
    "Shared changes identify pages for editorial review. Update dates for material changes only.",
    "", `Mode: ${result.mode}. ${result.reason}.`, ""];
  for (const { url } of result.pages) lines.push(`- ${canonicalOrigin}${new URL(url).pathname}`);
  const summary = lines.join("\n") + "\n";
  process.stdout.write(summary);
  if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, summary);
}

if (require.main === module) report();

module.exports = { reviewCandidates };
