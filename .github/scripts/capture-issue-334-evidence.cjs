"use strict";

const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

const corrected = path.resolve(__dirname, "../..");
const historical = process.env.PWA_HISTORICAL_ROOT || path.resolve(corrected, "../site-neovo-334-historical");
const before = process.env.PWA_BEFORE_ROOT || path.resolve(corrected, "../site-neovo-334-before");
const output = path.join(corrected, "docs/evidence/issue-334");
const types = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".json": "application/json" };

const serve = async (root) => new Promise((resolve) => {
  const base = path.resolve(root);
  const server = http.createServer((request, response) => {
    const pathname = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
    const target = path.resolve(base, pathname.replace(/^\/+/, "") || "index.html");
    if (!target.startsWith(base + path.sep)) { response.writeHead(403).end(); return; }
    const file = fs.existsSync(target) && fs.statSync(target).isDirectory()
      ? path.join(target, "index.html") : target;
    fs.readFile(file, (error, bytes) => {
      if (error) { response.writeHead(404).end(); return; }
      response.writeHead(200, { "Content-Type": types[path.extname(file)] || "application/octet-stream" });
      response.end(bytes);
    });
  });
  server.listen(0, "127.0.0.1", () => resolve({
    server, origin: `http://127.0.0.1:${server.address().port}`,
  }));
});

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const roots = { historical, before, corrected };
  const servers = {};
  const browser = await chromium.launch({ headless: true });
  try {
    for (const [name, root] of Object.entries(roots)) servers[name] = await serve(root);
    for (const [name, fixture] of Object.entries(servers)) {
      for (const [device, viewport] of Object.entries({
        desktop: { width: 1440, height: 900 }, mobile: { width: 390, height: 844 },
      })) {
        for (const colorScheme of ["light", "dark"]) {
          const context = await browser.newContext({ viewport, colorScheme, serviceWorkers: "block",
            userAgent: device === "mobile"
              ? "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1"
              : "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36" });
          const page = await context.newPage();
          try {
            await page.goto(fixture.origin + "/", { waitUntil: "load" });
            await page.evaluate(() => {
              sessionStorage.clear();
              const card = document.querySelector("#home-screen-install");
              if (card?.tagName === "ASIDE") card.hidden = false;
              else if (card?.tagName === "DIALOG" && !card.open) card.showModal();
            });
            await page.locator("#home-screen-install").waitFor({ state: "visible" });
            await page.screenshot({ path: path.join(output, `${name}-${device}-${colorScheme}.png`) });
          } finally { await context.close(); }
        }
      }
    }
  } finally {
    await browser.close();
    await Promise.all(Object.values(servers).map(({ server }) => new Promise((resolve) => server.close(resolve))));
  }
  console.log("Issue #334 comparison screenshots captured in " + output);
})().catch((error) => { console.error(error); process.exitCode = 1; });
