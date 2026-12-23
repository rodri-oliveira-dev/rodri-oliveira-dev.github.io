"use strict";

const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { createServer } = require("node:http");
const path = require("node:path");
const { test } = require("node:test");
const playwright = require("playwright");

const engine = process.env.PWA_BROWSER || "chromium";
const shellCache = "fixture-old-pwa-shell";
const channel = process.env.GA4_BROWSER_CHANNEL || undefined;
const handshake = "analytics-containment-v1";
const permitPath = "/containment-state";
const probePath = "/transport-probe";
const transports = ["fetch", "keepalive", "beacon", "pixel"];

async function listen(t, respond) {
  const server = createServer(respond);
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  t.after(() => new Promise((resolve) => {
    server.close(resolve);
    server.closeAllConnections();
  }));
  return `http://127.0.0.1:${server.address().port}`;
}

function send(response, type, body) {
  response.setHeader("Content-Type", type);
  response.end(body);
}

function workerSource(collector, guarded) {
  return `
    const collector = ${JSON.stringify(collector)};
    const shell = ${JSON.stringify(shellCache)};
    const permit = ${JSON.stringify(permitPath)};
    const probe = ${JSON.stringify(probePath)};
    const handshake = ${JSON.stringify(guarded ? handshake : "legacy")};
    self.addEventListener("install", (event) => {
      event.waitUntil(caches.open(shell).then((cache) => cache.addAll(["/fixture-shell", "/page.js"])));
    });
    self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
    self.addEventListener("message", (event) => {
      if (event.data === "analytics-policy" && event.ports.length === 1) event.ports[0].postMessage(handshake);
    });

    async function allowed() {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 600);
      try {
        const request = new Request(permit, { mode: "same-origin", cache: "no-store", credentials: "omit",
          redirect: "error", signal: controller.signal });
        const response = await fetch(request);
        return response.status === 200 && response.headers.get("cache-control") === "no-store" &&
          await response.text() === "allow-v1";
      } catch { return false; }
      finally { clearTimeout(timeout); }
    }

    self.addEventListener("fetch", (event) => {
      const url = new URL(event.request.url);
      if (${guarded} && url.origin === self.location.origin && url.pathname === probe && event.request.keepalive) {
        event.respondWith(Promise.resolve(new Response(handshake, { headers: { "Cache-Control": "no-store" } })));
      } else if (${guarded} && url.origin === collector) {
        event.respondWith((async () => {
          const client = event.clientId && await self.clients.get(event.clientId);
          const permit = Boolean(client) && await allowed();
          client?.postMessage({ path: url.pathname, permit });
          return permit ? fetch(event.request) : Response.error();
        })());
      } else if (event.request.mode === "navigate" && url.origin === self.location.origin && url.pathname === "/") {
        event.respondWith(caches.open(shell).then((cache) => cache.match("/fixture-shell")));
      } else if (url.origin === self.location.origin && url.pathname === "/page.js") {
        event.respondWith(caches.open(shell).then((cache) => cache.match("/page.js")));
      }
    });
  `;
}

function pageSource(collector, guarded, installWorker) {
  return `
    const worker = location.origin + "/worker.js";
    const tag = ${JSON.stringify(collector + "/tag.js")};
    const policy = window.trustedTypes?.createPolicy("containment-fixture", { createScriptURL(value) {
      if (value !== worker && value !== tag) throw new TypeError("Unexpected script URL");
      return value;
    } });
    const scriptURL = (value) => policy ? policy.createScriptURL(value) : value;
    window.verdicts = [];
    navigator.serviceWorker.addEventListener("message", (event) => window.verdicts.push(event.data));
    if (${installWorker} && !navigator.serviceWorker.controller) {
      navigator.serviceWorker.register(scriptURL(worker));
    }
    function supportedController(controller) {
      if (!controller) return false;
      return new Promise((resolve) => {
        const channel = new MessageChannel();
        const timeout = setTimeout(() => { channel.port1.close(); resolve(false); }, 600);
        channel.port1.onmessage = (event) => {
          clearTimeout(timeout);
          channel.port1.close();
          resolve(event.data === ${JSON.stringify(handshake)} && controller === navigator.serviceWorker.controller);
        };
        controller.postMessage("analytics-policy", [channel.port2]);
      });
    }
    async function supportedTransport() {
      try {
        const response = await fetch(${JSON.stringify(probePath)}, { mode: "no-cors", keepalive: true,
          credentials: "omit", cache: "no-store", method: "POST" });
        return response.ok && await response.text() === ${JSON.stringify(handshake)};
      } catch { return false; }
    }
    document.querySelector("button").addEventListener("click", async () => {
      const controller = navigator.serviceWorker.controller;
      if (${guarded} && (!await supportedController(controller) || !await supportedTransport() ||
          controller !== navigator.serviceWorker.controller)) {
        document.body.dataset.tag = "blocked";
        return;
      }
      const script = document.createElement("script");
      script.src = scriptURL(tag);
      script.onload = () => { document.body.dataset.tag = "ready"; };
      script.onerror = () => { document.body.dataset.tag = "blocked"; };
      document.head.append(script);
    });
  `;
}

async function fixture(t, { guarded = true, installWorker = true, workerGuarded = guarded } = {}) {
  const hits = [];
  const requests = [];
  const probes = [];
  let state = "allow";
  let collector;
  let site;
  collector = await listen(t, (request, response) => {
    hits.push(request.url);
    if (request.url === "/tag.js") {
      response.setHeader("Cache-Control", "no-store");
      return send(response, "text/javascript", `
        const endpoint = ${JSON.stringify(collector)};
        window.sendVendorTraffic = async () => {
          const first = fetch(endpoint + "/fetch", { method: "POST", mode: "no-cors", body: "fixture" });
          const second = fetch(endpoint + "/keepalive", { method: "POST", mode: "no-cors", body: "fixture", keepalive: true });
          navigator.sendBeacon(endpoint + "/beacon", "fixture");
          const pixel = document.createElement("img");
          pixel.src = endpoint + "/pixel";
          document.body.append(pixel);
          await Promise.allSettled([first, second]);
        };
      `);
    }
    request.resume();
    response.writeHead(204).end();
  });
  site = await listen(t, (request, response) => {
    switch (request.url) {
      case "/worker.js":
        response.setHeader("Content-Security-Policy", `default-src 'none'; connect-src 'self' ${collector}`);
        return send(response, "text/javascript", workerSource(collector, workerGuarded));
      case "/page.js":
        return send(response, "text/javascript", pageSource(collector, guarded, installWorker));
      case permitPath:
        requests.push({ state, cookie: Boolean(request.headers.cookie) });
        if (request.headers.cookie) return response.writeHead(403, { "Cache-Control": "no-store" }).end();
        if (state === "redirect") return response.writeHead(302, { Location: "/forced-allow" }).end();
        if (state === "timeout") return;
        if (state === "unavailable") return response.writeHead(503).end();
        response.setHeader("Cache-Control", state === "cacheable" ? "public, max-age=600" : "no-store");
        return send(response, "text/plain", state === "allow" || state === "cacheable" ? "allow-v1" : state);
      case "/forced-allow":
        requests.push({ state: "followed-redirect" });
        response.setHeader("Cache-Control", "no-store");
        return send(response, "text/plain", "allow-v1");
      case probePath:
        probes.push("network-denied");
        return response.writeHead(404, { "Cache-Control": "no-store" }).end();
      default:
        response.setHeader("Content-Security-Policy", `default-src 'none'; script-src 'self' ${collector}; worker-src 'self'; ` +
          `connect-src 'self' ${collector}; img-src ${collector}; frame-src 'none'; trusted-types containment-fixture; ` +
          "require-trusted-types-for 'script'");
        if (request.url === "/fixture-shell") response.setHeader("X-Fixture-Shell", "old");
        return send(response, "text/html", '<!doctype html><html lang="en"><title>Fixture</title>' +
          '<body><button>Start fixture tag</button><script src="/page.js"></script>');
    }
  });
  const browser = await playwright[engine].launch({ channel });
  t.after(() => browser.close());
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto(site + "/bootstrap");
  if (installWorker) {
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
    const cached = await page.goto(site + "/");
    assert.equal(cached.headers()["x-fixture-shell"], "old");
  }
  return { page, context, site, hits, requests, probes, setState: (next) => { state = next; } };
}

async function openTag(page, result) {
  await page.getByRole("button", { name: "Start fixture tag" }).click();
  await page.waitForFunction(() => Boolean(document.body.dataset.tag), null, { timeout: 5000 });
  const observed = await page.evaluate(() => ({ status: document.body.dataset.tag, verdicts: window.verdicts }));
  if (result) assert.equal(observed.status, result, JSON.stringify(observed));
  return observed.status;
}

async function hitsReach(hits, total) {
  const deadline = Date.now() + 5000;
  while (hits.length < total && Date.now() < deadline) await new Promise((resolve) => setTimeout(resolve, 30));
  assert.equal(hits.length, total);
}

async function attemptTransports(page, permitted) {
  await page.evaluate(() => { window.verdicts = []; });
  await page.evaluate(() => window.sendVendorTraffic());
  try {
    await page.waitForFunction((count) => window.verdicts.length >= count, transports.length, { timeout: 5000 });
  } catch {
    const verdicts = await page.evaluate(() => window.verdicts);
    assert.fail(`Worker did not report all expected transports: ${JSON.stringify(verdicts)}`);
  }
  const verdicts = await page.evaluate(() => window.verdicts);
  assert.deepEqual(verdicts.map(({ path }) => path).sort(), transports.map((type) => `/${type}`).sort());
  assert.ok(verdicts.every(({ permit }) => permit === permitted));
}

test("a cached client without the transport guard still reaches the collector after rollback", async (t) => {
  const { page, hits, requests, setState } = await fixture(t, { guarded: false });
  await openTag(page, "ready");
  setState("deny-v1");
  await page.evaluate(() => window.sendVendorTraffic());
  await hitsReach(hits, 1 + transports.length);
  assert.equal(requests.length, 0);
});

test("a cached page with a loaded tag is contained without reload, including after an offline launch", async (t) => {
  const { page, context, site, hits, requests, probes, setState } = await fixture(t);
  if (await openTag(page) === "blocked") {
    assert.deepEqual(probes, ["network-denied"], "only a failed transport probe can block the initial tag");
    setState("deny-v1");
    await openTag(page, "blocked");
    assert.deepEqual(hits, []);
    assert.deepEqual(requests, []);
    t.diagnostic("keepalive reached the network probe and the candidate stayed disabled");
    return;
  }
  await attemptTransports(page, true);
  await hitsReach(hits, 1 + transports.length);

  setState("deny-v1");
  await attemptTransports(page, false);
  assert.equal(hits.length, 1 + transports.length);
  assert.ok(requests.some(({ state }) => state === "deny-v1"));

  await context.setOffline(true);
  const second = await context.newPage();
  const offline = await second.goto(site + "/");
  assert.equal(offline.headers()["x-fixture-shell"], "old");
  await openTag(second, "blocked");
  await context.setOffline(false);
  await second.waitForFunction(() => navigator.onLine, null, { timeout: 10000 });
  await openTag(second, "blocked");
  await attemptTransports(page, false);
  assert.equal(hits.length, 1 + transports.length);
  assert.deepEqual(requests.filter(({ cookie }) => cookie).map(({ state }) => state), []);
  assert.equal(await second.evaluate(async (path) => Boolean(await caches.match(path)), permitPath), false);
});

test("a prior allow cannot authorize transport after invalid or unavailable responses", async (t) => {
  const { page, hits, requests, probes, setState } = await fixture(t);
  const started = await openTag(page) === "ready";
  if (!started) assert.deepEqual(probes, ["network-denied"]);
  for (const condition of ["unavailable", "malformed", "redirect", "cacheable", "timeout"]) {
    setState(condition);
    if (started) {
      await attemptTransports(page, false);
      assert.ok(requests.some(({ state }) => state === condition), condition);
      assert.deepEqual(hits, ["/tag.js"], condition);
    } else {
      await openTag(page, "blocked");
      assert.deepEqual(hits, [], condition);
      assert.deepEqual(requests, [], condition);
    }
  }
  assert.ok(requests.every(({ state }) => state !== "followed-redirect"));
});

test("a candidate cannot load the tag without a controlling worker", async (t) => {
  const { page, hits, requests } = await fixture(t, { installWorker: false });
  await openTag(page, "blocked");
  assert.deepEqual(hits, []);
  assert.deepEqual(requests, []);
});

test("a candidate cannot load the tag with an old worker that does not enforce the protocol", async (t) => {
  const { page, hits, requests, probes } = await fixture(t, { workerGuarded: false });
  await openTag(page, "blocked");
  assert.deepEqual(hits, []);
  assert.deepEqual(requests, []);
  assert.deepEqual(probes, []);
});

test("an ambient first-party cookie can never authorize collector traffic", async (t) => {
  const { page, hits, requests, probes } = await fixture(t);
  await page.evaluate(() => { document.cookie = "fixture_essential=1; Path=/"; });
  const status = await openTag(page);
  if (probes.length) {
    assert.equal(status, "blocked");
    assert.deepEqual(requests, []);
    assert.deepEqual(hits, []);
  } else if (requests.some(({ cookie }) => cookie)) {
    assert.equal(status, "blocked");
    assert.deepEqual(hits, []);
    t.diagnostic("the control endpoint rejected a cookie-bearing probe despite credentials omit");
  } else {
    assert.equal(status, "ready");
    assert.equal(requests.length, 1);
    assert.deepEqual(hits, ["/tag.js"]);
  }
});

test("the production Worker and module contain an already loaded cached client", async (t) => {
  const root = path.resolve(__dirname, "../..");
  const requests = [];
  const hits = [];
  const violations = [];
  const networkProbes = [];
  const externalAnalytics = [];
  let state = "allow";
  let pwaAllowed = false;
  let delivery = "allow";
  let workerRequests = 0;
  let shellRequests = 0;
  let finishInstall;
  const collector = await listen(t, (request, response) => {
    hits.push({ url: request.url, cookie: Boolean(request.headers.cookie) });
    response.setHeader("Cache-Control", "no-store");
    if (delivery !== "cors") response.setHeader("Access-Control-Allow-Origin", "*");
    if (request.url.startsWith("/gtag/js?")) {
      return send(response, "text/javascript", "window.fixtureTagLoaded = true;");
    }
    request.resume();
    if (delivery === "timeout") return;
    response.writeHead(delivery === "http" ? 503 : 204).end();
  });
  const worker = readFileSync(path.join(root, "sw.js"), "utf8");
  const moduleSource = readFileSync(path.join(root, "assets/js/analytics.mjs"), "utf8");
  const edge = require("../security-edge-policy.json").htmlClasses.institutional.enforcementCsp;
  const files = new Map();
  let csp;
  const site = await listen(t, (request, response) => {
    if (request.url === "/api/analytics/probe") {
      networkProbes.push(request.method);
      return response.writeHead(404, { "Cache-Control": "no-store" }).end();
    }
    if (request.url === "/api/analytics/state") {
      requests.push({ state, cookie: Boolean(request.headers.cookie), referrer: Boolean(request.headers.referer) });
      if (state === "redirect") return response.writeHead(302, { Location: "/api/forced-allow" }).end();
      if (state === "timeout") return;
      if (state === "malformed") return response.writeHead(204, { "Cache-Control": "no-store" }).end();
      const headers = { "Cache-Control": state === "cacheable" ? "public, max-age=600" : "no-store" };
      if (request.headers.cookie || state === "deny") {
        return response.writeHead(404, { ...headers, "X-Portfolio-Analytics-Policy": "v1" }).end();
      }
      return response.writeHead(204, {
        ...headers, "X-Portfolio-Analytics": "portfolio-analytics-v1",
        ...(pwaAllowed && { "X-Portfolio-Analytics-PWA": "allow-v1" }),
      }).end();
    }
    if (request.url === "/api/forced-allow") assert.fail("the Worker followed an authorization redirect");
    if (request.url === "/sw.js" && ++workerRequests === 1) {
      return response.writeHead(503, { "Cache-Control": "no-store" }).end();
    }
    if (request.url === "/fixture-shell.js") {
      if (++shellRequests === 1) return send(response, "text/javascript", "// mismatched shell");
      finishInstall = () => send(response, "text/javascript", files.get(request.url));
      return;
    }
    const body = files.get(request.url);
    if (!body) return response.writeHead(404, { "Cache-Control": "no-store" }).end();
    if (request.url === "/") {
      response.setHeader("Cache-Control", "no-store");
      response.setHeader("Content-Security-Policy", csp);
      return send(response, "text/html", body);
    }
    return send(response, "text/javascript", body);
  });
  csp = edge.replaceAll("https://rodrioliveira.com", site)
    .replaceAll(/https:\/\/(?:www\.googletagmanager|(?:www|region1)\.google-analytics)\.com/g, collector)
    .replace("; upgrade-insecure-requests", "");
  files.set("/", `<!doctype html><html lang="en" data-analytics-canonical-entry>
    <meta http-equiv="Content-Security-Policy" content="${csp.replace("; frame-ancestors 'none'", "")}">
    <link rel="canonical" href="${site}/"><title>Fixture</title>
    <main></main><footer class="site-footer"></footer><script type="module" src="/fixture.mjs"></script>
    <script src="/assets/js/pwa-register.js" defer></script>`);
  const config = /measurementId: "[^"]*",\s*enabled: (?:true|false)/;
  assert.match(moduleSource, config);
  files.set("/fixture.mjs", moduleSource.replace(config,
    `measurementId: "G-LOCALFIXTURE", enabled: true`)
    .replaceAll("https://rodrioliveira.com", site).replaceAll("https://www.googletagmanager.com", collector));
  files.set("/assets/js/pwa-register.js", readFileSync(path.join(root, "assets/js/pwa-register.js"), "utf8"));
  files.set("/fixture-shell.js", "// verified shell");
  const manifest = Object.fromEntries([...files].map(([url, body]) => [url, createHash("sha256").update(body).digest("hex")]));
  files.set("/sw.js", worker
    .replace(/const APP_SHELL = \[[\s\S]*?\n\];/, `const APP_SHELL = ${JSON.stringify([...files.keys()])};`)
    .replace(/const APP_SHELL_HASHES = \{[\s\S]*?\n\};/, `const APP_SHELL_HASHES = ${JSON.stringify(manifest)};`)
    .replaceAll(/https:\/\/(?:www\.googletagmanager|(?:www|region1)\.google-analytics)\.com/g, collector)
    .replace("G-2FV9XXP4RE", "G-LOCALFIXTURE"));

  const browser = await playwright[engine].launch({ channel });
  t.after(() => browser.close());
  const context = await browser.newContext();
  context.on("request", (request) => {
    if (/^https:\/\/(?:www\.googletagmanager|(?:www|region1)\.google-analytics)\.com\//.test(request.url())) {
      externalAnalytics.push(true);
    }
  });
  await context.route(/^https:\/\/(?:www\.googletagmanager|(?:www|region1)\.google-analytics)\.com\//, (route) => route.abort());
  await context.addInitScript(() => {
    sessionStorage.setItem("portfolio-analytics-debug", "1");
    navigator.serviceWorker.addEventListener("message", (event) => {
      if (window.suppressConsent && event.data?.action === "consent") event.stopImmediatePropagation();
    });
  });
  const page = await context.newPage();
  await page.exposeFunction("fixtureViolation", (directive) => violations.push(directive));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (event) => window.fixtureViolation(event.effectiveDirective));
  });
  await page.goto(site + "/");
  await page.locator("[data-analytics] summary").click();
  const accept = page.locator("[data-analytics-accept]");
  await accept.waitFor();
  assert.deepEqual(requests, []);
  assert.deepEqual(hits, []);
  await accept.click();
  const diagnostic = () => page.locator("[data-analytics-status]").getAttribute("data-analytics-diagnostic");
  const workerDiagnostic = () => page.locator("html").getAttribute("data-pwa-worker-diagnostic");
  const reconnect = () => page.evaluate(() => window.dispatchEvent(new Event("online")));
  await t.waitFor(async () => assert.equal(await workerDiagnostic(), "registration-failed"), { timeout: 10000 });
  assert.equal(workerRequests, 1);
  assert.equal(await diagnostic(), "worker-unavailable");
  await reconnect();
  await t.waitFor(async () => assert.equal(await workerDiagnostic(), "installation-failed"), { timeout: 10000 });
  assert.equal(shellRequests, 1);
  await reconnect();
  await t.waitFor(() => assert.ok(finishInstall), { timeout: 10000 });
  assert.equal(await diagnostic(), "worker-unavailable");
  assert.deepEqual(requests, []);
  assert.deepEqual(hits, []);
  finishInstall();
  await page.waitForFunction(() => navigator.serviceWorker.controller?.state === "activated");
  await t.waitFor(async () => {
    const observed = await diagnostic();
    if (engine === "firefox" && observed === "worker-incompatible") return;
    assert.equal(observed, "available");
  }, { timeout: 10000 });
  if (await diagnostic() === "worker-incompatible") {
    assert.equal(engine, "firefox");
    assert.deepEqual(networkProbes, ["POST"], "the exact keepalive probe reached the origin server");
    assert.deepEqual(requests, [], "the Worker did not ask the edge for permission");
    assert.deepEqual(hits, [], "the tag and collector stayed untouched");
    assert.deepEqual(externalAnalytics, [], "there was no actual Google request");
    assert.equal(await page.evaluate(() => Boolean(window.fixtureTagLoaded)), false);
    t.diagnostic("Firefox sent the keepalive probe directly to the fixture origin and remained fail-closed.");
  } else {
    assert.deepEqual(networkProbes, [], "a compatible browser never forwards the probe to the origin server");
    assert.deepEqual(hits, [{ url: "/gtag/js?id=G-LOCALFIXTURE", cookie: false }], JSON.stringify({ requests, violations }));
    const transmit = (client, kind) => client.evaluate(async ({ collectorUrl, transport }) => {
      const url = collectorUrl + "/g/collect?tid=G-LOCALFIXTURE&" + transport;
      if (transport === "beacon") {
        navigator.sendBeacon(url, "fixture");
      } else if (transport === "pixel") {
        const pixel = document.createElement("img");
        const done = new Promise((resolve) => { pixel.onload = pixel.onerror = resolve; });
        pixel.src = url;
        document.body.append(pixel);
        await done;
      } else {
        return fetch(url, { method: "POST", mode: "no-cors", body: "fixture",
          keepalive: transport === "keepalive" }).then(() => true, () => false);
      }
    }, { collectorUrl: collector, transport: kind });
    for (const transport of transports) await transmit(page, transport);
    await hitsReach(hits, 1 + transports.length);
    assert.equal(await page.evaluate(async (collectorUrl) => {
      try {
        await fetch(collectorUrl + "/g/collect?tid=G-OTHER", { mode: "no-cors" });
        return true;
      } catch { return false; }
    }, collector), false, "the Worker must reject an extra measurement destination");

    for (const [failure, code] of [["cors", "transport-unreachable"], ["http", "transport-http"], ["timeout", "transport-timeout"]]) {
      const previous = hits.length;
      delivery = failure;
      assert.equal(await transmit(page, "fetch"), false);
      await t.waitFor(async () => assert.equal(await diagnostic(), code));
      assert.equal(hits.length, previous + 1);
      assert.equal(await page.evaluate(() => window["ga-disable-G-LOCALFIXTURE"]), true);
      delivery = "allow";
      await accept.click();
      await t.waitFor(async () => assert.equal(await diagnostic(), "available"));
      assert.equal(hits.length, previous + 1, "recovery must run only the probe");
    }

    for (const [failure, code] of [["timeout", "edge-timeout"], ["allow", "consent-timeout"]]) {
      const previous = hits.length;
      state = failure;
      await page.evaluate(() => { window.suppressConsent = true; });
      assert.equal(await transmit(page, "fetch"), false);
      await t.waitFor(async () => assert.equal(await diagnostic(), code));
      assert.equal(hits.length, previous);
      state = "allow";
      await page.evaluate(() => { window.suppressConsent = false; });
      await accept.click();
      await t.waitFor(async () => assert.equal(await diagnostic(), "available"));
    }

    for (const condition of ["redirect", "cacheable", "malformed"]) {
      const previous = hits.length;
      state = condition;
      assert.equal(await transmit(page, "fetch"), false);
      await t.waitFor(async () => assert.equal(await diagnostic(), condition === "redirect" ? "edge-unreachable" : "edge-response"));
      assert.ok(requests.some((request) => request.state === condition), condition);
      assert.equal(hits.length, previous);
      state = "allow";
      await accept.click();
      await t.waitFor(async () => assert.equal(await diagnostic(), "available"));
    }

    const delivered = hits.length;
    state = "deny";
    for (const transport of transports) await transmit(page, transport);
    await page.locator('[data-analytics-preference="granted"][data-analytics-availability="blocked"]').waitFor();
    assert.equal(hits.length, delivered);
    assert.equal(await page.evaluate(() => window["ga-disable-G-LOCALFIXTURE"]), true);
    assert.equal(await diagnostic(), "edge-denied");
    state = "allow";
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await accept.click();
    assert.equal(await diagnostic(), "edge-denied");
    await context.setOffline(true);
    const cached = await context.newPage();
    // Offline launch must get this HTML and module from the installed shell.
    assert.equal((await cached.goto(site + "/")).status(), 200);
    await cached.locator("[data-analytics]").waitFor();
    await context.setOffline(false);
    const beforeBlocked = requests.length;
    assert.equal(await transmit(page, "fetch"), false);
    assert.equal(requests.length, beforeBlocked, "the retired cycle cannot query permission again");
    assert.equal(hits.length, delivered);
    assert.equal(await cached.evaluate(() => Boolean(window.fixtureTagLoaded)), false);

    await page.locator("[data-analytics-revoke]").click();
    assert.equal(await diagnostic(), "consent-revoked");
    assert.equal(await transmit(page, "fetch"), false);
    assert.equal(hits.length, delivered, "the withdrawn document cannot send again");
    const beforeNewGrant = requests.length;
    await Promise.all([page.waitForNavigation(), accept.click()]);
    await t.waitFor(async () => assert.equal(await diagnostic(), "available"));
    assert.ok(requests.length > beforeNewGrant, "a replacement document must obtain a new edge authorization");
    assert.equal(hits.length, delivered + 1, "a new tag loads only after the probe");
    assert.equal(await transmit(page, "fresh-consent"), true);
    await hitsReach(hits, delivered + 2);
    assert.ok(hits.at(-1).url.endsWith("&fresh-consent"), "only a new document transport reaches the collector");
    assert.equal(await cached.evaluate(() => Boolean(window.fixtureTagLoaded)), false);

    const deniedPwa = await context.newPage();
    await deniedPwa.addInitScript(() => {
      Object.defineProperty(navigator, "standalone", { value: true });
    });
    await deniedPwa.goto(site + "/");
    await deniedPwa.locator('[data-analytics-preference="granted"][data-analytics-availability="blocked"]').waitFor({ state: "attached" });
    assert.equal(await deniedPwa.locator("[data-analytics-status]").getAttribute("data-analytics-diagnostic"), "edge-pwa-denied");
    assert.equal(await deniedPwa.evaluate(() => Boolean(window.fixtureTagLoaded)), false);
    assert.equal(hits.length, delivered + 2);
    await deniedPwa.close();

    pwaAllowed = true;
    const installed = await context.newPage();
    await installed.addInitScript(() => {
      Object.defineProperty(navigator, "standalone", { value: true });
    });
    const beforeInstalled = requests.length;
    await installed.goto(site + "/");
    await t.waitFor(async () => {
      assert.equal(await installed.locator("[data-analytics-status]").getAttribute("data-analytics-diagnostic"), "available");
    });
    assert.deepEqual(await installed.evaluate(() => window.dataLayer
      .filter((command) => command[0] === "event" && command[1] === "page_view")
      .map((command) => command[2].visit_context)), ["pwa"]);
    assert.ok(requests.length > beforeInstalled, "the installed fixture must earn its own edge authorization");
    assert.equal(await transmit(installed, "installed"), true);
    await hitsReach(hits, delivered + 4);
    assert.ok(hits.at(-1).url.endsWith("&installed"));
    pwaAllowed = false;
    assert.equal(await transmit(installed, "installed-without-edge-permission"), false);
    await installed.locator('[data-analytics-availability="blocked"][data-analytics-diagnostic="edge-pwa-denied"]').waitFor({ state: "attached" });
    assert.equal(hits.length, delivered + 4);
    assert.equal(await transmit(page, "browser-after-pwa-denial"), true);
    await hitsReach(hits, delivered + 5);
    await installed.locator("[data-analytics] summary").click();
    await installed.locator("[data-analytics-revoke]").click();
    assert.equal(await transmit(installed, "fetch"), false);
    assert.equal(hits.length, delivered + 5);

    assert.ok(requests.length > 0 && requests.every(({ cookie, referrer }) => !cookie && !referrer));
    assert.ok(hits.every(({ cookie }) => !cookie));
    assert.deepEqual(externalAnalytics, []);
  }
});
