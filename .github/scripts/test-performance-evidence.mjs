import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {performance} from "node:perf_hooks";
import {test} from "node:test";
import {fileURLToPath} from "node:url";
import navigation from "../../docs/evidence/issue-540/measure-navigation.cjs";

const origin = "http://127.0.0.1:8841";
const extractor = fileURLToPath(new URL("../../docs/evidence/issue-540/extract-lighthouse.mjs", import.meta.url));
const lcpAudit = "largest-contentful-paint";

function report(lcp, route = "/") {
  return {
    finalDisplayedUrl: origin + route,
    lighthouseVersion: "12.6.1",
    environment: {hostUserAgent: "HeadlessChrome/158.0.0.0"},
    configSettings: {formFactor: "mobile", throttlingMethod: "simulate"},
    categories: {performance: {score: 1}},
    audits: {
      [lcpAudit]: {numericValue: lcp},
      "cumulative-layout-shift": {numericValue: 0.01234567},
      "first-contentful-paint": {numericValue: 250.12},
      "total-blocking-time": {numericValue: 0},
      "total-byte-weight": {numericValue: 530},
      "mainthread-work-breakdown": {numericValue: 127.01},
      "network-requests": {details: {items: [
        {url: origin + "/assets/css/site.css?local=1", transferSize: 530, networkRequestTime: 1.23},
        {url: "https://example.invalid/resource?query=fixture"},
      ]}},
      "lcp-phases-insight": {details: {items: [
        {items: [{phase: "timeToFirstByte", duration: 25.72}]}, {selector: "main h1"},
      ]}},
      "cls-culprits-insight": {details: {items: [{items: [
        {node: {selector: "main"}, score: 0.01234567, subItems: {items: [{cause: "Fixture"}]}},
        {node: {}},
      ]}]}},
      "render-blocking-insight": {details: {items: [{url: "https://example.invalid/style.css", wastedMs: 50}]}},
      "unused-css-rules": {details: {items: [{url: origin + "/assets/css/site.css", totalBytes: 530, wastedBytes: 80}]}},
      "long-tasks": {details: {items: [{duration: 53.24}]}},
    },
  };
}

function extractionFixture(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "portfolio-lhr-"));
  t.after(() => fs.rmSync(directory, {recursive: true, force: true}));
  const input = path.join(directory, "reports");
  fs.mkdirSync(input);
  const output = path.join(directory, "summary.json");
  return {
    output,
    write(name, data) { fs.writeFileSync(path.join(input, name), JSON.stringify(data)); },
    extract() { return spawnSync(process.execPath, [extractor, input, output], {encoding: "utf8"}); },
  };
}

test("Lighthouse CLI summarizes independent route samples and sanitizes diagnostics", (t) => {
  const fixture = extractionFixture(t);
  fixture.write("lhr-3.json", report(4000));
  fixture.write("lhr-1.json", report(0));
  fixture.write("lhr-2.json", report(3000));
  fixture.write("lhr-4.json", report(1000, "/en/"));
  fixture.write("lhr-5.json", report(1200, "/en/"));
  fixture.write("ignored.json", {runtimeError: {code: "NOT_A_REPORT"}});

  const result = fixture.extract();
  assert.equal(result.status, 0, result.stderr);
  const data = fs.readFileSync(fixture.output, "utf8");
  const summary = JSON.parse(data);
  const home = summary.routes["/"];
  assert.equal(summary.environment.browser, "158.0.0.0");
  assert.equal(summary.routes["/en/"].summary.lcpMs.median, 1100);
  assert.deepEqual(home.samples.map(({lcpMs}) => lcpMs), [0, 3000, 4000]);
  assert.deepEqual(home.summary.lcpMs, {median: 3000, min: 0, max: 4000, mad: 1000});
  assert.equal(home.summary.cls.median, 0.01235);
  assert.equal(home.summary.requests.median, 2);
  assert.equal(home.samples[0].lcpPhasesObservedMs.timeToFirstByte, 25.7);
  assert.deepEqual(home.samples[1].longTasksMs, [53.2]);
  assert.equal(home.traceSample, 2);
  assert.equal(home.trace.lcpNode, "main h1");
  assert.equal(home.trace.shiftSources[0].selector, "main");
  assert.deepEqual(home.trace.blockers, [{path: "[external]", estimatedMs: 50}]);
  assert.equal(home.trace.waterfall[0].path, "/assets/css/site.css");
  assert.doesNotMatch(data, /example\.invalid|query=fixture|\?local=1/);
});

test("Lighthouse CLI refuses a failed run or missing and invalid metrics before writing output", async (t) => {
  const cases = [
    ["runtime error", (input) => { input.runtimeError = {code: "NO_FCP"}; }, /Invalid run: NO_FCP/],
    ["missing audit", (input) => { delete input.audits[lcpAudit]; }],
    ["missing value", (input) => { delete input.audits[lcpAudit].numericValue; }],
    ["null value", (input) => { input.audits[lcpAudit].numericValue = null; }],
    ["string value", (input) => { input.audits[lcpAudit].numericValue = "3000"; }],
  ];
  for (const [label, change, diagnostic] of cases) {
    await t.test(label, (scenario) => {
      const fixture = extractionFixture(scenario);
      fixture.write("lhr-1-valid.json", report(2800));
      const invalid = report(3000);
      change(invalid);
      fixture.write("lhr-2-invalid.json", invalid);
      const result = fixture.extract();
      assert.notEqual(result.status, 0);
      assert.match(result.stderr, diagnostic ?? /lhr-2-invalid\.json: missing or invalid numericValue for audit largest-contentful-paint/);
      assert.equal(fs.existsSync(fixture.output), false);
    });
  }
});

function browsingFixture(t, {linkStatus = 200} = {}) {
  const settings = {scripts: [], visits: [], offline: [], cdp: [], contextsClosed: 0, browserClosed: 0};
  const globalValues = (values) => {
    for (const [name, value] of Object.entries(values)) {
      const descriptor = Object.getOwnPropertyDescriptor(globalThis, name);
      Object.defineProperty(globalThis, name, {value, configurable: true, writable: true});
      t.after(() => {
        if (descriptor) Object.defineProperty(globalThis, name, descriptor);
        else delete globalThis[name];
      });
    }
  };
  const observed = new Map();
  globalValues({
    window: {}, location: new URL(origin), document: {documentElement: {dataset: {}}},
    navigator: {serviceWorker: {controller: {}}},
    caches: {
      async keys() { return ["runtime", "saved-empty", "saved-article"]; },
      async open(key) { return {async match(url) { return key === "saved-article" && url === location.href; }}; },
    },
    PerformanceObserver: class {
      static supportedEntryTypes = ["largest-contentful-paint", "layout-shift", "longtask", "event"];
      constructor(callback) { this.callback = callback; }
      observe(options) { observed.set(options.type, this.callback); }
    },
  });
  t.mock.method(performance, "getEntriesByType", (type) => type === "navigation"
    ? [{responseStart: 3, domContentLoadedEventEnd: 10, loadEventEnd: 12, transferSize: 100}]
    : [{transferSize: 20}, {transferSize: 30}]);
  t.mock.method(performance, "getEntriesByName", () => location.pathname.includes("never-visited") ? [] : [{startTime: 8}]);

  function newContext() {
    const scripts = [];
    const history = [];
    let pendingResponse, pendingUrl;
    let offline = false;
    const paint = (type, entries) => observed.get(type)?.({getEntries: () => entries});
    const response = (url, status = 200) => ({
      ok: () => status === 200, status: () => status, fromServiceWorker: () => history.length > 1 || offline,
      url: () => url, request: () => ({isNavigationRequest: () => true}),
    });
    function visit(url, status) {
      globalThis.location = new URL(url);
      settings.visits.push({route: location.pathname, offline});
      scripts.forEach((script) => script());
      paint("largest-contentful-paint", [{startTime: 18, element: {tagName: "H1", id: "title", className: "title"}}]);
      const rectangle = {x: 0, y: 8, width: 150, height: 24};
      paint("layout-shift", [
        {hadRecentInput: true}, {startTime: 24, value: 0.01, sources: [
          {node: {tagName: "H1", id: "title", className: "title"}, previousRect: rectangle, currentRect: rectangle},
        ]},
      ]);
      paint("longtask", [{startTime: 30, duration: 55}]);
      return response(url, status);
    }
    function navigate(url, status) {
      history.push(url);
      return visit(url, status);
    }
    const locator = (selector) => ({
      first: () => locator(selector),
      async count() { return 1; },
      async press(key) {
        assert.equal(key, "Enter");
        const href = selector.match(/\[href="([^"]+)"\]/)?.[1];
        if (!href) return;
        const next = navigate(origin + href, linkStatus);
        assert.ok(pendingResponse.predicate(next));
        pendingResponse.resolve(next);
        assert.ok(pendingUrl.predicate(location));
        pendingUrl.resolve();
      },
      async fill(value) { location.searchParams.set("q", value); history[history.length - 1] = location.href; },
      async selectOption(value) { location.searchParams.set("tag", value); history[history.length - 1] = location.href; },
      async click() {
        paint("event", [{interactionId: 0}, {
          interactionId: 7, name: "click", duration: 24, startTime: 1, processingStart: 5, processingEnd: 10,
        }]);
      },
      async waitFor() {},
      async getAttribute() { return "true"; },
      async check() { document.documentElement.dataset.theme = "light"; },
    });
    const page = {
      addInitScript(script) { scripts.push(script); },
      async goto(url) { return navigate(url); },
      async goBack() { history.pop(); return visit(history.at(-1)); },
      async waitForTimeout() {},
      async evaluate(operation, argument) { return operation(argument); },
      async waitForFunction(predicate, argument) { assert.ok(await predicate(argument)); },
      waitForResponse(predicate) { pendingResponse = {...Promise.withResolvers(), predicate}; return pendingResponse.promise; },
      waitForURL(predicate) { pendingUrl = {...Promise.withResolvers(), predicate}; return pendingUrl.promise; },
      locator,
      url: () => location.href,
      keyboard: {async press(key) { assert.equal(key, "Escape"); }},
    };
    return {
      async newPage() { return page; },
      async newCDPSession() { return {async send(method, args) { settings.cdp.push({method, args}); }}; },
      async setOffline(value) { offline = value; settings.offline.push(value); },
      async close() { settings.scripts.push(scripts.length); settings.contextsClosed += 1; },
    };
  }
  const chromium = {
    async launch(options) {
      assert.deepEqual(options, {headless: true, channel: "chromium"});
      return {newContext, version: () => "test-browser", async close() { settings.browserClosed += 1; }};
    },
  };
  return {chromium, settings};
}

for (const profile of ["loopback", "slow", "standalone"]) {
  test(`navigation measures ${profile} in independent profiles and preserves the evidence shape`, async (t) => {
    const {chromium, settings} = browsingFixture(t);
    const measured = await navigation.measureNavigation(chromium, origin, profile);
    assert.deepEqual(Object.keys(measured.result), ["/", "/en/", "/es/"]);
    assert.equal(measured.profile, profile);
    assert.equal(measured.browser, "test-browser");
    assert.equal(settings.contextsClosed, 9);
    assert.equal(settings.browserClosed, 1);
    assert.deepEqual(settings.offline, Array.from({length: 9}, () => [true, false]).flat());
    assert.ok(settings.scripts.every((count) => count === (profile === "standalone" ? 2 : 1)));
    assert.equal(settings.cdp.filter(({method}) => method === "Network.emulateNetworkConditions").length,
      profile === "slow" ? 18 : 0);
    for (const [home, samples] of Object.entries(measured.result)) {
      assert.equal(samples.length, 3);
      const sample = samples[0];
      assert.equal(sample.coldHome.fromServiceWorker, false);
      assert.equal(sample.coldHome.transferBytes, 150);
      assert.equal(sample.coldHome.lcp.ms, 18);
      assert.equal(sample.coldHome.shifts[0].value, 0.01);
      assert.equal(sample.coldHome.tasks[0].ms, 55);
      assert.deepEqual(sample.catalogInteraction, []);
      assert.equal(sample.articleInteraction[0].ms, 24);
      assert.equal(sample.offlineArticle.fromServiceWorker, true);
      assert.equal(sample.offlineLibrary.status, 200);
      assert.equal(sample.offlineFallback.fcpMs, null);
      assert.equal(sample.reconnectedCatalog.status, 200);
      assert.equal(sample.languageChange.status, 200);
      assert.ok(settings.visits.some(({route, offline}) => offline && route === home + "case-studies/never-visited-540/"));
    }
  });
}

test("navigation rejects invalid profiles and closes the browser and context after a failed navigation", async (t) => {
  await assert.rejects(navigation.measureNavigation(null, origin, "unknown"), {name: "AssertionError"});
  const {chromium, settings} = browsingFixture(t, {linkStatus: 503});
  await assert.rejects(navigation.measureNavigation(chromium, origin, "loopback"), /Navigation failed for \/artigos\//);
  assert.equal(settings.contextsClosed, 1);
  assert.equal(settings.browserClosed, 1);
});
