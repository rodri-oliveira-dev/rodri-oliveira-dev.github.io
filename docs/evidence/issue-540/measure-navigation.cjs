"use strict";

const assert = require("node:assert/strict");
const { performance } = require("node:perf_hooks");

const languages = [
  ["/", "/artigos/", "/artigos/eventos-de-dominio-perspectiva-arquitetural/", "/biblioteca-offline/"],
  ["/en/", "/en/articles/", "/en/articles/domain-events-architectural-perspective/", "/en/offline-library/"],
  ["/es/", "/es/articulos/", "/es/articulos/eventos-de-dominio-perspectiva-de-la-arquitectura/", "/es/biblioteca-offline/"],
];
const observer = () => {
  const collected = window.roadmap540 = { shifts: [], tasks: [], events: [] };
  const observe = (type, callback, options = {}) => {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) return;
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) callback(entry);
    }).observe({ type, buffered: true, ...options });
  };
  observe("largest-contentful-paint", (entry) => {
    const element = entry.element;
    collected.lcp = {ms: entry.startTime, tag: element?.tagName, id: element?.id, classes: element?.className};
  });
  observe("layout-shift", (entry) => {
    if (!entry.hadRecentInput) collected.shifts.push({
      at: entry.startTime, value: entry.value,
      nodes: entry.sources.map(({node, previousRect, currentRect}) => ({
        tag: node?.tagName, id: node?.id, classes: node?.className?.baseVal ?? node?.className,
        previous: [previousRect.x, previousRect.y, previousRect.width, previousRect.height],
        current: [currentRect.x, currentRect.y, currentRect.width, currentRect.height],
      })),
    });
  });
  observe("longtask", (entry) => collected.tasks.push({at: entry.startTime, ms: entry.duration}));
  observe("event", (entry) => {
    if (entry.interactionId) collected.events.push({
      event: entry.name, ms: entry.duration,
      input: entry.processingStart - entry.startTime,
      processing: entry.processingEnd - entry.processingStart,
      presentation: Math.max(0, entry.startTime + entry.duration - entry.processingEnd),
    });
  }, {durationThreshold: 16});
};

async function snapshot(page, action) {
  const start = performance.now();
  const response = await action();
  const readyMs = Math.round(performance.now() - start);
  await page.waitForTimeout(350);
  return page.evaluate(({readyMs, fromServiceWorker, status}) => {
    const nav = performance.getEntriesByType("navigation")[0];
    const fcp = performance.getEntriesByName("first-contentful-paint")[0];
    const resources = performance.getEntriesByType("resource");
    return {
      readyMs, fromServiceWorker, status,
      ttfbMs: Math.round(nav.responseStart),
      dclMs: Math.round(nav.domContentLoadedEventEnd),
      loadMs: Math.round(nav.loadEventEnd),
      fcpMs: fcp ? Math.round(fcp.startTime) : null,
      transferBytes: nav.transferSize + resources.reduce((sum, resource) => sum + resource.transferSize, 0),
      requests: resources.length + 1,
      ...window.roadmap540,
    };
  }, {readyMs, status: response?.status() ?? null, fromServiceWorker: response?.fromServiceWorker() ?? null});
}

async function measure(browser, routes, origin, profile) {
  const [home, catalog, article, library] = routes;
  const slow = profile === "slow";
  const standalone = profile === "standalone";
  const context = await browser.newContext({viewport: {width: 390, height: 844}});
  const page = await context.newPage();
  await page.addInitScript(observer);
  if (standalone) await page.addInitScript(() => Object.defineProperty(navigator, "standalone", {value: true}));
  let throttle;
  if (slow) {
    const cdp = await context.newCDPSession(page);
    await cdp.send("Network.enable");
    throttle = () => cdp.send("Network.emulateNetworkConditions", {
      offline: false, latency: 150, downloadThroughput: 187500, uploadThroughput: 93750, connectionType: "cellular3g",
    });
    await throttle();
    await cdp.send("Emulation.setCPUThrottlingRate", {rate: 4});
  }
  const goto = (route) => page.goto(origin + route, {waitUntil: "domcontentloaded"});
  const follow = async (link, route) => {
    const [response] = await Promise.all([
      page.waitForResponse((value) => value.request().isNavigationRequest() && new URL(value.url()).pathname === route),
      page.waitForURL((url) => url.pathname === route, {waitUntil: "domcontentloaded"}),
      link.press("Enter"),
    ]);
    assert.ok(response.ok(), `Navigation failed for ${route}`);
    return response;
  };
  try {
    const result = {};
    result.coldHome = await snapshot(page, () => goto(home));
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, {timeout: 20000});
    result.controlledHome = await snapshot(page, () => goto(home));
    const menu = page.locator(".mobile-nav-toggle:visible");
    if (!standalone && await menu.count()) await menu.press("Enter");
    const navigation = standalone ? ".installed-nav" : "header";
    const toCatalog = page.locator(`${navigation} a[href="${catalog}"]:visible`).first();
    result.firstCatalog = await snapshot(page, () => follow(toCatalog, catalog));
    const search = page.locator("#article-search");
    await search.fill("DDD");
    await page.waitForFunction(() => new URL(location.href).searchParams.get("q") === "DDD");
    const tag = page.locator("#article-tag");
    await tag.selectOption("ddd");
    await page.waitForFunction(() => new URL(location.href).searchParams.get("tag") === "ddd");
    await page.waitForTimeout(100);
    result.catalogInteraction = await page.evaluate(() => window.roadmap540.events);
    const catalogHref = new URL(page.url());
    const openArticle = page.locator(`a[data-article-open="title"][href="${article}"]:visible`).first();
    result.firstArticle = await snapshot(page, () => follow(openArticle, article));
    const favorite = page.locator("[data-favorite]:visible").first();
    await favorite.click();
    await favorite.waitFor();
    assert.equal(await favorite.getAttribute("aria-pressed"), "true");
    const save = page.locator(".pwa-save-action:visible").first();
    await save.click();
    await page.waitForFunction(async (route) => {
      for (const key of await caches.keys()) {
        if (!key.includes("saved")) continue;
        if (await (await caches.open(key)).match(route)) return true;
      }
      return false;
    }, origin + article, {timeout: 15000});
    result.articleInteraction = await page.evaluate(() => window.roadmap540.events);
    result.backToCatalog = await snapshot(page, () => page.goBack({waitUntil: "domcontentloaded"}));
    assert.equal(new URL(page.url()).pathname, catalogHref.pathname);
    assert.equal(new URL(page.url()).search, catalogHref.search);
    result.warmCatalog = await snapshot(page, () => goto(catalog));
    result.warmArticle = await snapshot(page, () => goto(article));
    await goto(library);
    await context.setOffline(true);
    result.offlineArticle = await snapshot(page, () => goto(article));
    assert.equal(await page.locator("article").count(), 1);
    result.offlineLibrary = await snapshot(page, () => goto(library));
    assert.equal(await page.locator(`[data-pwa-saved] a[href="${article}"]`).count(), 1);
    result.offlineFallback = await snapshot(page, () => goto(home + "case-studies/never-visited-540/"));
    assert.equal(await page.locator("[data-pwa-offline]").count(), 1);
    await context.setOffline(false);
    await throttle?.();
    result.reconnectedCatalog = await snapshot(page, () => goto(catalog));
    assert.equal(await search.count(), 1);
    const themeBefore = performance.now();
    await page.locator("#appearance-toggle").press("Enter");
    await page.locator('input[name="portfolio-theme"][value="light"]').check();
    await page.waitForFunction(() => document.documentElement.dataset.theme === "light");
    result.theme = {ms: Math.round(performance.now() - themeBefore)};
    await page.keyboard.press("Escape");
    const currentLanguage = languages.indexOf(routes);
    const destination = languages[(currentLanguage + 1) % languages.length][1];
    await page.locator("#language-toggle").press("Enter");
    result.languageChange = await snapshot(page, () => follow(
      page.locator(`#header-language-options a[href="${destination}"]`), destination,
    ));
    return result;
  } finally {
    await context.close();
  }
}

async function measureNavigation(chromium, origin, profile) {
  assert.ok(["loopback", "slow", "standalone"].includes(profile));
  const browser = await chromium.launch({headless: true, channel: "chromium"});
  try {
    const result = {};
    for (const routes of languages) {
      const samples = result[routes[0]] = [];
      for (let i = 0; i < 3; i += 1) samples.push(await measure(browser, routes, origin, profile));
    }
    return {browser: browser.version(), profile, width: 390, height: 844, result};
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  const { chromium } = require("playwright");
  const origin = process.argv[2];
  const profile = process.argv[3] || process.env.PERF_NAV_PROFILE || "loopback";
  measureNavigation(chromium, origin, profile).then((result) => {
    console.log(JSON.stringify(result));
  }).catch((error) => { console.error(error); process.exitCode = 1; });
}

module.exports = { measureNavigation };
