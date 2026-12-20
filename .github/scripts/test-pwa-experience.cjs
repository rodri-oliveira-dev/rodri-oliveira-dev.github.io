"use strict";

const assert = require("node:assert/strict");
const { chromium, webkit } = require("playwright");
const { spawn } = require("node:child_process");
const http = require("node:http");
const net = require("node:net");
const path = require("node:path");
const fs = require("node:fs");

let origin;
const root = path.resolve(__dirname, "../..");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const ready = () => new Promise((resolve) => {
  http.get(origin + "/", (response) => { response.resume(); resolve(response.statusCode === 200); })
    .on("error", () => resolve(false));
});

(async () => {
  const port = await new Promise((resolve, reject) => {
    const socket = net.createServer();
    socket.once("error", reject);
    socket.listen(0, "127.0.0.1", () => {
      const value = socket.address().port;
      socket.close(() => resolve(value));
    });
  });
  origin = "http://127.0.0.1:" + port;
  const server = spawn(process.env.PWA_PYTHON || (process.platform === "win32" ? "python" : "python3"), [
    ".github/scripts/serve-test-site.py", "--port", String(port), "--bind", "127.0.0.1", "--directory", root
  ], { cwd: root, stdio: "ignore", windowsHide: true });
  try {
    for (let i = 0; i < 40 && !(await ready()); i += 1) await delay(100);
    assert.equal(await ready(), true, "local site must start");
    const evidenceDir = process.env.PWA_EVIDENCE_DIR;
    if (evidenceDir) fs.mkdirSync(evidenceDir, { recursive: true });
    const engines = process.env.PWA_TEST_WEBKIT === "1" ? { chromium, webkit } : { chromium };
    for (const [name, engine] of Object.entries(engines)) {
      const browser = await engine.launch({ headless: true });
      try {
        const context = await browser.newContext({ serviceWorkers: "allow" });
        const page = await context.newPage();
        const errors = [];
        page.on("pageerror", (error) => errors.push(error.message));
        await page.goto(origin + "/", { waitUntil: "load" });
        await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
        await page.goto(origin + "/biblioteca-offline/");
        assert.equal(await page.locator("[data-pwa-institutional]").count(), 0);
        await page.getByText("Nenhum artigo ou estudo de caso salvo").waitFor();
        assert.equal(await page.locator("[data-pwa-saved] li").count(), 1);
        assert.match(await page.locator("[data-pwa-saved]").innerText(), /Nenhum artigo ou estudo de caso salvo/);
        for (const width of [320, 360, 390, 768, 1024, 1440]) {
          await page.setViewportSize({ width, height: 844 });
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true,
            "library must not overflow at " + width + "px");
          if (evidenceDir && width === 390)
            await page.screenshot({ path: path.join(evidenceDir, name + "-library-mobile.png"), fullPage: true });
        }
        await page.setViewportSize({ width: 1280, height: 720 });
        if (evidenceDir) await page.screenshot({ path: path.join(evidenceDir, name + "-library-empty.png"), fullPage: true });
        await page.goto(origin + "/case-studies/adr-guard/");
        const save = page.getByRole("button", { name: "Salvar este estudo de caso" });
        assert.equal(await save.isVisible(), true);
        assert.equal(await save.evaluate((node) => Boolean(node.closest(".case-study-hero"))), true);
        await save.click();
        await page.waitForFunction(() => document.querySelector(".case-study-hero p[role='status']")?.textContent.includes("Disponível"), null, { timeout: 20000 });
        assert.equal(await page.locator(".case-study-hero .pwa-save-action").isVisible(), false);
        await page.emulateMedia({ media: "print" });
        assert.equal(await page.locator(".case-study-hero [role=status]").isVisible(), false);
        await page.emulateMedia({ media: "screen" });
        await page.goto(origin + "/biblioteca-offline/");
        await page.waitForFunction(() => document.querySelector("[data-pwa-saved]")?.textContent.includes("Da decisão"));
        if (evidenceDir) await page.screenshot({ path: path.join(evidenceDir, name + "-library-saved.png"), fullPage: true });
        await page.reload();
        await page.waitForFunction(() => document.querySelector("[data-pwa-saved]")?.textContent.includes("Da decisão"));
        await page.evaluate(() => localStorage.removeItem("pwa-saved-pages-v1"));
        await page.reload();
        await page.waitForFunction(() => document.querySelector("[data-pwa-saved]")?.textContent.includes("Da decisão"));
        await page.getByRole("button", { name: "Remover" }).click();
        await page.waitForFunction(() => document.querySelector("[data-pwa-saved]")?.textContent.includes("Nenhum artigo ou estudo de caso salvo"));
        assert.equal(await page.evaluate(async () => {
          const names = await caches.keys();
          const shell = await caches.open(names.find((name) => name.startsWith("rodrigo-portfolio-pwa-shell-")));
          return Boolean(await shell.match("/en/resume/"));
        }), true, "Removing a saved reading must leave the institutional cache intact");
        await page.goto(origin + "/case-studies/adr-guard/");
        await page.getByRole("button", { name: "Salvar este estudo de caso" }).click();
        await page.waitForFunction(() => document.querySelector(".case-study-hero p[role='status']")?.textContent.includes("Disponível"));
        await page.evaluate(async () => {
          const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
          await cache.delete("/case-studies/adr-guard/");
        });
        await page.goto(origin + "/biblioteca-offline/");
        await page.waitForFunction(() => document.querySelector("[data-pwa-saved]")?.textContent.includes("Nenhum artigo ou estudo de caso salvo"));
        const missing = await page.goto(origin + "/case-studies/not-present/");
        assert.equal(missing.status(), 404);
        await context.setOffline(true);
        await page.goto(origin + "/case-studies/not-present/");
        await page.waitForFunction(() => document.querySelectorAll("[data-pwa-institutional] li").length === 5);
        assert.equal(await page.locator("[data-pwa-retry]").isVisible(), true);
        if (evidenceDir) await page.screenshot({ path: path.join(evidenceDir, name + "-fallback.png"), fullPage: true });
        assert.deepEqual(errors, []);
        await context.close();
        process.stdout.write(name + " offline library/fallback passed\n");
      } finally { await browser.close(); }
    }
  } finally { server.kill(); }
})().catch((error) => { process.stderr.write(String(error.stack || error) + "\n"); process.exitCode = 1; });
