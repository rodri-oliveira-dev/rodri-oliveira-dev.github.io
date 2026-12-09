import assert from "node:assert/strict";
import handler from "../src/index.ts";

const origin = "https://rodrioliveira.com";
const upstream = "https://func-portpush-dev-1350159615.azurewebsites.net";
const originalFetch = globalThis.fetch;
const sample = { enabled: false };
globalThis.fetch = async (url, options) => {
  assert.equal(url, upstream + "/api/web-push/config");
  assert.equal(options.method, "GET");
  return Response.json(sample);
};

async function measure(label, operation) {
  for (let index = 0; index < 30; index++) await operation();
  const values = [];
  for (let index = 0; index < 200; index++) {
    const started = performance.now();
    const response = await operation();
    await response.text();
    values.push(performance.now() - started);
  }
  values.sort((left, right) => left - right);
  const percentile = fraction => values[Math.ceil(values.length * fraction) - 1].toFixed(3);
  console.log(`${label}: n=200, p50=${percentile(0.5)} ms, p95=${percentile(0.95)} ms`);
}

try {
  await measure("synthetic response reference", () => Response.json(sample));
  await measure("gateway configuration with mocked origin", () => handler.fetch(new Request(origin + "/api/web-push/config")));
  await measure("gateway denied route", () => handler.fetch(new Request(origin + "/api/health")));
  console.log("Node local only; no Azure, Cloudflare network or production latency measured.");
} finally { globalThis.fetch = originalFetch; }
