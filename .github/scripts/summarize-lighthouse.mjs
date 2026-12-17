import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { assertions } = require("../../lighthouserc.cjs").ci.assert;
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");
const { validatePlan, readBatchResults } = require("./lighthouse-batches.cjs");
const marker = "<!-- lighthouse-ci-report -->";

const categories = [
  ["performance", "Performance"],
  ["accessibility", "Accessibility"],
  ["best-practices", "Best Practices"],
  ["seo", "SEO"],
];
const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
};
const percent = (score) => `${Math.round(score * 100)}%`;

function summarize(env) {
  const lines = ["## Lighthouse CI", ""];
  let plan;
  let reports = new Map();
  let failures;
  try {
    const candidate = JSON.parse(fs.readFileSync(path.join(env.RUNNER_TEMP, "lighthouse-plan/lighthouse-plan.json"), "utf8"));
    validatePlan(candidate, env, discoverLighthousePages());
    plan = candidate;
    ({ reports, failures } = readBatchResults(plan, path.join(env.RUNNER_TEMP, "lighthouse-reports"), env,
      categories.map(([id]) => id)));
    if (env.PLAN_RESULT !== "success"
        || env.MEASURE_RESULT !== (plan.mode === "none" ? "skipped" : "success")) {
      failures.push("The plan or one or more measurement jobs did not succeed");
    }
    if (plan.mode !== "none" && env.DOWNLOAD_OUTCOME !== "success") {
      failures.push("The measurement artifacts could not be downloaded");
    }
  } catch {
    failures = ["The Lighthouse plan is missing, invalid or from another attempt"];
  }
  const measured = [...reports.values()].reduce((total, batch) => total + batch.length, 0);
  const planned = plan ? String(plan.urls.length * plan.runs) : "unknown";
  lines.push(
    `- **Mode:** ${plan?.mode ?? "unavailable"}`,
    `- **Reason:** ${plan?.reason ?? failures[0]}`,
    `- **Selected pages:** ${plan?.urls.length ?? "unknown"}`,
    `- **Measurements:** ${measured} verified / ${planned} planned`,
  );

  const scores = [...reports].filter(([, entries]) => entries.length === plan.runs && entries.length > 0)
    .map(([url, entries]) => ({
      url, entries, medians: categories.map(([id]) => median(entries.map((report) => report.categories[id].score))),
    }));
  const gates = scores.length ? categories.map(([id, label], index) => {
    const [level, { minScore }] = assertions["categories:" + id];
    const result = Math.min(...scores.map(({ medians }) => medians[index]));
    return { label, level, minScore, result, passed: result >= minScore };
  }) : [];
  const status = failures.length ? "❌ FAIL"
    : plan.mode === "none" ? "✅ PASS — no audit required"
    : gates.some(({ level, passed }) => level === "warn" && !passed) ? "⚠️ WARN" : "✅ PASS";
  lines.push("", `**Quality gate:** ${status}`);
  if (failures.length) lines.push("", ...failures.map((reason) => "- " + reason));

  if (scores.length > 0) {
    lines.push(
      "",
      `Scores are the medians of ${plan.runs} measurements for each page with complete coverage.`,
      "",
      "| Page | Performance | Accessibility | Best Practices | SEO |",
      "| --- | ---: | ---: | ---: | ---: |",
    );
    for (const { url, medians } of scores) {
      lines.push(`| \`${new URL(url).pathname}\` | ${medians.map(percent).join(" | ")} |`);
    }
    lines.push("", "### Quality gates", "",
      "| Gate | Threshold | Enforcement | Result |",
      "| --- | ---: | --- | --- |");
    for (const { label, level, minScore, result, passed } of gates) {
      const enforcement = level === "error" ? "Blocking" : "Warning";
      const status = passed ? "✅ PASS" : level === "error" ? "❌ FAIL" : "⚠️ WARN";
      lines.push(`| ${label} | ≥ ${percent(minScore)} | ${enforcement} | ${percent(result)} · ${status} |`);
    }
    for (const { url, entries } of scores) {
      const audits = new Set();
      for (const report of entries) {
        for (const { id, weight } of report.categories.seo.auditRefs ?? []) {
          const audit = report.audits?.[id];
          if (weight && /^[a-z0-9-]+$/.test(id) && audit && audit.score !== 1 && audit.scoreDisplayMode !== "notApplicable") {
            audits.add(id);
          }
        }
      }
      if (audits.size) lines.push("", `SEO audits below full score for \`${new URL(url).pathname}\` — ${[...audits].join(", ")}`);
    }
  }
  return { lines, failures };
}

const { lines, failures } = summarize(process.env);
const runLink = `[Open Lighthouse workflow run](${process.env.GITHUB_SERVER_URL}/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID})`;
const summary = lines.join("\n") + "\n";
const comment = summary.length < 60_000 ? summary
  : lines.slice(0, 8).join("\n") + "\n\nSee the workflow summary for all results.\n";
fs.writeFileSync(path.join(process.env.RUNNER_TEMP, "lighthouse-pr-comment.md"), `${marker}\n${comment}\n${runLink}\n`, "utf8");
fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, summary, "utf8");
if (failures.length) process.exitCode = 1;
