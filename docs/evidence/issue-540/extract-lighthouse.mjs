import fs from "node:fs";
import path from "node:path";

const [reports, output] = process.argv.slice(2);
const metrics = {
  lcpMs: "largest-contentful-paint",
  cls: "cumulative-layout-shift",
  fcpMs: "first-contentful-paint",
  tbtMs: "total-blocking-time",
  transferBytes: "total-byte-weight",
  mainThreadMs: "mainthread-work-breakdown",
};
const cleanRoute = (value) => {
  const url = new URL(value);
  return url.hostname === "127.0.0.1" ? url.pathname : "[external]";
};
const round = (value, decimals = 1) => Number.isFinite(value) ? Number(value.toFixed(decimals)) : null;
const records = fs.readdirSync(reports).filter((file) => /^lhr-.*\.json$/.test(file)).sort();
const runs = {};
const diagnostics = {};
let environment;
for (const file of records) {
  const r = JSON.parse(fs.readFileSync(path.join(reports, file), "utf8"));
  if (r.runtimeError) throw new Error(`Invalid run: ${r.runtimeError.code}`);
  const route = cleanRoute(r.finalDisplayedUrl);
  const a = r.audits;
  const sample = {};
  for (const [name, id] of Object.entries(metrics)) {
    const value = a?.[id]?.numericValue;
    if (!Number.isFinite(value)) {
      throw new TypeError(`${file}: missing or invalid numericValue for audit ${id}`);
    }
    sample[name] = round(value, name === "cls" ? 5 : 1);
  }
  const requests = a["network-requests"].details.items;
  sample.requests = requests.length;
  sample.lcpPhasesObservedMs = Object.fromEntries((a["lcp-phases-insight"].details?.items[0]?.items ?? []).map(({phase, duration}) => [phase, round(duration)]));
  sample.longTasksMs = (a["long-tasks"]?.details?.items ?? []).map(({duration}) => round(duration));
  sample.scores = Object.fromEntries(Object.entries(r.categories).map(([name, category]) => [name, category.score]));
  runs[route] ??= [];
  runs[route].push(sample);
  diagnostics[route] ??= [];
  diagnostics[route].push({
    lcpNode: a["lcp-phases-insight"].details?.items[1]?.selector ?? null,
    shiftSources: (a["cls-culprits-insight"].details?.items[0]?.items ?? []).filter(({node}) => node?.selector).map(({node, score, subItems}) => ({
      selector: node.selector,
      score: round(score, 5),
      possibleCauses: (subItems?.items ?? []).map(({extra, cause}) => ({selector: extra?.selector ?? null, cause})),
    })),
    blockers: (a["render-blocking-insight"].details?.items ?? []).map(({url, wastedMs}) => ({
      path: cleanRoute(url),
      estimatedMs: round(wastedMs),
    })),
    cssCoverage: (a["unused-css-rules"].details?.items ?? []).map(({url, totalBytes, wastedBytes}) => ({
      path: cleanRoute(url),
      totalBytes,
      unusedBytes: wastedBytes,
    })),
    waterfall: requests.filter(({url}) => url.startsWith("http://127.0.0.1:")).map(({url, resourceType, networkRequestTime, networkEndTime, transferSize, priority}) => ({
      path: cleanRoute(url),
      resourceType,
      startMs: round(networkRequestTime),
      endMs: round(networkEndTime),
      transferBytes: transferSize,
      priority,
    })),
  });
  environment ??= {
    lighthouse: r.lighthouseVersion,
    browser: r.environment.hostUserAgent.match(/(?:Headless)?Chrome\/([\d.]+)/)?.[1],
    profile: r.configSettings.formFactor,
    throttlingMethod: r.configSettings.throttlingMethod,
    throttling: r.configSettings.throttling,
    screen: r.configSettings.screenEmulation,
  };
}
function stats(values, decimals) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  const distances = values.map((value) => Math.abs(value - median)).sort((a, b) => a - b);
  const mad = distances.length % 2 ? distances[mid] : (distances[mid - 1] + distances[mid]) / 2;
  return {median: round(median, decimals), min: sorted[0], max: sorted.at(-1), mad: round(mad, decimals)};
}
const routes = {};
for (const [route, samples] of Object.entries(runs)) {
  const summary = Object.fromEntries([...Object.keys(metrics), "requests"].map((key) => [key, stats(samples.map((sample) => sample[key]), key === "cls" ? 5 : 1)]));
  const representative = samples.reduce((pick, sample, index) => Math.abs(sample.lcpMs - summary.lcpMs.median) < Math.abs(samples[pick].lcpMs - summary.lcpMs.median) ? index : pick, 0);
  routes[route] = {samples, summary, traceSample: representative + 1, trace: diagnostics[route][representative]};
}
fs.writeFileSync(output, JSON.stringify({environment, routes}, null, 2) + "\n");
