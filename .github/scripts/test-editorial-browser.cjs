/* Browser checks for static editorial discovery. Set EDITORIAL_EVIDENCE_DIR for captures. */
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { chromium, firefox, webkit } = require("playwright");

const origin = process.env.EDITORIAL_ORIGIN || "http://127.0.0.1:8080";
const evidence = process.env.EDITORIAL_EVIDENCE_DIR;
const python = process.env.EDITORIAL_PYTHON || (process.platform === "win32" ? "py" : "python3");
const pythonArgs = process.platform === "win32" && !process.env.EDITORIAL_PYTHON ? ["-3"] : [];
const publicationCounts = JSON.parse(execFileSync(python, [...pythonArgs, "-c", [
  "import json, runpy, sys",
  "sys.path.insert(0, '.github/scripts')",
  "rows = runpy.run_path('.github/scripts/render-editorial-library.py')['load_publications']()",
  "result = {language: [item for item in rows if item['language'] == language] for language in ('pt-BR', 'en', 'es-419')}",
  "print(json.dumps({language: {'count': len(items), 'oldestTitle': items[-1]['title'] if items else ''} for language, items in result.items()}))",
].join("\n")], { cwd: path.resolve(__dirname, "../.."), encoding: "utf8" }));
const variants = [
  ["pt", "/publicacoes/", "/", "Artigos", "pt-BR", "LinkedIn", "Domain Events in Practice", "validacao"],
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
        for (const [locale, route, home, title, language, platform, foreignTitle, accentQuery] of variants) {
          const { count, oldestTitle } = publicationCounts[language];
          assert.ok(count > 0, `${name} ${language} has classified articles`);
          const response = await page.goto(origin + route, { waitUntil: "domcontentloaded" });
          assert.equal(response.status(), 200, `${name} ${route}`);
          assert.equal(await page.locator(".editorial-entry").count(), count);
          assert.equal(await page.locator("h1").textContent(), title);
          assert.equal(await page.locator(".editorial-entry a[target=_blank]").count(), count);
          assert.equal(await page.locator(`.editorial-entry:not([lang="${language}"])`).count(), 0);
          assert.equal(await page.locator('main a[href*="offline"]').count(), 0);
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true,
            `${name} ${route} ${width}px overflow`);
          const field = page.locator("#publication-search");
          await field.fill(platform);
          assert.equal(await page.locator(".editorial-entry:visible").count() > 0, true);
          await field.fill(accentQuery);
          assert.equal(await page.locator(".editorial-entry:visible").count() > 0, true, `${name} ${route} accent-insensitive search`);
          await field.fill(oldestTitle);
          assert.equal(await page.locator(".editorial-entry:visible").count() > 0, true, `${name} ${route} oldest article searchable`);
          await field.fill(foreignTitle);
          assert.equal(await page.locator(".editorial-entry:visible").count(), 0, `${name} ${route} excludes other languages`);
          await field.fill("NO MATCH 12345");
          assert.equal(await page.locator(".editorial-no-results:visible").count(), 1);
          await field.fill("");
          assert.equal(await page.locator(".editorial-entry:visible").count(), count);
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
      const switchPage = await browser.newPage({ viewport: { width: 390, height: 844 } });
      await installHttpFixture(switchPage);
      await switchPage.goto(origin + "/publicacoes/");
      for (const [language, route] of [["en", "/en/articles/"], ["es-419", "/es/articulos/"]]) {
        await switchPage.goto(origin + "/publicacoes/");
        await switchPage.locator("#language-toggle").click();
        await switchPage.locator(`.language-switcher a[lang="${language}"]`).click();
        await switchPage.waitForURL(origin + route);
        assert.ok(await switchPage.locator(".authorial-index").isVisible());
      }
      for (const [oldRoute, newRoute] of [["/en/publications/", "/en/articles/"], ["/es/publicaciones/", "/es/articulos/"]]) {
        await switchPage.goto(origin + oldRoute);
        await switchPage.waitForURL(origin + newRoute);
        assert.ok(await switchPage.locator(".authorial-index").isVisible());
      }
      await switchPage.close();
      checks += 1;
      const page = await browser.newPage({ javaScriptEnabled: false });
      await installHttpFixture(page);
      await page.goto(origin + "/publicacoes/");
      assert.equal(await page.locator(".editorial-entry:visible").count(), publicationCounts["pt-BR"].count);
      assert.equal(await page.locator(".editorial-search:visible").count(), 0);
      await page.close();
      checks += 1;
    } finally { await browser.close(); }
    console.log(`${name}: editorial checks passed`);
  }
  if (checks === 0) throw new Error("No editorial browser scenarios ran.");
  console.log(`Editorial browser route scenarios: ${checks}`);
})().catch((error) => { console.error(error); process.exitCode = 1; });
