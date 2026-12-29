
const fs = require("node:fs");
const { auditPages, authorialScope, responsiveScope } = require("./accessibility-urls.cjs");
const { internal } = require("./lighthouse-impact.cjs");
const { comparePullRequest, selectSiteImpact } = require("./site-audit-impact.cjs");

const FORCE_FULL = new Set([
  ".pa11yci.cjs",
  ".github/workflows/accessibility.yml",
  ".github/scripts/accessibility-urls.cjs",
  ".github/scripts/accessibility-results.cjs",
  ".github/scripts/select-accessibility-impact.cjs",
  ".github/scripts/site-audit-impact.cjs",
  ".github/scripts/lighthouse-impact.cjs",
  ".github/scripts/editorial-validation.py",
  ".github/scripts/pa11y-impact.cjs",
  ".github/scripts/pa11y-editorial.cjs",
  ".github/scripts/test-pa11y-editorial.cjs",
  ".github/scripts/test-select-accessibility-impact.cjs",
  ".github/scripts/check-contrast.mjs",
  ".github/scripts/serve-test-site.py",
  ".github/scripts/diagnose-rendered-contrast.cjs",
  ".github/scripts/test-responsive.cjs",
  ".github/scripts/accessibility-browser-context.cjs",
  ".github/scripts/test-accessibility-browser-context.cjs",
  ".github/scripts/test-authorial-browser.cjs",
  ".github/scripts/test-accessibility-adaptations.cjs",
  ".github/scripts/test-contrast-preference.cjs",
  "assets/css/contrast.css",
  "assets/css/mobile-enhancements.css",
  "assets/js/contrast.js",
]);
const INTERNAL_WORKFLOWS = new Set([
  ".github/workflows/azure-oidc-validation.yml",
  ".github/workflows/terraform-validation.yml",
  ".github/workflows/adr-guard.yml",
  ".github/workflows/actions-security.yml",
]);

function isInternal(file) {
  return !FORCE_FULL.has(file) && (internal(file) || INTERNAL_WORKFLOWS.has(file)
    || file.startsWith("infra/terraform/") || file.startsWith(".agents/skills/"));
}

function summarize(result) {
  const urls = result.pages.map(({ url }) => url);
  const responsive = responsiveScope(urls);
  return {
    mode: result.mode,
    reason: result.reason,
    run: result.mode !== "none",
    urls,
    responsive: result.mode === "full" || Boolean(responsive.layout.length || responsive.navigation.length
      || responsive.privacy || responsive.notifications),
    authorial: result.mode === "full" || authorialScope(urls),
  };
}

function selectAffectedPages(options) {
  return summarize(selectSiteImpact({
    ...options, pages: options.pages ?? auditPages(), forceFull: FORCE_FULL, isInternal, auditNoindex: true,
  }));
}

function planForEvent({ eventName, base, head, eventSha, root = process.cwd(), pages = auditPages() }) {
  const full = (reason) => summarize({ mode: "full", reason, pages });
  if (!pages.length) throw new Error("Accessibility audit inventory is empty");
  if (eventName !== "pull_request") return full("Non-PR event uses the full inventory or proven editorial scope");

  let comparison;
  try {
    comparison = comparePullRequest(root, base, head, eventSha);
  } catch (error) {
    return full(error.message);
  }
  try {
    const { changes, baseSha } = comparison;
    return selectAffectedPages({ changes, root, baseRevision: baseSha, pages });
  } catch {
    return full("Invalid comparison or dependency graph; complete audit required");
  }
}

if (require.main === module) {
  const plan = planForEvent({
    eventName: process.env.GITHUB_EVENT_NAME,
    base: process.env.BASE_SHA,
    head: process.env.HEAD_SHA,
    eventSha: process.env.GITHUB_SHA,
  });
  console.log(plan.mode + ": " + plan.reason + " (" + plan.urls.length + " URL(s))");
  if (!process.env.GITHUB_OUTPUT) throw new Error("GITHUB_OUTPUT is required.");
  const body = Object.entries(plan).map(([key, value]) =>
    key + "=" + (Array.isArray(value) ? JSON.stringify(value) : value)).join("\n");
  fs.appendFileSync(process.env.GITHUB_OUTPUT, body + "\n");
}

module.exports = { isInternal, planForEvent, selectAffectedPages };
