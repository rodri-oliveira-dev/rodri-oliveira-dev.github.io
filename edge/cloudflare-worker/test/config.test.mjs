import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import handler from "../src/index.ts";

const config = JSON.parse(readFileSync(new URL("../wrangler.jsonc", import.meta.url), "utf8"));
const turnstile = JSON.parse(readFileSync(new URL("../turnstile-policy.json", import.meta.url), "utf8"));
const environments = ["dev", "staging", "production"];

test("Wrangler never owns routes or exposes preview endpoints", () => {
  assert.equal(config.workers_dev, false);
  assert.equal(config.preview_urls, false);
  assert.equal(config.observability.enabled, false);
  assert.equal(config.observability.logs.invocation_logs, false);
  assert.equal(config.route, undefined);
  assert.equal(config.routes, undefined);
  for (const environment of environments) {
    const value = config.env[environment];
    assert.equal(value.workers_dev, false);
    assert.equal(value.preview_urls, false);
    assert.equal(value.observability.enabled, true);
    assert.equal(value.observability.head_sampling_rate, 0.1);
    assert.equal(value.observability.logs.invocation_logs, false);
    assert.equal(value.route, undefined);
    assert.equal(value.routes, undefined);
    assert.equal(value.name, `portfolio-web-push-gateway-${environment}`);
  }
});

test("rate limit namespaces are isolated and free of extra products", () => {
  const ids = new Set();
  for (const environment of environments) {
    const bindings = config.env[environment].ratelimits;
    assert.deepEqual(bindings.map(({ name }) => name), ["CONFIG_LIMIT", "REGISTER_LIMIT", "REVOKE_LIMIT"]);
    assert.deepEqual(bindings.map(({ simple }) => simple), [
      { limit: 60, period: 60 }, { limit: 5, period: 60 }, { limit: 8, period: 60 },
    ]);
    for (const binding of bindings) {
      assert.match(binding.namespace_id, /^[1-9][0-9]*$/);
      assert.equal(ids.has(binding.namespace_id), false);
      ids.add(binding.namespace_id);
    }
    for (const product of ["kv_namespaces", "d1_databases", "r2_buckets", "durable_objects", "queues", "analytics_engine_datasets"]) {
      assert.equal(config.env[environment][product], undefined);
    }
  }
});

test("gateway denies unlisted paths without upstream requests", async () => {
  const response = await handler.fetch(new Request("https://rodrioliveira.com/api/health"));
  assert.equal(response.status, 404);
  assert.equal(response.headers.get("cache-control"), "no-store");
  assert.deepEqual(await response.json(), { code: "invalid_request" });
});

test("Turnstile policy is managed, restricted and contains no credentials", () => {
  assert.equal(turnstile.owner, "cloudflare-dashboard-bootstrap");
  assert.equal(turnstile.mode, "managed");
  assert.equal(turnstile.preClearance, false);
  assert.equal(turnstile.anyHostname, false);
  assert.deepEqual(turnstile.environments.production.hostnames, ["rodrioliveira.com"]);
  assert.deepEqual(turnstile.environments.dev.hostnames, []);
  assert.deepEqual(turnstile.environments.staging.hostnames, []);
  assert.equal(JSON.stringify(turnstile).match(/secret|sitekey|token/i), null);
});
