"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const playwright = require("playwright");

const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
const engine = process.env.PWA_BROWSER || "chromium";
const evidence = engine === "chromium" && process.env.NOT_FOUND_EVIDENCE_DIR;
const probe = "__test_not_found__";
const languageNavigation = "Páginas iniciais por idioma";
const locales = {
  "pt-BR": ["/", "Página não encontrada", "Página inicial", "/artigos/", "Explorar artigos", "Alto contraste"],
  en: ["/en/", "Page not found", "Home", "/en/articles/", "Explore articles", "High contrast"],
  "es-419": ["/es/", "Página no encontrada", "Inicio", "/es/articulos/", "Explorar artículos", "Alto contraste"],
};
const missing = [
  [`/${probe}`, "pt-BR"], [`/pt-br/${probe}/`, "pt-BR"], [`/english/${probe}/`, "pt-BR"],
  [`/en/${probe}/`, "en"], [`/es/${probe}/`, "es-419"],
  ["/artigos/artigo-ausente/", "pt-BR"], ["/en/articles/missing-article/", "en"],
  ["/es/articulos/articulo-ausente/", "es-419"],
  [`/en/${probe}/level/three/?ref=not-found-marker#fragment-marker`, "en"],
];

async function check404(page, route, language) {
  const [home, title, homeLabel, articles, articlesLabel] = locales[language];
  const response = await page.goto(origin + route, { waitUntil: "load" });
  assert.equal(response.status(), 404, route);
  assert.equal(response.request().redirectedFrom(), null, route);
  assert.equal(page.url(), origin + route);
  assert.equal(await page.locator("html").getAttribute("lang"), language, route);
  assert.equal(await page.title(), title + " | Rodrigo de Oliveira");
  assert.equal(await page.getByRole("heading", { name: "404 " + title, level: 1 }).count(), 1);
  assert.equal(await page.getByRole("main").getByRole("link", { name: homeLabel }).getAttribute("href"), home);
  assert.equal(await page.getByRole("link", { name: articlesLabel }).getAttribute("href"), articles);
  assert.equal(await page.locator("header .brand").getAttribute("href"), home);
  assert.equal(await page.locator('meta[name="robots"]').getAttribute("content"), "noindex, follow");
  assert.equal(await page.locator('link[rel="canonical"], link[hreflang], script[type="application/ld+json"], [data-pwa-offline]').count(), 0);
  assert.doesNotMatch(await page.locator("body").innerText(), /not-found-marker|fragment-marker/);
  return response;
}

async function checkLayout(page, language) {
  const [home, , homeLabel, , articlesLabel, contrastLabel] = locales[language];
  await check404(page, home + probe + "/", language);
  for (const width of [320, 360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 900 });
    for (const label of [homeLabel, articlesLabel]) {
      const bounds = await page.getByRole("main").getByRole("link", { name: label }).boundingBox();
      assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= width && bounds.height >= 44, label);
    }
    if (evidence && (width === 390 || width === 1440)) {
      const device = width === 390 ? "mobile" : "desktop";
      await page.screenshot({ path: path.join(evidence, `404-${language}-${device}.png`), fullPage: true });
    }
  }
  await page.setViewportSize({ width: 320, height: 720 });
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  assert.equal(await page.evaluate(() => {
    const viewport = window.innerWidth;
    return [...document.querySelectorAll("h1, .hero-copy, .hero-actions a")].every((element) => {
      const bounds = element.getBoundingClientRect();
      return bounds.right <= viewport && element.scrollWidth <= element.clientWidth + 1;
    });
  }), true, language + " at 200% text size");

  const appearance = page.locator("#appearance-toggle");
  await appearance.click();
  const contrast = page.getByRole("checkbox", { name: contrastLabel });
  await contrast.check();
  assert.equal(await page.locator("html").getAttribute("data-contrast"), "high");
  await contrast.uncheck();
  assert.equal(await page.locator("html").getAttribute("data-contrast"), "normal");
  await page.keyboard.press("Escape");
  assert.equal(await appearance.evaluate((button) => document.activeElement === button), true);
}

(async () => {
  if (evidence) fs.mkdirSync(evidence, { recursive: true });
  const browser = await playwright[engine].launch({ headless: true });
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    const page = await context.newPage();
    const errors = [];
    const assets = new Set();
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (response) => {
      const url = new URL(response.url());
      if (!url.pathname.startsWith("/assets/")) return;
      const knownRevalidation = response.status() === 304 && assets.has(url.href);
      if (url.origin !== origin || (!response.ok() && !knownRevalidation)) {
        errors.push(`Unexpected asset response ${response.status()}: ${response.url()}`);
      } else if (response.ok()) {
        assets.add(url.href);
      }
    });
    await page.addInitScript(() => {
      window.violations = [];
      document.addEventListener("securitypolicyviolation", (event) => window.violations.push(event.effectiveDirective));
    });
    for (const [route, language] of missing) {
      await check404(page, route, language);
      assert.deepEqual(await page.evaluate(() => window.violations), [], route);
      assert.equal(await page.getByRole("navigation", { name: languageNavigation }).count(), 0);
    }
    // Real language roots are valid. Replay the fixture's actual 404 response
    // at the slashless paths to exercise locale selection without removing them.
    const slashless = /^http:\/\/127\.0\.0\.1:\d+\/(?:en|es)$/;
    await page.route(slashless, async (route) => {
      const response = await context.request.get(origin + "/" + probe);
      const csp = (await response.text()).match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)[1];
      await route.fulfill({
        response,
        headers: { ...response.headers(), "content-security-policy": csp + "; frame-ancestors 'none'" },
      });
    });
    for (const language of ["en", "es-419"]) {
      const route = locales[language][0].slice(0, -1);
      const response = await check404(page, route, language);
      assert.match(response.headers()["content-security-policy"], /frame-ancestors 'none'/);
      assert.deepEqual(await page.evaluate(() => window.violations), [], route);
    }
    await page.unroute(slashless);
    for (const name of ["css/site.css", "css/contrast.css", "css/not-found.css", "js/not-found.js", "js/contrast.js"]) {
      assert.ok(assets.has(origin + "/assets/" + name), name);
    }
    assert.equal((await context.request.head(origin + "/" + probe)).status(), 404);
    for (const language of Object.keys(locales)) await checkLayout(page, language);
    assert.deepEqual(errors, []);

    await page.setViewportSize({ width: 390, height: 844 });
    await check404(page, "/en/" + probe, "en");
    // Link traversal in WebKit depends on system keyboard settings.
    if (engine === "webkit") await page.locator(".skip-link").focus();
    else await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement.className), "skip-link");
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "main");
    const home = page.getByRole("main").getByRole("link", { name: "Home" });
    if (engine === "webkit") await home.focus();
    else await page.keyboard.press("Tab");
    assert.equal(await home.evaluate((element) => element === document.activeElement &&
      getComputedStyle(element).outlineStyle === "solid"), true);
    await page.keyboard.press("Enter");
    await page.waitForURL(origin + "/en/");
    assert.equal(await page.getByRole("main").count(), 1);
    await context.close();

    const noScript = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 320, height: 720 } });
    const fallback = await noScript.newPage();
    for (const [route, label, destination, language, hreflang] of [
      ["/es/" + probe, "Português", "/", null, "pt-BR"],
      ["/en/" + probe, "English", "/en/", "en", "en"],
      ["/es/" + probe, "Español", "/es/", "es-419", "es"],
    ]) {
      await check404(fallback, route, "pt-BR");
      const navigation = fallback.getByRole("navigation", { name: languageNavigation });
      const link = navigation.getByRole("link", { name: label });
      assert.equal(await link.getAttribute("href"), destination);
      assert.equal(await link.getAttribute("lang"), language);
      assert.equal(await link.getAttribute("hreflang"), hreflang);
      const bounds = await link.boundingBox();
      assert.ok(bounds && bounds.x >= 0 && bounds.x + bounds.width <= 320 && bounds.height >= 44, label);
      await link.focus();
      assert.equal(await link.evaluate((element) => getComputedStyle(element).outlineStyle), "solid");
      await fallback.keyboard.press("Enter");
      await fallback.waitForURL(origin + destination);
    }
    await check404(fallback, "/es/" + probe, "pt-BR");
    await fallback.getByRole("link", { name: "Explorar artigos" }).click();
    await fallback.waitForURL(origin + "/artigos/");
    await noScript.close();

    const installed = await browser.newContext({ serviceWorkers: "allow" });
    const pwa = await installed.newPage();
    await pwa.goto(origin + "/");
    await pwa.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
    const retired = await check404(pwa, "/publicacoes/", "pt-BR");
    assert.equal(retired.fromServiceWorker(), true);
    for (const route of ["/en/" + probe + "/", "/es/articulos/articulo-ausente/"]) {
      const response = await check404(pwa, route, route.startsWith("/en/") ? "en" : "es-419");
      assert.equal(response.fromServiceWorker(), true, route);
    }
    assert.equal((await pwa.goto(origin + "/404.html")).status(), 200, "local static file");
    const cachePaths = await pwa.evaluate(async () => {
      const names = await caches.keys();
      const entries = await Promise.all(names.map(async (name) => (await caches.open(name)).keys()));
      return entries.flat().map((request) => new URL(request.url).pathname);
    });
    assert.ok(!cachePaths.some((name) => /404\.html|__test_not_found__|articulo-ausente/.test(name)));
    await pwa.goto(origin + "/__pwa_test_503__/" + probe);
    assert.equal(await pwa.locator("[data-pwa-offline]").count(), 1);
    // The existing cross-browser PWA suite also stops the origin to verify
    // genuine network failure on engines where browser emulation is incomplete.
    await installed.close();
    console.log(`Native 404, localization, keyboard, reflow and PWA passed in ${engine}.`);
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
