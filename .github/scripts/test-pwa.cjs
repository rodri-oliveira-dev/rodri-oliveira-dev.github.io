"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { createHash, randomUUID } = require("node:crypto");

const ROOT = path.resolve(__dirname, "../..");
const read = (file) => fs.readFileSync(path.join(ROOT, file), "utf8");
const ORIGIN = "https://rodrioliveira.com";
const LEGACY_ORIGIN = "https://rodri-oliveira-dev.github.io";
const workerSource = read("sw.js");
const workerVersion = workerSource.match(/^const CACHE_VERSION = "([^"]+)";$/m)?.[1];
assert.ok(workerVersion, "sw.js must declare a literal CACHE_VERSION");
const SHELL_CACHE = "rodrigo-portfolio-pwa-shell-" + workerVersion;
const RUNTIME_CACHE = "rodrigo-portfolio-pwa-runtime-" + workerVersion;
const shellHashes = JSON.parse(workerSource.match(/const APP_SHELL_HASHES = (\{[\s\S]*?\});/)?.[1] || "{}");

const htmlPages = [
  "index.html", "en/index.html", "es/index.html",
  "curriculo/index.html", "en/resume/index.html", "es/curriculo/index.html",
  "servicos/index.html", "en/services/index.html", "es/servicios/index.html",
  "notificacoes/index.html", "privacidade-web-push/index.html"
];
for (const locale of ["", "en/", "es/"]) {
  const dir = path.join(ROOT, locale, "case-studies");
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) htmlPages.push(locale + "case-studies/" + entry.name + "/index.html");
  }
}

test("all site pages register PWA without weakening existing CSP", () => {
  for (const file of htmlPages) {
    const html = read(file);
    assert.match(html, /<script src="\/assets\/js\/pwa-register\.js" defer><\/script>/, file);
    assert.match(html, /<link rel="manifest" href="\/site\.webmanifest">/, file);
    if (html.includes('http-equiv="Content-Security-Policy"')) {
      assert.match(html, /worker-src 'self'/, file);
      assert.doesNotMatch(html, /worker-src 'none'/, file);
      const policy = file === "notificacoes/index.html" ? "web-push-turnstile" : "portfolio-analytics";
      assert.ok(html.includes(`trusted-types pwa-worker ${policy}; require-trusted-types-for 'script'`), file);
    }
  }
  const manifest = JSON.parse(read("site.webmanifest"));
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.scope, "/");
});

test("browser scripts avoid HTML injection sinks and register only a fixed trusted worker URL", () => {
  for (const file of fs.readdirSync(path.join(ROOT, "assets/js"))) {
    if (!/\.(?:js|mjs)$/.test(file)) continue;
    assert.doesNotMatch(read("assets/js/" + file), /\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(|document\.write\s*\(/, file);
  }
  const registration = read("assets/js/pwa-register.js");
  assert.match(registration, /createPolicy\("pwa-worker"/);
  assert.match(registration, /value !== "\/sw\.js"/);
});

test("PWA checks for updates on foreground, restored pages and reconnect without overlapping requests", async () => {
  const events = () => {
    const handlers = new Map();
    return {
      addEventListener(name, fn) {
        if (!handlers.has(name)) handlers.set(name, []);
        handlers.get(name).push(fn);
      },
      fire(name, event = {}) {
        for (const fn of handlers.get(name) || []) fn(event);
      }
    };
  };
  const document = {
    ...events(), documentElement: { lang: "pt-BR" }, visibilityState: "visible",
    createElement: () => ({ setAttribute() {} }),
    querySelector: () => null
  };
  let calls = 0;
  let finish;
  let now = 10000;
  const registration = {
    ...events(), active: {}, waiting: null, installing: null,
    update() {
      calls += 1;
      return new Promise((resolve, reject) => { finish = { resolve, reject }; });
    }
  };
  const serviceWorker = {
    ...events(), controller: {}, register: async () => registration
  };
  const window = { ...events(), isSecureContext: true };
  vm.runInNewContext(read("assets/js/pwa-register.js"), {
    window, document, navigator: { serviceWorker },
    Date: { now: () => now }, setTimeout: () => 0, clearTimeout() {}
  });
  const flush = () => new Promise((resolve) => setImmediate(resolve));
  window.fire("load");
  await flush();
  assert.equal(calls, 0, "registration already performs the initial check");
  document.visibilityState = "hidden";
  document.fire("visibilitychange");
  assert.equal(calls, 0);
  document.visibilityState = "visible";
  document.fire("visibilitychange");
  window.fire("pageshow", { persisted: true });
  window.fire("online");
  assert.equal(calls, 1, "simultaneous lifecycle events must not overlap");
  finish.resolve();
  await flush();
  window.fire("pageshow", { persisted: true });
  assert.equal(calls, 1, "foreground events are coalesced for five seconds");
  now += 6000;
  window.fire("pageshow", { persisted: false });
  assert.equal(calls, 1, "ordinary page load does not duplicate registration");
  window.fire("pageshow", { persisted: true });
  assert.equal(calls, 2);
  finish.reject(new Error("offline"));
  await flush();
  window.fire("online");
  assert.equal(calls, 3, "reconnect retries even during the foreground cooldown");
  finish.resolve();
  await flush();
  registration.installing = {};
  window.fire("online");
  assert.equal(calls, 3, "an installation already in progress is not interrupted");
});

test("fallbacks have matching languages and verified local escape routes", () => {
  for (const [file, lang] of [
    ["offline.html", "pt-BR"],
    ["en/offline.html", "en"],
    ["es/offline.html", "es-419"]
  ]) {
    const html = read(file);
    assert.ok(html.includes('lang="' + lang + '"'));
    assert.ok(html.includes('name="robots" content="noindex,nofollow"'));
    assert.ok(html.includes('data-pwa-institutional'));
    assert.ok(html.includes('data-pwa-retry'));
    assert.ok(html.includes('/assets/js/offline-availability.js'));
    assert.ok(html.includes('data-pwa-offline="true"'));
  }
});

test("offline libraries have reciprocal routes and contain only explicitly saved content", () => {
  for (const [file, lang] of [
    ["biblioteca-offline/index.html", "pt-BR"],
    ["en/offline-library/index.html", "en"],
    ["es/biblioteca-offline/index.html", "es-419"]
  ]) {
    const html = read(file);
    assert.ok(html.includes('lang="' + lang + '"'));
    assert.ok(html.includes('data-pwa-library="true"'));
    assert.ok(!html.includes('data-pwa-institutional'));
    assert.ok(html.includes('data-pwa-saved'));
    assert.ok(html.includes('name="robots" content="noindex,follow"'));
    for (const route of ["/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/"])
      assert.ok(html.includes(route));
  }
});

function createWorker(origin = ORIGIN, articles = []) {
  const resumePdfRequests = [];
  const catalogBytes = JSON.stringify(articles);
  const manifest = "/assets/data/authorial-articles.json";
  const catalogHash = createHash("sha256").update(catalogBytes).digest("hex");
  const listeners = new Map();
  const stores = new Map();
  const notifications = [];
  const windowClients = [];
  const openedWindows = [];
  let isOffline = false;
  let serverStatus = 200;
  let cacheDirective = null;
  let stallResponseBody = false;
  let stallCatalogBody = false;
  let savedPagePutFailure = false;
  let responseWasAborted = false;
  let claimed = false;
  let showNotificationFails = false;
  let matchAllFails = false;
  let openWindowFails = false;
  let lastWaitUntilCount = 0;
  let lastPending = [];
  let currentTime = Date.now();
  let badShellDigest = false;
  let badShellMime = false;
  let privateShell = false;
  let bookCsp = require("../security-edge-policy.json").htmlClasses.institutional.enforcementCsp;
  let preloadEnabled = false;
  let skippedWaiting = false;
  let badgeSet = 0;
  let badgeCleared = 0;
  let badgeFails = false;
  let fetchCount = 0;
  let quotaFailure = false;
  let oversizedImage = false;
  let runtimePutGate = null;
  let nextDigestGate = null;
  let analyticsNetwork;
  const savedResponses = new Map();
  const networkAssets = new Map();
  class WorkerDate extends Date {
    static now() { return currentTime; }
  }
  const keyOf = (request) => typeof request === "string" ? new URL(request, origin).href : request.url;
  const cacheFor = (name) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name);
    return {
      async addAll(urls) {
        for (const url of urls) store.set(keyOf(url), new Response("shell:" + url));
      },
      async put(request, response) {
        if (quotaFailure && name === RUNTIME_CACHE) throw new Error("QuotaExceededError");
        if (savedPagePutFailure && name === "rodrigo-portfolio-pwa-saved-v1" &&
            /\/(?:artigos|en\/articles|es\/articulos)\//.test(keyOf(request))) {
          savedPagePutFailure = false;
          throw new Error("Synthetic saved page write failure");
        }
        if (name === RUNTIME_CACHE && runtimePutGate) await runtimePutGate;
        store.set(keyOf(request), response.clone());
      },
      async match(request) { return store.get(keyOf(request))?.clone(); },
      async keys() { return [...store.keys()]; },
      async delete(request) { return store.delete(keyOf(request)); }
    };
  };
  const caches = {
    open: async (name) => cacheFor(name),
    keys: async () => [...stores.keys()],
    delete: async (name) => stores.delete(name),
    async match(request) {
      for (const name of stores.keys()) {
        const match = await cacheFor(name).match(request);
        if (match) return match;
      }
    }
  };
  const context = {
    self: {
      location: new URL(origin),
      registration: {
        navigationPreload: { async enable() { preloadEnabled = true; } },
        async showNotification(title, options) {
          if (showNotificationFails) throw new Error("synthetic notification failure");
          notifications.push({ title, options });
        }
      },
      navigator: {
        async setAppBadge() { if (badgeFails) throw new Error("badge unavailable"); badgeSet += 1; },
        async clearAppBadge() { if (badgeFails) throw new Error("badge unavailable"); badgeCleared += 1; }
      },
      async skipWaiting() { skippedWaiting = true; },
      clients: {
        async claim() { claimed = true; },
        async get(id) { return windowClients.find((client) => client.id === id); },
        async matchAll() {
          if (matchAllFails) throw new Error("synthetic client lookup failure");
          return windowClients;
        },
        async openWindow(url) {
          if (openWindowFails) throw new Error("synthetic window open failure");
          openedWindows.push(url);
          return null;
        }
      },
      addEventListener(type, callback) { listeners.set(type, callback); }
    },
    caches,
    URL, Response, Headers, AbortController, MessageChannel, clearTimeout, ReadableStream, TextEncoder, TextDecoder, Date: WorkerDate,
    crypto: { randomUUID, subtle: { async digest(_algorithm, data) {
      if (!Buffer.from(data).toString().startsWith("shell:")) {
        if (nextDigestGate && (nextDigestGate.body === undefined || Buffer.from(data).toString() === nextDigestGate.body)) {
          const blocked = nextDigestGate;
          nextDigestGate = null;
          blocked.entered();
          await blocked.gate;
        }
        const digest = createHash("sha256").update(Buffer.from(data)).digest();
        return digest.buffer.slice(digest.byteOffset, digest.byteOffset + digest.byteLength);
      }
      const shellPath = Buffer.from(data).toString().split("\n")[0].slice("shell:".length);
      const hex = badShellDigest ? "00".repeat(32) : shellHashes[shellPath];
      return Uint8Array.from(hex.match(/.{2}/g), byte => Number.parseInt(byte, 16)).buffer;
    } } },
    setTimeout(callback, timeout, ...args) {
      // Shorten the deadline only for the intentionally stalled-body fixture.
      return setTimeout(callback, stallResponseBody || stallCatalogBody ? Math.min(timeout, 50) : timeout, ...args);
    },
    async fetch(request, options = {}) {
      const { signal } = options;
      if (typeof request === "string" && request === "/api/analytics/state" && analyticsNetwork) {
        return analyticsNetwork(request, options);
      }
      if (typeof request === "string") {
        if (request.startsWith(origin) && request.endsWith("/rodrigo-de-oliveira.pdf")) {
          resumePdfRequests.push({ request, options });
          if (isOffline) throw new Error("offline");
          return networkAssets.get(new URL(request).pathname)?.clone() ?? new Response(null, { status: 404 });
        }
        if (stallCatalogBody && request === "/assets/data/authorial-articles.json") {
          const response = new Response(new ReadableStream({ start() {} }), {
            status: 200, headers: { "content-type": "application/json" }
          });
          Object.defineProperty(response, "url", { value: new URL(request, origin).href });
          return response;
        }
        const saved = savedResponses.get(request)?.clone();
        if (saved) {
          Object.defineProperty(saved, "url", { value: new URL(request, origin).href });
          return saved;
        }
        if (request === manifest && !badShellMime && !badShellDigest && !privateShell) {
          return new Response(catalogBytes, { headers: { "content-type": "application/json" } });
        }
        const mime = request.endsWith("/") || request.endsWith(".html") ? "text/html" :
          request.endsWith(".css") ? "text/css" :
            request.endsWith(".js") || request.endsWith(".mjs") ? "text/javascript" :
              request.endsWith(".webmanifest") || request === manifest ? "application/manifest+json" :
                request.endsWith(".svg") ? "image/svg+xml" :
                  request.endsWith(".webp") ? "image/webp" : "image/png";
        const body = "shell:" + request + (["/artigos/", "/en/articles/", "/es/articulos/"].includes(request)
          ? '\n<select id="article-tag"><option value="ddd">DDD</option></select>' : "");
        return new Response(body, {
          status: 200, headers: {
            "content-type": badShellMime ? "application/octet-stream" : mime,
            ...(privateShell ? { "cache-control": "private" } : {}),
            ...(bookCsp && request.endsWith("/engenharia-dotnet/") ? { "content-security-policy": bookCsp } : {})
          }
        });
      }
      fetchCount += 1;
      if (analyticsNetwork && new URL(request.url).origin !== origin) return analyticsNetwork(request, options);
      if (isOffline) throw new Error("offline");
      if (serverStatus !== 200) return new Response("server:" + serverStatus, { status: serverStatus });
      const asset = networkAssets.get(new URL(request.url).pathname);
      if (asset) return asset.clone();
      if (stallResponseBody) {
        return new Response(new ReadableStream({
          start(controller) {
            const abort = () => {
              responseWasAborted = true;
              controller.error(new Error("Response body aborted"));
            };
            if (signal?.aborted) abort();
            else signal?.addEventListener("abort", abort, { once: true });
          }
        }), { status: 200, headers: { "content-type": "text/html" } });
      }
      if (oversizedImage && request.destination === "image") {
        return new Response(new Uint8Array(600 * 1024), {
          status: 200, headers: { "content-type": "image/png" }
        });
      }
      const contentType = request.mode === "navigate" ? "text/html" :
        request.destination === "script" ? "text/javascript" :
          request.destination === "style" ? "text/css" : "image/png";
      return new Response("network:" + keyOf(request), {
        status: 200,
        headers: { "content-type": contentType, ...(cacheDirective ? { "cache-control": cacheDirective } : {}) }
      });
    }
  };
  vm.runInNewContext(workerSource.replace(shellHashes[manifest], catalogHash), context, { filename: path.join(ROOT, "sw.js") });

  const dispatch = async (type, request, properties = {}, awaitPending = true) => {
    let response;
    const pending = [];
    lastPending = pending;
    listeners.get(type)({
      request,
      origin,
      ...properties,
      waitUntil(promise) { pending.push(promise); },
      respondWith(promise) { response = promise; }
    });
    lastWaitUntilCount = pending.length;
    const result = response ? await response : null;
    if (awaitPending) await Promise.all(pending);
    return result;
  };
  const request = (pathname, mode = "navigate", destination = "document") => ({
    url: new URL(pathname, origin).href, method: "GET", mode, destination
  });
  const addWindow = (url, { focusFails = false, navigateFails = false } = {}) => {
    const client = {
      id: String(windowClients.length + 1),
      url,
      messages: [],
      postMessage(message) { this.messages.push(message); },
      focusCalls: 0,
      navigateCalls: [],
      async focus() {
        this.focusCalls += 1;
        if (focusFails) throw new Error("synthetic focus failure");
        return this;
      },
      async navigate(target) {
        this.navigateCalls.push(target);
        if (navigateFails) throw new Error("synthetic navigation failure");
        this.url = target;
        return this;
      }
    };
    windowClients.push(client);
    return client;
  };
  return {
    caches, stores, dispatch, request, notifications, openedWindows, addWindow,
    setAnalyticsNetwork(handler) { analyticsNetwork = handler; },
    setOffline(value) { isOffline = value; },
    setServerStatus(value) { serverStatus = value; },
    setCacheControl(value) { cacheDirective = value; },
    setStalledBody(value) { stallResponseBody = value; },
    setStalledCatalog(value) { stallCatalogBody = value; },
    failNextSavedPagePut() { savedPagePutFailure = true; },
    setShowNotificationFails(value) { showNotificationFails = value; },
    setMatchAllFails(value) { matchAllFails = value; },
    setOpenWindowFails(value) { openWindowFails = value; },
    setCurrentTime(value) { currentTime = value; },
    setBadShellDigest(value) { badShellDigest = value; },
    setBadShellMime(value) { badShellMime = value; },
    setPrivateShell(value) { privateShell = value; },
    setBookCsp(value) { bookCsp = value; },
    setBadgeFails(value) { badgeFails = value; },
    setQuotaFailure(value) { quotaFailure = value; },
    setOversizedImage(value) { oversizedImage = value; },
    blockRuntimePut() {
      let release;
      runtimePutGate = new Promise((resolve) => { release = resolve; });
      return () => { runtimePutGate = null; release(); };
    },
    blockNextDigest(body) {
      let entered;
      let release;
      const ready = new Promise((resolve) => { entered = resolve; });
      const gate = new Promise((resolve) => { release = resolve; });
      nextDigestGate = { entered, gate, body };
      return { ready, release };
    },
    setSavedResponse(pathname, response) { savedResponses.set(pathname, response); },
    setNetworkAsset(pathname, response) { networkAssets.set(pathname, response); },
    closeWindow(client) { windowClients.splice(windowClients.indexOf(client), 1); },
    resumePdfRequests,
    get fetchCount() { return fetchCount; },
    get preloadEnabled() { return preloadEnabled; },
    get skippedWaiting() { return skippedWaiting; },
    get badgeSet() { return badgeSet; },
    get badgeCleared() { return badgeCleared; },
    get responseWasAborted() { return responseWasAborted; },
    get claimed() { return claimed; },
    get lastWaitUntilCount() { return lastWaitUntilCount; },
    get lastPending() { return lastPending; }
  };
}

const validPushPayload = (overrides = {}) => JSON.stringify({
  version: 1,
  title: "Novo artigo disponível",
  body: "Leia o novo artigo em português no portfólio.",
  url: ORIGIN + "/case-studies/adr-guard/",
  lang: "pt-BR",
  expiresAtUtc: new Date(Date.now() + 60_000).toISOString(),
  ...overrides
});

const pushData = (payload) => ({ text: () => payload });

test("valid versioned PT-BR push payload displays a bounded notification", async () => {
  const worker = createWorker();
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload()) });

  assert.equal(worker.lastWaitUntilCount, 1);
  assert.equal(worker.notifications.length, 1);
  assert.deepEqual(JSON.parse(JSON.stringify(worker.notifications[0])), {
    title: "Novo artigo disponível",
    options: {
      body: "Leia o novo artigo em português no portfólio.",
      data: { url: ORIGIN + "/case-studies/adr-guard/" },
      icon: "/assets/brand/android-icon-192x192.png",
      badge: "/assets/brand/android-icon-192x192.png",
      lang: "pt-BR",
      tag: "new-article-pt-br"
    }
  });
});

test("updated workers display all four origin and payload pairs with local click targets", async () => {
  for (const workerOrigin of [ORIGIN, LEGACY_ORIGIN]) {
    for (const payloadOrigin of [ORIGIN, LEGACY_ORIGIN]) {
      const worker = createWorker(workerOrigin);
      const payloadUrl = payloadOrigin + "/case-studies/adr-guard/";
      const localUrl = workerOrigin + "/case-studies/adr-guard/";
      await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url: payloadUrl })) });
      assert.equal(worker.notifications.length, 1, `${workerOrigin} receives ${payloadOrigin}`);
      assert.equal(worker.notifications[0].options.data.url, localUrl);
      await worker.dispatch("notificationclick", undefined, {
        notification: { data: { url: payloadUrl }, close() {} }
      });
      assert.deepEqual(worker.openedWindows, [localUrl]);
    }
  }
});

test("missing, malformed, expired and structurally invalid push payloads are ignored", async () => {
  const worker = createWorker();
  const invalidPayloads = [
    undefined,
    pushData("not-json"),
    pushData(validPushPayload({ expiresAtUtc: new Date(Date.now() - 1000).toISOString() })),
    pushData(validPushPayload({ expiresAtUtc: new Date(Date.now() + 25 * 60 * 60 * 1000).toISOString() })),
    pushData(validPushPayload({ version: 2 })),
    pushData(validPushPayload({ lang: "en" })),
    pushData(validPushPayload({ extra: "unexpected" })),
    pushData(validPushPayload({ title: " titulo inválido" })),
    pushData(validPushPayload({ body: "controle\u0085inválido" })),
    pushData("x".repeat(4097))
  ];
  for (const data of invalidPayloads) {
    await worker.dispatch("push", undefined, { data });
    assert.equal(worker.lastWaitUntilCount, 1);
  }
  assert.equal(worker.notifications.length, 0);
});

test("calendar-invalid expiration is rejected even when Date.parse normalizes it", async () => {
  const worker = createWorker();
  worker.setCurrentTime(Date.parse("2026-11-30T23:59:00Z"));
  await worker.dispatch("push", undefined, {
    data: pushData(validPushPayload({ expiresAtUtc: "2026-11-31T00:00:00.1234567Z" }))
  });
  assert.equal(worker.notifications.length, 0);
});

test("external, credentialed and unauthorized notification destinations are rejected", async () => {
  const worker = createWorker();
  for (const url of [
    "https://attacker.example.test/case-studies/adr-guard/",
    "https://rodri-oliveira-dev.github.io.attacker.example/case-studies/adr-guard/",
    "https://user:password@rodri-oliveira-dev.github.io/case-studies/adr-guard/",
    ORIGIN + "/case-studies/adr-guard/?next=https://attacker.example",
    ORIGIN + "/case-studies/adr-guard/#redirect",
    ORIGIN + "/en/case-studies/adr-guard/",
    ORIGIN + "/assets/js/site.js",
    "https://www.rodrioliveira.com/",
    "https://rodrioliveira.com.evil.test/",
    "https://rodrioliveira.com@attacker.example/",
    "https://rodrioliveira.com:443/",
    "http://rodrioliveira.com/",
    "https://rodrioliveira.com//attacker.example/",
    "https://rodrioliveira.com/case-studies/%2e%2e/admin/",
    "https://rodrioliveira.com/case-studies/../admin/",
    "https://rodrioliveira.com/case-studies/ADR-guard/",
    "https://rodrioliveira.com/case-studies/adr-guard/?next=https://attacker.example/",
    "https://rodrioliveira.com/case-studies/adr-guard/#fragment"
  ]) {
    await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url })) });
  }
  assert.equal(worker.notifications.length, 0);
});

test("notification click focuses and navigates an existing window to the authorized target", async () => {
  const worker = createWorker();
  const client = worker.addWindow(ORIGIN + "/servicos/");
  let closed = false;
  await worker.dispatch("notificationclick", undefined, {
    notification: {
      data: { url: ORIGIN + "/case-studies/adr-guard/" },
      close() { closed = true; }
    }
  });

  assert.equal(worker.lastWaitUntilCount, 1);
  assert.equal(closed, true);
  assert.deepEqual(client.navigateCalls, [ORIGIN + "/case-studies/adr-guard/"]);
  assert.equal(client.focusCalls, 1);
  assert.deepEqual(worker.openedWindows, []);
});

test("Portuguese authorial push opens the exact page and reuses a matching window first", async () => {
  const worker = createWorker();
  const target = ORIGIN + "/artigos/eventos-de-dominio/";
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target })) });
  const { data, tag } = worker.notifications[0].options;
  assert.equal(data.url, target);
  const other = worker.addWindow(ORIGIN + "/");
  const exact = worker.addWindow(target);
  await worker.dispatch("notificationclick", undefined, { notification: { data, tag, close() {} } });
  assert.equal(exact.focusCalls, 1);
  assert.deepEqual(other.navigateCalls, []);
  const fallback = createWorker();
  fallback.addWindow(ORIGIN + "/", { navigateFails: true });
  await fallback.dispatch("notificationclick", undefined, { notification: { data, tag, close() {} } });
  assert.deepEqual(fallback.openedWindows, [target]);
});

test("authorial clicks reject manual payloads, unsafe paths and legacy-origin workers", async () => {
  const target = ORIGIN + "/artigos/eventos-de-dominio/";
  const worker = createWorker();
  const legacy = createWorker(LEGACY_ORIGIN);
  await legacy.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target })) });
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target, kind: "manual-test" })) });
  for (const url of [
    target + "\n", target + "?next=https://attacker.example/", target + "#fragment",
    ORIGIN + "/artigos/../notificacoes/", ORIGIN + "/artigos/%2farticle/", ORIGIN + "/artigos/artigo%5c/",
    ORIGIN + "/en/articles/domain-events/", LEGACY_ORIGIN + "/artigos/eventos-de-dominio/",
  ]) {
    await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url })) });
    await worker.dispatch("notificationclick", undefined, {
      notification: { tag: "new-article-pt-br", data: { url }, close() {} },
    });
  }
  await worker.dispatch("notificationclick", undefined, {
    notification: { tag: "manual-test-pt-br", data: { url: target }, close() {} },
  });
  assert.deepEqual(worker.notifications, []);
  assert.deepEqual(legacy.notifications, []);
  assert.deepEqual(worker.openedWindows, []);
});

test("only the canonical notification page receives the active worker capability", async () => {
  const worker = createWorker();
  const reported = [];
  for (const url of [ORIGIN + "/", ORIGIN + "/notificacoes/", LEGACY_ORIGIN + "/notificacoes/"]) {
    await worker.dispatch("message", undefined, {
      origin: new URL(url).origin, source: { url }, ports: [{ postMessage: (version) => reported.push(version) }],
      data: { type: "WEB_PUSH_AUTHORIAL_CLICK_VERSION" },
    });
  }
  assert.deepEqual(reported, [1]);
});

test("book notifications use the exact canonical route, a distinct tag, and the existing badge and click behavior", async () => {
  const target = ORIGIN + "/livros/engenharia-dotnet/";
  const worker = createWorker();
  const legacy = createWorker(LEGACY_ORIGIN);
  for (const url of [target + "?other", target + "#other", target.replace("https:", "http:"),
    target.replace(ORIGIN, LEGACY_ORIGIN), ORIGIN + "/", target.slice(0, -1)]) {
    await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url, kind: "book-edition" })) });
    await worker.dispatch("notificationclick", undefined, {
      notification: { tag: "new-book-edition-pt-br", data: { url }, close() {} }
    });
  }
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target })) });
  await legacy.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target, kind: "book-edition" })) });
  assert.equal(worker.notifications.length, 0);
  assert.equal(legacy.notifications.length, 0);
  assert.deepEqual(worker.openedWindows, []);

  await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ url: target, kind: "book-edition" })) });
  const { data, tag } = worker.notifications[0].options;
  assert.equal(tag, "new-book-edition-pt-br");
  const exact = worker.addWindow(target);
  await worker.dispatch("notificationclick", undefined, { notification: { data, tag, close() {} } });
  assert.equal(exact.focusCalls, 1);
  const fallback = createWorker();
  fallback.addWindow(ORIGIN + "/", { navigateFails: true });
  await fallback.dispatch("notificationclick", undefined, { notification: { data, tag, close() {} } });
  assert.deepEqual(fallback.openedWindows, [target]);

  const versions = [];
  for (const url of [ORIGIN + "/", ORIGIN + "/notificacoes/"]) {
    await worker.dispatch("message", undefined, {
      origin: ORIGIN, source: { url }, ports: [{ postMessage: (version) => versions.push(version) }],
      data: { type: "WEB_PUSH_BOOK_CLICK_VERSION" },
    });
  }
  assert.deepEqual(versions, [1]);
});

test("notification click opens a new window only for an authorized target", async () => {
  const worker = createWorker();
  await worker.dispatch("notificationclick", undefined, {
    notification: { data: { url: ORIGIN + "/" }, close() {} }
  });
  assert.deepEqual(worker.openedWindows, [ORIGIN + "/"]);

  await worker.dispatch("notificationclick", undefined, {
    notification: { data: { url: "https://attacker.example.test/" }, close() {} }
  });
  assert.deepEqual(worker.openedWindows, [ORIGIN + "/"]);
});

test("asynchronous notification and window failures remain contained", async () => {
  const worker = createWorker();
  worker.setShowNotificationFails(true);
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload()) });
  await worker.dispatch("push", undefined, { data: { text() { throw new Error("synthetic parse failure"); } } });
  assert.equal(worker.notifications.length, 0);

  worker.setMatchAllFails(true);
  worker.setOpenWindowFails(true);
  await worker.dispatch("notificationclick", undefined, {
    notification: { data: { url: ORIGIN + "/" }, close() { throw new Error("synthetic close failure"); } }
  });
  assert.deepEqual(worker.openedWindows, []);
});

test("installs localized shell and claims on activation, without deleting unrelated caches", async () => {
  const worker = createWorker();
  await (await worker.caches.open("unrelated-cache")).put("https://example.com/", new Response("other"));
  await (await worker.caches.open("rodrigo-portfolio-pwa-old")).put(ORIGIN + "/", new Response("old"));
  await worker.dispatch("install");
  assert.ok((await worker.caches.keys()).includes(SHELL_CACHE));
  await worker.dispatch("activate");
  assert.ok(worker.claimed);
  assert.ok(!(await worker.caches.keys()).includes("rodrigo-portfolio-pwa-old"));
  assert.ok((await worker.caches.keys()).includes("unrelated-cache"));
});

test("offline availability requires the active shell except for optional animation", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const messages = [];
  const query = async (paths = ["/", "/biblioteca-offline/"]) => worker.dispatch("message", undefined, {
    source: { url: ORIGIN + "/biblioteca-offline/" },
    data: { type: "PWA_AVAILABILITY", paths },
    ports: [{ postMessage(value) { messages.push(value); } }]
  });
  await query();
  assert.equal(messages.at(-1).type, "PWA_AVAILABILITY_RESULT");
  assert.deepEqual(Array.from(messages.at(-1).available), ["/", "/biblioteca-offline/"]);
  const shell = await worker.caches.open(SHELL_CACHE);
  assert.equal(await shell.delete("/assets/js/navigation-motion.mjs"), true);
  assert.equal(await shell.delete("/assets/js/vendor/motion-mini-15.0.3.js"), true);
  await query();
  assert.deepEqual(Array.from(messages.at(-1).available), ["/", "/biblioteca-offline/"]);

  await query(["/", "/assets/js/navigation-motion.mjs"]);
  assert.deepEqual(Array.from(messages.at(-1).available), ["/"]);
  await shell.delete("/assets/css/site.css");
  await query();
  assert.deepEqual(Array.from(messages.at(-1).available), []);
});

test("the legacy origin retains its own shell and serves localized pages offline", async () => {
  const worker = createWorker(LEGACY_ORIGIN);
  await worker.dispatch("install");
  await worker.dispatch("activate");
  worker.setOffline(true);
  for (const pathname of ["/", "/en/", "/es/", "/curriculo/"]) {
    const response = await worker.dispatch("fetch", worker.request(pathname));
    assert.equal(await response.text(), "shell:" + pathname);
  }
  const shell = await worker.caches.open(SHELL_CACHE);
  assert.ok(await shell.match(LEGACY_ORIGIN + "/"));
  assert.equal(await shell.match(ORIGIN + "/"), undefined);
});

test("updated worker uses isolated caches until activation, then removes old revisions", async () => {
  const worker = createWorker();
  const oldShell = await worker.caches.open("rodrigo-portfolio-pwa-shell-2026-11-20.1");
  await oldShell.put(ORIGIN + "/", new Response("old-html"));
  const oldRuntime = await worker.caches.open("rodrigo-portfolio-pwa-runtime-2026-11-20.1");
  await oldRuntime.put(ORIGIN + "/", new Response("old-runtime-html"));
  await oldRuntime.put(ORIGIN + "/publicacoes/", new Response("retired-catalog"));

  await worker.dispatch("install");
  const activeNames = await worker.caches.keys();
  assert.ok(activeNames.includes("rodrigo-portfolio-pwa-shell-2026-11-20.1"),
    "install must not modify the active worker caches");
  assert.equal(await (await oldRuntime.match(ORIGIN + "/")).text(), "old-runtime-html");
  assert.ok(activeNames.includes(SHELL_CACHE));

  await worker.dispatch("activate");
  const names = await worker.caches.keys();
  assert.ok(!names.includes("rodrigo-portfolio-pwa-shell-2026-11-20.1"));
  assert.ok(!names.includes("rodrigo-portfolio-pwa-runtime-2026-11-20.1"));
  worker.setOffline(true);
  const offlineHome = await worker.dispatch("fetch", worker.request("/"));
  assert.equal(await offlineHome.text(), "shell:/",
    "previous runtime HTML must not override the new application's shell");
  const retired = await worker.dispatch("fetch", worker.request("/publicacoes/index.html"));
  assert.equal(await retired.text(), "shell:/offline.html");
  for (const [legacy, target] of [["/en/publications/", "/en/articles/"], ["/es/publicaciones/index.html", "/es/articulos/"]]) {
    const redirect = await worker.dispatch("fetch", worker.request(legacy));
    assert.equal(redirect.status, 301);
    assert.equal(redirect.headers.get("location"), ORIGIN + target);
  }
  for (const rss of ["/artigos/rss/", "/en/articles/rss/", "/es/articulos/rss/"]) {
    const response = await worker.dispatch("fetch", worker.request(rss));
    assert.equal(await response.text(), "shell:" + rss);
  }
});

test("query-bearing URLs do not silently resolve from the cache for a different URL", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  worker.setOffline(true);
  const response = await worker.dispatch("fetch", worker.request("/en/?format=print"));
  assert.equal(await response.text(), "shell:/en/offline.html");
});

test("network-first serves fresh institutional HTML and falls back to the installed revision", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  const req = worker.request("/en/");
  assert.match(await (await worker.dispatch("fetch", req)).text(), /^network:/);
  worker.setOffline(true);
  assert.equal(await (await worker.dispatch("fetch", req)).text(), "shell:/en/");
});

test("installed pages accept directory aliases and only the known notification language queries", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  worker.setOffline(true);
  for (const [path, expected] of [
    ["/en/services/index.html", "/en/services/"],
    ["/notificacoes/?lang=en", "/notificacoes/"],
    ["/privacidade-web-push/?lang=es", "/privacidade-web-push/"],
    ["/notificacoes/?extra=1&lang=en", "/offline.html"],
  ]) {
    const response = await worker.dispatch("fetch", worker.request(path));
    assert.equal(await response.text(), "shell:" + expected);
  }
  for (const path of ["/newsletter/feed.xml", "/artigos/feed.xml", "/en/articles/feed.xml",
    "/es/articulos/feed.xml", "/en/resume/rodrigo-de-oliveira.pdf", "/api/web-push/configuration"]) {
    assert.equal(await worker.dispatch("fetch", worker.request(path)), null);
  }
});

test("a byte-stable edition survives an online visit and activation without recreating a removed copy", async () => {
  const path = "/en/articles/saved-before-upgrade/";
  const body = "<html><main>Same published edition.</main></html>";
  const digest = createHash("sha256").update(body).digest("hex");
  const article = { url: path, sha256: digest, revision: "a".repeat(64), status: "published", assets: {} };
  const worker = createWorker(ORIGIN, [article]);
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  const type = { "content-type": "text/html" };
  await saved.put(path, new Response(body, { headers: {
    ...type, "x-pwa-saved-digest": article.sha256, "x-pwa-saved-revision": article.revision,
  } }));

  worker.setNetworkAsset(path, new Response(body, { headers: type }));
  const online = await worker.dispatch("fetch", worker.request(path));
  assert.equal(await online.text(), body, "the published bytes remain compatible with the previous worker");
  assert.ok(await saved.match(path), "the online visit must keep the saved edition");

  await worker.dispatch("activate");
  worker.setOffline(true);
  const offline = await worker.dispatch("fetch", worker.request(path));
  assert.equal(await offline.text(), body, "the installed worker opens the same saved edition");
  assert.equal((await saved.match(path)).headers.get("x-pwa-saved-revision"), article.revision,
    "rollback can still verify the previous revision");

  const catalog = JSON.stringify([article]);
  const blocked = worker.blockNextDigest(catalog);
  const activation = worker.dispatch("activate");
  await blocked.ready;
  await saved.delete(path);
  blocked.release();
  await activation;
  assert.equal(await saved.match(path), undefined, "activation must never recreate a removed reading");
});

test("an older shell may preserve verified downloads across navigation and CSP updates", async () => {
  const manifest = "/assets/data/authorial-articles.json";
  const routes = [
    "/artigos/bom-desenvolvedor-na-era-da-ia/",
    "/en/articles/good-software-developer-in-the-age-of-ai/",
    "/es/articulos/buen-desarrollador-en-la-era-de-la-ia/",
  ];
  const catalog = JSON.parse(read(manifest.slice(1))).filter((item) => routes.includes(item.url));
  assert.equal(catalog.length, routes.length);
  const worker = createWorker(ORIGIN, catalog);
  await worker.dispatch("install");
  worker.setSavedResponse(manifest, new Response(JSON.stringify(catalog), {
    headers: { "content-type": "application/json" },
  }));
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  const digest = (value) => createHash("sha256").update(value).digest("hex");
  const htmlType = { "content-type": "text/html" };
  const copies = new Map();
  for (const article of catalog) {
    const current = read(article.url.slice(1) + "index.html");
    const stricter = current.replace(" https://rodrioliveira.com/api/analytics/probe;", ";");
    const previous = article.language === "pt-BR"
      ? stricter.replace('<a href="/servicos/">', '<a href="/publicacoes/">Publicações externas</a><a href="/servicos/">')
      : stricter;
    assert.notEqual(previous, current);
    const assets = Object.keys(article.assets);
    for (const asset of assets) {
      await saved.put(asset, new Response(fs.readFileSync(path.join(ROOT, asset.slice(1))),
        { headers: { "content-type": "image/" + path.extname(asset).slice(1) } }));
    }
    copies.set(article.url, previous);
    await saved.put(article.url, new Response(previous, { headers: {
      ...htmlType, "x-pwa-saved-digest": digest(previous), "x-pwa-saved-revision": "a".repeat(64),
      "x-pwa-saved-assets": JSON.stringify(assets),
    } }));
    worker.setNetworkAsset(article.url, new Response(current, { headers: htmlType }));
  }

  await worker.dispatch("activate");
  for (const article of catalog) {
    const online = await worker.dispatch("fetch", worker.request(article.url));
    assert.equal(digest(await online.text()), article.sha256);
    assert.equal(await (await saved.match(article.url)).text(), copies.get(article.url));
  }
  let copiesReport;
  await worker.dispatch("message", undefined, {
    source: { url: ORIGIN + "/biblioteca-offline/" }, data: { type: "PWA_ARTICLE_COPIES" },
    ports: [{ postMessage(reply) { copiesReport = JSON.parse(JSON.stringify(reply)); } }],
  });
  assert.deepEqual(copiesReport.available, catalog.map(({ url, revision }) => [url, revision]));
  assert.deepEqual(copiesReport.stored, catalog.map(({ url }) => [url, "a".repeat(64)]));
  worker.setOffline(true);
  for (const article of catalog) {
    const offline = await worker.dispatch("fetch", worker.request(article.url));
    assert.equal(await offline.text(),
      copies.get(article.url).replace('<a href="/publicacoes/">Publicações externas</a>', ""));
  }

  const edited = catalog[0];
  const incompatible = copies.get(edited.url) + "<!-- Different article bytes -->";
  const headers = new Headers((await saved.match(edited.url)).headers);
  headers.set("x-pwa-saved-digest", digest(incompatible));
  await saved.put(edited.url, new Response(incompatible, { headers }));
  worker.setOffline(false);
  await worker.dispatch("activate");
  assert.equal(await saved.match(edited.url), undefined, "edits beyond the probe permission remain incompatible");
});

test("WebMCP uses one verified shell revision during publication, rollback and offline fallback", async () => {
  const worker = createWorker();
  const entry = "/assets/js/webmcp.js";
  const leaf = "/assets/js/webmcp-articles-data.mjs";
  const expected = read(leaf.slice(1)).replace(/\r\n/g, "\n");
  const script = (body) => new Response(body, { headers: { "content-type": "text/javascript" } });
  const request = (file) => worker.request(file, "cors", "script");
  const serve = (file) => worker.dispatch("fetch", request(file));
  const shell = await worker.caches.open(SHELL_CACHE);

  worker.setNetworkAsset(entry, script(read(entry.slice(1))));
  assert.equal(await (await serve(entry)).text(), read(entry.slice(1)), "serve verified online entry");
  await shell.put(leaf, script(expected));
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  await runtime.put(leaf, script("An unrelated runtime revision"));
  worker.setNetworkAsset(leaf, script("A temporarily different published revision"));
  assert.equal(await (await serve(leaf)).text(), expected, "serve leaf from the same shell as the entry");
  worker.setServerStatus(404);
  assert.equal(await (await serve(leaf)).text(), expected, "retain verified leaf while a publication is partial");
  worker.setOffline(true);
  assert.equal(await (await serve(leaf)).text(), expected, "serve verified leaf offline");
  await shell.put(leaf, script("A damaged shell copy"));
  assert.equal((await serve(leaf)).type, "error", "never use a damaged or unrelated cached leaf");
});

test("HTTP 200 with a stalled body must time out and use cached content", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  const visitedPage = worker.request("/case-studies/adr-guard/");
  assert.match(await (await worker.dispatch("fetch", visitedPage)).text(), /^network:/);

  worker.setStalledBody(true);
  const institutional = await worker.dispatch("fetch", worker.request("/en/"));
  assert.equal(await institutional.text(), "shell:/en/", "timeout should serve the installed institutional page");
  const cached = await worker.dispatch("fetch", visitedPage);
  assert.match(await cached.text(), /^network:/,
    "timeout should serve the previously visited page");
  assert.equal(worker.responseWasAborted, true,
    "deadline should abort the stalled response stream");

  const unvisitedPage = worker.request("/en/case-studies/unvisited/");
  const fallback = await worker.dispatch("fetch", unvisitedPage);
  assert.equal(await fallback.text(), "shell:/en/offline.html");
});

test("transient 5xx failures use cached HTML or a localized fallback, not a false 404", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  await worker.dispatch("fetch", worker.request("/en/"));
  worker.setServerStatus(503);

  const previouslyViewed = await worker.dispatch("fetch", worker.request("/en/"));
  assert.equal(await previouslyViewed.text(), "shell:/en/",
    "a temporary server failure should not replace a known-good cached page");

  const neverViewed = await worker.dispatch("fetch", worker.request("/es/case-studies/unknown/"));
  assert.equal(await neverViewed.text(), "shell:/es/offline.html");

  worker.setServerStatus(404);
  const missingPage = await worker.dispatch("fetch", worker.request("/es/case-studies/unknown/"));
  assert.equal(missingPage.status, 404, "a valid 404 must not become a success response");
});

test("a missing navigation remains uncached and can become a valid page", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const request = worker.request("/en/not-yet-published/");
  const directErrorDocument = worker.request("/404.html");
  const runtime = await worker.caches.open(RUNTIME_CACHE);

  worker.setServerStatus(404);
  assert.equal((await worker.dispatch("fetch", request)).status, 404);
  assert.equal(await runtime.match(request.url), undefined);

  worker.setOffline(true);
  assert.equal(await (await worker.dispatch("fetch", request)).text(), "shell:/en/offline.html");

  worker.setOffline(false);
  worker.setServerStatus(200);
  assert.equal((await worker.dispatch("fetch", request)).status, 200);
  assert.equal((await runtime.match(request.url)).status, 200);
  assert.equal((await worker.dispatch("fetch", directErrorDocument)).status, 200);
  assert.equal(await runtime.match(directErrorDocument.url), undefined);
});

test("private and no-store responses must not enter runtime cache", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  worker.setCacheControl("private, no-store");
  const request = worker.request("/servicos/");
  const response = await worker.dispatch("fetch", request);
  assert.equal(response.status, 200);
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.equal(await runtime.match(request.url), undefined);
});

test("offline fallback cannot be shadowed by an unrelated cache", async () => {
  const worker = createWorker();
  const other = await worker.caches.open("unrelated-cache");
  await other.put(ORIGIN + "/en/offline.html", new Response("unexpected content"));
  await worker.dispatch("install");
  worker.setOffline(true);
  const response = await worker.dispatch("fetch", worker.request("/en/never-seen/"));
  assert.equal(await response.text(), "shell:/en/offline.html");
});

test("unknown offline navigation uses PT/EN/ES fallback", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  worker.setOffline(true);
  for (const [pathname, expected] of [
    ["/not-visited/", "shell:/offline.html"],
    ["/en/not-visited/", "shell:/en/offline.html"],
    ["/en", "shell:/en/offline.html"],
    ["/es/not-visited/", "shell:/es/offline.html"],
    ["/es", "shell:/es/offline.html"]
  ]) {
    const response = await worker.dispatch("fetch", worker.request(pathname));
    assert.equal(await response.text(), expected);
  }
});

test("only same-origin GET navigations and assets are intercepted", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  for (const req of [
    { url: "https://external.example/", method: "GET", mode: "navigate", destination: "document" },
    { url: ORIGIN + "/submit", method: "POST", mode: "navigate", destination: "document" },
    worker.request("/curriculo/rodrigo-de-oliveira.pdf"),
    worker.request("/robots.txt", "no-cors", "")
  ]) {
    assert.equal(await worker.dispatch("fetch", req), null);
  }
});

test("the Worker returns only the current resume's public PDF bytes by message", async () => {
  const worker = createWorker();
  const directory = "/en/resume/";
  const filename = "rodrigo-de-oliveira.pdf";
  const request = ORIGIN + directory + filename;
  const reply = async (source, origin = ORIGIN) => {
    const messages = [];
    await worker.dispatch("message", undefined, {
      origin, source: { url: ORIGIN + source },
      data: { type: "PWA_RESUME_PDF", url: "https://external.example/file.pdf" },
      ports: [{ postMessage(value) { messages.push(value); } }],
    });
    return messages;
  };
  worker.setNetworkAsset(directory + filename,
    new Response("%PDF-1.7 fixture", { headers: { "content-type": "application/pdf" } }));
  const [bytes] = await reply(directory + "index.html");
  assert.equal(Buffer.from(bytes).toString(), "%PDF-1.7 fixture");
  assert.equal(worker.resumePdfRequests.length, 1);
  const [observed] = worker.resumePdfRequests;
  assert.equal(observed.request, request);
  assert.equal(observed.options.credentials, "omit");
  assert.equal(observed.options.redirect, "error");
  assert.deepEqual(await reply("/en/"), [null]);
  assert.deepEqual(await reply(directory, "https://external.example"), []);
  assert.equal(worker.resumePdfRequests.length, 1);

  worker.setNetworkAsset(directory + filename, new Response("not a PDF"));
  assert.deepEqual(await reply(directory), [null]);
  worker.setOffline(true);
  assert.deepEqual(await reply(directory), [null]);
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.equal(await runtime.match(request), undefined);
});

test("analytics probe and transport require a cycle, fresh edge state and current document consent", async () => {
  const worker = createWorker();
  const client = worker.addWindow(ORIGIN + "/");
  const protocol = "portfolio-analytics-v1";
  const state = "/api/analytics/state";
  const origin = "https://www.google-analytics.com";
  const calls = [];
  const receipts = [];
  let decision = true;
  let documentUnreachable = false;
  const allowed = () => new Response(null, { status: 204, headers: {
    "cache-control": "no-store", "x-portfolio-analytics": protocol,
  } });
  let edge = allowed;
  let transport = () => new Response(null, { status: 204 });
  client.postMessage = (message, ports) => {
    if (ports && documentUnreachable) throw new Error("synthetic document communication failure");
    client.messages.push(message);
    if (ports) {
      assert.equal(message.action, "consent");
      receipts.push(message.cycle);
      ports[0].postMessage(decision);
      ports[0].close();
    }
  };
  worker.setAnalyticsNetwork((request, options) => {
    const url = typeof request === "string" ? request : request.url;
    calls.push(url);
    assert.equal(options.credentials, "omit");
    assert.equal(options.cache, "no-store");
    assert.equal(options.redirect, "error");
    assert.equal(options.referrerPolicy, "no-referrer");
    return url === state ? edge() : transport();
  });
  const dispatch = (request, clientId = client.id) => worker.dispatch("fetch", request, { clientId });
  const probe = { ...worker.request("/api/analytics/probe", "no-cors", ""), method: "POST", keepalive: true, headers: new Headers() };
  const collect = worker.request(origin + "/g/collect?tid=G-2FV9XXP4RE", "no-cors", "");
  const tag = worker.request("https://www.googletagmanager.com/gtag/js?id=G-2FV9XXP4RE", "no-cors", "script");
  assert.equal((await dispatch({ ...probe, keepalive: false })).status, 404);
  assert.equal((await dispatch(probe, "")).status, 404);
  assert.equal((await dispatch(collect)).type, "error");
  assert.equal(client.messages[0].reason, "cycle-unavailable");
  assert.equal(client.messages[1], protocol + "-stop");
  assert.deepEqual(calls, []);
  const response = await dispatch(probe);
  assert.equal(response.headers.get("x-portfolio-analytics"), protocol);
  assert.equal(response.headers.get("x-portfolio-analytics-protocol"), "3");
  const cycle = response.headers.get("x-portfolio-analytics-cycle");
  assert.ok(cycle);
  assert.equal((await dispatch(tag)).status, 204);
  assert.equal((await dispatch(collect)).status, 204);
  assert.deepEqual(calls, [state, state, tag.url, state, collect.url]);
  assert.deepEqual(receipts, [cycle, cycle]);

  for (const invalid of [
    { ...tag, url: tag.url + "&extra=1" },
    { ...collect, url: collect.url + "&tid=G-2FV9XXP4RE" },
    { ...collect, method: "PUT" },
    { ...collect, destination: "script" },
  ]) assert.equal((await dispatch(invalid)).type, "error");
  assert.equal((await dispatch(collect, "closed-client")).type, "error");
  assert.equal(calls.length, 5);
  edge = () => new Response(null, { status: 204, headers: {
    "cache-control": "public, max-age=600", "x-portfolio-analytics": protocol,
  } });
  assert.equal((await dispatch(collect)).type, "error");
  assert.equal(receipts.length, 2);
  assert.equal(client.messages.at(-1).reason, "edge-response");
  assert.equal(client.messages.at(-1).cycle, cycle);

  edge = allowed;
  await dispatch(probe);
  decision = "consent-revoked";
  assert.equal((await dispatch(collect)).type, "error");
  assert.equal(receipts.length, 3);
  assert.equal(calls.at(-1), state);
  assert.equal(client.messages.at(-1).reason, "consent-revoked");
  await dispatch(probe);
  documentUnreachable = true;
  assert.equal((await dispatch(collect)).type, "error");
  assert.equal(calls.at(-1), state);
  assert.equal(client.messages.at(-1).reason, "document-communication");
  documentUnreachable = false;
  decision = true;
  await dispatch(probe);
  transport = () => { throw new TypeError("synthetic offline transport"); };
  assert.equal((await dispatch(collect)).type, "error");
  assert.equal(calls.at(-1), collect.url);
  assert.equal(client.messages.at(-1).reason, "transport-unreachable");
  assert.equal(await worker.caches.match(state), undefined);
});

test("a new analytics probe cannot authorize a transport already waiting on the edge", async () => {
  const worker = createWorker();
  const client = worker.addWindow(ORIGIN + "/");
  client.postMessage = (_, ports) => {
    ports?.[0].postMessage(true);
    ports?.[0].close();
  };
  const probe = { ...worker.request("/api/analytics/probe", "no-cors", ""), method: "POST", keepalive: true, headers: new Headers() };
  const collect = worker.request("https://www.google-analytics.com/g/collect?tid=G-2FV9XXP4RE", "no-cors", "");
  const dispatch = (request) => worker.dispatch("fetch", request, { clientId: client.id });
  const allowed = () => new Response(null, { status: 204, headers: {
    "cache-control": "no-store", "x-portfolio-analytics": "portfolio-analytics-v1",
  } });
  const entered = Promise.withResolvers();
  const pendingEdge = Promise.withResolvers();
  let reads = 0;
  let deliveries = 0;
  worker.setAnalyticsNetwork((request) => {
    if (request === "/api/analytics/state") {
      if (++reads !== 2) return allowed();
      entered.resolve();
      return pendingEdge.promise;
    }
    deliveries++;
    return new Response(null, { status: 204 });
  });
  assert.equal((await dispatch(probe)).status, 204);
  const pending = dispatch(collect);
  await entered.promise;
  assert.equal((await dispatch(probe)).status, 204);
  pendingEdge.resolve(allowed());
  assert.equal((await pending).type, "error");
  assert.equal(deliveries, 0);
  assert.equal((await dispatch(collect)).status, 204);
  assert.equal(deliveries, 1);
});

for (const stage of ["edge", "consent", "transport", "probe"]) {
  test(`analytics revocation cancels the old cycle while ${stage} is pending`, async () => {
    const worker = createWorker();
    const client = worker.addWindow(ORIGIN + "/");
    const other = worker.addWindow(ORIGIN + "/en/");
    const protocol = "portfolio-analytics-v1";
    const allowed = () => new Response(null, { status: 204, headers: {
      "cache-control": "no-store", "x-portfolio-analytics": protocol,
    } });
    const entered = Promise.withResolvers();
    const stalled = Promise.withResolvers();
    let stageToStall;
    let forwarded = 0;
    let finishConsent;
    let operation;
    client.postMessage = (_message, ports) => {
      if (!ports) return;
      const reply = () => {
        ports[0].postMessage(true);
        ports[0].close();
      };
      if (stageToStall === "consent") {
        finishConsent = reply;
        entered.resolve();
      } else reply();
    };
    worker.setAnalyticsNetwork((request, { signal }) => {
      const edge = request === "/api/analytics/state";
      if (!edge) forwarded++;
      if (edge ? ["edge", "probe"].includes(stageToStall) : stageToStall === "transport") {
        operation = signal;
        entered.resolve();
        return stalled.promise;
      }
      return edge ? allowed() : new Response(null, { status: 204 });
    });
    const dispatch = (request) => worker.dispatch("fetch", request, { clientId: client.id });
    const collect = worker.request("https://www.google-analytics.com/g/collect?tid=G-2FV9XXP4RE", "no-cors", "");
  const probe = { ...worker.request("/api/analytics/probe", "no-cors", ""), method: "POST", keepalive: true, headers: new Headers() };
    const initial = await dispatch(probe);
    const cycle = initial.headers.get("x-portfolio-analytics-cycle");
    assert.ok(cycle);
    const recovery = new AbortController();
    stageToStall = stage;
    const pending = dispatch(stage === "probe" ? { ...probe, signal: recovery.signal } : collect);
    await entered.promise;
    const revoke = (source, id = cycle) => worker.dispatch("message", undefined, {
      source, data: { type: protocol, action: "cancel", cycle: id },
    });
    await revoke(other);
    await revoke(client, "unrelated-cycle");
    if (operation) assert.equal(operation.aborted, false);
    await revoke(client);
    if (stage === "probe") recovery.abort();
    if (operation) assert.equal(operation.aborted, true);
    if (stage === "consent") {
      assert.equal((await pending).type, "error");
      finishConsent();
    } else {
      stalled.resolve(stage === "transport" ? new Response(null, { status: 204 }) : allowed());
      const response = await pending;
      if (stage === "probe") assert.equal(response.status, 404);
      else assert.equal(response.type, "error");
    }
    assert.equal((await dispatch(collect)).type, "error");
    assert.equal(forwarded, Number(stage === "transport"));
  });
}

test("gateway requests bypass the worker cache and offline fallback", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  worker.setOffline(true);
  for (const request of [
    worker.request("/api/web-push/config"),
    { url: ORIGIN + "/api/web-push/config", method: "GET", mode: "navigate", destination: "document" },
    { url: ORIGIN + "/api/subscriptions", method: "POST", mode: "cors", destination: "" },
    { url: ORIGIN + "/api/subscriptions", method: "DELETE", mode: "cors", destination: "" }
  ]) {
    assert.equal(await worker.dispatch("fetch", request), null);
  }
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.ok((await runtime.keys()).every((key) => !key.includes("/api/")));
});

test("only the exact authorial catalogs accept validated offline filter URLs", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  for (const route of ["/artigos/", "/en/articles/", "/es/articulos/",
    "/artigos/exemplo/", "/en/articles/example/", "/es/articulos/ejemplo/"]) {
    const response = await worker.dispatch("fetch", worker.request(route));
    assert.equal(response.status, 200);
  }
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.ok((await runtime.keys()).every((key) => !/\/(?:artigos|articles|articulos)\//.test(key)));
  for (const route of ["/artigos/", "/en/articles/", "/es/articulos/"]) {
    const filtered = worker.request(route + "?q=C%23&tag=ddd&status=favorites");
    worker.setServerStatus(404);
    assert.equal((await worker.dispatch("fetch", filtered)).status, 404);
    worker.setServerStatus(503);
    assert.match(await (await worker.dispatch("fetch", filtered)).text(), /^shell:/);
    worker.setOffline(true);
    assert.match(await (await worker.dispatch("fetch", filtered)).text(), /^shell:/);
    assert.equal((await worker.dispatch("fetch", worker.request(route + "?tag=unknown"))).type, "error");
    for (const query of ["?x=1", "?q=x&q=y", "?q=%00", "?q=%ff", "?q=%zz", "?tag=%2F", "?q=" + "x".repeat(161)]) {
      assert.equal(await worker.dispatch("fetch", worker.request(route + query)), null);
    }
    worker.setOffline(false);
  }
  const shell = await worker.caches.open(SHELL_CACHE);
  await shell.delete("/en/articles/");
  worker.setOffline(true);
  assert.equal((await worker.dispatch("fetch", worker.request("/en/articles/?q=C%23"))).type, "error");
});

test("offline library status URLs use only the verified shell for their route", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const shell = await worker.caches.open(SHELL_CACHE);
  for (const route of ["/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/"]) {
    const filtered = [route, route + "index.html"].map((path) => worker.request(path + "?status=favorites"));
    worker.setServerStatus(404);
    for (const request of filtered) assert.equal((await worker.dispatch("fetch", request)).status, 404);
    worker.setOffline(true);
    const expected = await (await shell.match(route)).text();
    assert.equal(await shell.match(route + "index.html"), undefined);
    for (const request of [...filtered, worker.request(route + "index.html")]) {
      assert.equal(await (await worker.dispatch("fetch", request)).text(), expected);
    }
    const invalid = await worker.dispatch("fetch", worker.request(route + "index.html?query=favorites"));
    assert.ok(!(await invalid.text()).includes(route));
    await shell.put(route, new Response("Damaged shell"));
    for (const request of filtered) {
      const damaged = await worker.dispatch("fetch", request);
      assert.notEqual(await damaged.text(), "Damaged shell");
    }
    worker.setOffline(false);
  }
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.ok((await runtime.keys()).every((key) => !key.includes("?status=")));
});

test("published articles in three languages can be saved offline and withdrawn copies are purged", async () => {
  for (const route of ["/artigos/texto/", "/en/articles/text/", "/es/articulos/texto/"]) {
    const body = "<h1>Published article</h1>";
    const sha256 = createHash("sha256").update(body).digest("hex");
    const revision = createHash("sha256").update(sha256 + "{}").digest("hex");
    const catalog = [{ url: route, sha256, revision, assets: {}, status: "published" }];
    const worker = createWorker(ORIGIN, catalog);
    await worker.dispatch("install");
    worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify(catalog), {
      headers: { "content-type": "application/json" }
    }));
    worker.setSavedResponse(route, new Response(body, { headers: { "content-type": "text/html" } }));
    const client = worker.addWindow(ORIGIN + route);
    const replies = [];
    await worker.dispatch("message", undefined, {
      source: client, data: { type: "PWA_SAVE", path: route, assets: [], deadline: Date.now() + 32000 },
      ports: [{ postMessage(value) { replies.push(value); } }]
    });
    assert.equal(replies.at(-1).ok, true, route);
    worker.setOffline(true);
    assert.equal(await (await worker.dispatch("fetch", worker.request(route))).text(), body);
    worker.setOffline(false);
    worker.setSavedResponse("/assets/data/authorial-articles.json", new Response("[]", {
      headers: { "content-type": "application/json" }
    }));
    const nextWorker = createWorker();
    const saved = await (await worker.caches.open("rodrigo-portfolio-pwa-saved-v1")).match(route);
    await nextWorker.dispatch("install");
    nextWorker.setSavedResponse("/assets/data/authorial-articles.json", new Response("[]", {
      headers: { "content-type": "application/json" },
    }));
    const nextSaved = await nextWorker.caches.open("rodrigo-portfolio-pwa-saved-v1");
    await nextSaved.put(route, saved);
    await nextWorker.dispatch("activate");
    assert.equal(await nextSaved.match(route), undefined);
    await worker.dispatch("message", undefined, {
      source: client, data: { type: "PWA_SAVE", path: route, assets: [], deadline: Date.now() + 32000 },
      ports: [{ postMessage(value) { replies.push(value); } }]
    });
    assert.equal(replies.at(-1).ok, false, "withdrawn page must not be saved");
  }
});

test("an online article revision invalidates an older explicit offline copy", async () => {
  const route = "/en/articles/revised/";
  const worker = createWorker();
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(ORIGIN + route, new Response("<h1>Old version</h1>", {
    headers: { "content-type": "text/html", "x-pwa-saved-digest": createHash("sha256").update("<h1>Old version</h1>").digest("hex") }
  }));
  const response = await worker.dispatch("fetch", worker.request(route));
  assert.equal(response.status, 200);
  assert.equal(await saved.match(route), undefined);
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  assert.equal(await runtime.match(route), undefined);
});

test("catalog availability requires the verified manifest, revision, HTML and every saved image", async () => {
  const url = "/en/articles/verified/";
  const image = "/assets/cover.webp";
  const body = "<h1>Verified edition</h1>";
  const digest = (value) => createHash("sha256").update(value).digest("hex");
  const revision = "a".repeat(64);
  const worker = createWorker(ORIGIN, [{
    url, sha256: digest(body), revision, status: "published", assets: { [image]: digest("cover") },
  }]);
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  const storePage = (text, version = revision) => saved.put(url, new Response(text, { headers: {
    "content-type": "text/html", "x-pwa-saved-revision": version, "x-pwa-saved-digest": digest(body),
  } }));
  const catalog = worker.addWindow(ORIGIN + "/en/articles/?q=verified");
  const unrelated = worker.addWindow(ORIGIN + "/en/");
  const available = async (source = catalog) => {
    let answer;
    await worker.dispatch("message", undefined, {
      source, data: { type: "PWA_ARTICLE_COPIES" },
      ports: [{ postMessage(reply) { answer = JSON.parse(JSON.stringify(reply.available)); } }],
    });
    return answer;
  };
  assert.equal(await available(unrelated), undefined);
  await storePage(body);
  assert.deepEqual(await available(), [], "an absent image invalidates a copy");
  await saved.put(image, new Response("changed", { headers: { "content-type": "image/webp" } }));
  assert.deepEqual(await available(), []);
  await saved.put(image, new Response("cover", { headers: { "content-type": "image/webp" } }));
  await storePage(body, "b".repeat(64));
  assert.deepEqual(await available(), [], "an old revision must not appear");
  await storePage("damaged");
  assert.deepEqual(await available(), []);
  await storePage(body);
  assert.deepEqual(await available(), [[url, revision]]);
  await (await worker.caches.open(SHELL_CACHE)).delete("/assets/data/authorial-articles.json");
  assert.equal(await available(), null, "missing manifest makes verification unavailable");
});

test("a new publication cannot be saved against an older active shell", async () => {
  const page = "/en/articles/revised/";
  const body = "<h1>New edition</h1>";
  const item = { url: page, sha256: createHash("sha256").update(body).digest("hex"),
    revision: "b".repeat(64), assets: {}, status: "published" };
  const worker = createWorker(ORIGIN, [{ ...item, revision: "a".repeat(64) }]);
  await worker.dispatch("install");
  worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify([item]), {
    headers: { "content-type": "application/json" },
  }));
  worker.setSavedResponse(page, new Response(body, { headers: { "content-type": "text/html" } }));
  const source = worker.addWindow(ORIGIN + page);
  let result;
  await worker.dispatch("message", undefined, {
    source, data: { type: "PWA_SAVE", path: page, assets: [], deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { result = JSON.parse(JSON.stringify(value)); } }],
  });
  assert.deepEqual(result, { type: "PWA_SAVE_RESULT", ok: false, reason: "revision" });
  assert.equal(await (await worker.caches.open("rodrigo-portfolio-pwa-saved-v1")).match(page), undefined);
});

test("an intermediate shell does not discard a newer saved edition or its image", async () => {
  const page = "/en/articles/revised/";
  const asset = "/assets/edition.webp";
  const body = "<h1>Latest edition</h1>";
  const sha256 = (value) => createHash("sha256").update(value).digest("hex");
  const item = { url: page, sha256: sha256(body), revision: "b".repeat(64),
    assets: { [asset]: sha256("image") }, status: "published" };
  for (const response of [
    new Response(JSON.stringify([item]), { headers: { "content-type": "application/json" } }),
    new Response("", { status: 503 }),
  ]) {
    const worker = createWorker(ORIGIN, [{ ...item, revision: "a".repeat(64) }]);
    await worker.dispatch("install");
    worker.setSavedResponse("/assets/data/authorial-articles.json", response);
    const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
    await saved.put(page, new Response(body, { headers: {
      "content-type": "text/html", "x-pwa-saved-revision": item.revision, "x-pwa-saved-digest": item.sha256,
      "x-pwa-saved-assets": JSON.stringify([asset]),
    } }));
    await saved.put(asset, new Response("image", { headers: { "content-type": "image/webp" } }));
    await worker.dispatch("activate");
    assert.equal(await (await saved.match(page)).text(), body);
    assert.ok(await saved.match(asset));
    worker.setOffline(true);
    assert.equal(await (await worker.dispatch("fetch", worker.request(page))).text(), "shell:/en/offline.html");
  }
});

test("verification cannot report a saved copy after the request deadline", async () => {
  const page = "/en/articles/revised/";
  const body = "<h1>Verified edition</h1>";
  const item = { url: page, sha256: createHash("sha256").update(body).digest("hex"),
    revision: "b".repeat(64), assets: {}, status: "published" };
  const worker = createWorker(ORIGIN, [item]);
  await worker.dispatch("install");
  worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify([item]), {
    headers: { "content-type": "application/json" },
  }));
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(page, new Response(body, { headers: {
    "content-type": "text/html", "x-pwa-saved-revision": item.revision, "x-pwa-saved-digest": item.sha256,
  } }));
  const gate = worker.blockNextDigest(body);
  let reply;
  const deadline = Date.now() + 1000;
  const saving = worker.dispatch("message", undefined, {
    source: worker.addWindow(ORIGIN + page),
    data: { type: "PWA_SAVE", path: page, assets: [], deadline },
    ports: [{ postMessage(value) { reply = value; } }],
  });
  await gate.ready;
  worker.setCurrentTime(deadline);
  gate.release();
  await saving;
  assert.equal(reply.ok, false);
  assert.equal(await (await saved.match(page)).text(), body);
});

test("stalled article body falls back to its explicit saved copy before the deadline", async () => {
  const route = "/en/articles/offline/";
  const body = "<h1>Saved article</h1>";
  const sha256 = createHash("sha256").update(body).digest("hex");
  const revision = "f".repeat(64);
  const worker = createWorker(ORIGIN, [{ url: route, sha256, revision, assets: {}, status: "published" }]);
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(route, new Response(body, { headers: {
    "content-type": "text/html",
    "x-pwa-saved-digest": sha256, "x-pwa-saved-revision": revision
  } }));
  worker.setStalledBody(true);
  assert.equal(await (await worker.dispatch("fetch", worker.request(route))).text(), body);
  assert.ok(await saved.match(route), "a timeout must not delete the saved copy");
  assert.equal(worker.responseWasAborted, true);
});

test("activation uses the verified local manifest and a stalled live catalog cannot save a copy", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  worker.setStalledCatalog(true);
  await worker.dispatch("activate");
  assert.equal(worker.claimed, true);
  const route = "/artigos/offline/";
  const client = worker.addWindow(ORIGIN + route);
  const replies = [];
  await worker.dispatch("message", undefined, {
    source: client, data: { type: "PWA_SAVE", path: route, assets: [], deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { replies.push(value); } }]
  });
  assert.equal(replies.at(-1).ok, false);
});

test("online revalidation cannot delete an article saved during that navigation", async () => {
  const route = "/en/articles/concurrent/";
  const oldBody = "<h1>Old edition</h1>";
  const newBody = "<h1>New edition</h1>";
  const sha256 = createHash("sha256").update(newBody).digest("hex");
  const revision = createHash("sha256").update(sha256 + "{}").digest("hex");
  const catalog = [{ url: route, sha256, revision, assets: {}, status: "published" }];
  const worker = createWorker(ORIGIN, catalog);
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(route, new Response(oldBody, { headers: {
    "content-type": "text/html",
    "x-pwa-saved-digest": createHash("sha256").update(oldBody).digest("hex"),
    "x-pwa-saved-revision": "0".repeat(64)
  } }));
  worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify(catalog), {
    headers: { "content-type": "application/json" },
  }));
  worker.setSavedResponse(route, new Response(newBody, { headers: { "content-type": "text/html" } }));
  const gate = worker.blockNextDigest();
  const navigation = worker.dispatch("fetch", worker.request(route));
  await gate.ready;
  const client = worker.addWindow(ORIGIN + route);
  const replies = [];
  await worker.dispatch("message", undefined, {
    source: client, data: { type: "PWA_SAVE", path: route, assets: [], deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { replies.push(value); } }]
  });
  assert.equal(replies.at(-1).ok, true);
  gate.release();
  assert.equal((await navigation).status, 200);
  assert.equal(await (await saved.match(route)).text(), newBody);
});

test("article navigation does not wait for an unrelated offline save before serving 200 or 404", async () => {
  for (const status of [200, 404]) {
    const savingRoute = "/artigos/saving/";
    const visitingRoute = "/en/articles/visiting/";
    const savingBody = "<h1>Saving</h1>";
    const sha256 = createHash("sha256").update(savingBody).digest("hex");
    const revision = createHash("sha256").update(sha256 + "{}").digest("hex");
    const catalog = [{ url: savingRoute, sha256, revision, assets: {}, status: "published" }];
    const worker = createWorker(ORIGIN, catalog);
    await worker.dispatch("install");
    worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify(catalog), {
      headers: { "content-type": "application/json" },
    }));
    worker.setSavedResponse(savingRoute, new Response(savingBody, { headers: { "content-type": "text/html" } }));
    const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
    await saved.put(visitingRoute, new Response("<h1>Old version</h1>", { headers: {
      "content-type": "text/html",
      "x-pwa-saved-digest": createHash("sha256").update("<h1>Old version</h1>").digest("hex")
    } }));
    const gate = worker.blockNextDigest();
    const client = worker.addWindow(ORIGIN + savingRoute);
    const replies = [];
    const saving = worker.dispatch("message", undefined, {
      source: client, data: { type: "PWA_SAVE", path: savingRoute, assets: [], deadline: Date.now() + 32000 },
      ports: [{ postMessage(value) { replies.push(value); } }]
    });
    await gate.ready;
    worker.setServerStatus(status);
    const navigation = worker.dispatch("fetch", worker.request(visitingRoute), {}, false);
    let timer;
    let response;
    let pending;
    try {
      response = await Promise.race([
        navigation,
        new Promise((resolve) => { timer = setTimeout(() => resolve(null), 500); })
      ]);
      pending = worker.lastPending;
    } finally {
      clearTimeout(timer);
      gate.release();
    }
    await saving;
    assert.equal(replies.at(-1).ok, true);
    if (!response) {
      await navigation;
      assert.fail(`${status} navigation waited for an unrelated savedWrite`);
    }
    assert.equal(response.status, status);
    if (status === 200) assert.match(await response.text(), /^network:/);
    await Promise.all(pending);
    assert.equal(await saved.match(visitingRoute), undefined, "the observed stale copy must be invalidated");
  }
});

test("failed article replacement restores its earlier page and shared image", async () => {
  const route = "/artigos/revisado/";
  const asset = "/assets/images/shared.webp";
  const oldPage = "<h1>Earlier edition</h1>";
  const oldImage = "old-image";
  const newPage = "<h1>New edition</h1>";
  const newImage = "new-image";
  const sha256 = createHash("sha256").update(newPage).digest("hex");
  const revision = createHash("sha256").update(newImage).digest("hex");
  const catalog = [{ url: route, sha256, revision, assets: { [asset]: revision }, status: "published" }];
  const worker = createWorker(ORIGIN, catalog);
  await worker.dispatch("install");
  worker.setSavedResponse("/assets/data/authorial-articles.json", new Response(JSON.stringify(catalog), {
    headers: { "content-type": "application/json" },
  }));
  worker.setSavedResponse(route, new Response(newPage, { headers: { "content-type": "text/html" } }));
  worker.setSavedResponse(asset, new Response(newImage, { headers: { "content-type": "image/webp" } }));
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(route, new Response(oldPage, { headers: {
    "content-type": "text/html", "x-pwa-saved-revision": "0".repeat(64),
    "x-pwa-saved-size": String(oldPage.length)
  } }));
  await saved.put(asset, new Response(oldImage, { headers: {
    "content-type": "image/webp", "x-pwa-saved-size": String(oldImage.length)
  } }));
  const client = worker.addWindow(ORIGIN + route);
  const replies = [];
  worker.failNextSavedPagePut();
  await worker.dispatch("message", undefined, {
    source: client, data: { type: "PWA_SAVE", path: route, assets: [asset], deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { replies.push(value); } }]
  });
  assert.equal(replies.at(-1).ok, false);
  assert.equal(await (await saved.match(route)).text(), oldPage);
  assert.equal(await (await saved.match(asset)).text(), oldImage);
});

test("runtime entries are bounded and URLs with query strings are never cached", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  for (let i = 0; i < 70; i += 1) {
    await worker.dispatch("fetch", worker.request("/case-studies/item-" + i + "/"));
  }
  await worker.dispatch("fetch", worker.request("/en/?utm_source=test"));
  const runtime = await worker.caches.open(RUNTIME_CACHE);
  const keys = await runtime.keys();
  assert.equal(keys.length, 64);
  assert.ok(keys.every((key) => !key.includes("?")));
});


test("PWA and Apple touch icons are PNGs with the declared dimensions", () => {
  const manifest = JSON.parse(read("site.webmanifest"));
  const icons = new Map(manifest.icons.map(icon => [icon.src.slice(1), icon.sizes]));
  for (const file of htmlPages) {
    for (const match of read(file).matchAll(/<link rel="apple-touch-icon" sizes="(\d+x\d+)" href="\/([^"]+)">/g)) {
      icons.set(match[2], match[1]);
    }
  }
  assert.equal(icons.size, 7);
  for (const [file, size] of icons) {
    const png = fs.readFileSync(path.join(ROOT, file));
    assert.deepEqual([...png.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10], file);
    assert.equal(png.toString("ascii", 12, 16), "IHDR", file);
    assert.equal(png.readUInt32BE(16) + "x" + png.readUInt32BE(20), size, file);
  }
  assert.equal(manifest.icons.find(icon => icon.purpose === "maskable")?.sizes, "512x512");
});

test("selected Apple startup images use the existing mark with exact portrait dimensions", () => {
  const targets = [
    ["iphone-14-pro-portrait.png", 1179, 2556, "device-width: 393px", "device-height: 852px", "pixel-ratio: 3"],
    ["ipad-pro-12-9-portrait.png", 2048, 2732, "device-width: 1024px", "device-height: 1366px", "pixel-ratio: 2"]
  ];
  for (const [file, width, height, deviceWidth, deviceHeight, ratio] of targets) {
    const png = fs.readFileSync(path.join(ROOT, "assets/brand", file));
    assert.deepEqual([...png.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
    assert.equal(png.readUInt32BE(16), width);
    assert.equal(png.readUInt32BE(20), height);
    for (const html of ["index.html", "en/index.html", "es/index.html"]) {
      const source = read(html);
      assert.ok(source.includes(file));
      assert.ok(source.includes(deviceWidth) && source.includes(deviceHeight) && source.includes(ratio));
    }
  }
  const generator = read(".github/scripts/generate-pwa-startup.cjs");
  assert.ok(generator.includes("ro-architect-mark.svg"));
  assert.ok(read("assets/js/pwa-startup.js").includes("prefers-reduced-motion: reduce"));
});

test("startup mark is decorative only on a new standalone home navigation", () => {
  const script = read("assets/js/pwa-startup.js");
  const run = ({ standalone = true, reduced = false, path = "/", type = "navigate", referrer = "" } = {}) => {
    let animated = false;
    const symbol = {
      classList: { add() { animated = true; }, remove() {} },
      addEventListener() {}, getClientRects() { return [{}]; }
    };
    const matchMedia = (query) => ({ matches: query.includes("display-mode") ? standalone : reduced });
    vm.runInNewContext(script, {
      window: { matchMedia }, matchMedia,
      navigator: { standalone: false },
      document: { referrer, querySelector(selector) { return selector === ".brand-symbol-image" ? symbol : null; } },
      location: { pathname: path, origin: ORIGIN },
      performance: { getEntriesByType() { return [{ type }]; } },
      URL, setTimeout() {}
    });
    return animated;
  };
  assert.equal(run(), true);
  assert.equal(run({ standalone: false }), false);
  assert.equal(run({ reduced: true }), false);
  assert.equal(run({ type: "reload" }), false);
  assert.equal(run({ path: "/curriculo/" }), false);
  assert.equal(run({ referrer: ORIGIN + "/servicos/" }), false);
});

test("manifest keeps installed identity and references real shortcuts and screenshots", () => {
  const manifest = JSON.parse(read("site.webmanifest"));
  assert.equal(manifest.id, "/");
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.scope, "/");
  assert.equal(manifest.display, "standalone");
  assert.notEqual(new URL(manifest.id, ORIGIN).href, new URL(manifest.id, LEGACY_ORIGIN).href);
  for (const origin of [ORIGIN, LEGACY_ORIGIN]) {
    assert.equal(new URL(manifest.start_url, origin).href, origin + "/");
    assert.equal(new URL(manifest.scope, origin).href, origin + "/");
  }
  assert.match(manifest.background_color, /^#[0-9a-f]{6}$/i);
  assert.match(manifest.theme_color, /^#[0-9a-f]{6}$/i);
  assert.ok(manifest.description.length > 20);
  assert.equal(manifest.shortcuts.length, 4);
  for (const shortcut of manifest.shortcuts) {
    const url = new URL(shortcut.url, ORIGIN);
    assert.equal(url.origin, ORIGIN);
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1) + "index.html";
    assert.ok(fs.existsSync(path.join(ROOT, file)), shortcut.url);
    if (url.hash) assert.ok(read(file).includes('id="' + url.hash.slice(1) + '"'), shortcut.url);
    for (const icon of shortcut.icons) assert.ok(fs.existsSync(path.join(ROOT, icon.src.slice(1))));
  }
  assert.deepEqual(manifest.screenshots.map(item => item.form_factor), ["narrow", "wide"]);
  for (const screenshot of manifest.screenshots) {
    assert.ok(screenshot.label.length > 20);
    const jpeg = fs.readFileSync(path.join(ROOT, screenshot.src.slice(1)));
    assert.equal(jpeg.readUInt16BE(0), 0xffd8);
    let size;
    for (let at = 2; at < jpeg.length - 9;) {
      if (jpeg[at] !== 0xff) break;
      const marker = jpeg[at + 1];
      if ([0xc0, 0xc1, 0xc2].includes(marker)) {
        size = jpeg.readUInt16BE(at + 7) + "x" + jpeg.readUInt16BE(at + 5);
        break;
      }
      at += 2 + jpeg.readUInt16BE(at + 2);
    }
    assert.equal(size, screenshot.sizes, screenshot.src);
    assert.ok(jpeg.length < 200_000, "screenshot should stay small");
    assert.ok(!workerSource.includes(screenshot.src), "screenshots should not enter APP_SHELL");
  }
});

test("partial shell publication rejects new installation and preserves active cache", async () => {
  const worker = createWorker();
  await (await worker.caches.open("rodrigo-portfolio-pwa-shell-older")).put(ORIGIN + "/", new Response("old"));
  worker.setBadShellDigest(true);
  await assert.rejects(worker.dispatch("install"), /Shell revision mismatch/);
  assert.ok((await worker.caches.keys()).includes("rodrigo-portfolio-pwa-shell-older"));
  assert.ok(!(await worker.caches.keys()).includes(SHELL_CACHE));
});

test("shell resources with unexpected MIME cannot install", async () => {
  const worker = createWorker();
  worker.setBadShellMime(true);
  await assert.rejects(worker.dispatch("install"), /Shell revision mismatch/);
  assert.ok(!(await worker.caches.keys()).includes(SHELL_CACHE));
});

test("private shell responses cannot install", async () => {
  const worker = createWorker();
  worker.setPrivateShell(true);
  await assert.rejects(worker.dispatch("install"), /Shell revision mismatch/);
  assert.ok(!(await worker.caches.keys()).includes(SHELL_CACHE));
});

test("book shell requires the homologated enforcement header at the canonical origin", async () => {
  const worker = createWorker();
  const previous = "rodrigo-portfolio-pwa-shell-older";
  await (await worker.caches.open(previous)).put(ORIGIN + "/", new Response("previous"));
  const enforced = require("../security-edge-policy.json").htmlClasses.institutional.enforcementCsp;
  for (const value of ["", enforced.replace("; frame-ancestors 'none'", ""), enforced + ", " + enforced]) {
    worker.setBookCsp(value);
    await assert.rejects(worker.dispatch("install"), /Shell revision mismatch/);
    assert.deepEqual(await worker.caches.keys(), [previous]);
  }
  worker.setBookCsp(enforced.split(";").reverse().join(";"));
  await worker.dispatch("install");
  assert.ok((await worker.caches.keys()).includes(SHELL_CACHE));
});

test("mutable navigation ignores a potentially stale preload and sends one no-store fetch", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  await worker.dispatch("activate");
  assert.equal(worker.preloadEnabled, false);
  const response = await worker.dispatch("fetch", worker.request("/case-studies/adr-guard/"), {
    preloadResponse: Promise.resolve(new Response("preloaded", { headers: { "content-type": "text/html" } }))
  });
  assert.match(await response.text(), /^network:/);
  assert.equal(worker.fetchCount, 1);
});

test("editorial push sets a qualitative badge; manual tests and badge failures are isolated", async () => {
  const worker = createWorker();
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload()) });
  assert.equal(worker.badgeSet, 1);
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload({ kind: "manual-test" })) });
  assert.equal(worker.badgeSet, 1);
  await worker.dispatch("notificationclick", undefined, {
    notification: { tag: "new-article-pt-br", data: { url: ORIGIN + "/" }, close() {} }
  });
  assert.equal(worker.badgeCleared, 1);
  worker.setBadgeFails(true);
  await worker.dispatch("push", undefined, { data: pushData(validPushPayload()) });
  assert.equal(worker.notifications.length, 3);
});

test("visitor activation waits until other portfolio tabs close", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const first = worker.addWindow(ORIGIN + "/");
  const other = worker.addWindow(ORIGIN + "/en/");
  await worker.dispatch("message", undefined, { source: first, data: { type: "PWA_ACTIVATE" } });
  assert.equal(worker.skippedWaiting, false);
  assert.equal(first.messages[0].type, "PWA_ACTIVATION_DEFERRED");
  assert.equal(first.messages[0].reason, "tabs");
  worker.closeWindow(other);
  await worker.dispatch("message", undefined, { source: first, data: { type: "PWA_ACTIVATE" } });
  assert.equal(worker.skippedWaiting, true);
});

test("activation reports a damaged shell without suggesting nonexistent tabs", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const client = worker.addWindow(ORIGIN + "/");
  await (await worker.caches.open(SHELL_CACHE)).delete(ORIGIN + "/");
  await worker.dispatch("message", undefined, { source: client, data: { type: "PWA_ACTIVATE" } });
  assert.equal(client.messages[0].reason, "integrity");
  assert.equal(worker.skippedWaiting, false);
});

test("activation restores the update action when shell storage cannot open", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const client = worker.addWindow(ORIGIN + "/");
  const open = worker.caches.open;
  worker.caches.open = async (name) => {
    if (name === SHELL_CACHE) throw new Error("Storage unavailable");
    return open(name);
  };
  await worker.dispatch("message", undefined, { source: client, data: { type: "PWA_ACTIVATE" } });
  assert.equal(client.messages[0].reason, "integrity");
  assert.equal(worker.skippedWaiting, false);
});

test("slow runtime writes and oversized cloned bodies never delay a fresh response", async () => {
  const worker = createWorker();
  const release = worker.blockRuntimePut();
  const fresh = await Promise.race([
    worker.dispatch("fetch", worker.request("/servicos/"), {}, false),
    new Promise((_, reject) => setTimeout(() => reject(new Error("cache queue delayed network")), 500))
  ]);
  assert.match(await fresh.text(), /^network:/);
  release();

  const large = createWorker();
  large.setOversizedImage(true);
  const imageRequest = large.request("/assets/example.png", "no-cors", "image");
  const response = await Promise.race([
    large.dispatch("fetch", imageRequest, {}, false),
    new Promise((_, reject) => setTimeout(() => reject(new Error("clone cancellation delayed network")), 500))
  ]);
  assert.equal((await response.arrayBuffer()).byteLength, 600 * 1024);
  assert.equal(await (await large.caches.open(RUNTIME_CACHE)).match(imageRequest.url), undefined);
});

test("expired runtime entries fall back; quota failures do not break online navigation", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const page = worker.request("/case-studies/adr-guard/");
  await worker.dispatch("fetch", page);
  worker.setCurrentTime(Date.now() + 8 * 24 * 60 * 60 * 1000);
  worker.setOffline(true);
  assert.equal(await (await worker.dispatch("fetch", page)).text(), "shell:/offline.html");
  const another = createWorker();
  await another.dispatch("install");
  another.setQuotaFailure(true);
  assert.match(await (await another.dispatch("fetch", another.request("/servicos/"))).text(), /^network:/);
});

test("explicitly saved pages survive worker cache cleanup", async () => {
  const worker = createWorker();
  await worker.dispatch("install");
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  await saved.put(ORIGIN + "/case-studies/adr-guard/", new Response("saved-page"));
  await worker.dispatch("activate");
  worker.setOffline(true);
  assert.equal(await (await worker.dispatch("fetch", worker.request("/case-studies/adr-guard/"))).text(), "saved-page");
});

test("saved case study validates source, downloads local resources, and rejects partial content", async () => {
  const worker = createWorker();
  const pathname = "/case-studies/adr-guard/";
  const asset = "/assets/brand/example.png";
  const client = worker.addWindow(ORIGIN + pathname);
  const result = [];
  const message = (origin = ORIGIN, page = pathname, assets = [asset]) => worker.dispatch("message", undefined, {
    origin, source: client, data: { type: "PWA_SAVE", path: page, assets, deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { result.push(value); } }]
  });
  worker.setSavedResponse(pathname, new Response("<h1>Local study</h1>", {
    headers: { "content-type": "text/html" }
  }));
  worker.setSavedResponse(asset, new Response("PNG", { headers: { "content-type": "image/png" } }));
  await message("https://invalid.example");
  assert.equal(result.length, 0, "foreign origin must not reach the save handler");
  worker.setCurrentTime(Date.now() + 1000);
  await worker.dispatch("message", undefined, {
    source: client, data: { type: "PWA_SAVE", path: pathname, assets: [asset], deadline: Date.now() - 1 },
    ports: [{ postMessage(value) { result.push(value); } }]
  });
  assert.equal(result.at(-1).ok, false, "an expired queued request must not publish a saved page");
  assert.equal(await (await worker.caches.open("rodrigo-portfolio-pwa-saved-v1")).match(pathname), undefined);
  await message();
  assert.equal(result.at(-1).ok, true);
  const saved = await worker.caches.open("rodrigo-portfolio-pwa-saved-v1");
  assert.equal(await (await saved.match(pathname)).text(), "<h1>Local study</h1>");
  assert.deepEqual(JSON.parse((await saved.match(pathname)).headers.get("x-pwa-saved-assets")), [asset]);
  assert.equal(await (await saved.match(asset)).text(), "PNG");
  await message();
  assert.equal(result.at(-1).bytes, 0, "repeat saves reuse the explicit cache");
  await message(ORIGIN, "/case-studies/other/");
  assert.equal(result.at(-1).ok, false, "a page cannot save another page");

  const partial = createWorker();
  const otherClient = partial.addWindow(ORIGIN + pathname);
  partial.setSavedResponse(pathname, new Response("<h1>Local study</h1>", {
    headers: { "content-type": "text/html" }
  }));
  partial.setSavedResponse(asset, new Response("missing", { status: 404 }));
  const replies = [];
  await partial.dispatch("message", undefined, {
    source: otherClient, data: { type: "PWA_SAVE", path: pathname, assets: [asset], deadline: Date.now() + 32000 },
    ports: [{ postMessage(value) { replies.push(value); } }]
  });
  assert.equal(replies[0].ok, false);
  assert.equal(await (await partial.caches.open("rodrigo-portfolio-pwa-saved-v1")).match(pathname), undefined);
});
