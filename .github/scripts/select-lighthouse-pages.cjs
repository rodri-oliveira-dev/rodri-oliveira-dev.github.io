const fs = require("node:fs");
const path = require("node:path");
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");
const { planEvidence } = require("./lighthouse-batches.cjs");
const { internal } = require("./lighthouse-impact.cjs");
const { SHA, git, assertCleanCheckout, compareRevisions, comparePullRequest, parseNameStatus, selectSiteImpact } = require("./site-audit-impact.cjs");

const FORCE_FULL = new Set([
  ".github/workflows/lighthouse.yml",
  ".github/scripts/lighthouse-pages.cjs",
  ".github/scripts/lighthouse-batches.cjs",
  ".github/scripts/select-lighthouse-pages.cjs",
  ".github/scripts/summarize-lighthouse.mjs",
  "lighthouserc.cjs",
  ".github/scripts/site-audit-impact.cjs",
  ".github/scripts/lighthouse-impact.cjs",
  ".github/scripts/lighthouse-baseline.py",
]);

// These named CI inputs are outside the Pages assembly and Lighthouse fixture
// preparation. Keep unknown paths and changes to publication tooling conservative.
const INTERNAL_PR_INPUTS = new Set([
  ".github/scripts/measure-workflows.py",
  ".github/workflows/owasp-zap.yml",
  "scripts/security/active_probe.py",
  "scripts/security/public_probe.py",
  "scripts/security/test_zap_dast.py",
  "scripts/security/test_zap_helpers.py",
  "scripts/security/test_zap_runner.py",
  "scripts/security/zap_dast.py",
  "scripts/security/zap_history.py",
]);

function selectAffectedPages({ eventName = "pull_request", ...options }) {
  const pages = options.pages ?? discoverLighthousePages(options.root);
  const result = selectSiteImpact({
    ...options,
    pages,
    forceFull: FORCE_FULL,
    isInternal: (file) => internal(file) || (eventName === "pull_request" && INTERNAL_PR_INPUTS.has(file)),
  });
  return { ...result, runs: result.mode === "none" ? 0 : 2 };
}

function planForEvent({ eventName, root = process.cwd(), base, head, mode = "full", verifiedBase, eventSha, ref }) {
  const pages = discoverLighthousePages(root);
  if (!pages.length) throw new Error("No Lighthouse pages discovered");
  const full = (reason, runs) => ({ mode: "full", reason, runs, pages });
  if (eventName === "schedule" || (eventName === "workflow_dispatch" && mode === "full")) {
    return full("Scheduled or manual full audit", 3);
  }
  const incremental = eventName === "workflow_dispatch" && mode === "incremental";
  if (eventName === "workflow_dispatch" && !incremental) throw new Error("Invalid Lighthouse mode");
  if (!incremental && eventName !== "pull_request") return full("Comparison context is unavailable", 2);
  if (incremental) {
    const checkout = git(root, ["rev-parse", "HEAD"]);
    if (ref !== "refs/heads/main" || !SHA.test(head ?? "") || eventSha !== head
        || checkout.status !== 0 || checkout.stdout.trim() !== head) {
      throw new Error("Incremental Lighthouse must audit the exact dispatched main SHA");
    }
    try { assertCleanCheckout(root); } catch { throw new Error("Incremental Lighthouse checkout is not clean"); }
    if (verifiedBase !== base) return full("Published baseline could not be verified", 3);
    if (!SHA.test(base ?? "") || base === head) return full("Comparison SHAs are missing, equal or invalid", 3);
  }
  let comparison;
  try {
    comparison = incremental ? compareRevisions(root, base, head) : comparePullRequest(root, base, head, eventSha);
  } catch (error) {
    return full(error.message, incremental ? 3 : 2);
  }
  try {
    const { baseSha, headSha, changes } = comparison;
    const result = selectAffectedPages({ changes, root, baseRevision: baseSha, pages, eventName });
    return { ...result, runs: incremental && result.mode === "full" ? 3 : result.runs, baseSha, headSha };
  } catch {
    return full("Invalid comparison or dependency graph; complete audit required", incremental ? 3 : 2);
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

module.exports = { parseNameStatus, planForEvent, selectAffectedPages };
