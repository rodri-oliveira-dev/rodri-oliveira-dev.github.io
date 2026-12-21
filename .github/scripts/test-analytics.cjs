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
const cookieSeconds = 90 * 24 * 60 * 60;
const resumeRoutes = [
  ["/curriculo/", "pt-BR"], ["/en/resume/", "en"], ["/es/curriculo/", "es-419"],
];
const browserName = process.env.PWA_BROWSER || "chromium";
const fixtureVersion = "131";
const approvedAgent = `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${fixtureVersion}.0.0.0 Safari/537.36`;
let browser;

before(async () => {
  browser = await playwright[browserName].launch({ channel: process.env.GA4_BROWSER_CHANNEL || undefined });
});
after(async () => { await browser?.close(); });

const googleFixture = `
  const layer = window.dataLayer;
  const flag = "ga-disable-${measurement}";
  let consent, metadata, configured, engaged;
  const send = (name, params) => {
    if (window[flag] || consent !== "granted" || !configured) return;
    fetch("${collect}", { method: "POST", body: JSON.stringify([name, { ...metadata, ...params }]) }).catch(() => {});
  };
  const apply = ([command, action, params]) => {
    if (command === "consent") consent = params.analytics_storage;
    if (command === "set") metadata = action;
    if (command === "config" && !window[flag] && consent === "granted") {
      configured = true;
      const attributes = "; Secure; Path=" + params.cookie_path + "; Max-Age=" + params.cookie_expires;
      if (params.cookie_update !== false || !document.cookie.includes("_ga=")) {
        document.cookie = "_ga=fixture" + attributes + "; Domain=" + params.cookie_domain;
        document.cookie = "_ga_TESTFIXTURE=fixture" + attributes;
      }
      if (params.send_page_view !== false) send("page_view");
    }
    if (command === "event") send(action, params);
  };
  window.fixtureAtEvaluation = layer.map(([command, action]) => [command, action]);
  layer.forEach(apply);
  const push = layer.push.bind(layer);
  layer.push = function (entry) {
    apply(entry);
    return push(entry);
  };
  document.addEventListener("visibilitychange", (event) => {
    if (event.isTrusted || document.visibilityState !== "hidden" || engaged || window[flag] || !configured) return;
    engaged = true;
    send("user_engagement", { send_to: "${measurement}" });
  });
`;

async function fixture(t, {
  active = true, observed = false, missingAnalyticsPolicy = false,
  tagBody = () => googleFixture, beforeModule = async () => {},
  userAgent = approvedAgent,
  measurementId = measurement, vendorPayloads, approvedInstalled = false,
} = {}) {
  const context = await browser.newContext({ serviceWorkers: "block", userAgent });
  t.after(() => context.close());
  // This suite isolates tag lifecycle. The PWA suite exercises the real probe.
  await context.addInitScript(() => {
    Object.defineProperty(navigator.serviceWorker, "controller", { value: { scriptURL: location.origin + "/sw.js" } });
    const network = window.fetch.bind(window);
    window.fetch = (input, options) => input === "/api/analytics/probe"
      ? Promise.resolve(new Response(null, { status: 204, headers: { "X-Portfolio-Analytics": "portfolio-analytics-v1" } }))
      : network(input, options);
  });
  const google = [];
  const events = [];
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) {
      if (/(^|\.)(?:google(?:-analytics)?\.com|googletagmanager\.com|doubleclick\.net|googlesyndication\.com)$/.test(url.hostname)) {
        google.push(url.href);
      }
      if (url.origin + url.pathname === tag && url.search === `?id=${measurementId}`) {
        return route.fulfill({ contentType: "text/javascript", body: await tagBody() });
      }
      if (vendorPayloads && url.pathname === "/g/collect" &&
          ["https://www.google-analytics.com", "https://region1.google-analytics.com"].includes(url.origin)) {
        vendorPayloads.push({ query: url.searchParams, body: route.request().postData() ?? "" });
        return route.fulfill({ status: 204, headers: { "access-control-allow-origin": origin } });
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
      await beforeModule();
      const disabled = await readFile(file, "utf8");
      assert.match(disabled, /measurementId: "",\s*enabled: false/);
      return route.fulfill({
        contentType: "text/javascript",
        body: disabled.replace(/measurementId: "",\s*enabled: false,\s*approvedBrowser: "",\s*approvedInstalled: false/,
          `measurementId: "${measurementId}", enabled: true, approvedBrowser: "${fixtureVersion}", approvedInstalled: ${approvedInstalled}`),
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
const metadataFor = (route, language, contentType = "page", visitContext = "browser") => ({
  page_location: origin + route, page_referrer: "", ignore_referrer: true, page_title: contentType,
  page_language: language, visit_context: visitContext, content_type: contentType,
});

test("the current public Google tag respects the browser privacy contract with collection intercepted", {
  skip: process.env.GA4_TEST_PUBLIC_TAG !== "1",
}, async (t) => {
  const vendorId = "G-2FV9XXP4RE";
  const asset = await fetch(`${tag}?id=${vendorId}`, {
    redirect: "error", signal: AbortSignal.timeout(15000),
  });
  assert.ok(asset.ok, "Google tag asset unavailable");
  const tagSource = await asset.text();
  const payloads = [];
  const { page, context, google, violations } = await fixture(t, {
    observed: true, measurementId: vendorId, vendorPayloads: payloads, tagBody: () => tagSource,
  });
  await page.goto(origin + "/en/", { referer: "https://fixture.invalid/?email=fixture%40example.invalid" });
  await open(page);
  assert.equal(google.length, 0, "the tag tried to contact Google before opt-in");
  assert.equal((await cookies(context)).length, 0, "analytics cookies exist before opt-in");
  await button(page, "accept").click();
  await page.waitForFunction(() => window.dataLayer?.some((entry) => entry[1] === "page_view"));
  const deadline = Date.now() + 5000;
  while (!payloads.length && Date.now() < deadline) await new Promise((resolve) => setTimeout(resolve, 25));
  assert.ok(payloads.length, `No page view payload. CSP directives reported: ${[...new Set(violations)].join(", ")}`);
  const parameters = payloads.flatMap(({ query, body }) => body
    ? body.split("\n").filter(Boolean).map((line) => new URLSearchParams([...query, ...new URLSearchParams(line)]))
    : [query]);
  const views = parameters.filter((params) => params.get("en") === "page_view");
  assert.equal(views.length, 1, "expected one page view");
  assert.ok(payloads.every(({ query }) => query.getAll("tid").join(",") === vendorId),
    "the Worker requires the single consented destination in every collection URL");
  assert.ok(views.every((params) => params.get("tid") === vendorId &&
    params.get("dl") === origin + "/en/" && !params.get("dr")), "unexpected destination, location or referrer");
  const firstCookies = await cookies(context);
  const durations = firstCookies.map(({ expires }) => Math.round(expires - Date.now() / 1000));
  assert.ok(firstCookies.length, "no analytics cookie was set after consent");
  await new Promise((resolve) => setTimeout(resolve, 1100));
  await page.reload();
  await page.waitForFunction(() => window.dataLayer?.some((entry) => entry[1] === "page_view"));
  const expiredLater = (await cookies(context)).filter((cookie) => firstCookies.some((previous) =>
    previous.name === cookie.name && previous.expires < cookie.expires)).length;
  await open(page);
  await button(page, "revoke").click();
  assert.equal((await cookies(context)).length, 0, "GA cookies remained after revocation");
  assert.ok(!expiredLater && durations.every((seconds) => Math.abs(seconds - cookieSeconds) < 10),
    `GA cookie durations (seconds): ${durations}. Cookies with renewed expiry: ${expiredLater}.`);
});
const expectedEvent = (name, metadata, params = {}) => [name, { ...metadata, ...params, send_to: measurement }];

const sensitive = "fixture@example.invalid";
const activePreference = async (context) => context.addInitScript((preference) => {
  if (!localStorage.getItem(preference)) localStorage.setItem(preference,
    JSON.stringify({ decision: "granted", expires: Date.now() + 3600000 }));
}, key);

async function waitForEvents(events, count, route) {
  const until = Date.now() + 5000;
  while (events.length < count && Date.now() < until) await new Promise((resolve) => setTimeout(resolve, 25));
  assert.equal(events.length, count, route);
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
  const before = await cookies(context);
  const storedChoice = await page.evaluate((preference) => JSON.parse(localStorage.getItem(preference)), key);
  assert.equal(storedChoice.decision, "granted");
  assert.ok(storedChoice.expires > Date.now() + cookieSeconds * 1000 - 30000);
  assert.ok(storedChoice.expires <= Date.now() + cookieSeconds * 1000);
  await button(page, "accept").click();
  const homeMetadata = metadataFor("/en/", "en");
  assert.deepEqual(events[0], expectedEvent("page_view", homeMetadata));
  const layer = await commands(page);
  assert.deepEqual(layer[0], ["consent", "default", {
    analytics_storage: "denied", ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied",
  }]);
  assert.deepEqual(layer[1], ["consent", "update", { ...layer[0][2], analytics_storage: "granted" }]);
  assert.deepEqual(layer[2], ["set", homeMetadata]);
  assert.deepEqual(layer.find(([name]) => name === "config"), ["config", measurement, {
    send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false,
    cookie_domain: "rodrioliveira.com", cookie_path: "/", cookie_expires: cookieSeconds, cookie_update: false,
  }]);
  assert.deepEqual(await page.evaluate(() => window.fixtureAtEvaluation), [["consent", "default"]]);
  assert.equal(google.filter((url) => url.startsWith(tag)).length, 1);
  assert.equal(before.length, 2);
  for (const cookie of before) {
    assert.ok(cookie.expires > Date.now() / 1000 && cookie.expires <= Date.now() / 1000 + cookieSeconds);
    assert.equal(cookie.path, "/");
    assert.equal(cookie.secure, true);
  }

  const professional = await page.locator('a[href="https://github.com/rodri-oliveira-dev"]').first().elementHandle();
  await professional.evaluate((link, payload) => {
    link.target = "_blank";
    link.href += `?email=${payload}&token=fixture-token&subscriptionId=fixture-subscription&q=fixture-search`;
  }, sensitive);
  await professional.click();
  await waitForEvents(events, 2);
  assert.deepEqual(events[1], expectedEvent("professional_link_click", homeMetadata, { destination: "github" }));
  await page.evaluate(() => {
    history.pushState(null, "", "#analytics-privacy");
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
    document.dispatchEvent(new Event("visibilitychange"));
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await waitForEvents(events, 3);
  assert.deepEqual(events[2], expectedEvent("user_engagement", homeMetadata));
  assert.deepEqual((await commands(page)).filter(([name]) => name === "event").map(([, name]) => name),
    ["page_view", "professional_link_click"]);
  for (const [index, [route, language]] of resumeRoutes.entries()) {
    await page.goto(origin + route);
    const resumeMetadata = metadataFor(route, language, "resume");
    await waitForEvents(events, index * 2 + 4);
    await page.locator(".site-header .resume-download[download]").click();
    await waitForEvents(events, index * 2 + 5);
    assert.deepEqual(events.slice(-2), [expectedEvent("page_view", resumeMetadata),
      expectedEvent("file_download", resumeMetadata, { file_extension: "pdf", resume_language: language })]);
  }
  assert.deepEqual(await cookies(context), before);
  assert.doesNotMatch(JSON.stringify(events), /fixture@example\.invalid|fixture-token|fixture-subscription|fixture-search|github\.com|user_id/);
  assert.deepEqual(violations, []);
});

test("installed article context, search input and sensitive URL exclusions", async (t) => {
  const { context, page, google, events } = await fixture(t, { approvedInstalled: true });
  await context.addInitScript((preference) => {
    Object.defineProperty(navigator, "standalone", { value: true });
    localStorage.setItem(preference, JSON.stringify({ decision: "granted", expires: Date.now() + 3600000 }));
  }, key);
  for (const route of [
    "/artigos/?q=fixture-search", "/en/articles/", "/es/articulos/", "/en/#fixture-private", "/es/?token=fixture-token",
    "/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/", "/privacidade-web-push/",
    "/publicacoes/", "/en/publications/", "/es/publicaciones/",
  ]) {
    await page.goto(origin + route);
    await page.locator("[data-analytics]").waitFor();
    assert.deepEqual(await commands(page), [], route);
    assert.deepEqual(google, [], route);
  }
  for (const route of ["/notificacoes/?subscriptionId=fixture-subscription", "/offline.html", "/es/offline.html", "/404.html"]) {
    await page.goto(origin + route);
    assert.equal(await page.locator("[data-analytics]").count(), 0, route);
    assert.deepEqual(await commands(page), [], route);
    assert.deepEqual(google, [], route);
  }
  const articles = [
    ["/artigos/eventos-de-dominio-perspectiva-arquitetural/", "pt-BR"],
    ["/en/articles/domain-events-architectural-perspective/", "en"],
    ["/es/articulos/eventos-de-dominio-perspectiva-de-la-arquitectura/", "es-419"],
  ];
  for (const [index, [route, language]] of articles.entries()) {
    await page.goto(origin + route);
    await waitForEvents(events, index + 1);
    assert.deepEqual(events[index], expectedEvent("page_view", metadataFor(route, language, "article", "pwa")));
  }
});

test("every eligible sitemap route sends one view in its published language", async (t) => {
  const { context, page, google, events, violations } = await fixture(t, { observed: true });
  await activePreference(context);
  const sitemap = await readFile(path.join(root, "sitemap.xml"), "utf8");
  const excluded = new Set([
    "/artigos/", "/en/articles/", "/es/articulos/", "/publicacoes/", "/en/publications/", "/es/publicaciones/",
    "/privacidade-web-push/", "/notificacoes/",
  ]);
  const routes = Array.from(sitemap.matchAll(/<loc>([^<]+)<\/loc>/g), ([, url]) => new URL(url).pathname)
    .filter((route) => !excluded.has(route));
  assert.ok(routes.length > 0);
  for (const [index, route] of routes.entries()) {
    const language = route.startsWith("/en/") ? "en" : route.startsWith("/es/") ? "es-419" : "pt-BR";
    const kind = edge.resume.paths.includes(route) ? "resume" :
      edge.institutional.pathPrefixes.some((prefix) => route.startsWith(prefix)) ? "article" : "page";
    await page.goto(origin + route, { waitUntil: "domcontentloaded" });
    assert.equal(await page.locator("html").getAttribute("lang"), language, route);
    await waitForEvents(events, index + 1, route);
    assert.deepEqual(events[index], expectedEvent("page_view", metadataFor(route, language, kind)), route);
  }
  assert.equal(google.filter((url) => url === `${tag}?id=${measurement}`).length, routes.length);
  assert.deepEqual(violations, []);
});

test("a restored document keeps its view count and stops tracking after a BFCache lifecycle", async (t) => {
  const { page, google, events } = await fixture(t);
  await page.goto(origin + "/en/resume/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  await page.evaluate(() => {
    window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
    window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
  });
  await page.locator(".site-header .resume-download[download]").click();
  assert.equal(await page.evaluate((id) => window[`ga-disable-${id}`], measurement), true);
  assert.equal(await page.locator(`script[src^="${tag}"]`).count(), 0);
  assert.deepEqual((await commands(page)).filter(([name]) => name === "event").map(([, name]) => name), ["page_view"]);
  assert.equal(events.length, 1);
  assert.equal(google.length, 2);
});

test("entry fragment stays excluded after the article removes it", async (t) => {
  let releaseModule;
  const moduleGate = new Promise((resolve) => { releaseModule = resolve; });
  const { context, page, google } = await fixture(t, { beforeModule: () => moduleGate });
  await activePreference(context);
  const article = origin + "/en/articles/domain-events-architectural-perspective/";
  try {
    await page.goto(article + "#continue-reading", { waitUntil: "domcontentloaded" });
    await page.waitForURL(article, { waitUntil: "domcontentloaded" });
  } finally {
    releaseModule();
  }
  await page.locator("[data-analytics]").waitFor();
  assert.deepEqual(await commands(page), []);
  assert.deepEqual(google, []);
  assert.deepEqual(await cookies(context), []);
});

test("expiry before tag evaluation leaves granted/config commands and cookies absent", async (t) => {
  let releaseTag;
  const tagGate = new Promise((resolve) => { releaseTag = () => resolve(googleFixture); });
  const { context, page, google, events } = await fixture(t, { tagBody: () => tagGate });
  await page.goto(origin + "/");
  await open(page);
  try {
    const request = page.waitForRequest(`${tag}?id=${measurement}`);
    await button(page, "accept").click();
    await request;
    await page.evaluate((preference) => localStorage.setItem(preference,
      JSON.stringify({ decision: "granted", expires: Date.now() - 1 })), key);
  } finally {
    releaseTag();
  }
  await page.waitForFunction(() => Boolean(window.fixtureAtEvaluation));
  assert.deepEqual(await page.evaluate(() => window.fixtureAtEvaluation), [["consent", "default"]]);
  assert.deepEqual(await commands(page), []);
  assert.deepEqual(await cookies(context), []);
  assert.deepEqual(events, []);
  assert.deepEqual(google, [`${tag}?id=${measurement}`]);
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
