/* Reproducible local before/after captures. Use a clean main worktree for before. */
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const origin = process.env.EVIDENCE_ORIGIN || "http://127.0.0.1:8080";
const phase = process.env.EVIDENCE_PHASE || "after";
if (!["before", "after"].includes(phase)) throw new Error("Expected before or after phase");
const output = path.resolve(`docs/evidence/feature-285/${phase}`);
fs.mkdirSync(output, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  try {
    for (const [locale, home] of [["pt", "/"], ["en", "/en/"], ["es", "/es/"]]) {
      for (const width of locale === "pt" ? [390, 1440] : [390]) {
        const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme: "dark", reducedMotion: "reduce" });
        await page.route((url) => url.origin === origin && url.pathname.endsWith("/"), async (route) => {
          const response = await route.fetch();
          await route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
        });
        await page.goto(origin + home, { waitUntil: "networkidle" });
        await page.evaluate(() => { document.querySelector(".writing-section").scrollIntoView(); window.scrollBy(0, -80); });
        await page.screenshot({ path: path.join(output, `${locale}-home-editorial-${width}.png`) });
        if (width === 390) {
          await page.evaluate(() => { document.querySelector(".writing-section .article-list").scrollIntoView(); window.scrollBy(0, -80); });
          await page.screenshot({ path: path.join(output, `${locale}-home-articles-390.png`) });
        }
        await page.close();
      }
    }
    for (const width of [390, 1440]) {
      const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme: "dark", reducedMotion: "reduce" });
      await page.route((url) => url.origin === origin && url.pathname.endsWith("/"), async (route) => {
        const response = await route.fetch();
        await route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
      });
      await page.goto(origin + "/case-studies/adr-guard/", { waitUntil: "networkidle" });
      await page.screenshot({ path: path.join(output, `pt-case-study-${width}.png`) });
      if (phase === "after" && width === 390) {
        await page.locator(".case-study-toc").scrollIntoViewIfNeeded();
        await page.screenshot({ path: path.join(output, "pt-case-study-index-390.png") });
      }
      await page.close();
    }
    if (phase === "after") {
      const page = await browser.newPage({ viewport: { width: 390, height: 900 }, colorScheme: "dark", reducedMotion: "reduce" });
      await page.route((url) => url.origin === origin && url.pathname.endsWith("/"), async (route) => {
        const response = await route.fetch();
        await route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
      });
      await page.goto(origin + "/publicacoes/", { waitUntil: "networkidle" });
      await page.locator("#publication-search").fill("Hashnode");
      await page.screenshot({ path: path.join(output, "pt-search-results-390.png") });
      await page.locator("#publication-search").fill("sem correspondencia 12345");
      await page.screenshot({ path: path.join(output, "pt-search-empty-390.png") });
      await page.close();
    }
  } finally { await browser.close(); }
  console.log(`Captured ${phase} evidence at ${output}`);
})().catch((error) => { console.error(error); process.exitCode = 1; });
