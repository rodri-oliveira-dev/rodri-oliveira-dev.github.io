"use strict";

const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const http = require("node:http");
const net = require("node:net");
const path = require("node:path");
const fs = require("node:fs");
const { chromium, firefox, webkit } = require("playwright");

const root = path.resolve(__dirname, "../..");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

(async () => {
  const port = await new Promise((resolve, reject) => {
    const socket = net.createServer();
    socket.once("error", reject);
    socket.listen(0, "127.0.0.1", () => {
      const value = socket.address().port;
      socket.close(() => resolve(value));
    });
  });
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(process.env.PWA_PYTHON || (process.platform === "win32" ? "python" : "python3"), [
    ".github/scripts/serve-test-site.py", "--port", String(port), "--bind", "127.0.0.1", "--directory", root,
  ], { cwd: root, stdio: "ignore", windowsHide: true });
  try {
    let ready = false;
    for (let i = 0; i < 40; i++) {
      ready = await new Promise((resolve) => http.get(origin + "/", (res) => {
        res.resume(); resolve(res.statusCode === 200);
      }).on("error", () => resolve(false)));
      if (ready) break;
      await delay(100);
    }
    assert.equal(ready, true, "local fixture starts");
    const engineName = ["chromium", "firefox", "webkit"].includes(process.env.PWA_TEST_ENGINE)
      ? process.env.PWA_TEST_ENGINE : "chromium";
    const browser = await { chromium, firefox, webkit }[engineName].launch({ headless: true });
    try {
      const context = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
      if (engineName === "webkit") {
        await context.route("**/*", async (route) => {
          if (route.request().resourceType() !== "document") return route.continue();
          try {
            const response = await route.fetch();
            const body = (await response.text()).replace(/; upgrade-insecure-requests/g, "");
            await route.fulfill({ response, body });
          } catch {
            await route.abort().catch(() => {});
          }
        });
      }
      await context.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true, configurable: true }));
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      for (const [home, articles, offline] of [
        ["/", "/publicacoes/", "/biblioteca-offline/"],
        ["/en/", "/en/publications/", "/en/offline-library/"],
        ["/es/", "/es/publicaciones/", "/es/biblioteca-offline/"],
      ]) {
        await page.goto(origin + home);
        assert.equal(await page.locator(".installed-nav").isVisible(), true,
          `${home} standalone navigation; class=${await page.locator("html").getAttribute("class")}; errors=${errors.join(" | ")}`);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').count(), 1);
        assert.equal(await page.locator('.installed-nav a[data-destination="articles"]').getAttribute("href"), articles);
        assert.equal(await page.locator('.installed-nav a[data-destination="offline"]').getAttribute("href"), offline);
        await page.locator(".installed-nav button").click();
        assert.equal(await page.locator("#mobile-navigation").getAttribute("aria-hidden"), "false");
        await page.keyboard.press("Escape");
        assert.equal(await page.locator("#mobile-navigation").getAttribute("aria-hidden"), "true");
        assert.equal(await page.evaluate(() => document.activeElement?.matches(".installed-nav button")), true,
          "Escape restores focus to the More button that opened the menu");
        await page.goto(origin + articles);
        assert.equal(await page.locator(".installed-nav").count(), 1,
          `${articles} nav created; page errors: ${errors.join(" | ")}`);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').count(), 1,
          `${articles} active state; page errors: ${errors.join(" | ")}`);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "articles");
        if (home === "/") {
          await page.goto(origin + "/servicos/");
          assert.equal(await page.locator(".installed-nav button.has-current-page").count(), 1);
          await page.locator(".installed-nav button").click();
          await page.locator('#mobile-navigation a[href="#atuacao"]').click();
          await page.waitForURL(origin + "/servicos/#atuacao");
          assert.equal(new URL(page.url()).hash, "#atuacao", "mobile anchor updates the URL");
          assert.equal(await page.locator('#mobile-navigation a[href="#atuacao"][aria-current="page"]').count(), 1,
            "mobile anchor updates the active destination");
          await page.goto(origin + "/servicos/#atuacao");
          assert.equal(await page.locator('#mobile-navigation a[href="#atuacao"][aria-current="page"]').count(), 1);
        }
      }
      await page.goto(origin + "/");
      await page.locator('.language-switcher a[lang="en"]').click();
      assert.equal(await page.evaluate(() => localStorage.getItem("pwa-explicit-language-v1")), "en");
      // Headless WebKit drops a synthetic Cache Storage response on navigation;
      // its route/UI checks remain valid, while real Safari needs device testing.
      if (engineName !== "webkit") {
        await page.evaluate(async () => {
          const cache = await caches.open("installed-language-fixture");
          await cache.put("/en/", new Response("cached localized home", { headers: { "Content-Type": "text/html" } }));
        });
        await page.goto(origin + "/");
        await page.waitForURL(origin + "/en/");
        await page.evaluate(() => caches.delete("installed-language-fixture"));
      }
      await page.goto(origin + "/");
      await page.waitForTimeout(350);
      assert.equal(new URL(page.url()).pathname, "/", "uncached preferred home leaves the current page available");
      await page.goto(origin + "/#projects");
      assert.equal(new URL(page.url()).hash, "#projects", "deep link keeps its destination");
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "projects");
      await page.goto(origin + "/publicacoes/");
      await page.goBack();
      assert.equal(new URL(page.url()).hash, "#projects", "back restores the deep link");
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "projects");
      await page.goForward();
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "articles");
      for (const [width, height] of [[320, 700], [360, 760], [375, 812], [390, 844], [393, 852], [430, 932], [640, 400], [768, 900], [1024, 768], [1440, 900], [1920, 1080]]) {
        await page.setViewportSize({ width, height });
        const visible = width <= 700 && height >= 480;
        assert.equal(await page.locator(".installed-nav").isVisible(), visible, `${width}x${height} contextual visibility`);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true, `${width} no horizontal overflow`);
      }
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(origin + "/en/");
      await page.evaluate(() => {
        document.documentElement.style.scrollBehavior = "auto";
        window.scrollTo(0, document.documentElement.scrollHeight);
      });
      await page.waitForFunction(() => document.querySelector(".site-footer").getBoundingClientRect().top < innerHeight);
      const footer = await page.locator(".site-footer").boundingBox();
      const bar = await page.locator(".installed-nav").boundingBox();
      assert.ok(footer && bar && footer.y < bar.y,
        `footer remains above the fixed bar when scrolled to end: footer=${JSON.stringify(footer)}, bar=${JSON.stringify(bar)}`);
      const evidence = process.env.PWA_EVIDENCE_DIR;
      if (evidence) {
        fs.mkdirSync(evidence, { recursive: true });
        await page.evaluate(() => localStorage.removeItem("pwa-explicit-language-v1"));
        await page.goto(origin + "/");
        await page.screenshot({ path: path.join(evidence, "standalone-mobile.png"), fullPage: false });
        await page.locator(".installed-nav button").click();
        await page.waitForTimeout(250);
        await page.screenshot({ path: path.join(evidence, "standalone-more.png"), fullPage: false });
        await page.goto(origin + "/#install-help");
        await page.screenshot({ path: path.join(evidence, "install-help.png"), fullPage: false });
      }
      assert.deepEqual(errors, []);
      await context.close();

      const normal = await browser.newPage({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
      await normal.goto(origin + "/");
      assert.equal(await normal.locator(".installed-nav").isVisible(), false, "browser keeps conventional navigation");
      await normal.close();

      if (engineName === "chromium") {
        const offlineContext = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "allow" });
        await offlineContext.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true, configurable: true }));
        const offlinePage = await offlineContext.newPage();
        await offlinePage.goto(origin + "/");
        await offlinePage.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
        await offlinePage.evaluate(() => localStorage.setItem("pwa-explicit-language-v1", "en"));
        await offlineContext.setOffline(true);
        await offlinePage.goto(origin + "/");
        await offlinePage.waitForURL(origin + "/en/");
        assert.equal(await offlinePage.locator("html").getAttribute("lang"), "en", "offline launch uses cached preferred language");
        await offlineContext.close();
      }
      process.stdout.write(`Installed navigation and localized routes passed in ${engineName} simulation; cached language redirect ${engineName === "webkit" ? "requires physical validation" : "passed"}\n`);
    } finally { await browser.close(); }
  } finally { server.kill(); }
})().catch((error) => { process.stderr.write(String(error.stack || error) + "\n"); process.exitCode = 1; });
