"use strict";
const assert = require("node:assert/strict");
const { chromium, firefox, webkit } = require("playwright");
const fs = require("node:fs");
const http = require("node:http");
const { spawn } = require("node:child_process");

const browsers = { chromium, firefox, webkit };
const name = process.env.PWA_BROWSER;
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
if (!browsers[name]) throw new Error("Set PWA_BROWSER to chromium, firefox, or webkit");

// Playwright's emulated offline mode does not always block network fetches
// initiated inside Firefox's Service Worker. Stop the actual local server as
// well, so every engine exercises the same real network failure.
const pidFile = "/tmp/pwa-http.pid";
let serverPid = process.env.PWA_SERVER_PID ? Number(process.env.PWA_SERVER_PID) : null;
const pythonCommand = process.env.PWA_PYTHON || "python3";
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const serverResponds = () => new Promise((resolve) => {
  const request = http.get(origin + "/", (response) => {
    response.resume();
    resolve(response.statusCode >= 200 && response.statusCode < 400);
  });
  request.setTimeout(500, () => request.destroy());
  request.on("error", () => resolve(false));
});
const stopServer = async () => {
  const pid = serverPid || Number(fs.readFileSync(pidFile, "utf8").trim());
  process.kill(pid, "SIGTERM");
  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (!(await serverResponds())) return;
    await delay(100);
  }
  throw new Error("Local fixture server did not stop");
};
const restartServer = async () => {
  const server = spawn(pythonCommand, [".github/scripts/serve-test-site.py", "--port", "8765", "--bind", "127.0.0.1", "--directory", "."], {
    detached: true,
    stdio: "ignore"
  });
  server.unref();
  serverPid = server.pid;
  if (!process.env.PWA_SERVER_PID) fs.writeFileSync(pidFile, String(server.pid));
  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (await serverResponds()) return;
    await delay(100);
  }
  throw new Error("Local fixture server did not restart");
};


(async () => {
  const browser = await browsers[name].launch({
    headless: true,
    ...(name === "chromium" ? { args: ["--no-sandbox"] } : {})
  });
  try {
    const context = await browser.newContext({ serviceWorkers: "allow" });
    try {
      const page = await context.newPage();
      const pageErrors = [];
      let activeScenario = "inactive";
      let configurationAttempts = 0;
      const transportRequests = [];
      page.on("pageerror", (error) => pageErrors.push(error.message));
      await page.route("https://api.fixture.invalid/**", async (route) => {
        const request = route.request();
        const url = new URL(request.url());
        transportRequests.push({ method: request.method(), pathname: url.pathname, body: request.postData() });
        const headers = {
          "access-control-allow-origin": origin,
          "access-control-allow-headers": "content-type",
          "access-control-allow-methods": "GET,POST,DELETE,OPTIONS",
          "content-type": "application/json",
        };
        if (request.method() === "OPTIONS") {
          await route.fulfill({ status: 204, headers, body: "" });
          return;
        }
        if (url.pathname === "/web-push/config") {
          configurationAttempts += 1;
          const temporaryFailure = activeScenario === "configuration-recovery" && configurationAttempts === 1;
          await route.fulfill({
            status: temporaryFailure ? 503 : 200,
            headers,
            body: JSON.stringify(temporaryFailure
              ? { error: "temporary" }
              : { enabled: true, vapidPublicKey: "B".repeat(87) }),
          });
          return;
        }
        if (url.pathname === "/subscriptions" && request.method() === "POST") {
          await route.fulfill({
            status: activeScenario === "activation-error" ? 503 : 201,
            headers,
            body: JSON.stringify({
              subscriptionId: "sub_" + "A".repeat(43),
              cancellationCapability: "B".repeat(43),
              recoveryCapability: "C".repeat(43),
              expiresAtUtc: "2099-11-27T12:00:00Z",
            }),
          });
          return;
        }
        if (url.pathname === "/subscriptions" && request.method() === "DELETE") {
          await route.fulfill({ status: activeScenario === "backend-unavailable" ? 503 : 202, headers, body: "{}" });
          return;
        }
        await route.abort();
      });
      await page.route("https://func-portpush-dev-1350159615.azurewebsites.net/**", async (route) => {
        await route.fulfill({
          status: 200,
          headers: { "access-control-allow-origin": "*", "content-type": "application/json" },
          body: JSON.stringify({ enabled: false }),
        });
      });
      await page.addInitScript(() => {
        window.__webPushNativeCalls = { permission: 0, subscribe: 0, unsubscribe: 0 };
        if (typeof Notification !== "undefined") {
          try {
            Object.defineProperty(Notification, "requestPermission", {
              configurable: true,
              value: () => { window.__webPushNativeCalls.permission += 1; return Promise.resolve("denied"); }
            });
          } catch { /* browser-owned descriptor can be immutable */ }
        }
        if (typeof PushManager !== "undefined") {
          const originalSubscribe = PushManager.prototype.subscribe;
          PushManager.prototype.subscribe = function (...args) {
            window.__webPushNativeCalls.subscribe += 1;
            return originalSubscribe.apply(this, args);
          };
        }
        if (typeof PushSubscription !== "undefined") {
          const originalUnsubscribe = PushSubscription.prototype.unsubscribe;
          PushSubscription.prototype.unsubscribe = function (...args) {
            window.__webPushNativeCalls.unsubscribe += 1;
            return originalUnsubscribe.apply(this, args);
          };
        }
      });
      const fixture = origin + "/.github/scripts/fixtures/web-push-manual.html";
      const openScenario = async (scenario) => {
        activeScenario = scenario;
        configurationAttempts = 0;
        await page.goto(fixture + "?scenario=" + encodeURIComponent(scenario), { waitUntil: "load" });
        await page.waitForFunction(() => window.__webPushFixtureReady === true);
      };
      await openScenario("inactive");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "inactive");
      assert.equal(await page.locator("[data-web-push]").getAttribute("data-state"), "inactive");
      await page.locator("[data-web-push-consent-input]").check();
      assert.equal(await page.locator("[data-web-push-activate]").isDisabled(), true);
      await page.locator("[data-web-push-transfer-consent-input]").check();
      await page.locator("[data-web-push-activate]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      assert.deepEqual(await page.evaluate(() => window.__webPushNativeCalls), {
        permission: 0, subscribe: 0, unsubscribe: 0
      }, "manual fixture must not invoke native Web Push capabilities");
      assert.ok(transportRequests.some((request) => request.method === "POST" && request.pathname === "/subscriptions"),
        "activation must use the real browser transport against the controlled endpoint");

      await openScenario("active");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      await page.locator("[data-web-push-cancel]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "inactive");
      assert.ok(transportRequests.some((request) => request.method === "DELETE" && request.pathname === "/subscriptions"),
        "cancellation must use the real browser transport against the controlled endpoint");

      await openScenario("backend-unavailable");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      await page.locator("[data-web-push-cancel]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "cancel-pending-remote");

      await openScenario("recovery-required");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "recovery-required");
      await page.locator("[data-web-push-recovery-id]").fill("sub_" + "R".repeat(43));
      await page.locator("[data-web-push-recovery-capability]").fill("S".repeat(43));
      await page.locator("[data-web-push-recover]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "inactive");

      await openScenario("configuration-recovery");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "inactive");
      assert.equal(configurationAttempts, 2, "one bounded retry must recover a transient configuration failure");
      assert.equal(pageErrors.some((message) => /Illegal invocation/i.test(message)), false);

      await page.goto(origin + "/notificacoes/", { waitUntil: "load" });
      assert.equal(await page.locator("[data-web-push]").getAttribute("data-state"), "disabled");
      assert.equal(await page.locator("[data-web-push-activate]:visible").count(), 0);
      assert.deepEqual(await page.evaluate(() => window.__webPushNativeCalls), {
        permission: 0, subscribe: 0, unsubscribe: 0
      }, "public gate must not invoke native Web Push capabilities");
      assert.deepEqual(pageErrors, [], "browser scenarios must not raise uncaught errors");
      await page.unroute("https://api.fixture.invalid/**");
      await page.unroute("https://func-portpush-dev-1350159615.azurewebsites.net/**");
      if (process.env.PWA_WEB_PUSH_ONLY === "1") {
        console.log("PWA Web Push browser scenarios passed: " + name);
        return;
      }
      await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
      if (name === "chromium") {
        assert.equal(await page.evaluate(() => {
          try { document.createElement("div").innerHTML = "<b>untrusted</b>"; return false; }
          catch (error) { return error instanceof TypeError; }
        }), true, "Trusted Types CSP must reject raw HTML at injection sinks");
      }
      // One study page is deliberately absent from APP_SHELL: it must be
      // populated by the runtime cache rather than the install precache.
      for (const route of ["/", "/en/", "/es/", "/notificacoes/", "/case-studies/adr-guard/"]) {
        await page.goto(origin + route, { waitUntil: "domcontentloaded" });
        assert.notEqual(await page.locator("h1").count(), 0, "Online page must render " + route);
      }
      await context.setOffline(true);
      await stopServer();
      // One study page is deliberately absent from APP_SHELL: it must be
      // populated by the runtime cache rather than the install precache.
      for (const route of ["/", "/en/", "/es/", "/notificacoes/", "/case-studies/adr-guard/"]) {
        await page.goto(origin + route, { waitUntil: "domcontentloaded" });
        assert.equal(await page.locator("[data-pwa-offline]").count(), 0, "Visited page must be cached: " + route);
        const expectedTitle = route.includes("/case-studies/adr-guard/") ? "ADR Guard" : "Rodrigo";
        assert.ok((await page.title()).includes(expectedTitle), "Expected cached HTML for " + route);
      }
      for (const [route, lang] of [
        ["/case-studies/never-visited/", "pt-BR"],
        ["/en/case-studies/never-visited/", "en"],
        ["/es/case-studies/never-visited/", "es-419"]
      ]) {
        await page.goto(origin + route, { waitUntil: "domcontentloaded" });
        assert.equal(await page.locator("[data-pwa-offline]").count(), 1, "Fallback is required: " + route);
        assert.equal(await page.locator("html").getAttribute("lang"), lang);
      }
      await context.setOffline(false);
      // Change the server's HTML *after* the offline phase. Only a real
      // network response can contain this marker; cached HTML cannot.
      const homePath = require("node:path").resolve(__dirname, "../../index.html");
      const originalHtml = fs.readFileSync(homePath, "utf8");
      const updatedHtml = originalHtml.replace("</body>",
        '<span data-pwa-reconnected="network-fresh" hidden></span>\n</body>');
      assert.notEqual(updatedHtml, originalHtml, "HTML fixture must have a body");
      fs.writeFileSync(homePath, updatedHtml, "utf8");
      try {
        await restartServer();
        await page.goto(origin + "/", { waitUntil: "domcontentloaded" });
        assert.equal(await page.locator("[data-pwa-offline]").count(), 0);
        assert.equal(await page.locator('[data-pwa-reconnected="network-fresh"]').count(), 1,
          "after reconnecting, navigation must return newly published network HTML");
      } finally {
        fs.writeFileSync(homePath, originalHtml, "utf8");
      }
      await page.goto(origin + "/case-studies/adr-guard/", { waitUntil: "load" });
      await page.locator(".pwa-reading summary").click();
      const readingTab = await context.newPage();
      try {
        await readingTab.goto(origin + "/case-studies/dapper-fluentmap/", { waitUntil: "load" });
        await readingTab.locator(".pwa-reading summary").click();
        await Promise.all([
          page.locator(".pwa-reading > details > button").click(),
          readingTab.locator(".pwa-reading > details > button").click()
        ]);
        await page.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 2);
        await readingTab.reload({ waitUntil: "load" });
        await readingTab.locator(".pwa-reading summary").click();
        await readingTab.locator('.pwa-reading li:has(a[href="/case-studies/dapper-fluentmap/"]) button').click();
        await readingTab.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 1);
      } finally { await readingTab.close(); }
      await page.waitForFunction(() => document.querySelector(".pwa-reading [role=status]")?.textContent.includes("Disponível"));
      assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true);
      await context.setOffline(true);
      await stopServer();
      try {
        await page.goto(origin + "/case-studies/adr-guard/", { waitUntil: "domcontentloaded" });
        assert.ok((await page.title()).includes("ADR Guard"), "saved study must be available offline");
        await page.locator(".pwa-reading summary").click();
        assert.equal(await page.locator(".pwa-reading li a").count(), 1);
        await page.locator(".pwa-reading li button").click();
        assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), false);
      } finally {
        await context.setOffline(false);
        await restartServer();
      }
      await page.goto(origin + "/case-studies/adr-guard/", { waitUntil: "load" });
      await page.locator(".pwa-reading summary").click();
      await page.locator(".pwa-reading > details > button").click();
      await page.waitForFunction(() => document.querySelector(".pwa-reading [role=status]")?.textContent.includes("Disponível"));
      const secondTab = await context.newPage();
      const workerPath = require("node:path").resolve(__dirname, "../../sw.js");
      const originalWorker = fs.readFileSync(workerPath, "utf8");
      const revision = originalWorker.match(/const CACHE_VERSION = "([^"]+)";/)?.[1];
      assert.ok(revision);
      try {
        await secondTab.goto(origin + "/en/", { waitUntil: "load" });
        await secondTab.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
        fs.writeFileSync(workerPath, originalWorker.replace(
          `const CACHE_VERSION = "${revision}";`,
          `const CACHE_VERSION = "${revision}-fixture";`
        ), "utf8");
        await page.evaluate(async () => (await navigator.serviceWorker.getRegistration()).update());
        await page.locator(".pwa-update-notice").waitFor({ state: "visible", timeout: 20000 });
        await page.locator(".pwa-update-notice button").first().click();
        await page.waitForFunction(() => document.querySelector(".pwa-update-notice span")?.textContent.includes("Feche as outras abas"));
        await secondTab.close();
        await page.waitForTimeout(300);
        await Promise.all([
          page.waitForNavigation({ waitUntil: "domcontentloaded", timeout: 20000 }),
          page.locator(".pwa-update-notice button").first().click()
        ]);
        assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true,
          "saved content must survive an approved worker update");
      } finally {
        if (!secondTab.isClosed()) await secondTab.close();
        fs.writeFileSync(workerPath, originalWorker, "utf8");
      }
      console.log("PWA browser scenarios passed: " + name);
    } finally {
      await context.close();
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
