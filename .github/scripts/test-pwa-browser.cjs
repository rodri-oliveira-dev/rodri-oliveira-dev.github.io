"use strict";
const assert = require("node:assert/strict");
const { chromium, firefox, webkit } = require("playwright");
const fs = require("node:fs");
const http = require("node:http");
const { spawn } = require("node:child_process");
const path = require("node:path");

const browsers = { chromium, firefox, webkit };
const name = process.env.PWA_BROWSER;
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
const testRoot = process.env.PWA_TEST_ROOT || path.resolve(__dirname, "../..");
const bookRoutes = ["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"];
const bookDownloadsPath = path.join(testRoot, "assets/data/engenharia-dotnet-downloads.v1.json");
const bookDownloads = fs.existsSync(bookDownloadsPath) ? JSON.parse(fs.readFileSync(bookDownloadsPath, "utf8")) : null;
if (!browsers[name]) throw new Error("Set PWA_BROWSER to chromium, firefox, or webkit");

async function checkBookDownloads(page) {
  const metric = page.locator(".book-download-total");
  if (!bookDownloads) {
    assert.equal(await metric.count(), 0);
    return;
  }
  const language = await page.locator("html").getAttribute("lang");
  const number = new Intl.NumberFormat(language).format(bookDownloads.total);
  assert.equal(await metric.isVisible(), true);
  assert.equal(await metric.locator("strong").textContent(), number);
}

async function checkBookWebMCPDisclosure(page) {
  const disclosure = page.locator(".book-webmcp");
  const summary = disclosure.locator("summary");
  const link = disclosure.locator("a");
  const language = await page.locator("html").getAttribute("lang");
  assert.equal(await disclosure.getAttribute("open"), null);
  assert.equal(await summary.isVisible(), true);
  assert.equal(await link.isVisible(), false);
  await summary.press("Enter");
  assert.equal(await disclosure.locator("li:visible").count(), 5);
  assert.equal(await link.isVisible(), true);
  assert.equal(await link.getAttribute("href"), `/docs/webmcp.${language}.md`);
  await summary.press("Enter");
  assert.equal(await link.isVisible(), false);
}

// Playwright's emulated offline mode does not always block network fetches
// initiated inside Firefox's Service Worker. Stop the actual local server as
// well, so every engine exercises the same real network failure.
const pidFile = process.env.PWA_PID_FILE || "/tmp/pwa-http.pid";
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
  const server = spawn(pythonCommand, [".github/scripts/serve-test-site.py", "--port", new URL(origin).port, "--bind", "127.0.0.1", "--directory", testRoot], {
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
    // With progressive enhancement disabled, only the usable manual RSS
    // fallback is presented. Check the actual CSS, not just hidden attributes.
    const noScript = await browser.newContext({ javaScriptEnabled: false, serviceWorkers: "block" });
    const attachments = http.createServer((request, response) => {
      const name = path.posix.basename(request.url);
      response.writeHead(200, {
        "Content-Type": "application/octet-stream",
        "Content-Disposition": `attachment; filename="${name}"`,
      });
      response.end("Local attachment fixture");
    });
    try {
      await new Promise((resolve, reject) => {
        attachments.once("error", reject);
        attachments.listen(0, "127.0.0.1", resolve);
      });
      await noScript.route("https://github.com/**", (route) => route.fulfill({ body: "Local GitHub fixture" }));
      const page = await noScript.newPage();
      for (const route of bookRoutes) {
        await page.goto(origin + route, { waitUntil: "load" });
        await checkBookDownloads(page);
        assert.equal(await page.locator("#downloads noscript .book-connection").isVisible(), true);
        assert.equal(await page.locator("#author, .book-author").count(), 0);
        assert.equal(await page.locator("#license a").count(), 2);
        assert.equal(await page.locator(".book-areas details[open], #history details[open]").count(), 0);
        await page.emulateMedia({ media: "print" });
        const chapterLists = await page.locator(".book-area").evaluateAll((areas) => areas.map((area) => ({
          open: area.open,
          printable: getComputedStyle(area, "::details-content").contentVisibility === "visible"
            && area.querySelector(".book-area-content ul").getBoundingClientRect().height > 0,
        })));
        assert.ok(chapterLists.length > 0 && chapterLists.every(({ open, printable }) => !open && printable),
          "closed study areas must show their chapters in print: " + route);
        await page.emulateMedia({ media: "screen" });
        assert.equal(await page.locator(".book-area[open]").count(), 0);
        const areas = page.locator(".book-areas details > summary");
        await areas.nth(0).press("Enter");
        await areas.nth(1).press("Space");
        assert.equal(await page.locator(".book-areas details[open]").count(), 2);
        await areas.nth(0).press("Enter");
        assert.equal(await areas.nth(1).locator("..").getAttribute("open"), "");
        const provenance = page.locator('#history details:has(a[href$="/SHA256SUMS"])').first();
        if (await provenance.count()) {
          await provenance.locator("summary").press("Enter");
          assert.equal(await provenance.locator('a[href$="/SHA256SUMS"]').isVisible(), true);
        }
        assert.equal(await page.locator(".book-rss > button").isHidden(), true, "inert copy button: " + route);
        const fallback = page.locator(".book-rss > details[data-rss-fallback]");
        assert.equal(await fallback.isVisible(), true, "manual RSS fallback: " + route);
        await fallback.locator("summary").click();
        assert.equal(await fallback.locator("input").isVisible(), true);
        assert.equal(await fallback.locator("input").inputValue(), "https://rodrioliveira.com/livros/engenharia-dotnet/feed.xml");
        await checkBookWebMCPDisclosure(page);
      }
      const github = page.locator(".book-history-actions > a");
      const [popup] = await Promise.all([page.waitForEvent("popup"), github.click()]);
      await popup.waitForLoadState();
      assert.equal(popup.url(), await github.getAttribute("href"));
      assert.equal(await popup.evaluate(() => window.opener === null), true);
      await popup.close();
      assert.equal(new URL(page.url()).pathname, bookRoutes.at(-1));
      const assets = page.locator('[data-book-download], #history details[open] a[href$="/SHA256SUMS"]');
      for (const asset of await assets.all()) {
        const publishedUrl = new URL(await asset.getAttribute("href"));
        assert.equal(publishedUrl.hostname, "github.com");
        assert.match(publishedUrl.pathname, /\/releases\/download\//);
        assert.equal(await asset.getAttribute("target"), null);
        const filename = path.posix.basename(publishedUrl.pathname);
        const fixtureUrl = `http://127.0.0.1:${attachments.address().port}/${filename}`;
        // A real attachment response works across engines, including WebKit.
        await asset.evaluate((link, url) => { link.href = url; }, fixtureUrl);
        const [download] = await Promise.all([page.waitForEvent("download"), asset.click()]);
        assert.equal(download.url(), fixtureUrl);
        assert.equal(download.suggestedFilename(), filename);
        assert.equal(await download.failure(), null);
      }
    } finally {
      await noScript.close();
      attachments.close();
    }
    // Fresh profile: only the home is loaded online. The server is stopped as
    // well as browser networking, so HTTP cache or residual network cannot
    // satisfy the other, never-visited institutional navigations.
    const institutional = await browser.newContext({ serviceWorkers: "allow" });
    try {
      const first = await institutional.newPage();
      await first.goto(origin + "/", { waitUntil: "load" });
      await first.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
      await first.waitForFunction(() => document.querySelector(".pwa-connection")?.hidden === true);
      await first.locator(".pwa-reading").waitFor({ state: "attached" });
      assert.equal(await first.locator(".pwa-reading").isHidden(), true,
        "empty reading list must be hidden on the home");
      const book = JSON.parse(fs.readFileSync(path.join(testRoot, "assets/data/engenharia-dotnet.v2.json"), "utf8"));
      const bookDownloadCount = book.referenceEditionTag ? 1 : 0;
      const bookEdition = book.editions.find((edition) => edition.tag === book.referenceEditionTag);
      const routes = ["/", "/en/", "/es/", "/curriculo/", "/en/resume/", "/es/curriculo/",
        "/servicos/", "/en/services/", "/es/servicios/", "/biblioteca-offline/",
        "/en/offline-library/", "/es/biblioteca-offline/", "/artigos/", "/en/articles/", "/es/articulos/",
        "/artigos/rss/", "/en/articles/rss/", "/es/articulos/rss/",
        "/notificacoes/", "/privacidade-web-push/", ...bookRoutes];
      const shellRoutes = await first.evaluate(async () => {
        const name = (await caches.keys()).find((value) => value.startsWith("rodrigo-portfolio-pwa-shell-"));
        return name ? {
          paths: (await (await caches.open(name)).keys()).map((request) => new URL(request.url).pathname),
          name
        } : null;
      });
      assert.ok(shellRoutes?.name, "an activated, complete shell must exist");
      assert.ok(!shellRoutes.paths.some((route) => /\.(?:pdf|epub)$/.test(route)));
      assert.ok(!shellRoutes.paths.includes("/livros/engenharia-dotnet/feed.xml"));
      for (const route of routes) assert.ok(shellRoutes.paths.includes(route), "missing institutional shell route " + route);
      for (const asset of [
        "/assets/css/design-tokens.css", "/assets/css/navigation.css",
        "/assets/js/navigation-motion.mjs", "/assets/js/vendor/motion-mini-15.0.3.js",
        "/assets/css/book.css", "/assets/books/engenharia-dotnet-cover.webp",
      ]) {
        assert.ok(shellRoutes.paths.includes(asset), "missing verified offline design resource " + asset);
      }
      await first.evaluate(async () => {
        for (const name of await caches.keys()) {
          if (name.startsWith("rodrigo-portfolio-pwa-runtime-")) await caches.delete(name);
        }
      });
      const offlineAssets = [];
      first.on("response", (response) => {
        if (new URL(response.url()).pathname.endsWith(".css")) {
          offlineAssets.push({ path: new URL(response.url()).pathname, worker: response.fromServiceWorker() });
        }
      });
      await institutional.setOffline(true);
      await stopServer();
      try {
        for (const route of routes) {
          const response = await first.goto(origin + route, { waitUntil: "domcontentloaded" });
          assert.equal(response?.status(), 200, "offline institutional status " + route);
          assert.equal(response?.fromServiceWorker(), true, "response must come from Service Worker " + route);
          assert.equal(await first.locator("[data-pwa-offline]").count(), 0, "no fallback for " + route);
          assert.ok((await first.title()).includes("Rodrigo"), "correct institutional HTML for " + route);
          assert.equal(await first.locator("html").getAttribute("lang"),
            route.startsWith("/en/") ? "en" : route.startsWith("/es/") ? "es-419" : "pt-BR");
          if (route.endsWith("/engenharia-dotnet/")) {
            assert.ok(await first.locator("main.book-page h1").isVisible());
            await checkBookDownloads(first);
            await first.locator("[data-book-connection]").waitFor({ state: "visible" });
            await checkBookWebMCPDisclosure(first);
            assert.equal(await first.locator('a[href^="https://github.com/"][type="application/pdf"]').count(), bookDownloadCount);
            assert.equal(await first.locator('a[href^="https://github.com/"][type="application/epub+zip"]').count(), bookDownloadCount);
            assert.equal(await first.locator('.book-badge-current + time + .book-release-notes > a, #edition-changes > .book-release-notes > a').count(), bookDownloadCount);
            assert.equal(await first.locator('#edition-changes [lang="pt-BR"]').count(), bookEdition?.notesMarkdown ? 1 : 0);
          }
        }
        for (const route of ["/notificacoes/", "/privacidade-web-push/"]) {
          for (const [locale, language] of [["en", "en"], ["es", "es-419"]]) {
            const response = await first.goto(origin + route + "?lang=" + locale);
            assert.equal(response?.fromServiceWorker(), true);
            await first.waitForFunction((expected) => document.documentElement.lang === expected, language);
            assert.equal(await first.locator("html").getAttribute("lang"), language);
            assert.equal(await first.locator("[data-pwa-offline]").count(), 0);
          }
        }
        await first.goto(origin + "/en/resume/");
        await first.locator(".resume-download").click();
        await first.getByText("Connect to the internet to download the resume PDF.").waitFor();
        const feedPage = await institutional.newPage();
        try {
          await assert.rejects(feedPage.goto(origin + "/newsletter/feed.xml"), "An offline RSS URL must not render HTML");
        } finally {
          await feedPage.close();
        }
        assert.ok(offlineAssets.some((item) => item.path === "/assets/css/servicos.css" && item.worker),
          "never-visited services stylesheet must be served by the worker");
        assert.ok(offlineAssets.some((item) => item.path === "/curriculo/curriculo.css" && item.worker),
          "never-visited resume stylesheet must be served by the worker");
        await first.goto(origin + "/notificacoes/");
        await first.waitForFunction(() =>
          document.querySelector(".pwa-connection")?.textContent.includes("Conexão indisponível"));
        await first.setViewportSize({ width: 390, height: 844 });
        await first.goto(origin + "/es/curriculo/");
        const menu = first.locator("#mobile-navigation");
        await first.locator(".mobile-nav-toggle").press("Enter");
        await menu.waitFor({ state: "visible" });
        await first.waitForFunction(() => typeof window.Motion?.animate === "function");
        assert.equal(await first.locator(".site-header").evaluate((header) => getComputedStyle(header).backgroundColor), "rgb(7, 11, 20)");
        assert.equal(await first.locator("body").evaluate((body) => getComputedStyle(body).backgroundColor), "rgb(17, 26, 45)");
        await first.keyboard.press("Escape");
        assert.equal(await menu.isHidden(), true);
        const evicted = await first.evaluate(async (name) => {
          const cache = await caches.open(name);
          const removed = await cache.delete("/en/resume/");
          return { removed, present: Boolean(await cache.match("/en/resume/")) };
        }, shellRoutes.name);
        assert.equal(evicted.removed, true, "shell eviction fixture must remove the route");
        assert.equal(evicted.present, false, "evicted route must be absent from shell");
        const evictedResponse = await first.goto(origin + "/en/resume/", { waitUntil: "domcontentloaded" });
        assert.equal(await first.locator("[data-pwa-offline]").count(), 1,
          "evicted shell content must not be represented as available: " +
          JSON.stringify({ status: evictedResponse?.status(), worker: evictedResponse?.fromServiceWorker() }));
      } finally {
        await institutional.setOffline(false);
        await restartServer();
      }
      const missing = await first.goto(origin + "/case-studies/not-present/", { waitUntil: "domcontentloaded" });
      assert.equal(missing?.status(), 404, "a real online 404 must remain a 404");
      const temporary = await first.goto(origin + "/__pwa_test_503__/", { waitUntil: "domcontentloaded" });
      assert.equal(temporary?.status(), 200, "a 503 should use the localized fallback");
      assert.equal(await first.locator("[data-pwa-offline]").count(), 1);
      console.log("Fresh institutional offline shell passed: " + name);
    } finally { await institutional.close(); }
    const context = await browser.newContext({ serviceWorkers: "allow" });
    try {
      const page = await context.newPage();
      const pageErrors = [];
      let activeScenario = "inactive";
      let configurationAttempts = 0;
      let preferences = { articles: false, book: false };
      const transportRequests = [];
      page.on("pageerror", (error) => pageErrors.push(error.message));
      await page.route(origin + "/api/**", async (route) => {
        const request = route.request();
        const url = new URL(request.url());
        transportRequests.push({ method: request.method(), pathname: url.pathname, body: request.postData() });
        const headers = {
          "access-control-allow-origin": origin,
          "access-control-allow-headers": "content-type",
          "access-control-allow-methods": "GET,POST,PATCH,DELETE,OPTIONS",
          "content-type": "application/json",
        };
        if (request.method() === "OPTIONS") {
          await route.fulfill({ status: 204, headers, body: "" });
          return;
        }
        if (url.pathname === "/api/web-push/config") {
          configurationAttempts += 1;
          if (activeScenario === "book-preferences") {
            headers["X-Web-Push-Book-Preferences"] = "1";
            headers["X-Web-Push-Book-Click"] = "1";
          }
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
        if (url.pathname === "/api/subscriptions" && request.method() === "POST") {
          if (activeScenario === "book-preferences") {
            const payload = request.postDataJSON();
            assert.equal(payload.purposeId, "new-book-editions-pt-br");
            assert.equal(payload.bookConsent.clickVersion, 1);
            preferences = { articles: false, book: true };
          }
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
        if (url.pathname === "/api/subscriptions" && request.method() === "PATCH") {
          const payload = request.postDataJSON();
          assert.equal(payload.capability, "B".repeat(43));
          if (payload.action === "enableArticles") {
            assert.equal(payload.articleConsentVersion, "1.3.0");
            preferences.articles = true;
          } else if (payload.action === "disableBook") {
            preferences.book = false;
          } else if (payload.action === "enableBook") {
            assert.equal(payload.bookConsent.internationalTransferConsentGranted, true);
            preferences.book = true;
          } else {
            assert.equal(payload.action, "read");
          }
          await route.fulfill({ status: 200, headers, body: JSON.stringify(preferences) });
          return;
        }
        if (url.pathname === "/api/subscriptions" && request.method() === "DELETE") {
          await route.fulfill({ status: activeScenario === "backend-unavailable" ? 503 : 202, headers, body: "{}" });
          return;
        }
        await route.abort();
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
        console.log("PWA Web Push scenario: " + name + "/" + scenario);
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
      assert.ok(transportRequests.some((request) => request.method === "POST" && request.pathname === "/api/subscriptions"),
        "activation must use the real browser transport against the controlled endpoint");

      await openScenario("book-preferences");
      const bookConsent = page.locator("[data-web-push-book-consent]");
      assert.equal(await bookConsent.isChecked(), false);
      assert.equal(await page.locator("[data-web-push-consent-input]").isChecked(), false);
      await bookConsent.check();
      assert.equal(await page.locator("[data-web-push-activate]").isDisabled(), true);
      await page.locator("[data-web-push-transfer-consent-input]").check();
      await page.locator("[data-web-push-activate]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      const articleButton = page.locator("[data-web-push-article-preference]");
      const bookButton = page.locator("[data-web-push-book-preference]");
      await articleButton.focus();
      await page.keyboard.press("Enter");
      await page.waitForFunction(() => document.querySelector("[data-web-push-article-preference]").dataset.action === "disableArticles");
      await bookButton.click();
      await page.waitForFunction(() => document.querySelector("[data-web-push-book-preference]").dataset.action === "enableBook");
      assert.deepEqual(preferences, { articles: true, book: false });
      assert.equal(await bookButton.isDisabled(), true);
      await page.locator("[data-web-push-book-transfer-input]").check();
      await bookButton.click();
      await page.waitForFunction(() => document.querySelector("[data-web-push-book-preference]").dataset.action === "disableBook");
      assert.deepEqual(preferences, { articles: true, book: true });
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 960 });
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, "overflow at " + width);
        assert.equal(await bookButton.isVisible(), true);
      }

      await openScenario("active");
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      await page.locator("[data-web-push-cancel]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "inactive");
      assert.ok(transportRequests.some((request) => request.method === "DELETE" && request.pathname === "/api/subscriptions"),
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
      await page.unroute(origin + "/api/**");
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
      const homePath = path.resolve(testRoot, "index.html");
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
          page.locator(".case-study-hero .pwa-save-action").click(),
          readingTab.locator(".case-study-hero .pwa-save-action").click()
        ]);
        // Cache Storage is authoritative. Concurrent tabs can briefly race on
        // the best-effort localStorage index; a reload must recover both pages.
        await page.waitForFunction(async () => {
          const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
          return Boolean(await cache.match("/case-studies/adr-guard/")) &&
            Boolean(await cache.match("/case-studies/dapper-fluentmap/"));
        });
        await page.reload({ waitUntil: "load" });
        await page.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 2);
        await readingTab.reload({ waitUntil: "load" });
        await readingTab.locator(".pwa-reading summary").click();
        await readingTab.locator('.pwa-reading li:has(a[href="/case-studies/dapper-fluentmap/"]) button').click();
        await readingTab.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 1);
      } finally { await readingTab.close(); }
      await page.waitForFunction(() => document.querySelector(".case-study-hero .pwa-save-action")?.hidden === true);
      assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true);
      await page.evaluate(() => localStorage.removeItem("pwa-saved-pages-v1"));
      await page.reload({ waitUntil: "load" });
      await page.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 1);
      await context.setOffline(true);
      await stopServer();
      try {
        await page.goto(origin + "/case-studies/adr-guard/", { waitUntil: "domcontentloaded" });
        assert.ok((await page.title()).includes("ADR Guard"), "saved study must be available offline");
        assert.equal(await page.locator(".case-study-toc").evaluate((toc) => getComputedStyle(toc).borderTopStyle), "solid",
          "saved studies keep their shared stylesheet offline");
        await page.waitForFunction(() => [...document.querySelectorAll("main img")].every((image) =>
          image.complete && image.naturalWidth > 0));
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
      await page.locator(".case-study-hero .pwa-save-action").click();
      await page.waitForFunction(() => document.querySelector(".case-study-hero [role=status]")?.textContent.includes("Disponível"));
      const secondTab = await context.newPage();
      const workerPath = path.resolve(testRoot, "sw.js");
      const originalWorker = fs.readFileSync(workerPath, "utf8");
      const revision = originalWorker.match(/const CACHE_VERSION = "([^"]+)";/)?.[1];
      const cssPath = path.resolve(testRoot, "assets/css/offline.css");
      const originalCss = fs.readFileSync(cssPath);
      assert.ok(revision);
      try {
        fs.writeFileSync(workerPath, originalWorker.replace(
          `const CACHE_VERSION = "${revision}";`,
          `const CACHE_VERSION = "${revision}-invalid";`
        ), "utf8");
        fs.writeFileSync(cssPath, Buffer.concat([originalCss, Buffer.from("\n/* incomplete publication */\n")]));
        const failedState = await page.evaluate(async () => {
          const registration = await navigator.serviceWorker.getRegistration();
          const state = new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error("Failed update did not finish")), 20000);
            registration.addEventListener("updatefound", () => {
              const installing = registration.installing;
              const finish = () => {
                if (["installed", "redundant"].includes(installing.state)) {
                  clearTimeout(timer);
                  resolve(installing.state);
                }
              };
              installing.addEventListener("statechange", finish);
              finish();
            }, { once: true });
          });
          await registration.update();
          return state;
        });
        assert.equal(failedState, "redundant", "integrity mismatch must reject the new worker");
        await page.waitForFunction(() => document.querySelector(".pwa-update-notice span")?.textContent.includes("A atualização falhou"));
        let cacheNames = [];
        for (let attempt = 0; attempt < 100; attempt += 1) {
          cacheNames = await page.evaluate(() => caches.keys());
          if (!cacheNames.some((entry) => entry.endsWith("-invalid"))) break;
          await delay(100);
        }
        assert.equal(cacheNames.some((entry) => entry.endsWith("-invalid")), false,
          "partial shell must be removed: " + cacheNames.join(", "));
        assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true,
          "failed installation must preserve saved content");
        fs.writeFileSync(cssPath, originalCss);
        fs.writeFileSync(workerPath, originalWorker);
        await secondTab.goto(origin + "/en/", { waitUntil: "load" });
        await secondTab.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
        fs.writeFileSync(workerPath, originalWorker.replace(
          `const CACHE_VERSION = "${revision}";`,
          `const CACHE_VERSION = "${revision}-fixture";`
        ), "utf8");
        await page.evaluate(async () => (await navigator.serviceWorker.getRegistration()).update());
        await page.waitForFunction(() => document.querySelector(".pwa-update-notice span")?.textContent === "Uma nova versão está disponível.",
          null, { timeout: 20000 });
        await page.locator(".pwa-update-notice button").first().click();
        try {
          await page.waitForFunction(() => document.querySelector(".pwa-update-notice span")?.textContent.includes("Feche as outras abas"),
            null, { timeout: 7000 });
        } catch (error) {
          const state = await page.evaluate(async () => ({
            notice: document.querySelector(".pwa-update-notice span")?.textContent || null,
            waiting: (await navigator.serviceWorker.getRegistration())?.waiting?.state || null
          }));
          throw new Error("Expected multi-tab deferral: " + JSON.stringify(state), { cause: error });
        }
        await secondTab.close();
        await page.waitForTimeout(300);
        await Promise.all([
          page.waitForNavigation({ waitUntil: "domcontentloaded", timeout: 20000 }),
          page.locator(".pwa-update-notice button").first().click()
        ]);
        assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true,
          "saved content must survive an approved worker update");
        fs.writeFileSync(workerPath, originalWorker);
        await page.evaluate(async () => (await navigator.serviceWorker.getRegistration()).update());
        await page.locator(".pwa-update-notice").waitFor({ state: "visible", timeout: 20000 });
        await Promise.all([
          page.waitForNavigation({ waitUntil: "domcontentloaded", timeout: 20000 }),
          page.locator(".pwa-update-notice button").first().click()
        ]);
        assert.equal(await page.evaluate(async (name) => (await caches.keys()).includes(name),
          "rodrigo-portfolio-pwa-shell-" + revision), true, "rollback shell must activate");
        assert.equal(await page.evaluate(async () => Boolean(await (await caches.open("rodrigo-portfolio-pwa-saved-v1")).match("/case-studies/adr-guard/"))), true,
          "rollback must preserve saved content");
        await page.evaluate(async () => {
          const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
          await cache.delete("/assets/diagrams/adr-guard-verification-flow.svg");
        });
        await page.reload({ waitUntil: "load" });
        await page.waitForFunction(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]").length === 0);
        await page.locator(".pwa-reading summary").click();
        await page.locator(".case-study-hero .pwa-save-action").waitFor({ state: "visible" });
        assert.equal(await page.locator(".case-study-hero .pwa-save-action").isVisible(), true,
          "evicted saved image must restore the save action and remove the invalid entry");
      } finally {
        if (!secondTab.isClosed()) await secondTab.close();
        fs.writeFileSync(workerPath, originalWorker, "utf8");
        fs.writeFileSync(cssPath, originalCss);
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
