/* Browser checks for static editorial discovery. Set EDITORIAL_EVIDENCE_DIR for captures. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium, firefox, webkit } = require("playwright");

const origin = process.env.EDITORIAL_ORIGIN || "http://127.0.0.1:8080";
const evidence = process.env.EDITORIAL_EVIDENCE_DIR;
const variants = [
  ["pt", "/publicacoes/", "/", "Publicações"],
  ["en", "/en/publications/", "/en/", "Publications"],
  ["es", "/es/publicaciones/", "/es/", "Publicaciones"],
];
async function localHttpFixture(route) {
  const response = await route.fetch();
  const body = (await response.text()).replace("; upgrade-insecure-requests", "");
  await route.fulfill({ response, body });
}
function installHttpFixture(page) {
  // WebKit upgrades local HTTP subresources under the production CSP; the CI
  // fixture removes only that directive, matching the existing browser gates.
  return page.route((url) => url.origin === origin &&
    (url.pathname.endsWith("/") || url.pathname.endsWith(".html")), localHttpFixture);
}

(async () => {
  if (evidence) fs.mkdirSync(evidence, { recursive: true });
  let checks = 0;
  for (const [name, engine] of [["chromium", chromium], ["firefox", firefox], ["webkit", webkit]]) {
    let browser;
    try { browser = await engine.launch({ headless: true }); }
    catch (error) { console.log(`${name}: unavailable (${error.message.split("\n")[0]})`); continue; }
    try {
      for (const width of [320, 360, 375, 390, 393, 768, 1024, 1440, 1920]) {
        const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme: "dark", reducedMotion: "reduce" });
        await installHttpFixture(page);
        const errors = [];
        page.on("pageerror", (error) => errors.push(error.message));
        for (const [locale, route, home, title] of variants) {
          const response = await page.goto(origin + route, { waitUntil: "domcontentloaded" });
          assert.equal(response.status(), 200, `${name} ${route}`);
          assert.equal(await page.locator(".editorial-entry").count(), 30);
          assert.equal(await page.locator("h1").textContent(), title);
          assert.equal(await page.locator(".editorial-entry a[target=_blank]").count(), 30);
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true,
            `${name} ${route} ${width}px overflow`);
          const field = page.locator("#publication-search");
          await field.fill("hashnode");
          assert.equal(await page.locator(".editorial-entry:visible").count(), 6);
          await field.fill("validacao");
          assert.equal(await page.locator(".editorial-entry:visible").count() > 0, true);
          await field.fill("NO MATCH 12345");
          assert.equal(await page.locator(".editorial-no-results:visible").count(), 1);
          await field.fill("");
          assert.equal(await page.locator(".editorial-entry:visible").count(), 30);
          if (name === "chromium" && evidence && [390, 1440].includes(width)) {
            await page.screenshot({ path: path.join(evidence, `${locale}-library-${width}.png`), fullPage: true });
          }
          const homeResponse = await page.goto(origin + home, { waitUntil: "domcontentloaded" });
          assert.equal(homeResponse.status(), 200);
          assert.equal(await page.locator(`a[href="${route}"]`).count() > 0, true);
          checks += 1;
        }
        // WebKit's local HTTP fixture can reject the existing service worker
        // registration; the dedicated PWA browser suite covers that contract.
        assert.deepEqual(errors.filter((message) => !message.includes("sw.js due to access control checks")), [],
          `${name} ${width}px page errors`);
        await page.close();
      }
      const page = await browser.newPage({ javaScriptEnabled: false });
      await installHttpFixture(page);
      await page.goto(origin + "/publicacoes/");
      assert.equal(await page.locator(".editorial-entry:visible").count(), 30);
      assert.equal(await page.locator(".editorial-search:visible").count(), 0);
      await page.close();
      checks += 1;
    } finally { await browser.close(); }
    console.log(`${name}: editorial checks passed`);
  }
  if (checks === 0) throw new Error("No editorial browser scenarios ran.");
  console.log(`Editorial browser route scenarios: ${checks}`);
})().catch((error) => { console.error(error); process.exitCode = 1; });
