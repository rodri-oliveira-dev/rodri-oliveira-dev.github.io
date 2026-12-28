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
const challengeToken = "synthetic.turnstile.token";
const environment = {
  ENTRA_TENANT_ID: tenant, ENTRA_CLIENT_ID: client,
  ENTRA_CLIENT_SECRET: "synthetic-client-secret-only", ENTRA_SCOPE: `api://${tenant}/portfolio-web-push-manual-test-dev/.default`,
  FUNCTION_KEY_CONFIG: "config-" + "a".repeat(40),
  FUNCTION_KEY_REGISTER: "register-" + "b".repeat(40),
  FUNCTION_KEY_REVOKE: "revoke-" + "c".repeat(40),
  RATE_LIMIT_KEY_SECRET: "synthetic-rate-key-secret-" + "d".repeat(40),
  TURNSTILE_SECRET: "synthetic-turnstile-secret-only",
  TURNSTILE_HOSTNAME: "rodrioliveira.com",
};
const rateBindings = Object.fromEntries(["CONFIG_LIMIT", "REGISTER_LIMIT", "REVOKE_LIMIT"]
  .map((name, index) => [name, { namespace_id: String(900001 + index), simple: { limit: [60, 5, 8][index], period: 60 } }]));
const allowLimiter = { limit: async () => ({ success: true }) };
const directEnvironment = { ...environment, CONFIG_LIMIT: allowLimiter, REGISTER_LIMIT: allowLimiter, REVOKE_LIMIT: allowLimiter };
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
const registerRequest = (challenge = challengeToken) => ({ method: "POST", headers: {
  "Content-Type": "application/json", "X-Turnstile-Token": challenge,
}, body: JSON.stringify(registration) });

async function worker(run, intercept, overrides = {}, identityResponse, siteverifyResponse, limits = rateBindings) {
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
      env: { ...Object.fromEntries(Object.entries(bindings).map(([name, value]) => [name, { type: "text", value }])),
        ...Object.fromEntries(Object.entries(limits).map(([name, value]) => [name,
          { type: "rate-limit", namespace: value.namespace_id, simple: value.simple }])) },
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
      if (new URL(request.url).hostname === "challenges.cloudflare.com") {
        if (siteverifyResponse) return siteverifyResponse(request);
        assert.equal(request.method, "POST");
        assert.equal(request.url, "https://challenges.cloudflare.com/turnstile/v0/siteverify");
        const fields = new URLSearchParams(await request.text());
        assert.equal(fields.get("secret"), environment.TURNSTILE_SECRET);
        assert.equal(fields.get("response"), challengeToken);
        assert.equal(fields.get("remoteip"), null);
        return Response.json({ success: true, hostname: environment.TURNSTILE_HOSTNAME,
          action: "web_push_register", challenge_ts: new Date().toISOString() });
      }
      assert.equal(new URL(request.url).origin, upstream);
      if (expected?.method) assert.equal(request.method, expected.method);
      if (expected?.path) assert.equal(new URL(request.url).pathname, expected.path);
      const options = { method: request.method, headers: Object.fromEntries(request.headers), body: await request.text() };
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

test("analytics state denies by default and never sends requests upstream", async () => {
  const path = "/api/analytics/state";
  for (const mode of [undefined, "deny-v1", "allow-v1"]) {
    const env = { PORTFOLIO_ANALYTICS: mode };
    const response = await handler.fetch(new Request(site + path), env);
    const allowed = mode === "allow-v1";
    assert.equal(response.status, allowed ? 204 : 404);
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.equal(response.headers.get("x-portfolio-analytics-policy"), "v1");
    assert.equal(response.headers.get("x-portfolio-analytics"), allowed ? "portfolio-analytics-v1" : null);
    assert.equal(response.headers.get("x-portfolio-analytics-pwa"), null);
    assert.equal(await response.text(), "");
  }
  for (const [mode, pwa, expected] of [
    ["allow-v1", "allow-v1", "allow-v1"],
    ["allow-v1", "deny-v1", null],
    ["allow-v1", "unknown", null],
    ["deny-v1", "allow-v1", null],
    [undefined, "allow-v1", null],
  ]) {
    const response = await handler.fetch(new Request(site + path), {
      PORTFOLIO_ANALYTICS: mode, PORTFOLIO_ANALYTICS_PWA: pwa,
    });
    assert.equal(response.status, mode === "allow-v1" ? 204 : 404);
    assert.equal(response.headers.get("x-portfolio-analytics-pwa"), expected);
  }
  for (const [url, init] of [
    [site + path + "?fixture=1"], [site + path, { method: "POST" }],
    [site + path, { headers: { Cookie: "fixture=1" } }],
    [site + path, { headers: { Authorization: "Bearer fixture" } }],
    ["https://example.invalid" + path],
  ]) {
    const response = await handler.fetch(new Request(url, init), {
      PORTFOLIO_ANALYTICS: "allow-v1", PORTFOLIO_ANALYTICS_PWA: "allow-v1",
    });
    assert.equal(response.status, 404);
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.equal(response.headers.get("x-portfolio-analytics-policy"), "v1");
    assert.equal(response.headers.get("x-portfolio-analytics"), null);
    assert.equal(response.headers.get("x-portfolio-analytics-pwa"), null);
  }
});

test("configuration is validated, sanitized and never cached", async () => {
  await worker(async dispatch => {
    const response = await dispatch("/api/web-push/config", { headers: { Authorization: "Bearer client-secret", Cookie: "session=client" } });
    assert.equal(response.status, 200);
    assertSafe(response);
    assert.equal(response.headers.get("access-control-allow-origin"), null);
    assert.equal(response.headers.get("X-Web-Push-Authorial-Click"), "1");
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
      headers: { "Content-Type": "application/json", "Set-Cookie": "server=secret",
        "Cache-Control": "public, max-age=3600", "X-Web-Push-Authorial-Click": "1" },
    } };
  }));
});

test("registration preserves response capabilities and strips caller headers", async () => {
  const result = { subscriptionId: revoke.subscriptionId, cancellationCapability: revoke.capability,
    recoveryCapability: "C".repeat(43), expiresAtUtc: "2027-01-01T00:00:00Z" };
  await worker(async dispatch => {
    const response = await dispatch("/api/subscriptions", { method: "POST", headers: {
      "Content-Type": "application/json", Authorization: "Bearer caller", Cookie: "s=caller",
      "X-Forwarded-Host": "evil.example", "CF-Connecting-IP": "127.0.0.1", "X-Turnstile-Token": challengeToken,
    }, body: JSON.stringify(registration) });
    assert.equal(response.status, 201);
    assertSafe(response);
    assert.deepEqual(await response.json(), result);
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(options => {
    assert.deepEqual(JSON.parse(options.body), registration);
    for (const header of ["cookie", "x-forwarded-host", "cf-connecting-ip", "origin", "x-turnstile-token"])
      assert.equal(options.headers[header], undefined);
    assert.equal(options.headers.authorization, `Bearer ${token}`);
    assert.equal(options.headers["x-functions-key"], environment.FUNCTION_KEY_REGISTER);
    assert.equal(options.headers["content-type"], "application/json");
    return { statusCode: 201, data: JSON.stringify(result), responseOptions: { headers: { "Content-Type": "application/json" } } };
  }));
});

test("new consent pair is accepted while mixed migration versions are rejected", async () => {
  const current = { ...registration, consentVersion: "1.3.0", privacyNoticeVersion: "1.3.0", authorialClickVersion: 1 };
  await worker(async (dispatch, calls) => {
    const accepted = await dispatch("/api/subscriptions", { ...registerRequest(), body: JSON.stringify(current) });
    assert.equal(accepted.status, 202);
    const before = calls.length;
    const rejected = await dispatch("/api/subscriptions", { ...registerRequest(), body: JSON.stringify({ ...current, privacyNoticeVersion: "1.2.0" }) });
    assert.equal(rejected.status, 400);
    const unsupported = await dispatch("/api/subscriptions", { ...registerRequest(), body: JSON.stringify({ ...current, authorialClickVersion: 2 }) });
    assert.equal(unsupported.status, 400);
    assert.equal(calls.length, before, "invalid mixed pair cannot reach Azure or Siteverify");
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(options => {
    assert.equal(JSON.parse(options.body).authorialClickVersion, 1);
    return { statusCode: 202, data: "", responseOptions: { headers: { "Content-Type": "application/json" } } };
  }));
});

test("book preferences require the specific choice and use the existing authenticated subscription route", async () => {
  const bookConsent = { purposeId: "new-book-editions-pt-br", consentVersion: "1.0.0", privacyNoticeVersion: "1.4.0",
    internationalTransferConsentGranted: true, clickVersion: 1 };
  const choice = { ...revoke, action: "enableBook", bookConsent };
  const request = body => ({ method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  await worker(async (dispatch, calls) => {
    for (const bad of [{ ...choice, bookConsent: { ...bookConsent, clickVersion: 2 } },
      { ...choice, bookConsent: { ...bookConsent, internationalTransferConsentGranted: false } },
      { ...choice, bookConsent: undefined }, { ...choice, url: "https://example.test/" }]) {
      assert.equal((await dispatch("/api/subscriptions", request(bad))).status, 400);
    }
    assert.equal(calls.length, 0);
    const accepted = await dispatch("/api/subscriptions", request(choice));
    assert.equal(accepted.status, 200);
    assertSafe(accepted);
    assert.deepEqual(await accepted.json(), { articles: true, book: true });
    assert.ok(calls.every(call => !String(call).includes("turnstile")));
  }, pool => pool.intercept({ method: "PATCH", path: "/api/subscriptions" }).reply(options => {
    assert.equal(options.headers["x-functions-key"], environment.FUNCTION_KEY_REGISTER);
    assert.deepEqual(JSON.parse(options.body), choice);
    return { statusCode: 200, data: JSON.stringify({ articles: true, book: true }),
      responseOptions: { headers: { "Content-Type": "application/json" } } };
  }));
});

test("the direct gateway applies the book contract and never forwards unrecognized capability versions", async () => {
  const originalFetch = globalThis.fetch;
  const current = { articles: true, book: true };
  const bookConsent = { purposeId: "new-book-editions-pt-br", consentVersion: "1.0.0", privacyNoticeVersion: "1.4.0",
    internationalTransferConsentGranted: true, clickVersion: 1 };
  globalThis.fetch = async (url, options) => {
    const address = new URL(url);
    if (address.hostname === "login.microsoftonline.com")
      return Response.json({ token_type: "Bearer", access_token: token, expires_in: 3600 });
    assert.equal(address.origin, upstream);
    if (options.method === "PATCH") return Response.json(current);
    return Response.json({ enabled: true, vapidPublicKey: "B".repeat(87) }, {
      headers: { "X-Web-Push-Book-Preferences": "1", "X-Web-Push-Book-Click": "9" },
    });
  };
  const request = async (payload) => handler.fetch(new Request(site + "/api/subscriptions", {
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...revoke, ...payload }),
  }), directEnvironment);
  try {
    const config = await handler.fetch(new Request(site + "/api/web-push/config"), directEnvironment);
    assert.equal(config.headers.get("X-Web-Push-Book-Preferences"), "1");
    assert.equal(config.headers.get("X-Web-Push-Book-Click"), null);
    for (const payload of [{ action: "read" }, { action: "disableBook" }, { action: "disableArticles" },
      { action: "enableBook", bookConsent }, { action: "enableArticles", articleConsentVersion: "1.3.0" }]) {
      const response = await request(payload);
      assert.equal(response.status, 200);
      assert.deepEqual(await response.json(), current);
    }
    assert.equal((await request({ action: "enableBook", bookConsent: { ...bookConsent, clickVersion: 2 } })).status, 400);
    assert.equal((await request({ action: "enableArticles", articleConsentVersion: "1.2.0" })).status, 400);
  } finally { globalThis.fetch = originalFetch; }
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
    const response = await dispatch("/api/subscriptions", { method: "POST", headers: { "Content-Type": "application/json", "X-Turnstile-Token": challengeToken }, body: JSON.stringify(registration) });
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
    const response = await handler.fetch(new Request(site + "/api/web-push/config"), directEnvironment);
    assert.equal(response.status, 503); assertSafe(response);
    assert.deepEqual(await response.json(), { code: "temporarily_unavailable" });
    assert.ok(performance.now() - started < 6500);
  } finally { globalThis.fetch = originalFetch; }
});

test("preflight is exact and never forwarded", async () => {
  const ok = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
      Origin: site, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
    } }), directEnvironment);
  assert.equal(ok.status, 204); assertSafe(ok);
  assert.equal(ok.headers.get("access-control-allow-methods"), "POST, PATCH, DELETE");
  const challengePreflight = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
    Origin: site, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type, x-turnstile-token",
  } }), directEnvironment);
  assert.equal(challengePreflight.status, 204);
  assert.equal(challengePreflight.headers.get("access-control-allow-headers"), "Content-Type, X-Turnstile-Token");
  const revokePreflight = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
    Origin: site, "Access-Control-Request-Method": "DELETE", "Access-Control-Request-Headers": "x-turnstile-token",
  } }), directEnvironment);
  assert.equal(revokePreflight.status, 403);
  const bad = await handler.fetch(new Request(site + "/api/subscriptions", { method: "OPTIONS", headers: {
      Origin: site, "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "authorization",
    } }), directEnvironment);
  assert.equal(bad.status, 403); assertSafe(bad);
  const evil = await handler.fetch(new Request(site + "/api/web-push/config", { headers: { Origin: "https://evil.example" } }), directEnvironment);
  assert.equal(evil.status, 403); assertSafe(evil);
  assert.equal(evil.headers.get("access-control-allow-origin"), null);
  const spoofedHost = await handler.fetch(new Request("https://evil.example/api/web-push/config", { headers: { Host: "rodrioliveira.com" } }), directEnvironment);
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

test("per-operation rate limits reject before Siteverify, Entra and Azure", async () => {
  const limits = Object.fromEntries(Object.entries(rateBindings).map(([name, value]) => [name,
    { ...value, namespace_id: String(Number(value.namespace_id) + 100), simple: { limit: name === "REGISTER_LIMIT" ? 1 : 2, period: 60 } }]));
  await worker(async (dispatch, calls) => {
    assert.equal((await dispatch("/api/web-push/config")).status, 200);
    assert.equal((await dispatch("/api/web-push/config")).status, 200);
    const readDenied = await dispatch("/api/web-push/config");
    assert.equal(readDenied.status, 429); assertSafe(readDenied);
    assert.equal(readDenied.headers.get("retry-after"), "60");

    assert.equal((await dispatch("/api/subscriptions", registerRequest("synthetic.challenge.one"))).status, 202);
    const registerDenied = await dispatch("/api/subscriptions", registerRequest("synthetic.challenge.two"));
    assert.equal(registerDenied.status, 429); assertSafe(registerDenied);

    for (let index = 0; index < 2; index++)
      assert.equal((await dispatch("/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) })).status, 202);
    const revokeDenied = await dispatch("/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) });
    assert.equal(revokeDenied.status, 429); assertSafe(revokeDenied);
    assert.equal(calls.filter(call => new URL(call.url).hostname === "challenges.cloudflare.com").length, 1);
    assert.equal(calls.filter(call => new URL(call.url).origin === upstream).length, 5);
  }, pool => pool.intercept({}).reply(options => {
    if (options.method === "GET")
      return { statusCode: 200, data: JSON.stringify({ enabled: false }), responseOptions: { headers: { "Content-Type": "application/json" } } };
    return { statusCode: 202, data: "" };
  }), {}, undefined, async request => {
    const fields = new URLSearchParams(await request.text());
    return Response.json({ success: true, hostname: environment.TURNSTILE_HOSTNAME,
      action: "web_push_register", challenge_ts: new Date().toISOString(), token: fields.get("response") });
  }, limits);
});

test("parallel requests denied by a limiter never reach Azure", async () => {
  let count = 0;
  let azureCalls = 0;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async url => {
    if (new URL(url).hostname === "login.microsoftonline.com")
      return Response.json({ token_type: "Bearer", access_token: token, expires_in: 3600 });
    azureCalls++;
    return Response.json({ enabled: false });
  };
  try {
    const env = { ...directEnvironment, CONFIG_LIMIT: { limit: async () => ({ success: ++count <= 5 }) } };
    const responses = await Promise.all(Array.from({ length: 10 }, () =>
      handler.fetch(new Request(site + "/api/web-push/config"), env)));
    assert.equal(responses.filter(response => response.status === 200).length, 5);
    assert.equal(responses.filter(response => response.status === 429).length, 5);
    assert.equal(azureCalls, 5);
  } finally { globalThis.fetch = originalFetch; }
});

test("missing, oversized and replayed challenge tokens never reach Azure", async () => {
  await worker(async (dispatch, calls) => {
    assert.equal((await dispatch("/api/subscriptions", registerRequest(""))).status, 403);
    assert.equal((await dispatch("/api/subscriptions", registerRequest("x".repeat(2049)))).status, 403);
    assert.equal((await dispatch("/api/subscriptions", { method: "POST", headers: {
      "Content-Type": "application/json", "CF-Turnstile-Response": challengeToken,
      Authorization: "Bearer forged", "X-Functions-Key": environment.FUNCTION_KEY_REGISTER,
    }, body: JSON.stringify(registration) })).status, 403);
    assert.equal(calls.length, 0);
    assert.equal((await dispatch("/api/subscriptions", registerRequest())).status, 202);
    assert.equal((await dispatch("/api/subscriptions", registerRequest())).status, 403);
    assert.equal(calls.filter(call => new URL(call.url).hostname === "challenges.cloudflare.com").length, 1);
    assert.equal(calls.filter(call => new URL(call.url).origin === upstream).length, 1);
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(202, ""));
});

test("parallel redemption of one token authorizes at most one registration in an isolate", async () => {
  await worker(async (dispatch, calls) => {
    const responses = await Promise.all([dispatch("/api/subscriptions", registerRequest()),
      dispatch("/api/subscriptions", registerRequest())]);
    assert.deepEqual(responses.map(response => response.status).sort(), [202, 403]);
    assert.equal(calls.filter(call => new URL(call.url).hostname === "challenges.cloudflare.com").length, 1);
    assert.equal(calls.filter(call => new URL(call.url).origin === upstream).length, 1);
  }, pool => pool.intercept({ method: "POST", path: "/api/subscriptions" }).reply(202, ""), {}, undefined,
  async () => { await new Promise(resolve => setTimeout(resolve, 50));
    return Response.json({ success: true, hostname: environment.TURNSTILE_HOSTNAME,
      action: "web_push_register", challenge_ts: new Date().toISOString() }); });
});

test("Siteverify rejects invalid, expired, wrong-host and wrong-action responses before Azure", async () => {
  const valid = { success: true, hostname: environment.TURNSTILE_HOSTNAME,
    action: "web_push_register", challenge_ts: new Date().toISOString() };
  for (const result of [
    { success: false, "error-codes": ["timeout-or-duplicate"] },
    { ...valid, hostname: "attacker.example" },
    { ...valid, action: "login" },
    { ...valid, challenge_ts: new Date(Date.now() - 301_000).toISOString() },
    { ...valid, challenge_ts: "bad-time" },
  ]) {
    await worker(async (dispatch, calls) => {
      const response = await dispatch("/api/subscriptions", registerRequest());
      assert.equal(response.status, 403); assertSafe(response);
      assert.equal(calls.filter(call => new URL(call.url).origin === upstream).length, 0);
      assert.equal(calls.filter(call => new URL(call.url).hostname === "login.microsoftonline.com").length, 0);
    }, undefined, {}, undefined, () => Response.json(result));
  }
});

test("Siteverify errors and malformed responses fail closed without leaking details", async () => {
  for (const responseFactory of [
    () => new Response("secret", { status: 503 }),
    () => new Response("redirect", { status: 302, headers: { Location: "https://evil.example" } }),
    () => new Response("{}", { status: 200, headers: { "Content-Type": "text/plain" } }),
    () => Response.json({ success: "true", hostname: environment.TURNSTILE_HOSTNAME }),
    () => Response.json({ success: false, "error-codes": ["internal-error"] }),
    () => Response.json({ success: false, "error-codes": ["invalid-input-secret"] }),
  ]) {
    await worker(async (dispatch, calls) => {
      const response = await dispatch("/api/subscriptions", registerRequest());
      assert.equal(response.status, 503); assertSafe(response);
      assert.deepEqual(await response.json(), { code: "temporarily_unavailable" });
      assert.equal(calls.filter(call => new URL(call.url).origin === upstream).length, 0);
    }, undefined, {}, undefined, responseFactory);
  }
});

test("Siteverify timeout fails closed before Entra and Azure", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = (url, options) => {
    calls.push(url);
    assert.equal(url, "https://challenges.cloudflare.com/turnstile/v0/siteverify");
    return new Promise((_resolve, reject) => options.signal.addEventListener("abort", () => reject(new Error("private timeout")), { once: true }));
  };
  try {
    const response = await handler.fetch(new Request(site + "/api/subscriptions", registerRequest("synthetic.timeout.challenge")), directEnvironment);
    assert.equal(response.status, 503); assertSafe(response);
    assert.equal(calls.length, 1);
  } finally { globalThis.fetch = originalFetch; }
});

test("revocation remains available without a Turnstile secret or challenge", async () => {
  await worker(async (dispatch, calls) => {
    const response = await dispatch("/api/subscriptions", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) });
    assert.equal(response.status, 202); assertSafe(response);
    assert.equal(calls.filter(call => new URL(call.url).hostname === "challenges.cloudflare.com").length, 0);
  }, pool => pool.intercept({ method: "DELETE", path: "/api/subscriptions" }).reply(202, ""),
  { TURNSTILE_SECRET: "disabled", TURNSTILE_HOSTNAME: "disabled" });
});

test("a missing or failing limiter fails closed before any external request", async () => {
  for (const method of ["GET", "POST", "DELETE"]) {
    const init = method === "GET" ? {} : method === "POST" ? registerRequest() :
      { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(revoke) };
    const name = method === "GET" ? "CONFIG_LIMIT" : method === "POST" ? "REGISTER_LIMIT" : "REVOKE_LIMIT";
    const originalFetch = globalThis.fetch;
    let calls = 0;
    globalThis.fetch = () => { calls++; throw new Error("unexpected external call"); };
    try {
      const response = await handler.fetch(new Request(site + (method === "GET" ? "/api/web-push/config" : "/api/subscriptions"), init),
        { ...directEnvironment, [name]: { limit: async () => { throw new Error("private limiter failure"); } } });
      assert.equal(response.status, 503); assertSafe(response);
      assert.equal(calls, 0);
    } finally { globalThis.fetch = originalFetch; }
  }
});

test("only trusted Cloudflare IP affects a pseudonymous limiter key; no sensitive logs", async () => {
  const keys = [];
  const logs = [];
  const original = [console.log, console.warn, console.error];
  const originalFetch = globalThis.fetch;
  console.log = console.warn = console.error = (...args) => logs.push(args);
  globalThis.fetch = async url => new URL(url).hostname === "login.microsoftonline.com" ?
    Response.json({ token_type: "Bearer", access_token: token, expires_in: 3600 }) :
    new URL(url).hostname === "challenges.cloudflare.com" ?
      Response.json({ success: false, "error-codes": ["invalid-input-response"] }) : Response.json({ enabled: false });
  try {
    for (const [ip, forwarded] of [["203.0.113.10", "1.1.1.1"], ["203.0.113.10", "2.2.2.2"], ["203.0.113.11", "1.1.1.1"]]) {
      const response = await handler.fetch(new Request(site + "/api/web-push/config", { headers: {
        "CF-Connecting-IP": ip, "X-Forwarded-For": forwarded,
      } }), { ...directEnvironment, CONFIG_LIMIT: { limit: async ({ key }) => { keys.push(key); return { success: true }; } } });
      assert.equal(response.status, 200);
    }
    assert.equal(keys[0], keys[1]); assert.notEqual(keys[1], keys[2]);
    assert.ok(keys.every(key => /^[a-f0-9]{64}$/.test(key) && !key.includes("203.0.113")));
    const denied = await handler.fetch(new Request(site + "/api/subscriptions", registerRequest("synthetic.sensitive.token")), directEnvironment);
    assert.equal(denied.status, 403);
    assert.equal((await denied.text()).includes("synthetic.sensitive.token"), false);
    assert.equal(logs.length, 4);
    for (const entry of logs) {
      assert.equal(entry.length, 1);
      const event = JSON.parse(entry[0]);
      assert.deepEqual(Object.keys(event), ["event", "route", "method", "status", "decision", "latencyMs", "correlationId"]);
      assert.equal(event.event, "edge_api_decision");
      assert.match(event.correlationId, /^[0-9a-f-]{36}$/);
      assert.ok(Number.isInteger(event.latencyMs) && event.latencyMs >= 0);
    }
    assert.equal(logs[3][0].includes("synthetic.sensitive.token"), false);
    assert.equal(JSON.stringify(logs).includes("203.0.113"), false);
    assert.equal(JSON.stringify(logs).includes("1.1.1.1"), false);
    assert.equal(JSON.stringify(logs).includes(directEnvironment.ENTRA_CLIENT_SECRET), false);
    assert.equal(JSON.stringify(logs).includes(directEnvironment.FUNCTION_KEY_CONFIG), false);
  } finally {
    [console.log, console.warn, console.error] = original;
    globalThis.fetch = originalFetch;
  }
});
