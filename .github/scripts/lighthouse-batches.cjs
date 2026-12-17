const fs = require("node:fs");
const path = require("node:path");
const { isDeepStrictEqual } = require("node:util");
const { toUrl } = require("./lighthouse-pages.cjs");

const MEASUREMENTS_PER_BATCH = 24;
const MAX_MATRIX_JOBS = 256;

function partitionPages(pages, runs) {
  if ((pages.length === 0 && runs !== 0) || (pages.length && ![2, 3].includes(runs))
      || new Set(pages.map(({ url }) => url)).size !== pages.length
      || pages.some(({ file, url }) => url !== toUrl(file))) {
    throw new Error("Invalid Lighthouse page inventory or run count");
  }
  if (pages.length === 0) return [];
  const size = Math.floor(MEASUREMENTS_PER_BATCH / runs);
  const batches = [];
  for (let index = 0; index < pages.length; index += size) {
    const chunk = pages.slice(index, index + size);
    batches.push({
      batch: batches.length + 1,
      urls: chunk.map(({ url }) => url),
      files: chunk.map(({ file }) => file),
    });
  }
  if (batches.length > MAX_MATRIX_JOBS) throw new Error("Lighthouse plan exceeds the GitHub matrix limit");
  return batches;
}

function identity(env) {
  return {
    head: env.GITHUB_SHA,
    event: env.GITHUB_EVENT_NAME,
    run_id: env.GITHUB_RUN_ID,
    run_attempt: env.GITHUB_RUN_ATTEMPT,
  };
}

function planEvidence(plan, env) {
  if (plan.headSha && plan.headSha !== env.GITHUB_SHA) throw new Error("Lighthouse plan SHA differs from event");
  return {
    ...identity(env),
    mode: plan.mode,
    reason: plan.reason,
    base: plan.baseSha ?? "",
    runs: plan.runs,
    urls: plan.pages.map(({ url }) => url),
    batches: partitionPages(plan.pages, plan.runs),
  };
}

function batchEvidence(env) {
  return {
    ...identity(env),
    batch: Number(env.LHCI_BATCH),
    runs: Number(env.LHCI_NUMBER_OF_RUNS),
    urls: JSON.parse(env.LHCI_URLS),
    collect: env.COLLECT_OUTCOME,
    assert: env.ASSERT_OUTCOME,
  };
}

function validatePlan(plan, env, fullPages) {
  const runCounts = { none: 0, incremental: 2, full: env.GITHUB_EVENT_NAME === "pull_request" ? 2 : 3 };
  if (!Object.entries(identity(env)).every(([key, value]) => plan[key] === value)
      || typeof plan.reason !== "string" || !Object.hasOwn(runCounts, plan.mode)
      || plan.runs !== runCounts[plan.mode] || (plan.mode === "none") !== (plan.urls.length === 0)) {
    throw new Error("Invalid Lighthouse plan identity or mode");
  }
  const selected = new Set(plan.urls);
  const pages = fullPages.filter(({ url }) => selected.has(url));
  const expected = planEvidence({ mode: plan.mode, reason: plan.reason, baseSha: plan.base, runs: plan.runs, pages }, env);
  if (!isDeepStrictEqual(plan, expected) || (plan.mode === "full" && pages.length !== fullPages.length)) {
    throw new Error("Lighthouse plan does not match the checkout inventory");
  }
}

function readBatchResults(plan, directory, env, categoryIds) {
  const reports = new Map(plan.urls.map((url) => [url, []]));
  const failures = [];
  const prefix = "lighthouse-" + plan.event + "-" + plan.run_id + "-" + plan.run_attempt + "-batch-";
  const expectedNames = new Set(plan.batches.map(({ batch }) => prefix + batch));
  const entries = fs.existsSync(directory) ? fs.readdirSync(directory, { withFileTypes: true }) : [];
  // download-artifact flattens the archive when the pattern matches exactly one.
  const flat = entries.some((entry) => entry.isFile() && entry.name === "batch.json");
  let flatBatch;
  if (flat) {
    try {
      flatBatch = JSON.parse(fs.readFileSync(path.join(directory, "batch.json"), "utf8")).batch;
    } catch {
      failures.push("Unreadable batch evidence");
    }
  }
  if (entries.some((entry) => flat ? !entry.isFile() : !entry.isDirectory() || !expectedNames.has(entry.name))) {
    failures.push("Unexpected batch artifact");
  }

  for (const { batch, urls } of plan.batches) {
    const location = flatBatch === batch ? directory : path.join(directory, prefix + batch);
    const label = "Batch " + batch;
    try {
      const receipt = JSON.parse(fs.readFileSync(path.join(location, "batch.json"), "utf8"));
      if (!Object.entries(identity(env)).every(([key, value]) => receipt[key] === value)
          || receipt.batch !== batch || receipt.runs !== plan.runs || !isDeepStrictEqual(receipt.urls, urls)) {
        failures.push(label + " has invalid attempt or coverage evidence");
        continue;
      }
      if (receipt.collect !== "success") failures.push(label + " failed collection");
      else if (receipt.assert !== "success") failures.push(label + " failed assertions");

      const allowed = new Set(urls);
      const fetchTimes = new Map(urls.map((url) => [url, new Set()]));
      const names = fs.readdirSync(location).filter((name) => /^lhr-.+\.json$/.test(name));
      for (const name of names) {
        const report = JSON.parse(fs.readFileSync(path.join(location, name), "utf8"));
        const url = report?.requestedUrl;
        const seoRefs = report?.categories?.seo?.auditRefs;
        if (!allowed.has(url) || (report.finalDisplayedUrl ?? report.finalUrl) !== url || report.runtimeError
            || !Number.isFinite(Date.parse(report.fetchTime)) || fetchTimes.get(url).has(report.fetchTime)
            || (seoRefs !== undefined && (!Array.isArray(seoRefs)
              || seoRefs.some((ref) => typeof ref?.id !== "string" || !Number.isFinite(ref.weight))))
            || categoryIds.some((id) => {
              const score = report.categories?.[id]?.score;
              return !Number.isFinite(score) || score < 0 || score > 1;
            })) {
          failures.push(label + " has an invalid, unexpected or duplicate Lighthouse report");
          continue;
        }
        fetchTimes.get(url).add(report.fetchTime);
        reports.get(url).push(report);
      }
      if (urls.some((url) => reports.get(url).length !== plan.runs)) {
        failures.push(label + " has an incorrect number of measurements");
      }
    } catch {
      failures.push(label + " is missing or contains unreadable evidence");
    }
  }
  return { reports, failures: [...new Set(failures)] };
}

if (require.main === module) {
  fs.mkdirSync(".lighthouseci", { recursive: true });
  fs.writeFileSync(".lighthouseci/batch.json", JSON.stringify(batchEvidence(process.env)), "utf8");
}

module.exports = { partitionPages, planEvidence, validatePlan, readBatchResults };
