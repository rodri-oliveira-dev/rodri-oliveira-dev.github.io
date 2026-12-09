import assert from "node:assert/strict";
import handler from "../src/index.ts";

const origin = "https://rodrioliveira.com";
const upstream = "https://func-portpush-dev-1350159615.azurewebsites.net";
const originalFetch = globalThis.fetch;
const sample = { enabled: false };
const environment = {
  ENTRA_TENANT_ID: "00000000-0000-0000-0000-000000000001",
  ENTRA_CLIENT_ID: "00000000-0000-0000-0000-000000000002",
  ENTRA_CLIENT_SECRET: "synthetic-client-secret-only",
  ENTRA_SCOPE: "api://00000000-0000-0000-0000-000000000001/portfolio-web-push-manual-test-dev/.default",
  FUNCTION_KEY_CONFIG: "config-" + "a".repeat(40),
  FUNCTION_KEY_REGISTER: "register-" + "b".repeat(40),
  FUNCTION_KEY_REVOKE: "revoke-" + "c".repeat(40),
  RATE_LIMIT_KEY_SECRET: "synthetic-rate-key-secret-" + "d".repeat(40),
  TURNSTILE_SECRET: "synthetic-turnstile-secret-only",
  TURNSTILE_HOSTNAME: "rodrioliveira.com",
  CONFIG_LIMIT: { limit: async () => ({ success: true }) },
  REGISTER_LIMIT: { limit: async () => ({ success: true }) },
  REVOKE_LIMIT: { limit: async () => ({ success: true }) },
};
globalThis.fetch = async (url, options) => {
  if (new URL(url).hostname === "login.microsoftonline.com")
    return Response.json({ token_type: "Bearer", access_token: "synthetic.jwt.access-token." + "a".repeat(48), expires_in: 3600 });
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
  await measure("gateway configuration with mocked origin", () => handler.fetch(new Request(origin + "/api/web-push/config"), environment));
  await measure("gateway denied route", () => handler.fetch(new Request(origin + "/api/health"), environment));
  console.log("Node local only; no Azure, Cloudflare network or production latency measured.");
} finally { globalThis.fetch = originalFetch; }
