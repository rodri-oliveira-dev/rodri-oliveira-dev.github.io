const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFile } = require("node:fs/promises");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { after, before, test } = require("node:test");
const playwright = require("playwright");

const root = path.resolve(__dirname, "../..");
const edge = require("../security-edge-policy.json").htmlClasses;
const origin = "https://rodrioliveira.com";
const tag = "https://www.googletagmanager.com/gtag/js";
const collect = "https://www.google-analytics.com/g/collect";
const measurement = "G-TESTFIXTURE";
const pilotMeasurement = "G-2FV9XXP4RE";
const analyticsConfig = /measurementId: "([^"]*)",\s*enabled: (true|false)/;
const key = "portfolio-analytics-v1";
const fixtureCycle = "00000000-0000-4000-8000-000000000001";
const cookieSeconds = 90 * 24 * 60 * 60;
const resumeRoutes = [
  ["/curriculo/", "pt-BR"], ["/en/resume/", "en"], ["/es/curriculo/", "es-419"],
];
const browserName = process.env.PWA_BROWSER || "chromium";
const dimensionSession = ["dimensions", "dimensions-intercepted"].includes(process.env.GA4_TEST_LIVE);
const liveAuthorized = process.env.GA4_TEST_LIVE === "1" || dimensionSession;
const lighthouseDir = process.env.GA4_LIGHTHOUSE_DIR;
let browser;
let lighthouseBrowser;

before(async () => {
  const channel = process.env.GA4_BROWSER_CHANNEL || undefined;
  const isolated = liveAuthorized || lighthouseDir;
  if (isolated) assert.ok(browserName === "chromium" && channel === "chrome", "isolated test requires desktop Chrome");
  if (liveAuthorized) {
    assert.equal(process.platform, "win32");
    assert.equal(process.arch, "x64");
  }
  const args = isolated ? ["--host-resolver-rules=MAP rodrioliveira.com ~NOTFOUND", "--disable-background-networking"] : [];
  if (lighthouseDir) {
    assert.equal(liveAuthorized, false, "Lighthouse runs with all collection intercepted");
    lighthouseBrowser = await require("puppeteer").launch({ channel, args, headless: false });
    browser = await playwright.chromium.connectOverCDP(lighthouseBrowser.wsEndpoint());
  } else {
    browser = await playwright[browserName].launch({ channel, args, headless: !liveAuthorized });
  }
  if (liveAuthorized) assert.equal(browser.version().split(".")[0], "159", "the authorized cohort requires Chrome 159");
});
after(async () => {
  await browser?.close();
  await lighthouseBrowser?.close();
});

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
    if (command === "set") {
      const { send_page_view, cookie_domain, cookie_path, cookie_expires, cookie_update, cookie_flags, ...page } = action;
      metadata = page;
    }
    if (command === "config" && !window[flag] && consent === "granted") {
      configured = true;
      const attributes = "; Secure; Path=" + params.cookie_path + "; " + params.cookie_flags;
      if (params.cookie_update !== false || !document.cookie.includes("_ga=")) {
        document.cookie = "_ga=fixture" + attributes + "; Domain=" + params.cookie_domain;
      }
      // The real tag rewrites the stream cookie even with cookie_update=false.
      document.cookie = "_ga_TESTFIXTURE=fixture" + attributes;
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
  userAgent,
  measurementId = measurement, vendorPayloads, pwaPermission = true,
  live, controllerAvailable = true, usePublishedConfig = false, hasTouch = false,
} = {}) {
  const context = await browser.newContext({
    serviceWorkers: live ? "allow" : "block", userAgent: live ? undefined : userAgent, hasTouch,
  });
  t.after(() => context.close());
  // This suite isolates tag lifecycle. The PWA suite exercises the real probe.
  if (!live) await context.addInitScript(({ available, cycle, pwaPermission }) => {
    Object.defineProperty(navigator.serviceWorker, "controller", {
      configurable: true,
      value: available ? { scriptURL: location.origin + "/sw.js", state: "activated" } : null,
    });
    const network = window.fetch.bind(window);
    window.fetch = (input, options) => {
      if (input !== "/api/analytics/probe") return network(input, options);
      const installed = options.headers?.Accept === "application/vnd.portfolio.analytics-pwa-v1";
      if (installed && !pwaPermission) return Promise.resolve(new Response(null, { status: 404, headers: {
        "X-Portfolio-Analytics-Protocol": "4", "X-Portfolio-Analytics-Diagnostic": "edge-pwa-denied",
      } }));
      return Promise.resolve(new Response(null, { status: 204, headers: {
        "X-Portfolio-Analytics": "portfolio-analytics-v1", "X-Portfolio-Analytics-Protocol": installed ? "4" : "3",
        "X-Portfolio-Analytics-Cycle": cycle,
      } }));
    };
  }, { available: controllerAvailable, cycle: fixtureCycle, pwaPermission });
  const google = [];
  const events = [];
  const source = await readFile(path.join(root, "assets/js/analytics.mjs"), "utf8");
  assert.match(source, analyticsConfig);
  const configured = usePublishedConfig ? source : source.replace(analyticsConfig,
    `measurementId: "${active ? measurementId : ""}", enabled: ${active}`);
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== origin) {
      if (/(^|\.)(?:google(?:-analytics)?\.com|googletagmanager\.com|doubleclick\.net|googlesyndication\.com)$/.test(url.hostname)) {
        google.push(url.href);
      }
      if (live) {
        const library = url.origin + url.pathname === tag && url.search === `?id=${measurementId}`;
        const collection = ["https://www.google-analytics.com", "https://region1.google-analytics.com"].includes(url.origin) &&
          url.pathname === "/g/collect" && url.searchParams.getAll("tid").join(",") === measurementId;
        if (!live.allow || !request.serviceWorker() || (!library && !collection)) {
          if (live.allow && url.pathname === "/g/collect") live.diagnostics.add("collection outside the permitted Worker route");
          return route.abort();
        }
        if (library && request.method() === "GET" && live.libraries === 0) {
          live.libraries += 1;
          return route.continue();
        }
        if (!collection || !["GET", "POST"].includes(request.method())) return route.abort();
        const body = request.postData() ?? "";
        if (/[\r\n]/.test(body)) {
          live.diagnostics.add("batched collection");
          return route.abort();
        }
        const parameters = new URLSearchParams([...url.searchParams, ...new URLSearchParams(body)]);
        const event = parameters.getAll("en").join(",");
        const expected = live.plan ? live.plan.get(event) : event === "page_view" ? pageDimensions : undefined;
        const alreadySent = () => live.sent ? live.sent.has(event) : live.views > 0;
        if (!expected || alreadySent()) return route.abort();
        const headers = await request.allHeaders();
        if (parameters.getAll("dl").join(",") !== (live.location || origin + "/en/") ||
            parameters.getAll("tid").join(",") !== measurementId ||
            parameters.get("dr") || parameters.has("uid") || parameters.has("em") || headers.cookie || headers.referer) {
          live.diagnostics.add("unexpected event, location or private data");
          return route.abort();
        }
        if (live.plan && [...parameters.keys()].some((name) =>
          /^(?:epn?\.|upn?\.)/.test(name) && !(name.startsWith("ep.") && Object.hasOwn(expected, name.slice(3))))) {
          live.diagnostics.add("unexpected custom parameter");
          return route.abort();
        }
        for (const [name, value] of Object.entries(expected)) {
          const actual = parameters.getAll("ep." + name);
          if (!actual.length && !live.plan) live.missingDimensions.add(name);
          else if (actual.length !== 1 || actual[0] !== value) {
            live.diagnostics.add("unexpected " + name);
            return route.abort();
          }
        }
        if (!live.allow || alreadySent()) return route.abort();
        live.sent?.set(event, new Date().toISOString());
        live.views += 1;
        if (live.intercept) return route.fulfill({ status: 204, headers: { "access-control-allow-origin": origin } });
        return route.continue();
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
    if (live && url.pathname === "/api/analytics/state") {
      live.lookups += 1;
      const headers = await request.allHeaders();
      const permit = live.allow && request.serviceWorker() && request.method() === "GET" &&
        !url.search && !headers.cookie && !headers.referer;
      return route.fulfill({ status: permit ? 204 : 404, headers: {
        "cache-control": "no-store",
        ...(permit && { "x-portfolio-analytics": "portfolio-analytics-v1" }),
      } });
    }
    if (live && url.pathname === "/sw.js") {
      const code = await readFile(path.join(root, "sw.js"), "utf8");
      const hash = createHash("sha256").update(configured).digest("hex");
      return route.fulfill({ contentType: "text/javascript",
        body: code.replace(/("\/assets\/js\/analytics.mjs": ")[a-f0-9]{64}/, (_, entry) => entry + hash) });
    }
    const relative = url.pathname.slice(1) + (url.pathname.endsWith("/") ? "index.html" : "");
    const file = path.join(root, relative);
    if (url.pathname.endsWith(".pdf")) {
      return route.fulfill({ contentType: "application/pdf", body: "%PDF-1.4" });
    }
    if (relative === "assets/js/analytics.mjs") {
      await beforeModule();
      return route.fulfill({ contentType: "text/javascript", body: configured });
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
      const contentType = live && relative.endsWith(".webmanifest") ? "application/manifest+json" : undefined;
      await route.fulfill({ path: file, headers, contentType });
    } catch { await route.abort(); }
  });
  const page = await context.newPage();
  const violations = [];
  await context.exposeFunction("captureViolation", (directive, blocked) => {
    violations.push(directive);
    if (live) {
      try {
        const host = new URL(blocked).hostname;
        const googleHost = /^(?:[a-z0-9-]+\.)*(?:google-analytics\.com|googletagmanager\.com|google\.com|doubleclick\.net)$/.test(host);
        live.diagnostics.add(directive + " at " + (googleHost ? host : "other origin"));
      } catch { live.diagnostics.add(directive + " for an inline resource"); }
    }
  });
  await context.addInitScript(() => document.addEventListener("securitypolicyviolation",
    (event) => window.captureViolation(event.effectiveDirective, event.blockedURI)));
  return { context, page, google, events, violations };
}

const button = (page, action) => page.locator(`[data-analytics-${action}]`);
const open = (page) => page.locator("[data-analytics] summary").click();
const cookies = async (context) => (await context.cookies()).filter(({ name }) => /^_ga(?:_|$)/.test(name));
const preferenceExpiry = (page) => page.evaluate((name) => JSON.parse(localStorage.getItem(name)).expires, key);
const commands = (page) => page.evaluate(() => window.dataLayer?.map((entry) => Array.from(entry)) || []);
const metadataFor = (route, language, contentType = "page", visitContext = "browser") => ({
  page_location: origin + route, page_referrer: "", ignore_referrer: true, page_title: contentType,
  page_language: language, visit_context: visitContext, content_type: contentType,
});

const defaultTraffic = { traffic_source: "direct_or_unknown" };
const pageDimensions = { page_language: "en", content_type: "page", visit_context: "browser", ...defaultTraffic };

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
  await page.goto(origin + "/en/#projects", { referer: "https://fixture.invalid/?email=fixture%40example.invalid" });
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
  const expires = await preferenceExpiry(page);
  assert.equal(firstCookies.length, 2, "expected both analytics cookies");
  assert.ok(firstCookies.every((cookie) => cookie.expires === Math.floor(expires / 1000)),
    "every cookie must use the absolute expiry of the consent");
  const durations = firstCookies.map(({ expires }) => Math.round(expires - Date.now() / 1000));
  assert.ok(firstCookies.length, "no analytics cookie was set after consent");
  await new Promise((resolve) => setTimeout(resolve, 1100));
  await page.reload();
  await page.waitForFunction(() => window.dataLayer?.some((entry) => entry[1] === "page_view"));
  await open(page);
  await button(page, "accept").click();
  assert.equal(await preferenceExpiry(page), expires, "accepting again must preserve the current consent expiry");
  const renewed = (await cookies(context)).filter((cookie) => firstCookies.some((previous) =>
    previous.name === cookie.name && previous.expires < cookie.expires));
  await button(page, "revoke").click();
  assert.equal((await cookies(context)).length, 0, "GA cookies remained after revocation");
  const missing = Object.keys(pageDimensions).filter((name) => views[0].get("ep." + name) !== pageDimensions[name]);
  assert.ok(!renewed.length && !missing.length && durations.every((seconds) => Math.abs(seconds - cookieSeconds) < 10),
    `GA cookie durations (seconds): ${durations}. Renewed expiry: ${renewed.map(({ name }) => name === "_ga" ? "_ga" : "_ga_*")}. ` +
    `Missing or unexpected dimensions: ${missing}.`);
});

test("the authorized Chrome session sends one synthetic view through the candidate Worker", {
  skip: !liveAuthorized || dimensionSession,
}, async (t) => {
  const live = { allow: false, views: 0, libraries: 0, lookups: 0, diagnostics: new Set(), missingDimensions: new Set() };
  const { page, context, google } = await fixture(t, {
    live, measurementId: pilotMeasurement,
  });
  const responses = [];
  context.on("response", (response) => {
    if (response.request().serviceWorker() && new URL(response.url()).pathname === "/g/collect") {
      responses.push(response.status());
    }
  });
  await page.goto(origin + "/en/");
  await page.waitForFunction(() => navigator.serviceWorker.controller?.state === "activated", null, { timeout: 15000 });
  await open(page);
  await button(page, "decline").click();
  assert.equal(google.length, 0, "pre-consent Google requests");
  assert.equal((await cookies(context)).length, 0, "pre-consent analytics cookies");
  live.allow = true;
  await button(page, "accept").click();
  const deadline = Date.now() + 10000;
  while (!responses.length && Date.now() < deadline) await new Promise((resolve) => setTimeout(resolve, 50));
  live.allow = false;
  assert.equal(live.libraries, 1, `expected one library load. Control lookups: ${live.lookups}`);
  assert.equal(live.views, 1, `expected one validated synthetic page view. Diagnostics: ${[...live.diagnostics].join("; ")}`);
  assert.ok(responses.some((status) => status >= 200 && status < 300), "collector did not confirm receipt");
  const beforeRollback = live.lookups;
  const blocked = await page.evaluate(() =>
    fetch("https://www.google-analytics.com/g/collect?tid=G-2FV9XXP4RE", {
      method: "POST", mode: "no-cors", keepalive: true,
    }).then(() => false, () => true));
  assert.equal(blocked, true, "rollback must block transport in the loaded tab");
  assert.ok(live.lookups > beforeRollback, "the Worker must check rollback before forwarding");
  await button(page, "revoke").click();
  assert.equal((await cookies(context)).length, 0, "analytics cookies remained after revocation");
  assert.equal(live.views, 1, "rollback or revocation admitted a second view");
  t.diagnostic(`Chrome ${browser.version().split(".")[0]}, one synthetic page_view, collector HTTP ${responses[0]}, rollback and revocation blocked.`);
  if (live.diagnostics.size) t.diagnostic([...live.diagnostics].join("; "));
  assert.equal(live.missingDimensions.size, 0, `missing dimensions: ${[...live.missingDimensions].join(", ")}`);
});

test("the authorized Chrome session verifies only the three pilot events", {
  skip: !dimensionSession,
}, async (t) => {
  const dimensions = { page_language: "en", content_type: "resume", visit_context: "browser" };
  const live = { allow: false, views: 0, libraries: 0, lookups: 0, diagnostics: new Set(), sent: new Map(),
    location: origin + "/en/resume/", intercept: process.env.GA4_TEST_LIVE === "dimensions-intercepted",
    plan: new Map([
      ["page_view", { ...dimensions, ...defaultTraffic }],
      ["professional_link_click", { ...dimensions, destination: "github" }],
      ["file_download", { ...dimensions, file_extension: "pdf", resume_language: "en" }],
    ]) };
  const { page, context } = await fixture(t, { live, measurementId: pilotMeasurement, usePublishedConfig: true });
  const responses = new Map();
  context.on("response", (response) => {
    const request = response.request();
    const url = new URL(response.url());
    if (request.serviceWorker() && url.pathname === "/g/collect") {
      const event = url.searchParams.get("en") || new URLSearchParams(request.postData() ?? "").get("en");
      if (live.plan.has(event)) responses.set(event, response.status());
    }
  });
  const receive = async (event) => {
    const end = Date.now() + 10000;
    while (!responses.has(event) && Date.now() < end) await new Promise((resolve) => setTimeout(resolve, 50));
    assert.ok(responses.has(event), `${event} missing from network. ${[...live.diagnostics].join(", ")}`);
    assert.equal(responses.get(event), 204, `${event} collector status`);
  };
  try {
    await page.goto(live.location);
    await page.waitForFunction(() => navigator.serviceWorker.controller?.state === "activated", null, { timeout: 15000 });
    await open(page);
    live.allow = true;
    await button(page, "accept").click();
    await receive("page_view");
    await page.locator('a[href="https://github.com/rodri-oliveira-dev"]').click({ modifiers: ["Control"] });
    await receive("professional_link_click");
    await page.locator(".site-header .resume-download[download]").click();
    await receive("file_download");
    assert.equal(live.libraries, 1);
  } finally {
    live.allow = false;
    t.diagnostic(JSON.stringify({ mode: live.intercept ? "intercepted" : "authorized",
      network: Object.fromEntries([...live.sent].map(([event, sentAt]) =>
        [event, { sentAt, status: responses.get(event) ?? null }])) }));
  }
});

test("Lighthouse compares consented and refused desktop navigation with the real tag", {
  skip: !lighthouseDir,
}, async (t) => {
  const { default: lighthouse } = await import(pathToFileURL(path.resolve(lighthouseDir, "core/index.js")));
  const { default: desktop } = await import(pathToFileURL(path.resolve(lighthouseDir, "core/config/desktop-config.js")));
  const version = (await lighthouseBrowser.version()).match(/Chrome\/(\d+)\./)[1];
  const target = origin + "/en/";
  const samples = { baseline: [], active: [] };
  for (const active of [false, true, true, false, false, true]) {
    const live = { allow: false, intercept: true, views: 0, libraries: 0, lookups: 0,
      diagnostics: new Set(), missingDimensions: new Set() };
    const { page, context } = await fixture(t, { live, measurementId: pilotMeasurement });
    try {
      await page.goto(target);
      await page.waitForFunction(() => navigator.serviceWorker.controller?.state === "activated", null, { timeout: 15000 });
      await open(page);
      await button(page, active ? "accept" : "decline").click();
      if (active) {
        await page.locator('[data-analytics-preference="granted"][data-analytics-availability="blocked"]').waitFor();
        live.allow = true;
      }
      const tab = (await lighthouseBrowser.pages()).find((candidate) => candidate.url() === target);
      assert.ok(tab, "expected the isolated audit tab");
      const result = await lighthouse(target, {
        logLevel: "silent", onlyCategories: ["performance", "accessibility", "best-practices", "seo"],
        disableStorageReset: true, emulatedUserAgent: false, skipAudits: ["robots-txt"],
      }, desktop, tab);
      assert.ok(result?.lhr && !result.lhr.runtimeError, "the Lighthouse navigation must complete");
      assert.equal(live.libraries, Number(active), "real tag load must match the consent scenario");
      assert.equal(live.views, Number(active), "only the measured active view may reach the intercepted collector");
      assert.equal(live.missingDimensions.size, 0);
      const { categories, audits, lighthouseVersion } = result.lhr;
      const { largestContentfulPaint, totalBlockingTime, cumulativeLayoutShift } = audits.metrics.details.items[0];
      samples[active ? "active" : "baseline"].push({
        ...Object.fromEntries(Object.entries(categories).map(([name, category]) => [name, category.score])),
        largestContentfulPaint, totalBlockingTime, cumulativeLayoutShift,
      });
      if (samples.active.length === 3) t.diagnostic(`Lighthouse ${lighthouseVersion} / Chrome ${version}`);
    } finally {
      await context.close();
    }
  }
  for (const [scenario, runs] of Object.entries(samples)) {
    const median = Object.fromEntries(Object.keys(runs[0]).map((name) =>
      [name, runs.map((run) => run[name]).sort((a, b) => a - b)[1]]));
    t.diagnostic(JSON.stringify({ scenario, median }));
  }
});
const expectedEvent = (name, metadata, params = {}) => [
  name, { ...metadata, ...(name === "page_view" && defaultTraffic), ...params, send_to: measurement },
];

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

test("the disabled rollback configuration stays off with stored consent", async (t) => {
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
    assert.equal(await page.locator("#analytics-privacy > [data-analytics]").count(), 1);
    assert.equal(await page.locator("[data-analytics] a").count(), 0);
    assert.equal(await button(page, "accept").isVisible(), true);
    assert.equal(await page.locator('link[rel="preconnect"], link[rel="dns-prefetch"]')
      .evaluateAll((links) => links.some((link) => /google/.test(link.href))), false);
    assert.deepEqual(await commands(page), []);
  }
  assert.deepEqual(await cookies(context), []);
  assert.deepEqual(google, []);
  assert.deepEqual(violations, []);
});

test("the published module makes the same capability decision across simulated platform identities", async (t) => {
  const source = await readFile(path.join(root, "assets/js/analytics.mjs"), "utf8");
  assert.match(source, analyticsConfig);
  const [, id, enabled] = source.match(analyticsConfig);
  const active = enabled === "true";
  assert.equal(id, active ? pilotMeasurement : "");
  for (const [userAgent, installed, pwaPermission = true] of [
    [undefined, false],
    ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/159.0.0.0 Safari/537.36", "display-mode"],
    ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/159.0.0.0 Safari/537.36 Edg/159.0.0.0", "display-mode"],
    ["Mozilla/5.0 (X11; Linux aarch64; rv:152.0) Gecko/20100101 Firefox/152.0", false],
    ["Mozilla/5.0 (Linux; Android 16; Pixel 10) Chrome/158.0.0.0 Mobile Safari/537.36", "display-mode"],
    ["Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) Version/26.1 Mobile/15E148 Safari/604.1", "standalone"],
    ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Version/26.1 Safari/605.1.15", false],
    ["Mozilla/5.0 (iPad; CPU OS 26_1 like Mac OS X) Version/26.1 Mobile/15E148 Safari/604.1", "standalone"],
    ["Mozilla/5.0 (X11; CrOS x86_64) Chrome/159.0.0.0 Safari/537.36", "display-mode"],
    [undefined, "standalone", false],
  ]) {
    const { context, page, google, events } = await fixture(t, {
      userAgent, pwaPermission,
    });
    if (installed) await context.addInitScript((mode) => {
      if (mode === "standalone") Object.defineProperty(navigator, "standalone", { value: true });
      else {
        const matchMedia = window.matchMedia.bind(window);
        window.matchMedia = (query) => query === "(display-mode: standalone)" ? { matches: true } : matchMedia(query);
      }
    }, installed);
    await page.goto(origin + (installed ? "/en/#main" : "/en/"));
    await open(page);
    assert.equal(await button(page, "accept").isVisible(), true);
    assert.deepEqual(google, []);
    assert.deepEqual(await cookies(context), []);
    await button(page, "accept").click();
    if (pwaPermission) {
      await waitForEvents(events, 1);
      assert.deepEqual(events, [expectedEvent("page_view", metadataFor("/en/", "en", "page", installed ? "pwa" : "browser"))]);
    } else {
      await page.locator('[data-analytics-preference="granted"][data-analytics-availability="blocked"]').waitFor();
      assert.match(await page.locator("[data-analytics-status]").textContent(), /consent for analytics is saved/);
      assert.deepEqual(google, []);
      assert.deepEqual(await cookies(context), []);
    }
    await context.close();
  }
});

test("localized installed preferences stay keyboard accessible and fit on narrow pages and offline fallbacks", async (t) => {
  const { context, page, google } = await fixture(t, { pwaPermission: false });
  await context.addInitScript(() => {
    Object.defineProperty(navigator, "standalone", { value: true });
    Object.defineProperty(navigator, "onLine", { value: false });
  });
  for (const route of ["/", "/en/", "/es/", "/offline.html", "/en/offline.html", "/es/offline.html"]) {
    await page.goto(origin + route);
    const summary = page.locator("[data-analytics] summary");
    await summary.focus();
    await page.keyboard.press("Enter");
    const accept = button(page, "accept");
    await page.keyboard.press("Tab");
    assert.equal(await accept.evaluate((element) => element === document.activeElement), true, route);
    await page.keyboard.press("Enter");
    await page.locator('[data-analytics-preference="granted"][data-analytics-availability="offline"]').waitFor();
    for (const width of [320, 360, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      const fits = await page.locator("[data-analytics]").evaluate((panel) => {
        const bounds = panel.getBoundingClientRect();
        return bounds.left >= 0 && bounds.right <= document.documentElement.clientWidth + 1 &&
          panel.scrollWidth <= panel.clientWidth + 1;
      });
      assert.ok(fits, `${route} at ${width}px`);
    }
  }
  assert.deepEqual(google, []);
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
  assert.match(await page.locator("[data-analytics-status]").textContent(), /Rechazaste/);
  assert.deepEqual(google, []);
  assert.deepEqual(await cookies(context), []);
  await page.addInitScript(() => { Object.defineProperty(window, "localStorage", { get() { throw new Error("blocked"); } }); });
  await page.reload();
  await open(page);
  await button(page, "accept").click();
  assert.match(await page.locator("[data-analytics-status]").textContent(), /No se pudo/);
  assert.deepEqual(google, []);
});

test("first Worker control restores the consent status and a transport refusal preserves shared cookies", async (t) => {
  const { context, page, events } = await fixture(t, { controllerAvailable: false });
  const status = page.locator("[data-analytics-status]");
  await page.goto(origin + "/en/");
  await open(page);
  await button(page, "accept").click();
  await page.locator('[data-analytics-preference="granted"][data-analytics-availability="unavailable"]').waitFor();
  assert.deepEqual(events, []);

  await page.evaluate(() => {
    const worker = navigator.serviceWorker;
    Object.defineProperty(worker, "controller", { value: { scriptURL: location.origin + "/sw.js", state: "activated" } });
    worker.dispatchEvent(new Event("controllerchange"));
  });
  await waitForEvents(events, 1);
  assert.equal(await status.textContent(), "Your consent for analytics is saved. Analytics is available.");
  const shared = await cookies(context);
  assert.equal(shared.length, 2);

  await page.evaluate((cycle) => {
    const worker = navigator.serviceWorker;
    const refused = new Event("message");
    Object.defineProperties(refused, {
      data: { value: { type: "portfolio-analytics-v1", reason: "edge-denied", cycle } },
      source: { value: worker.controller },
    });
    worker.dispatchEvent(refused);
    worker.dispatchEvent(new Event("controllerchange"));
  }, fixtureCycle);
  await button(page, "accept").click();
  assert.equal(await status.getAttribute("data-analytics-availability"), "blocked");
  assert.deepEqual(await cookies(context), shared);
  assert.equal((await commands(page)).filter((entry) => entry[1] === "page_view").length, 1);
  await button(page, "revoke").click();
  await page.locator('[data-analytics-preference="revoked"]').waitFor();
  await t.waitFor(async () => assert.deepEqual(await cookies(context), []));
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
  assert.equal(await preferenceExpiry(page), storedChoice.expires);
  const cookieFlags = "Expires=" + new Date(storedChoice.expires).toUTCString();
  const homeMetadata = metadataFor("/en/", "en");
  assert.deepEqual(events[0], expectedEvent("page_view", homeMetadata));
  const layer = await commands(page);
  assert.deepEqual(layer[0], ["consent", "default", {
    analytics_storage: "denied", ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied",
  }]);
  assert.deepEqual(layer[1], ["set", {
    ...homeMetadata, send_page_view: false, cookie_domain: "rodrioliveira.com",
    cookie_path: "/", cookie_expires: 0, cookie_update: false, cookie_flags: cookieFlags,
  }]);
  assert.deepEqual(layer[2], ["consent", "update", { ...layer[0][2], analytics_storage: "granted" }]);
  assert.deepEqual(layer.find(([name]) => name === "config"), ["config", measurement, {
    send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false,
    cookie_domain: "rodrioliveira.com", cookie_path: "/", cookie_expires: 0, cookie_update: false, cookie_flags: cookieFlags,
  }]);
  assert.deepEqual(await page.evaluate(() => window.fixtureAtEvaluation), [["consent", "default"]]);
  assert.equal(google.filter((url) => url.startsWith(tag)).length, 1);
  assert.equal(before.length, 2);
  for (const cookie of before) {
    assert.equal(cookie.expires, Math.floor(storedChoice.expires / 1000));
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
  const { context, page, google, events } = await fixture(t);
  await context.addInitScript((preference) => {
    Object.defineProperty(navigator, "standalone", { value: true });
    localStorage.setItem(preference, JSON.stringify({ decision: "granted", expires: Date.now() + 3600000 }));
  }, key);
  for (const route of [
    "/artigos/?q=fixture-search", "/en/articles/?status=favorites", "/es/articulos/?tag=unknown",
    "/en/#fixture-private", "/es/?token=fixture-token",
    "/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/", "/privacidade-web-push/",
  ]) {
    await page.goto(origin + route);
    await page.locator("[data-analytics]").waitFor();
    assert.deepEqual(await commands(page), [], route);
    assert.deepEqual(google, [], route);
  }
  for (const route of ["/offline.html", "/en/offline.html", "/es/offline.html"]) {
    await page.goto(origin + route);
    await open(page);
    assert.equal(await button(page, "revoke").isVisible(), true, route);
    assert.deepEqual(await commands(page), [], route);
    assert.deepEqual(google, [], route);
  }
  for (const route of ["/notificacoes/?subscriptionId=fixture-subscription", "/404.html"]) {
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
  for (const [index, [alias, destination, language]] of [
    ["/en/publications/", "/en/articles/", "en"], ["/es/publicaciones/", "/es/articulos/", "es-419"],
  ].entries()) {
    await page.goto(origin + alias);
    await page.waitForURL(origin + destination);
    await waitForEvents(events, articles.length + index + 1);
    assert.deepEqual(events.at(-1), expectedEvent("page_view", metadataFor(destination, language, "article_index", "pwa")));
  }
});

test("every eligible sitemap route sends one view in its published language", async (t) => {
  const { context, page, google, events, violations } = await fixture(t, { observed: true });
  await activePreference(context);
  const sitemap = await readFile(path.join(root, "sitemap.xml"), "utf8");
  const excluded = new Set([
    "/en/publications/", "/es/publicaciones/",
    "/privacidade-web-push/", "/notificacoes/",
  ]);
  const routes = Array.from(sitemap.matchAll(/<loc>([^<]+)<\/loc>/g), ([, url]) => new URL(url).pathname)
    .filter((route) => !excluded.has(route));
  assert.ok(routes.length > 0);
  for (const [index, route] of routes.entries()) {
    const language = route.startsWith("/en/") ? "en" : route.startsWith("/es/") ? "es-419" : "pt-BR";
    const kind = ["/artigos/", "/en/articles/", "/es/articulos/"].includes(route) ? "article_index" :
      edge.resume.paths.includes(route) ? "resume" :
      edge.institutional.pathPrefixes.some((prefix) => route.startsWith(prefix)) ? "article" : "page";
    await page.goto(origin + route, { waitUntil: "domcontentloaded" });
    assert.equal(await page.locator("html").getAttribute("lang"), language, route);
    await waitForEvents(events, index + 1, route);
    assert.deepEqual(events[index], expectedEvent("page_view", metadataFor(route, language, kind)), route);
  }
  assert.equal(google.filter((url) => url === `${tag}?id=${measurement}`).length, routes.length);
  assert.deepEqual(violations, []);
});

test("an opted-in catalog measures a real search and categorizes an approved referrer without sending input", async (t) => {
  const { context, page, events } = await fixture(t);
  await activePreference(context);
  await page.goto(origin + "/en/articles/?tag=ddd&utm_source=linkedin#main",
    { referer: "https://www.linkedin.com/feed/?secret=fixture@example.invalid" });
  const catalog = metadataFor("/en/articles/", "en", "article_index");
  await waitForEvents(events, 1);
  assert.deepEqual(events[0], expectedEvent("page_view", catalog, { traffic_source: "linkedin" }));
  const search = page.locator("#article-search");
  await search.fill("fixture@example.invalid");
  await waitForEvents(events, 2);
  assert.deepEqual(events[1], expectedEvent("article_search", catalog));
  await search.fill("domain events");
  await page.locator(".authorial-result-tools").waitFor();
  assert.doesNotMatch(JSON.stringify(events), /fixture@example\.invalid|domain events|https:\/\/www\.linkedin\.com|utm_source|tag=ddd/);
  assert.equal(events.filter(([name]) => name === "article_search").length, 1);
  await page.goto(origin + "/en/?utm_source=whatsapp");
  await waitForEvents(events, 3);
  assert.deepEqual(events.at(-1), expectedEvent("page_view", metadataFor("/en/", "en")));
});

test("contact and newsletter intents remain distinct and a language change requires landing", async (t) => {
  const { context, page, events } = await fixture(t, { hasTouch: true });
  await activePreference(context);
  await page.goto(origin + "/en/");
  await waitForEvents(events, 1);
  const home = metadataFor("/en/", "en");
  await page.locator('#contact a[href*="linkedin.com/in/"]').press("Enter");
  await t.waitFor(() => assert.deepEqual(events.find(([name]) => name === "contact_click"),
    expectedEvent("contact_click", home, { destination: "linkedin" })));
  await page.locator('a[href*="linkedin.com/newsletters/"]').tap();
  await t.waitFor(() => assert.deepEqual(events.find(([name]) => name === "newsletter_click"),
    expectedEvent("newsletter_click", home, { destination: "linkedin" })));
  assert.equal(events.some(([name]) => name === "professional_link_click"), false);
  const spanish = page.locator(".language-switcher a").filter({ hasText: /^ES$/ });
  await spanish.evaluate((link) => {
    link.addEventListener("click", (event) => event.preventDefault());
    link.click();
  });
  assert.equal(events.some(([name]) => name === "language_change"), false);
  await page.reload();
  await page.locator('[data-analytics-availability="available"]').waitFor({ state: "attached" });
  await Promise.all([page.waitForURL(origin + "/es/"), spanish.click()]);
  await t.waitFor(() => assert.deepEqual(events.find(([name]) => name === "language_change"),
    expectedEvent("language_change", metadataFor("/es/", "es-419"))));
  await page.reload();
  await page.locator('[data-analytics-availability="available"]').waitFor({ state: "attached" });
  assert.equal(events.filter(([name]) => name === "language_change").length, 1);
});

test("RSS copy, article copy and the native share request follow their platform outcomes", async (t) => {
  const { context, page, events } = await fixture(t);
  await activePreference(context);
  await context.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { value: { async writeText() {
      if (window.refuseCopy) throw new Error("fixture");
    } } });
    Object.defineProperty(navigator, "canShare", { value: () => true });
    Object.defineProperty(navigator, "share", { value: async () => { throw new DOMException("", "AbortError"); } });
  });
  await page.goto(origin + "/en/articles/rss/");
  await waitForEvents(events, 1);
  const rss = page.locator("#articles [aria-describedby]");
  await page.evaluate(() => { window.refuseCopy = true; });
  await rss.click();
  await page.locator("#articles [data-rss-fallback][open]").waitFor();
  assert.equal(events.some(([name]) => name === "rss_copy"), false);
  await page.evaluate(() => { window.refuseCopy = false; });
  await rss.press("Enter");
  await waitForEvents(events, 2);
  assert.deepEqual(events[1], expectedEvent("rss_copy", metadataFor("/en/articles/rss/", "en", "rss")));
  const route = "/en/articles/domain-events-architectural-perspective/";
  const article = metadataFor(route, "en", "article");
  await page.goto(origin + route);
  await waitForEvents(events, 3);
  const share = page.locator(".authorial-actions-start [data-share]");
  await share.click();
  await waitForEvents(events, 4);
  assert.deepEqual(events[3], expectedEvent("article_share", article, { destination: "native_requested" }));
  await page.locator(".authorial-actions-start [data-copy]").click();
  await waitForEvents(events, 5);
  assert.deepEqual(events[4], expectedEvent("article_share", article, { destination: "link_copied" }));
  assert.doesNotMatch(JSON.stringify(events), /feed\.xml|clipboard|recipient/);
  await page.evaluate(() => {
    navigator.clipboard.writeText = () => new Promise((resolve) => { window.fixtureFinishCopy = resolve; });
  });
  await page.locator(".authorial-actions-start [data-copy]").click();
  await page.waitForFunction(() => typeof window.fixtureFinishCopy === "function");
  await open(page);
  await button(page, "revoke").click();
  await page.evaluate(() => window.fixtureFinishCopy());
  assert.equal((await commands(page)).filter(([, name]) => name === "article_share").length, 2);
});

test("article completion reuses current progress and requires sustained, staged reading", async (t) => {
  const { context, page, events } = await fixture(t);
  await activePreference(context);
  await page.addInitScript(() => {
    const now = performance.now.bind(performance);
    window.fixtureElapsed = 0;
    performance.now = () => now() + window.fixtureElapsed;
  });
  const route = "/en/articles/domain-events-architectural-perspective/";
  await page.goto(origin + route);
  await waitForEvents(events, 1);
  const progress = () => page.locator(".authorial-progress").evaluate((element) => element.value);
  await page.keyboard.press("End");
  await t.waitFor(async () => assert.equal(await progress(), 100), { timeout: 5000 });
  assert.equal(events.some(([name]) => name === "article_read_complete"), false);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await t.waitFor(async () => assert.equal(await progress(), 0), { timeout: 5000 });
  await page.mouse.move(480, 400);
  async function scrollToProgress(target) {
    const scroll = await page.evaluate((percent) => {
      const body = document.querySelector(".authorial-body").getBoundingClientRect();
      const top = document.querySelector(".site-header").getBoundingClientRect().bottom;
      return Math.round(body.top - top + percent / 100 * (body.height - (innerHeight - top)));
    }, target);
    await page.mouse.wheel(0, scroll);
  }
  await scrollToProgress(25);
  await t.waitFor(async () => assert.ok(Math.abs((await progress()) - 25) < 10));
  await scrollToProgress(65);
  await t.waitFor(async () => assert.ok(Math.abs((await progress()) - 65) < 10));
  await page.evaluate(() => { window.fixtureElapsed += 31000; });
  await scrollToProgress(101);
  await t.waitFor(() => assert.deepEqual(events.find(([name]) => name === "article_read_complete"),
    expectedEvent("article_read_complete", metadataFor(route, "en", "article"))));
  await page.keyboard.press("End");
  assert.equal(events.filter(([name]) => name === "article_read_complete").length, 1);
});

test("a restored document revalidates without emitting a second view", async (t) => {
  const { page, google, events } = await fixture(t);
  await page.goto(origin + "/en/resume/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  await page.evaluate(() => {
    window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
  });
  assert.equal(await page.evaluate((id) => window[`ga-disable-${id}`], measurement), true);
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })));
  await page.waitForFunction((id) => window[`ga-disable-${id}`] === false, measurement);
  assert.equal(await page.locator(`script[src^="${tag}"]`).count(), 1);
  assert.deepEqual((await commands(page)).filter(([name]) => name === "event").map(([, name]) => name), ["page_view"]);
  await page.locator(".site-header .resume-download[download]").click();
  await waitForEvents(events, 2);
  assert.equal(google.length, 3);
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
  const second = await context.newPage();
  await second.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true }));
  await second.goto(origin + "/es/");
  await second.locator('[data-analytics-preference="absent"]').waitFor({ state: "attached" });
  await open(second);
  assert.deepEqual(google, []);
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 2);
  assert.deepEqual(events.map(([, { visit_context }]) => visit_context).sort(), ["browser", "pwa"]);
  await second.evaluate(() => { document.cookie = "essential=fixture; Secure; Path=/"; });
  await button(second, "revoke").click();
  await page.waitForFunction((id) => window[`ga-disable-${id}`] === true, measurement);
  assert.deepEqual(await cookies(context), []);
  assert.ok((await context.cookies()).some(({ name }) => name === "essential"));
  assert.equal(await second.evaluate((id) => window[`ga-disable-${id}`], measurement), true);
  assert.equal(await second.locator(`script[src^="${tag}"]`).count(), 0);
  const requests = google.length;
  await second.reload();
  await open(second);
  assert.match(await second.locator("[data-analytics-status]").textContent(), /Retiraste tu autorización/);
  assert.deepEqual(await commands(second), []);
  assert.equal(google.length, requests);
  assert.equal(events.length, 2);
});

test("explicit consent after withdrawal restarts a clean document and keeps the other tab stopped", async (t) => {
  const { context, page, events } = await fixture(t);
  await page.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true }));
  await page.goto(origin + "/en/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  const other = await context.newPage();
  await other.goto(origin + "/es/");
  await waitForEvents(events, 2);

  await button(page, "revoke").click();
  await other.waitForFunction((id) => window["ga-disable-" + id] === true, measurement);
  assert.deepEqual(await cookies(context), []);
  await page.evaluate(() => {
    window.retiredAnalyticsDocument = true;
    history.replaceState(history.state, "", "#contact");
  });
  await Promise.all([page.waitForNavigation(), button(page, "accept").click()]);
  assert.equal(page.url(), origin + "/en/");
  assert.equal(await page.evaluate(() => window.retiredAnalyticsDocument), undefined);
  await waitForEvents(events, 3);
  await open(page);
  await button(page, "accept").click();
  assert.equal(await page.locator("[data-analytics-status]").getAttribute("data-analytics-availability"), "available");
  assert.equal((await commands(page)).filter((entry) => entry[1] === "page_view").length, 1);
  assert.equal(await other.evaluate((id) => window["ga-disable-" + id], measurement), true);
  assert.equal(events.length, 3);
});

test("a WebMCP contact draft stays in memory even with analytics enabled", async (t) => {
  const { context, page, google, events } = await fixture(t);
  await context.addInitScript(() => {
    Object.defineProperty(document, "modelContext", { value: {
      registerTool(tool) {
        if (tool.name === "generateContactDraft") window.draftTool = tool;
      },
    } });
  });
  await page.goto(origin + "/en/services/");
  await page.waitForFunction(() => Boolean(window.draftTool));
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  // The offline reader reconciles its empty index asynchronously on first load.
  await page.waitForFunction(() => localStorage.getItem("pwa-saved-pages-v1") === "[]");
  const storage = await context.storageState({ indexedDB: true });
  const session = await page.evaluate(() => Object.entries(sessionStorage));
  const previousCommands = await commands(page);
  const requests = [];
  page.on("request", (request) => requests.push(request.url()));
  const draft = await page.evaluate(() => window.draftTool.execute({
    serviceId: "architecture-review", summary: "Synthetic portfolio scenario.",
    name: "Demo Person", email: "demo-draft@example.test",
  }));
  assert.match(draft.body, /Synthetic portfolio scenario/);
  assert.match(draft.body, /demo-draft@example\.test/);
  assert.equal(page.url(), origin + "/en/services/");
  assert.equal(context.pages().length, 1);
  assert.deepEqual(await page.evaluate(() => Object.entries(sessionStorage)), session);
  assert.deepEqual(await context.storageState({ indexedDB: true }), storage);
  assert.deepEqual(await commands(page), previousCommands);
  assert.deepEqual(requests, []);
  assert.doesNotMatch(JSON.stringify({ google, events }), /demo-draft|Demo Person|Synthetic portfolio scenario/);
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
  await page.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true }));
  await page.goto(origin + "/en/resume/");
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  await context.setOffline(true);
  await page.waitForFunction((id) => window[`ga-disable-${id}`] === true, measurement);
  await page.locator('a[href="https://github.com/rodri-oliveira-dev"]').click({ button: "middle" });
  await context.setOffline(false);
  await page.waitForFunction(() => navigator.onLine);
  assert.equal((await commands(page)).filter(([name]) => name === "event").length, 1);
  // Model a saved document booting without network. The PWA suites also cover
  // actual offline navigation through the project's Service Worker.
  await context.addInitScript(() => {
    Object.defineProperty(navigator, "onLine", { configurable: true, value: false });
    Object.defineProperty(navigator, "standalone", { value: true });
  });
  const savedPage = await context.newPage();
  await savedPage.goto(origin + "/es/");
  await open(savedPage);
  await button(savedPage, "revoke").click();
  await savedPage.locator('[data-analytics-preference="revoked"][data-analytics-availability="offline"]').waitFor();
  await button(savedPage, "accept").click();
  await savedPage.locator('[data-analytics-preference="granted"][data-analytics-availability="offline"]').waitFor();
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

test("an anchor after a canonical entry keeps collection canonical and emits a single view", async (t) => {
  const { page, events } = await fixture(t);
  await page.goto(origin + "/");
  await page.evaluate(() => { location.hash = "contact"; });
  await open(page);
  await button(page, "accept").click();
  await waitForEvents(events, 1);
  await page.evaluate(() => { location.hash = "projects"; });
  assert.equal((await commands(page)).filter(([, name]) => name === "page_view").length, 1);
  assert.equal(events[0][1].page_location, origin + "/");
  assert.equal(events.length, 1);
});

test("public homepage anchor entries measure only the canonical URL in all three languages", async (t) => {
  const { context, page, google, events } = await fixture(t);
  for (const [route, language, anchor, width] of [
    ["/", "pt-BR", "#projects", 1440],
    ["/en/", "en", "#contact", 390],
    ["/es/", "es-419", "#top", 360],
  ]) {
    const previous = events.length;
    await page.setViewportSize({ width, height: 900 });
    await page.goto(origin + route + anchor);
    if (previous === 0) {
      await open(page);
      assert.deepEqual(google, []);
      assert.deepEqual(await cookies(context), []);
      await button(page, "accept").click();
    }
    await waitForEvents(events, previous + 1, route);
    assert.deepEqual(events[previous], expectedEvent("page_view", metadataFor(route, language)));
    assert.equal(await page.locator("html").getAttribute("data-analytics-canonical-entry"), null,
      "a cached analytics module cannot consume the new anchor-entry marker");
    assert.equal(await page.locator("html").getAttribute("data-analytics-public-anchor-entry"), "");
    await page.locator('[data-analytics-status][data-analytics-availability="available"]').waitFor({ state: "attached" });
    await page.evaluate(() => {
      history.pushState(history.state, "", "#projects");
      location.hash = "#contact";
    });
    assert.equal((await commands(page)).filter(([, name]) => name === "page_view").length, 1);
    assert.equal(events.length, previous + 1);
  }
  assert.equal(google.filter((url) => url === `${tag}?id=${measurement}`).length, 3);
  const rss = "/es/articulos/rss/";
  await page.locator(`a[href="${rss}#newsletter"]`).click();
  await page.waitForURL(origin + rss + "#newsletter");
  await waitForEvents(events, 4);
  assert.deepEqual(events[3], expectedEvent("page_view", metadataFor(rss, "es-419", "rss")));
});

test("public destinations in navigation and published markup are eligible across page types and languages", async (t) => {
  const { context, page, events } = await fixture(t);
  await activePreference(context);
  const languages = [
    ["pt-BR", "/", "/curriculo/", "conteudo", "formacao", "/servicos/", "/artigos/", "eventos-de-dominio-perspectiva-arquitetural"],
    ["en", "/en/", "/en/resume/", "content", "education", "/en/services/", "/en/articles/", "domain-events-architectural-perspective"],
    ["es-419", "/es/", "/es/curriculo/", "contenido", "formacion", "/es/servicios/", "/es/articulos/", "eventos-de-dominio-perspectiva-de-la-arquitectura"],
  ];
  const cases = [];
  for (const [language, home, resume, skip, section, services, articles, slug] of languages) {
    const article = articles + slug + "/";
    const html = await readFile(path.join(root, article.slice(1), "index.html"), "utf8");
    const [, articleSection] = html.match(/data-authorial-toc><ol><li><a href="#([^"]+)"/);
    cases.push(
      [home, language, "page", ["main", "install-help", "career", "contributions", "writing", "collaboration", "about", "analytics-privacy"]],
      [resume, language, "resume", [skip, section]],
      [services, language, "page", ["atuacao", "abordagem", "experiencia", "evidencias", "contato"]],
      [articles + "rss/", language, "rss", ["newsletter", "articles"]],
      [home + "case-studies/reliable-webhooks/", language, "page", ["architecture", "scenarios", "tradeoffs"]],
      [home + "case-studies/engenharia-dotnet/", language, "page", ["reading"]],
      [article, language, "article", [articleSection]],
    );
  }
  // Round-robin routes force a new document without an artificial reload after each fragment.
  for (let offset = 0; offset < Math.max(...cases.map(([, , , anchors]) => anchors.length)); offset++) {
    for (const [route, language, kind, anchors] of cases) {
      if (!anchors[offset]) continue;
      const previous = events.length;
      if (new URL(page.url()).pathname === route) await page.goto("about:blank");
      await page.goto(origin + route + "#" + anchors[offset], { waitUntil: "domcontentloaded" });
      await waitForEvents(events, previous + 1, route + "#" + anchors[offset]);
      assert.deepEqual(events[previous], expectedEvent("page_view", metadataFor(route, language, kind)));
    }
  }
});

test("a new article and section use the published table of contents, excluding incidental IDs and duplicate targets", async (t) => {
  const { context, page, events, google } = await fixture(t);
  await activePreference(context);
  await context.addInitScript(() => sessionStorage.setItem("portfolio-analytics-debug", "1"));
  const route = "/en/articles/fixture-new-article/";
  const sample = await readFile(path.join(root, "en/articles/domain-events-architectural-perspective/index.html"), "utf8");
  await page.route(origin + route, (request) => request.fulfill({ contentType: "text/html", body: sample
    .replaceAll("/en/articles/domain-events-architectural-perspective/", route)
    .replace('data-authorial-toc><ol>', 'data-authorial-toc><ol><li><a href="#section-public-added">Added</a></li>')
    .replace(/(<div class="authorial-body"[^>]*>)/, '$1<h2 id="section-public-added">Added</h2>' +
      '<h2 id="section-incidental">Incidental</h2><a href="#section-incidental">Incidental</a>' +
      '<div id="section-duplicate" data-public-anchor></div><div id="section-duplicate"></div>')
  }));
  for (const hash of ["#section-incidental", "#section-duplicate", "#continue-reading"]) {
    await page.goto("about:blank");
    await page.goto(origin + route + hash);
    assert.equal(await page.locator("[data-analytics-status]").getAttribute("data-analytics-diagnostic"), "page-ineligible", hash);
    assert.deepEqual(google, []);
  }
  await page.goto("about:blank");
  await page.goto(origin + route + "#section-public-added");
  await waitForEvents(events, 1);
  assert.deepEqual(events[0], expectedEvent("page_view", metadataFor(route, "en", "article")));
});

test("native text directives are never sent and eligibility depends only on the URL exposed to scripts", async (t) => {
  const { context, page, events, google } = await fixture(t);
  await activePreference(context);
  await context.addInitScript(() => sessionStorage.setItem("portfolio-analytics-debug", "1"));
  const canonical = origin + "/en/";
  for (const [anchor, publicAnchor] of [["", true], ["projects", true], ["private", false]]) {
    await page.goto("about:blank");
    const route = canonical + "#" + anchor + ":~:text=fixture-selection-canary";
    const previous = events.length;
    const requests = google.length;
    await page.goto(route);
    const visibleUrl = await page.evaluate(() => location.href);
    const visibleAnchor = anchor ? canonical + "#" + anchor : canonical;
    assert.ok([route, visibleAnchor].includes(visibleUrl), visibleUrl);
    if (visibleUrl === visibleAnchor && publicAnchor) {
      await waitForEvents(events, previous + 1);
      assert.deepEqual(events[previous], expectedEvent("page_view", metadataFor("/en/", "en")));
    } else {
      assert.equal(await page.locator("[data-analytics-status]").getAttribute("data-analytics-diagnostic"), "page-ineligible");
      assert.equal(google.length, requests);
      assert.equal(events.length, previous);
    }
  }
  assert.doesNotMatch(JSON.stringify(events), /fixture-selection-canary|:~:text/);
});

test("other entries remain blocked even when they resemble a public anchor", async (t) => {
  const { context, page, google, events } = await fixture(t);
  await activePreference(context);
  await context.addInitScript(() => sessionStorage.setItem("portfolio-analytics-debug", "1"));
  for (const route of ["/#private", "/en/#%70rojects", "/es/?#contact", "/?token=fixture#projects",
    "/en/index.html#projects", "/servicos/#contact", "/es/#projects%3A~%3Atext=private",
    "/artigos/#article-search", "/en/offline-library/#main", "/es/curriculo/#contenido-extra", "/#home-screen-install-title",
    "/en/articles/rss/?q=fixture-search#newsletter", "/en/?utm_source=linkedin&token=fixture#projects",
    "/en/?utm_source=linkedin&utm_source=github"]) {
    await page.goto(origin + route);
    const status = page.locator("[data-analytics-status]");
    assert.equal(await status.getAttribute("data-analytics-diagnostic"), "page-ineligible", route);
    assert.deepEqual(await commands(page), [], route);
  }
  assert.deepEqual(google, []);
  assert.deepEqual(events, []);
});
