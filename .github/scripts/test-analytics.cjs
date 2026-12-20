const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const path = require("node:path");
const { after, before, test } = require("node:test");
const playwright = require("playwright");

const root = path.resolve(__dirname, "../..");
const edge = require("../security-edge-policy.json").htmlClasses;
const origin = "https://rodrioliveira.com";
const tag = "https://www.googletagmanager.com/gtag/js";
const collect = "https://www.google-analytics.com/g/collect";
const measurement = "G-TESTFIXTURE";
const key = "portfolio-analytics-v1";
const browserName = process.env.PWA_BROWSER || "chromium";
let browser;

before(async () => { browser = await playwright[browserName].launch(); });
after(async () => { await browser?.close(); });

const googleFixture = `
  const layer = window.dataLayer;
  const flag = "ga-disable-${measurement}";
  if (!window[flag]) {
    document.cookie = "_ga=fixture; Secure; Path=/; Domain=rodrioliveira.com";
    document.cookie = "_ga_TESTFIXTURE=fixture; Secure; Path=/";
  }
  const push = layer.push.bind(layer);
  layer.push = function (entry) {
    if (entry[0] === "event" && !window[flag]) {
      fetch("${collect}", { method: "POST", body: JSON.stringify([entry[1], entry[2]]) }).catch(() => {});
    }
    return push(entry);
  };
`;

async function fixture(t, { active = true, observed = false, missingAnalyticsPolicy = false, tagBody = async () => googleFixture } = {}) {
  const context = await browser.newContext({ serviceWorkers: "block" });
  t.after(() => context.close());
  const google = [];
  const events = [];
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) {
      google.push(url.href);
      if (url.origin + url.pathname === tag && url.search === `?id=${measurement}`) {
        return route.fulfill({ contentType: "text/javascript", body: await tagBody() });
      }
      if (url.href === collect) {
        events.push(JSON.parse(route.request().postData()));
        return route.fulfill({ status: 204, headers: { "access-control-allow-origin": origin } });
      }
      return route.abort();
    }
    const relative = url.pathname.slice(1) + (url.pathname.endsWith("/") ? "index.html" : "");
    const file = path.join(root, relative);
    if (url.pathname.endsWith(".pdf")) {
      return route.fulfill({ contentType: "application/pdf", body: "%PDF-1.4" });
    }
    if (relative === "assets/js/analytics.mjs" && active) {
      const disabled = await readFile(file, "utf8");
      assert.match(disabled, /measurementId: "",\s*enabled: false/);
      return route.fulfill({
        contentType: "text/javascript",
        body: disabled.replace(/measurementId: "",\s*enabled: false/, `measurementId: "${measurement}", enabled: true`),
      });
    }
    const group = Object.values(edge).find((entry) => entry.paths.includes(url.pathname) ||
      entry.pathPrefixes?.some((prefix) => url.pathname.startsWith(prefix)));
    try {
      const csp = observed ? group?.observedCsp || group?.enforcementCsp : group?.enforcementCsp;
      const headers = group && relative.endsWith(".html") ? {
        "content-security-policy": missingAnalyticsPolicy
          ? csp.replace("trusted-types pwa-worker portfolio-analytics;", "trusted-types pwa-worker;")
          : csp,
      } : undefined;
      await route.fulfill({ path: file, headers });
    } catch { await route.abort(); }
  });
  const page = await context.newPage();
  const violations = [];
  await context.exposeFunction("captureViolation", (directive) => violations.push(directive));
  await context.addInitScript(() => document.addEventListener("securitypolicyviolation",
    (event) => window.captureViolation(event.effectiveDirective)));
  return { context, page, google, events, violations };
}

const button = (page, action) => page.locator(`[data-analytics-${action}]`);
const open = (page) => page.locator("[data-analytics] summary").click();
const cookies = async (context) => (await context.cookies()).filter(({ name }) => /^_ga(?:_|$)/.test(name));
const commands = (page) => page.evaluate(() => window.dataLayer?.map((entry) => Array.from(entry)) || []);

async function waitForEvents(events, count) {
  const until = Date.now() + 5000;
  while (events.length < count && Date.now() < until) await new Promise((resolve) => setTimeout(resolve, 25));
  assert.equal(events.length, count);
}

test("the shipped configuration remains off even when a choice has already been stored", async (t) => {
  const { context, page, google, violations } = await fixture(t, { active: false });
  await context.addInitScript((preference) => localStorage.setItem(preference,
    JSON.stringify({ decision: "granted", expires: Date.now() + 3600000 })), key);
  for (const [route, locale, label] of [
    ["/", "pt-BR", "Preferências de estatísticas"],
    ["/en/", "en", "Analytics preferences"],
    ["/es/", "es-419", "Preferencias de estadísticas"],
  ]) {
    await page.goto(origin + route);
    assert.equal(await page.locator("html").getAttribute("lang"), locale);
    assert.equal(await page.locator("[data-analytics] summary").textContent(), label);
    assert.equal(await page.locator("#analytics-privacy h2").count(), 1);
    await open(page);
    assert.equal(await page.locator("[data-analytics] a").getAttribute("href"), route + "#analytics-privacy");
    assert.equal(await button(page, "accept").isVisible(), false);
    assert.equal(await page.locator('link[rel="preconnect"], link[rel="dns-prefetch"]')
      .evaluateAll((links) => links.some((link) => /google/.test(link.href))), false);
    assert.deepEqual(await commands(page), []);
  }
  assert.deepEqual(await cookies(context), []);
  assert.deepEqual(google, []);
  assert.deepEqual(violations, []);
});

test("decline survives navigation and storage denial still blocks Google", async (t) => {
  const { context, page, google } = await fixture(t);
  await page.goto(origin + "/");
  await open(page);
  assert.deepEqual(google, []);
  assert.deepEqual(await cookies(context), []);
  await page.evaluate((preference) => localStorage.setItem(preference,
    JSON.stringify({ decision: "granted", expires: Date.now() - 10 })), key);
  await page.reload();
  await open(page);
  assert.deepEqual(google, []);
  await button(page, "decline").click();
  await page.goto(origin + "/es/");
  await open(page);
  assert.match(await page.locator("[data-analytics-status]").textContent(), /desactivadas/);
  assert.deepEqual(google, []);
  assert.deepEqual(await cookies(context), []);
  await page.addInitScript(() => { Object.defineProperty(window, "localStorage", { get() { throw new Error("blocked"); } }); });
  await page.reload();
  await open(page);
  await button(page, "accept").click();
  assert.match(await page.locator("[data-analytics-status]").textContent(), /No se pudo/);
  assert.deepEqual(google, []);
});

test("granted consent sends one view per document and only the declared interactions", async (t) => {
  const { context, page, google, events, violations } = await fixture(t, { observed: true });
  await page.goto(origin + "/en/");
  await open(page);
  for (const width of [320, 360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(await page.evaluate(() => document.querySelector("[data-analytics]").scrollWidth <=
      document.querySelector("[data-analytics]").clientWidth + 1), `analytics reflow at ${width}px`);
  }
  await page.locator("[data-analytics] summary").focus();
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement.hasAttribute("data-analytics-accept")), true);
  await page.keyboard.press("Enter");
  await waitForEvents(events, 1);
  await button(page, "accept").click();
  assert.deepEqual(events[0], ["page_view", { send_to: measurement }]);
  const layer = await commands(page);
  assert.deepEqual(layer[0], ["consent", "default", {
    analytics_storage: "denied", ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied",
  }]);
  assert.deepEqual(layer[1], ["consent", "update", { ...layer[0][2], analytics_storage: "granted" }]);
  assert.equal(layer[2][1].page_location, origin + "/en/");
  assert.equal(layer[2][1].page_referrer, "");
  assert.equal(layer[2][1].page_language, "en");
  assert.equal(layer[2][1].visit_context, "browser");
  assert.equal(layer.find(([name]) => name === "config")[2].send_page_view, false);
  assert.equal(google.filter((url) => url.startsWith(tag)).length, 1);
  assert.equal((await cookies(context)).length, 2);

  const professional = await page.locator('a[href="https://github.com/rodri-oliveira-dev"]').first().elementHandle();
  await professional.evaluate((link) => {
    link.target = "_blank";
    link.href += "?credential=synthetic-sensitive";
  });
  await professional.click();
  await waitForEvents(events, 2);
  assert.deepEqual(events[1], ["professional_link_click", { destination: "github", send_to: measurement }]);
  await page.goto(origin + "/en/resume/");
  await waitForEvents(events, 3);
  await page.locator(".pwa-connection").evaluate((notice) => {
    notice.hidden = false;
    notice.dataset.state = "offline";
    notice.textContent = "Connection unavailable.";
  });
  await page.locator(".site-header .resume-download[download]").click();
  await waitForEvents(events, 4);
  assert.deepEqual(events[3], ["file_download", { file_extension: "pdf", resume_language: "en", send_to: measurement }]);
  assert.deepEqual(violations, []);
});

test("installed article context, search input and sensitive URL exclusions", async (t) => {
  const { context, page, google, events } = await fixture(t);
  await context.addInitScript((preference) => {
    Object.defineProperty(navigator, "standalone", { value: true });
    localStorage.setItem(preference, JSON.stringify({ decision: "granted", expires: Date.now() + 3600000 }));
  }, key);
  await page.goto(origin + "/artigos/?q=synthetic-sensitive");
  assert.deepEqual(google, []);
  await page.goto(origin + "/es/?token=synthetic-sensitive#private");
  assert.deepEqual(google, []);
  await page.goto(origin + "/artigos/");
  const article = await page.locator('main a[href^="/artigos/"]:not([href*="?"]):not([href="/artigos/"])').first().getAttribute("href");
  assert.deepEqual(google, []);
  await page.goto(origin + article);
  await waitForEvents(events, 1);
  const metadata = (await commands(page)).find(([name]) => name === "set")[1];
  assert.equal(metadata.content_type, "article");
  assert.equal(metadata.page_language, "pt-BR");
  assert.equal(metadata.visit_context, "pwa");
  assert.equal(metadata.page_location, origin + article);
});

test("withdrawal removes GA cookies, stops existing tabs and survives reload", async (t) => {
  const { context, page, google, events } = await fixture(t);
  await page.goto(origin + "/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  const second = await context.newPage();
  await second.goto(origin + "/es/");
  await waitForEvents(events, 2);
  await second.evaluate(() => { document.cookie = "essential=fixture; Secure; Path=/"; });
  await open(second);
  await button(second, "revoke").click();
  await page.waitForFunction((id) => window[`ga-disable-${id}`] === true, measurement);
  assert.deepEqual(await cookies(context), []);
  assert.ok((await context.cookies()).some(({ name }) => name === "essential"));
  assert.equal(await second.evaluate((id) => window[`ga-disable-${id}`], measurement), true);
  assert.equal(await second.locator(`script[src^="${tag}"]`).count(), 0);
  const requests = google.length;
  await second.reload();
  assert.deepEqual(await commands(second), []);
  assert.equal(google.length, requests);
  assert.equal(events.length, 2);
});

test("withdrawal during script loading discards bootstrap and does not send a view", async (t) => {
  let finish;
  const blocked = new Promise((resolve) => { finish = () => resolve(googleFixture); });
  const { context, page, google, events } = await fixture(t, { tagBody: () => blocked });
  try {
    await page.goto(origin + "/");
    await open(page);
    const loading = page.waitForRequest(`${tag}?id=${measurement}`);
    await button(page, "accept").click();
    await loading;
    await button(page, "revoke").click();
    assert.deepEqual(await commands(page), []);
  } finally {
    finish();
  }
  await page.waitForLoadState();
  assert.equal(google.length, 1);
  assert.deepEqual(events, []);
  assert.deepEqual(await cookies(context), []);
});

test("offline documents and offline interactions are not replayed after reconnect", async (t) => {
  const { context, page, google, events } = await fixture(t);
  await page.goto(origin + "/en/resume/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  await context.setOffline(true);
  await page.waitForFunction((id) => window[`ga-disable-${id}`] === true, measurement);
  await page.locator(".site-header .resume-download[download]").click();
  await context.setOffline(false);
  await page.waitForFunction(() => navigator.onLine);
  assert.equal((await commands(page)).filter(([name]) => name === "event").length, 1);
  // Model a saved document booting without network. The PWA suites also cover
  // actual offline navigation through the project's Service Worker.
  await context.addInitScript(() => {
    Object.defineProperty(navigator, "onLine", { configurable: true, value: false });
  });
  const savedPage = await context.newPage();
  await savedPage.goto(origin + "/es/");
  assert.deepEqual(await commands(savedPage), []);
  await savedPage.evaluate(() => {
    Object.defineProperty(navigator, "onLine", { value: true });
    window.dispatchEvent(new Event("online"));
    document.dispatchEvent(new Event("visibilitychange"));
  });
  assert.deepEqual(await commands(savedPage), []);
  assert.equal(google.length, 2);
  assert.equal(events.length, 1);
});

test("a restrictive edge header without the Analytics Trusted Types policy fails closed", async (t) => {
  const { page, google, violations } = await fixture(t, { observed: true, missingAnalyticsPolicy: true });
  await page.goto(origin + "/");
  if (!await page.evaluate(() => Boolean(window.trustedTypes))) return t.skip("Trusted Types unavailable");
  await open(page);
  await button(page, "accept").click();
  await page.waitForFunction(() => window.dataLayer === undefined);
  assert.deepEqual(google, []);
  await t.waitFor(() => assert.ok(violations.includes("trusted-types")));
});
