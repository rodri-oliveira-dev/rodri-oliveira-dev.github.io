"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const net = require("node:net");
const path = require("node:path");
const { spawn } = require("node:child_process");
const { chromium, firefox, webkit } = require("playwright");

const root = path.resolve(process.env.NOTIFICATION_TEST_ROOT || path.join(__dirname, "../.."));
const engineName = process.env.NOTIFICATION_TEST_ENGINE || "chromium";
const engine = { chromium, firefox, webkit }[engineName];
if (!engine) throw new Error("Unknown browser engine");
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

(async () => {
  const port = await new Promise((resolve, reject) => {
    const socket = net.createServer();
    socket.once("error", reject);
    socket.listen(0, "127.0.0.1", () => {
      const selectedPort = socket.address().port;
      socket.close(() => resolve(selectedPort));
    });
  });
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(process.env.PWA_PYTHON || (process.platform === "win32" ? "python" : "python3"), [
    ".github/scripts/serve-test-site.py", "--port", String(port), "--bind", "127.0.0.1", "--directory", root,
  ], { cwd: root, stdio: "ignore", windowsHide: true });
  try {
    let ready = false;
    for (let attempt = 0; attempt < 40 && !ready; attempt += 1) {
      ready = await new Promise((resolve) => http.get(origin + "/", (response) => {
        response.resume(); resolve(response.statusCode === 200);
      }).on("error", () => resolve(false)));
      if (!ready) await wait(100);
    }
    assert.equal(ready, true, "local test server starts");
    const browser = await engine.launch({ headless: true });
    try {
      const context = await browser.newContext({ serviceWorkers: "block" });
      if (engineName === "webkit") {
        await context.route("**/*", async (route) => {
          if (route.request().resourceType() !== "document") return route.continue();
          const response = await route.fetch();
          await route.fulfill({ response, body: (await response.text()).replace(/; upgrade-insecure-requests/g, "") });
        });
      }
      let scenario = "inactive";
      await context.route("https://api.fixture.invalid/**", async (route) => {
        const request = route.request();
        const url = new URL(request.url());
        const headers = { "access-control-allow-origin": origin, "content-type": "application/json" };
        if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers, body: "" });
        if (url.pathname === "/web-push/config") return route.fulfill({ status: 200, headers, body: JSON.stringify({ enabled: true, vapidPublicKey: "B".repeat(87) }) });
        if (request.method() === "POST") return route.fulfill({ status: 201, headers, body: JSON.stringify({
          subscriptionId: "sub_" + "A".repeat(43), cancellationCapability: "B".repeat(43),
          recoveryCapability: "C".repeat(43), expiresAtUtc: "2099-11-27T12:00:00Z",
        }) });
        if (request.method() === "DELETE") return route.fulfill({ status: scenario === "backend-unavailable" ? 503 : 202, headers, body: "{}" });
        return route.abort();
      });
      await context.route("https://func-portpush-dev-1350159615.azurewebsites.net/**", (route) => route.fulfill({
        status: 200, headers: { "access-control-allow-origin": "*", "content-type": "application/json" }, body: '{"enabled":false}',
      }));
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 844 });
        await page.goto(origin + "/notificacoes/", { waitUntil: "load" });
        assert.equal(await page.locator("[data-web-push]").getAttribute("data-state"), "disabled");
        assert.equal(await page.locator("[data-web-push-activate]:visible").count(), 0);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `notification page overflow at ${width}px`);
        if (process.env.NOTIFICATION_EVIDENCE_DIR && [390, 1440].includes(width) && engineName === "chromium") {
          const directory = path.resolve(process.env.NOTIFICATION_EVIDENCE_DIR);
          fs.mkdirSync(directory, { recursive: true });
          await page.screenshot({ path: path.join(directory, `notification-${width}.png`), fullPage: true });
        }
      }
      if (process.env.NOTIFICATION_CAPTURE_ONLY === "1") {
        console.log(`Notification screenshots captured in ${engineName}`);
        return;
      }
      const open = async (value) => {
        scenario = value;
        await page.goto(`${origin}/.github/scripts/fixtures/web-push-manual.html?scenario=${value}`, { waitUntil: "load" });
        await page.waitForFunction(() => window.__webPushFixtureReady === true);
      };
      await open("permission-granted");
      assert.match(await page.locator("[data-web-push-description]").textContent(), /já foi concedida/);
      await open("permission-denied");
      assert.equal(await page.locator("[data-web-push-activate]:visible").count(), 0);
      await open("install-required");
      assert.match(await page.locator("[data-web-push-status]").textContent(), /Instalação necessária/);
      await open("inactive");
      assert.equal(await page.locator("[data-web-push-recovery-disclosure]").isVisible(), true);
      assert.equal(await page.locator("[data-web-push-recovery-disclosure]").getAttribute("open"), null);
      await page.locator("[data-web-push-recovery-disclosure] summary").focus();
      await page.keyboard.press("Enter");
      assert.equal(await page.locator("[data-web-push-recovery-disclosure]").getAttribute("open"), "");
      await page.keyboard.press("Enter");
      assert.equal(await page.locator("[data-web-push-recovery-disclosure]").getAttribute("open"), null);
      await page.locator("[data-web-push-consent-input]").check();
      assert.equal(await page.locator("[data-web-push-activate]").isDisabled(), true);
      await page.locator("[data-web-push-transfer-consent-input]").check();
      await page.locator("[data-web-push-activate]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "active");
      assert.match(await page.locator("[data-web-push-status]").textContent(), /Inscrição confirmada/);
      await open("active");
      if (process.env.NOTIFICATION_EVIDENCE_DIR && engineName === "chromium") {
        await page.setViewportSize({ width: 390, height: 844 });
        await page.screenshot({ path: path.join(path.resolve(process.env.NOTIFICATION_EVIDENCE_DIR), "synthetic-active-390.png"), fullPage: true });
      }
      await page.locator("[data-web-push-cancel]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push-status]")?.textContent.includes("Cancelamento concluído"));
      await open("backend-unavailable");
      await page.locator("[data-web-push-cancel]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push]")?.dataset.state === "cancel-pending-remote");
      assert.match(await page.locator("[data-web-push-cancel]").textContent(), /Tentar cancelar novamente/);
      assert.equal(await page.locator("[data-web-push-retry]:visible").count(), 0);
      await open("recovery-required");
      assert.equal(await page.locator("[data-web-push-recovery-disclosure]").getAttribute("open"), "");
      await page.locator("[data-web-push-recovery-id]").fill("sub_" + "R".repeat(43));
      await page.locator("[data-web-push-recovery-capability]").fill("S".repeat(43));
      await page.locator("[data-web-push-recover]").click();
      await page.waitForFunction(() => document.querySelector("[data-web-push-status]")?.textContent.includes("Cancelamento concluído"));
      assert.deepEqual(errors, []);
      console.log(`Notification UX passed in ${engineName}: 6 widths and synthetic states`);
    } finally { await browser.close(); }
  } finally { server.kill(); }
})().catch((error) => { console.error(error); process.exitCode = 1; });
