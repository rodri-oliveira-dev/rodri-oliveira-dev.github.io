"use strict";

// Uses the existing Playwright dependency from the PWA workflow.
// Serve the checkout or assembled Pages artifact at SITE_ORIGIN before running.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { urls } = require("../../.pa11yci.cjs");

const origin = process.env.SITE_ORIGIN || "http://127.0.0.1:8080";
const widths = [320, 360, 390, 768, 1024, 1440];
const routes = [...new Set(urls.map(url => new URL(url).pathname.replace(/.*\/__test_not_found__\/$/, "/404.html")))];
const localizedUtilities = ["/notificacoes/?lang=en", "/notificacoes/?lang=es", "/privacidade-web-push/?lang=en", "/privacidade-web-push/?lang=es"];
const homes = ["/", "/en/", "/es/"];
const institutional = /\/(?:case-studies|livros|books|libros)\/|\/(?:servicos|services|servicios)\/$/;
const representative = routes.filter(route => homes.includes(route) ||
  /\/(?:servicos|services|servicios|curriculo|resume|biblioteca-offline|offline-library)\/$/.test(route) ||
  /\/adr-guard\/$|\/rss\/$|\/engenharia-dotnet\/$|\/offline\.html$/.test(route) ||
  ["/artigos/", "/en/articles/", "/es/articulos/", "/notificacoes/", "/privacidade-web-push/", "/404.html"].includes(route));

function expectedHeadingSize(route, width) {
  const bounded = (min, value, max) => Math.min(max, Math.max(min, value));
  if (homes.includes(route)) return bounded(36, 28 + width * .02, 56);
  if (institutional.test(route)) return bounded(32, 24 + width * .02, 48);
  if (route.endsWith("/offline.html")) return bounded(26, 23.2 + width * .007, 32);
  return bounded(28, 24 + width * .0125, 40);
}

async function inspect(page, route, width) {
  await page.setViewportSize({ width, height: 900 });
  const expectedSize = expectedHeadingSize(route, width);
  const label = route + " at " + width + "px";
  // Window dimensions update before viewport units in some resize frames.
  await page.waitForFunction(({ width, expectedSize }) => {
    const heading = document.querySelector("main h1");
    return window.innerWidth === width && heading &&
      Math.abs(parseFloat(getComputedStyle(heading).fontSize) - expectedSize) <= .5;
  }, { width, expectedSize }, { timeout: 3000 }).catch(async error => {
    const heading = await page.evaluate(() => {
      const h1 = document.querySelector("main h1");
      return h1 ? getComputedStyle(h1).fontSize : "missing";
    });
    throw new Error(`${label} expected H1 near ${expectedSize}px, measured ${heading}`, { cause: error });
  });
  const result = await page.evaluate(() => {
    const h1 = document.querySelector("main h1");
    const headings = [...document.querySelectorAll("main h1, main h2, main h3, main h4")].filter(el => el.getClientRects().length && !el.closest(".visually-hidden"));
    return {
      h1: h1 && parseFloat(getComputedStyle(h1).fontSize),
      headings: headings.map(el => {
        const rect = el.getBoundingClientRect();
        return { tag: el.tagName, size: parseFloat(getComputedStyle(el).fontSize),
          overflow: rect.left < -1 || rect.right > innerWidth + 1, text: el.textContent.trim().slice(0, 80) };
      }),
      root: parseFloat(getComputedStyle(document.documentElement).fontSize),
      overflow: document.documentElement.scrollWidth > innerWidth + 1,
    };
  });
  assert.equal(result.root, 16, label + " default root");
  assert.ok(result.h1 > 0 && Math.abs(result.h1 - expectedSize) <= .5, label + " H1: " + result.h1);
  const h2Oversize = result.headings.filter(h => h.tag === "H2" && h.size > 32.1);
  assert.deepEqual(h2Oversize, [], label + " H2 scale");
  assert.deepEqual(result.headings.filter(h => h.overflow), [], label + " heading geometry");
  assert.equal(result.overflow, false, label + " document overflow");
  return result.h1;
}

async function visit(context, route, requestedWidths, theme, contrast) {
  const page = await context.newPage();
  try {
    await page.addInitScript(({ theme, contrast }) => {
      localStorage.setItem("portfolio-theme", theme);
      localStorage.setItem("portfolio-contrast", contrast);
    }, { theme, contrast });
    await page.goto(origin + route, { waitUntil: "load" });
    const measured = [];
    for (const width of requestedWidths) measured.push(await inspect(page, route, width));
    return measured;
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ["--no-sandbox"],
  });
  try {
    for (const installed of [false, true]) {
      const context = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce" });
      await context.route("**/*", route => {
        const url = route.request().url();
        return url.startsWith(origin + "/") && !url.startsWith(origin + "/api/") ? route.continue() : route.abort();
      });
      if (installed) await context.addInitScript(() => {
        Object.defineProperty(navigator, "standalone", { value: true, configurable: true });
      });
      const scope = [...(installed ? representative : routes), ...localizedUtilities];
      for (let i = 0; i < scope.length; i += 4) {
        const batch = scope.slice(i, i + 4);
        const results = await Promise.allSettled(batch.map(route => visit(context, route, widths, "dark", "normal")));
        for (let j = 0; j < batch.length; j += 1) {
          const result = results[j];
          if (result.status === "fulfilled") console.log(installed ? "PWA simulation" : "Web", batch[j], result.value.join(", "));
          else { console.error(result.reason); process.exitCode = 1; }
        }
      }
      // Check contrast/theme variants on a representative set without repeating all widths.
      for (const [theme, contrast] of [["light", "normal"], ["dark", "high"], ["light", "high"]]) {
        for (const route of ["/", "/en/services/", "/es/curriculo/", "/artigos/", "/biblioteca-offline/", "/notificacoes/"]) {
          await visit(context, route, [390, 1440], theme, contrast);
        }
      }
      await context.close();
    }
    console.log("Routes:", routes.length, "widths:", widths.length, "installed sample:", representative.length);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
