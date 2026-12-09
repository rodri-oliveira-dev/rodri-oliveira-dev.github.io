import assert from "node:assert/strict";
import { createECDH, randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import miniflare from "miniflare";
import handler from "../src/index.ts";
const { Miniflare } = miniflare;

const site = "https://rodrioliveira.com";
const upstream = "https://func-portpush-dev-1350159615.azurewebsites.net";
const tenant = "00000000-0000-0000-0000-000000000001";
const client = "00000000-0000-0000-0000-000000000002";
const token = "synthetic.jwt.access-token." + "a".repeat(48);
const environment = {
  ENTRA_TENANT_ID: tenant, ENTRA_CLIENT_ID: client,
  ENTRA_CLIENT_SECRET: "synthetic-client-secret-only", ENTRA_SCOPE: `api://${tenant}/portfolio-web-push-manual-test-dev/.default`,
  FUNCTION_KEY_CONFIG: "config-" + "a".repeat(40),
  FUNCTION_KEY_REGISTER: "register-" + "b".repeat(40),
  FUNCTION_KEY_REVOKE: "revoke-" + "c".repeat(40),
};
const script = readFileSync(new URL("../dist/index.js", import.meta.url), "utf8");
const publicKey = createECDH("prime256v1").generateKeys().toString("base64url");
const auth = randomBytes(16).toString("base64url");
const registration = {
  endpoint: "https://fcm.googleapis.com/fcm/send/test",
  keys: { p256Dh: publicKey, auth },
  locale: "pt-BR", purposeId: "new-articles-pt-br", consentVersion: "1.2.0",
  privacyNoticeVersion: "1.2.0", consentGranted: true,
  consentMethod: "explicit-button", internationalTransferConsentGranted: true,
};
const revoke = { subscriptionId: `sub_${"A".repeat(43)}`, capability: "B".repeat(43) };

async function worker(run, intercept, overrides = {}, identityResponse) {
  const bindings = { ...environment, ...overrides };
  const calls = [];
  let expected;
  let reply;
  const pool = {
    intercept(specification) {
      expected = specification;
      return { reply(...args) { reply = args; } };
    },
  };
  if (intercept) intercept(pool);
  const mf = new Miniflare({ workers: [{
    config: { name: "gateway-test", compatibilityDate: "2026-12-09",
      env: Object.fromEntries(Object.entries(bindings).map(([name, value]) => [name, { type: "text", value }])),
      manifest: { mainModule: "index.js", modulesRoot: fileURLToPath(new URL("../dist/", import.meta.url)),
        modules: { "index.js": { type: "esm", contents: script } } },
    },
    dev: { outboundService: { type: "fetcher", handler: async request => {
      calls.push(request);
      if (new URL(request.url).hostname === "login.microsoftonline.com") {
        if (identityResponse) return identityResponse(request);
        assert.equal(request.method, "POST");
        assert.equal(new URL(request.url).pathname, `/${tenant}/oauth2/v2.0/token`);
        const fields = new URLSearchParams(await request.text());
        assert.equal(fields.get("client_id"), client);
        assert.equal(fields.get("client_secret"), environment.ENTRA_CLIENT_SECRET);
        assert.equal(fields.get("scope"), environment.ENTRA_SCOPE);
        assert.equal(fields.get("grant_type"), "client_credentials");
        return Response.json({ token_type: "Bearer", access_token: token, expires_in: 3600 });
      }
      assert.equal(new URL(request.url).origin, upstream);
      assert.equal(request.method, expected?.method);
      assert.equal(new URL(request.url).pathname, expected?.path);
      const options = { headers: Object.fromEntries(request.headers), body: await request.text() };
      const raw = typeof reply?.[0] === "function" ? await reply[0](options) :
        { statusCode: reply?.[0], data: reply?.[1], responseOptions: reply?.[2] };
      return new Response(raw.data, { status: raw.statusCode, headers: raw.responseOptions?.headers });
    } } },
  }] });
  try {
    const fetcher = await mf.getWorker("gateway-test");
    await run((path, init = {}) => fetcher.fetch(new Request(site + path, init)), calls);
  }
  finally { await mf.dispose(); }
}

function assertSafe(response) {
  assert.equal(response.headers.get("cache-control"), "no-store");
  assert.equal(response.headers.get("x-content-type-options"), "nosniff");
  assert.equal(response.headers.get("referrer-policy"), "no-referrer");
  assert.match(response.headers.get("x-correlation-id"), /^[0-9a-f-]{36}$/);
  assert.equal(response.headers.get("set-cookie"), null);
  assert.equal(response.headers.get("location"), null);
}

test("configuration is validated, sanitized and never cached", async () => {
  await worker(async dispatch => {
    const response = await dispatch("/api/web-push/config", { headers: { Authorization: "Bearer client-secret", Cookie: "session=client" } });
    assert.equal(response.status, 200);
    assertSafe(response);
    assert.equal(response.headers.get("access-control-allow-origin"), null);
    assert.deepEqual(await response.json(), { enabled: true, vapidPublicKey: publicKey });
  }, pool => pool.intercept({ method: "GET", path: "/api/web-push/config" }).reply(options => {
    assert.equal(options.headers.authorization, `Bearer ${token}`);
    assert.equal(options.headers["x-functions-key"], environment.FUNCTION_KEY_CONFIG);
    assert.equal(options.headers.cookie, undefined);
    assert.equal(options.headers.host, new URL(upstream).host);
    assert.equal(options.headers["cf-connecting-ip"], undefined);
    assert.equal(options.headers["x-forwarded-host"], undefined);
    assert.equal(options.headers.origin, undefined);
    assert.match(options.headers["x-correlation-id"], /^[0-9a-f-]{36}$/);
    return { statusCode: 200, data: JSON.stringify({ enabled: true, vapidPublicKey: publicKey }), responseOptions: {
      headers: { "Content-Type": "application/json", "Set-Cookie": "server=secret", "Cache-Control": "public, max-age=3600" },
    } };
  }));
});

test("registration preserves response capabilities and strips caller headers", async () => {
  const result = { subscriptionId: revoke.subscriptionId, cancellationCapability: revoke.capability,
    recoveryCapability: "C".repeat(43), expiresAtUtc: "2027-01-01T00:00:00Z" };
  await worker(async dispatch => {
    const response = await dispatch("/api/subscriptions", { method: "POST", headers: {
      "Content-Type": "application/json", Authorization: "Bearer caller", Cookie: "s=caller",
      "X-Forwarded-Host": "evil.example", "CF-Connecting-IP": "127.0.0.1",
    }, body: JSON.stringify(registration) });
    assert.equal(response.status, 201);
    assertSafe(response);
    assert.deepEqual(await response.json(), result);
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(options => {
    assert.deepEqual(JSON.parse(options.body), registration);
    for (const header of ["cookie", "x-forwarded-host", "cf-connecting-ip", "origin"])
      assert.equal(options.headers[header], undefined);
    assert.equal(options.headers.authorization, `Bearer ${token}`);
    assert.equal(options.headers["x-functions-key"], environment.FUNCTION_KEY_REGISTER);
    assert.equal(options.headers["content-type"], "application/json");
    return { statusCode: 201, data: JSON.stringify(result), responseOptions: { headers: { "Content-Type": "application/json" } } };
  }));
});

test("revocation is idempotent and strips upstream response metadata", async () => {
  await worker(async dispatch => {
    const response = await dispatch("/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) });
    assert.equal(response.status, 202);
    assertSafe(response);
    assert.equal(await response.text(), "");
  }, pool => pool.intercept({ method: "DELETE", path: "/api/subscriptions" }).reply(options => {
    assert.equal(options.headers["x-functions-key"], environment.FUNCTION_KEY_REVOKE);
    return { statusCode: 202, data: "", responseOptions: {
    headers: { "Set-Cookie": "hidden=1", Location: "https://private.example" },
    } };
  }));
});

test("missing bindings and per-operation keys fail closed before any network call", async () => {
  for (const [path, init, missing] of [
    ["/api/web-push/config", {}, "FUNCTION_KEY_CONFIG"],
    ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(registration) }, "FUNCTION_KEY_REGISTER"],
    ["/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) }, "FUNCTION_KEY_REVOKE"],
  ]) {
    await worker(async (dispatch, calls) => {
      const response = await dispatch(path, init);
      assert.equal(response.status, 503); assertSafe(response);
      assert.deepEqual(await response.json(), { code: "temporarily_unavailable" });
      assert.equal(calls.length, 0);
    }, undefined, { [missing]: "disabled" });
  }
  await worker(async (dispatch, calls) => {
    assert.equal((await dispatch("/api/web-push/config")).status, 503);
    assert.equal(calls.length, 0);
  }, undefined, { ENTRA_CLIENT_SECRET: "disabled" });
});

test("failed or malformed Entra responses never reach Azure", async () => {
  for (const identityResponse of [
    () => new Response("denied", { status: 401 }),
    () => Response.json({ token_type: "Bearer", access_token: "short", expires_in: 3600 }),
    () => new Response("redirect", { status: 302, headers: { Location: "https://evil.example" } }),
    () => new Response("{}", { status: 200, headers: { "Content-Type": "text/plain" } }),
  ]) {
    await worker(async (dispatch, calls) => {
      const response = await dispatch("/api/web-push/config");
      assert.equal(response.status, 503); assertSafe(response);
      assert.equal(calls.length, 1);
      assert.equal(new URL(calls[0].url).hostname, "login.microsoftonline.com");
    }, undefined, {}, identityResponse);
  }
});

test("an Azure authentication rejection is sanitized", async () => {
  await worker(async dispatch => {
    const response = await dispatch("/api/web-push/config");
    assert.equal(response.status, 503); assertSafe(response);
    assert.deepEqual(await response.json(), { code: "temporarily_unavailable" });
  }, pool => pool.intercept({ method: "GET", path: "/api/web-push/config" }).reply(401, "secret authentication detail"));
});

test("duplicate registration does not return capabilities", async () => {
  await worker(async dispatch => {
    const response = await dispatch("/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(registration) });
    assert.equal(response.status, 202); assertSafe(response);
    assert.equal(await response.text(), "");
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(202, "hidden capability"));
});

test("negative routes, methods, hosts, queries and payloads never reach upstream", async () => {
  await worker(async (dispatch, calls) => {
    const bad = [
      ["/api/health", {}, 404], ["/api/web-push/test", {}, 404],
      ["/api/subscriptions/extra", { method: "POST" }, 404],
      ["/api/%73ubscriptions", { method: "POST" }, 400],
      ["/api/..%2fsubscriptions", { method: "POST" }, 400],
      ["/api/%2e%2e%2fsubscriptions", { method: "POST" }, 400],
      ["/api/subscriptions?url=https://evil.example", { method: "POST" }, 400],
      ["/api/web-push/config?", {}, 400],
      ["/api/subscriptions", { method: "PUT" }, 405],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "text/plain" }, body: "{}" }, 415],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{" }, 400],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...registration, extra: 1 }) }, 400],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...registration, endpoint: "http://127.0.0.1/private" }) }, 400],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...registration, endpoint: "https://fcm.googleapis.com.evil.example/send" }) }, 400],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json", "Content-Encoding": "gzip" }, body: JSON.stringify(registration) }, 415],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...registration, consentGranted: false }) }, 400],
      ["/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json" }, body: "x".repeat(8193) }, 413],
      ["/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: "x".repeat(513) }, 413],
    ];
    for (const [path, init, status] of bad) {
      const response = await dispatch(path, init);
      assert.equal(response.status, status, path);
      assertSafe(response);
    }
    assert.equal(calls.length, 0);
  });
});

test("upstream timeout returns a stable, uncached error", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (url, options) => new URL(url).hostname === "login.microsoftonline.com" ?
    Promise.resolve(Response.json({ token_type: "Bearer", access_token: token, expires_in: 3600 })) : new Promise((_resolve, reject) => {
    options.signal.addEventListener("abort", () => reject(new Error("private timeout detail")), { once: true });
  });
  try {
    const started = performance.now();
    const response = await handler.fetch(new Request(site + "/api/web-push/config"), environment);
    assert.equal(response.status, 503); assertSafe(response);
    assert.deepEqual(await response.json(), { code: "temporarily_unavailable" });
    assert.ok(performance.now() - started < 6500);
  } finally { globalThis.fetch = originalFetch; }
});

test("preflight is exact and never forwarded", async () => {
  const ok = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
      Origin: site, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
    } }), environment);
  assert.equal(ok.status, 204); assertSafe(ok);
  assert.equal(ok.headers.get("access-control-allow-methods"), "POST, DELETE");
  const bad = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
      Origin: site, "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "authorization",
    } }), environment);
  assert.equal(bad.status, 403); assertSafe(bad);
  const evil = await handler.fetch(new Request(site + "/api/web-push/config", { headers: { Origin: "https://evil.example" } }), environment);
  assert.equal(evil.status, 403); assertSafe(evil);
  assert.equal(evil.headers.get("access-control-allow-origin"), null);
  const spoofedHost = await handler.fetch(new Request("https://evil.example/api/web-push/config", { headers: { Host: "rodrioliveira.com" } }), environment);
  assert.equal(spoofedHost.status, 403); assertSafe(spoofedHost);
});

test("redirects, invalid upstream schema and errors never reveal upstream data", async () => {
  for (const [status, data, headers, expected] of [
    [302, "redirect", { Location: "https://internal.example/secret" }, 503],
    [200, JSON.stringify({ enabled: true, vapidPublicKey: publicKey, secret: "hidden" }), { "Content-Type": "application/json" }, 503],
    [200, "x".repeat(4097), { "Content-Type": "application/json" }, 503],
    [500, "database secret", { "Content-Type": "text/plain" }, 503],
    [429, "rate secret", { "Retry-After": "60", "Content-Type": "text/plain" }, 429],
  ]) {
    await worker(async dispatch => {
      const response = await dispatch("/api/web-push/config");
      assert.equal(response.status, expected); assertSafe(response);
      assert.equal((await response.text()).includes("secret"), false);
      if (expected === 429) assert.equal(response.headers.get("retry-after"), "60");
    }, pool => pool.intercept({ method: "GET", path: "/api/web-push/config" }).reply(status, data, { headers }));
  }
});
