const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const filename = path.resolve(__dirname, "../../assets/js/analytics.mjs");
const source = readFileSync(filename, "utf8");
const key = "portfolio-analytics-v1";
const cycleId = (id) => `00000000-0000-4000-8000-${String(id).padStart(12, "0")}`;
const origin = "https://rodrioliveira.com";
const id = "G-LOCALFIXTURE";
const disable = `ga-disable-${id}`;
const preference = (decision, duration = 3600000) => JSON.stringify({ decision, expires: Date.now() + duration });

function element() {
  return {
    children: [], dataset: {}, listeners: {},
    append(...children) { this.children.push(...children); },
    setAttribute() {},
    addEventListener(name, listener) { this.listeners[name] = listener; },
    remove() { this.removed = true; },
  };
}

function fixture({
  url = origin + "/", lang = "pt-BR", choice = null, enabled = true, measurement = id,
  offline = false, article = false, resume = false, search = false, blockedStorage = false,
  blockedCookies = false, blockedPolicy = false, trustedTypes = true, dataLayer, noFooter = false,
  entryUrl = url, verify = true, installed = article, pwaProtocol = "4", brokenProbe = false,
  capable = true, debug = false, probeHandler, referrer = "", session = new Map(), rss = false,
} = {}) {
  const location = new URL(url);
  let reloads = 0;
  location.reload = () => { reloads += 1; };
  const cancellations = [];
  const makeController = () => ({
    ...element(),
    scriptURL: origin + "/sw.js",
    state: "activated",
    postMessage(message) { cancellations.push(message); },
  });
  const serviceWorker = { ...element(), controller: makeController() };
  const navigator = { onLine: !offline, standalone: installed, serviceWorker };
  Object.defineProperty(navigator, "userAgent", {
    get() { throw new Error("Analytics must not access User-Agent"); },
  });
  Object.defineProperty(navigator, "userAgentData", {
    get() { throw new Error("Analytics must not access Client Hints"); },
  });
  const head = element();
  const footer = element();
  footer.classList = { contains: () => resume };
  footer.querySelector = () => null;
  const cookies = [];
  let timer;
  let retry;
  let probes = 0;
  let mounted = false;
  const document = {
    ...element(),
    head,
    referrer,
    documentElement: { lang, getAttribute: () => null, hasAttribute: (name) => name === "data-analytics-canonical-entry" &&
      entryUrl === origin + new URL(entryUrl).pathname },
    createElement: element,
    visibilityState: "visible",
    querySelector(selector) {
      if (selector.startsWith("footer")) return mounted && !noFooter ? footer : null;
      if (selector.includes("authorial-index")) return search;
      if (selector.includes("authorial-reading")) return article;
      if (selector.includes("rss-page")) return rss;
      if (selector.includes("canonical")) return { href: origin + location.pathname };
      return null;
    },
    get cookie() {
      if (blockedCookies) throw new Error("blocked cookies");
      return "_ga=fixture; _ga_TEST=fixture; essential=yes";
    },
    set cookie(value) { cookies.push(value); },
  };
  const window = { ...element(), matchMedia: () => ({ matches: false }) };
  window.dataLayer = dataLayer;
  let policy;
  if (trustedTypes) window.trustedTypes = {
    createPolicy(name, rules) {
      assert.equal(name, "portfolio-analytics");
      if (blockedPolicy) throw new TypeError("HTTP CSP");
      return (policy = rules);
    },
  };
  const localStorage = {
    getItem() { if (blockedStorage) throw new Error("blocked read"); return choice; },
    setItem(_, value) { if (blockedStorage) throw new Error("blocked write"); choice = value; },
  };
  const context = vm.createContext({
    URL, Event, location, navigator, document, window, localStorage,
    sessionStorage: {
      getItem: (key) => key === "portfolio-analytics-debug" && debug ? "1" : session.get(key) ?? null,
      setItem: (key, value) => session.set(key, value),
      removeItem: (key) => session.delete(key),
    },
    performance: { getEntriesByType: () => [{ type: "navigate" }] },
    fixtureConfig: { enabled, measurementId: measurement },
    AbortController, Request, MessageChannel: capable ? MessageChannel : undefined,
    async fetch(_, options) {
      probes += 1;
      if (probeHandler) return probeHandler(options, probes);
      if (brokenProbe) throw new Error("synthetic network error");
      return new Response(null, { status: verify ? 204 : 404,
        headers: verify ? {
          "X-Portfolio-Analytics": key, "X-Portfolio-Analytics-Cycle": cycleId(probes),
          "X-Portfolio-Analytics-Protocol": options.headers?.Accept === "application/vnd.portfolio.analytics-pwa-v1"
            ? pwaProtocol : "3",
        } : {} });
    },
    setTimeout: (callback, delay) => {
      if (delay === 2500) return setTimeout(callback, delay);
      if ([1000, 3000, 10000].includes(delay)) {
        retry = { callback, delay };
        return "retry";
      }
      timer = callback;
      return "expiry";
    },
    clearTimeout: (handle) => {
      if (handle === "expiry") timer = undefined;
      else if (handle === "retry") retry = undefined;
      else clearTimeout(handle);
    },
  });
  vm.runInContext(source, context, { filename });
  mounted = true;
  vm.runInContext("bootstrap(fixtureConfig)", context);
  const panel = footer.children[0];
  const controls = panel?.children[2];
  return {
    window, navigator, document, cookies, controls, cancellations, makeController, notice: panel?.children[3],
    status: () => panel.children[1].textContent,
    stored: () => choice && JSON.parse(choice),
    diagnostic: () => panel.children[1].dataset.analyticsDiagnostic,
    probes: () => probes,
    reloads: () => reloads,
    preference: () => panel.children[1].dataset.analyticsPreference,
    availability: () => panel.children[1].dataset.analyticsAvailability,
    tag: () => head.children.findLast((tag) => !tag.removed),
    retry: () => retry?.delay,
    runRetry() { const current = retry; retry = undefined; current.callback(); },
    choose: (index, isTrusted = true) => controls.children[index].listeners.click({ isTrusted }),
    policy: () => policy,
    store(value, name = key) { choice = value; window.listeners.storage({ key: name, newValue: value }); },
    changeUrl(path) { location.href = origin + path; },
    expire() { choice = preference("granted", -10); timer(); },
    commands: (kind) => Array.from(window.dataLayer ?? [], (entry) => [...entry]).filter(([name]) => name === kind),
    action(name, event) {
      let complete;
      window.listeners["portfolio-analytics-action"]({ detail: { name, event, ready: (callback) => { complete = callback; } } });
      return complete;
    },
    click(href, {
      button = 0, type = "click", download = false, isTrusted = true, defaultPrevented = false,
      targetLanguage, section, bookDownload = false,
    } = {}) {
      const link = { href, lang: targetLanguage, hasAttribute: (name) => name === "download" ? download : name === "data-book-download" && bookDownload,
        closest: (selector) => section && selector.includes(section) ? {} : null };
      document.listeners[type]({ type, button, isTrusted, defaultPrevented, target: {
        closest: (selector) => href && (targetLanguage || !selector.includes("language-switcher")) ? link : null,
      } });
    },
  };
}

test("only consented official book clicks emit PDF and EPUB download intent", async () => {
  const url = origin + "/en/books/engenharia-dotnet/";
  const release = "https://github.com/rodri-oliveira-dev/engenharia-dotnet/releases/download/livro-" + "a".repeat(40);
  const pdf = release + "/engenharia-dotnet.pdf";
  const epub = release + "/engenharia-dotnet.epub";
  for (const installed of [false, true]) {
    const denied = fixture({ url, lang: "en", installed, choice: preference("denied") });
    denied.click(pdf, { bookDownload: true });
    assert.equal(denied.probes(), 0);
    assert.equal(denied.commands("event").length, 0);
    const granted = fixture({ url, lang: "en", installed, choice: preference("granted") });
    await new Promise(setImmediate);
    assert.ok(granted.tag());
    granted.tag().listeners.load();
    granted.click(pdf, { bookDownload: true });
    granted.click(epub, { bookDownload: true });
    granted.click(pdf + "?example=1", { bookDownload: true });
    granted.click(pdf.replace("github.com", "example.com"), { bookDownload: true });
    granted.click(release + "/SHA256SUMS", { bookDownload: true });
    const events = granted.commands("event");
    assert.deepEqual(events.map(([, name]) => name), ["page_view", "book_download_intent", "book_download_intent"]);
    assert.deepEqual(events.slice(1).map(([, , params]) => params.file_extension), ["pdf", "epub"]);
    for (const [, , params] of events) {
      assert.equal(params.page_location, url);
      assert.equal(params.visit_context, installed ? "pwa" : "browser");
      assert.ok(!JSON.stringify(params).includes(release));
    }
    granted.choose(2);
    granted.click(epub, { bookDownload: true });
    assert.equal(granted.commands("event").length, events.length);
    assert.equal(granted.preference(), "revoked");
    assert.equal(granted.tag(), undefined);
  }
});

test("disabled, refused, malformed and unwritable preferences are fail-closed", () => {
  const disabled = fixture({ enabled: false, choice: preference("granted") });
  assert.equal(disabled.preference(), "granted");
  assert.equal(disabled.availability(), "blocked");
  assert.deepEqual(disabled.cookies, []);
  disabled.choose(2);
  assert.match(disabled.status(), /autorização foi retirada/);
  assert.equal(disabled.stored().decision, "revoked");
  assert.equal(disabled.cookies.length, 4);
  assert.ok(disabled.cookies.every((cookie) => !cookie.includes("essential")));
  disabled.choose(0);
  assert.equal(disabled.stored().decision, "granted");
  assert.equal(disabled.probes(), 0);
  assert.equal(disabled.tag(), undefined);
  const preview = fixture({ url: "https://example.com/", installed: true, choice: preference("granted") });
  assert.equal(preview.controls.hidden, true);
  assert.match(preview.status(), /coleta de estatísticas está desativada/);
  assert.equal(preview.probes(), 0);
  assert.equal(preview.tag(), undefined);
  for (const options of [
    { measurement: "GTM-EXAMPLE" }, { lang: "fr" }, { noFooter: true },
  ]) assert.equal(fixture({ ...options, choice: preference("granted") }).tag(), undefined);
  const spanish = fixture({ lang: "es-419", choice: "malformed" });
  assert.match(spanish.status(), /Elige/);
  assert.equal(spanish.notice.href, "/es/#analytics-privacy");
  spanish.choose(1);
  assert.match(spanish.status(), /Rechazaste/);
  assert.equal(spanish.preference(), "denied");
  assert.equal(spanish.tag(), undefined);
  const storage = fixture({ lang: "en", blockedStorage: true, blockedCookies: true });
  storage.choose(0);
  assert.match(storage.status(), /could not be saved/);
  assert.equal(storage.tag(), undefined);
});

const settled = () => new Promise((resolve) => setImmediate(resolve));

test("consent does not inspect Client Hints and missing capabilities fail closed", async () => {
  const unavailable = fixture({ capable: false, choice: preference("granted"), debug: true });
  await settled();
  assert.equal(unavailable.tag(), undefined);
  assert.equal(unavailable.diagnostic(), "capability-unavailable");

  let complete;
  const f = fixture({ probeHandler: () => new Promise((resolve) => { complete = resolve; }) });
  assert.equal(f.probes(), 0);
  f.choose(0);
  assert.equal(f.probes(), 1);
  f.choose(2);
  complete(new Response(null, { status: 204, headers: {
    "X-Portfolio-Analytics": key, "X-Portfolio-Analytics-Protocol": "3", "X-Portfolio-Analytics-Cycle": cycleId(1),
  } }));
  await settled();
  assert.equal(f.tag(), undefined);
  assert.equal(f.commands("consent").length, 0);
});

test("a grant loads once and emits only the declared events after readiness", async () => {
  const f = fixture({ article: true });
  f.choose(0, false);
  await settled();
  assert.equal(f.tag(), undefined);
  f.choose(0);
  await settled();
  const tag = f.tag();
  assert.equal(tag.src, `https://www.googletagmanager.com/gtag/js?id=${id}`);
  assert.equal(tag.referrerPolicy, "no-referrer");
  assert.throws(() => f.policy().createScriptURL(tag.src + "&extra=1"), /Unexpected Analytics script URL/);
  assert.equal(f.window[disable], true);
  assert.equal(f.availability(), "checking");
  assert.deepEqual(f.commands("consent").map(([, action]) => action), ["default"]);
  assert.equal(f.commands("config").length, 0);
  const professional = "https://github.com/rodri-oliveira-dev/project";
  f.click(professional);
  assert.equal(f.commands("event").length, 0);
  tag.listeners.load();
  assert.equal(f.window[disable], false);
  assert.equal(f.status(), "Sua autorização para a coleta de estatísticas foi salva. A coleta está disponível.");
  assert.equal(f.commands("consent")[1][2].ad_user_data, "denied");
  assert.equal(f.commands("set")[0][1].content_type, "article");
  assert.equal(f.commands("set")[0][1].visit_context, "pwa");
  assert.equal(f.commands("config")[0][2].send_page_view, false);
  f.choose(0);
  f.click(professional + "?ignored=1", { type: "auxclick", button: 1 });
  f.click(origin + "/es/curriculo/rodrigo-de-oliveira.pdf", { download: true });
  f.click("https://other.example/");
  f.click("https://user@github.com/rodri-oliveira-dev");
  f.click(professional, { button: 1 });
  f.click(professional, { isTrusted: false });
  f.click(professional, { defaultPrevented: true });
  f.click(null);
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view", "professional_link_click", "file_download"]);
  for (const [, , params] of f.commands("event")) {
    assert.equal(params.page_language, "pt-BR");
    assert.equal(params.content_type, "article");
    assert.equal(params.visit_context, "pwa");
  }
});

test("route, browser, probe, network and Trusted Types restrictions leave the tag unloaded", async () => {
  for (const options of [
    { search: true, url: origin + "/artigos/?q=fixture" }, { url: origin + "/?q=fixture" }, { url: origin + "/#private" },
    { entryUrl: origin + "/#continue-reading" },
    { url: origin + "/privacidade-web-push/" }, { offline: true }, { blockedPolicy: true }, { dataLayer: [] },
    { verify: false }, { brokenProbe: true }, { installed: true, pwaProtocol: "3" },
  ]) {
    const blocked = fixture({ ...options, choice: preference("granted") });
    await settled();
    assert.equal(blocked.tag(), undefined);
    assert.equal(blocked.preference(), "granted");
    assert.notEqual(blocked.availability(), "available");
  }
  const f = fixture({ resume: true, choice: preference("granted"), trustedTypes: false });
  await settled();
  const failed = f.tag();
  failed.listeners.error();
  assert.equal(f.window[disable], true);
  assert.equal(failed.removed, true);
  assert.equal(f.commands("event").length, 0);
  assert.equal(f.availability(), "unavailable");
  const changed = fixture({ choice: preference("granted") });
  await settled();
  changed.changeUrl("/#private");
  changed.tag().listeners.load();
  assert.equal(changed.window[disable], false);
  assert.equal(changed.commands("set")[0][1].page_location, origin + "/");
  assert.equal(changed.commands("config").length, 1);
});

test("installed windows revalidate after suspension without replaying the document or clicks", async () => {
  const f = fixture({ installed: true, choice: preference("granted") });
  await settled();
  f.tag().listeners.load();
  assert.equal(f.commands("event").length, 1);
  f.document.visibilityState = "hidden";
  f.document.listeners.visibilitychange();
  assert.equal(f.window[disable], true);
  assert.equal(f.cancellations.at(-1).cycle, cycleId(1));
  const link = "https://github.com/rodri-oliveira-dev";
  f.click(link);
  f.window.listeners.online();
  assert.equal(f.probes(), 1);
  f.document.visibilityState = "visible";
  f.document.listeners.visibilitychange();
  await settled();
  assert.equal(f.probes(), 2);
  assert.equal(f.availability(), "available");
  assert.equal(f.commands("event").length, 1);
  f.click(link);
  assert.deepEqual(f.commands("event").map(([, event, params]) => [event, params.visit_context]),
    [["page_view", "pwa"], ["professional_link_click", "pwa"]]);
  f.window.listeners.pagehide({ persisted: false });
  assert.equal(f.cancellations.at(-1).cycle, cycleId(2));
});

test("installation metrics require a trusted confirmation under an active cycle and emit once", async () => {
  const f = fixture();
  f.window.listeners.appinstalled({ isTrusted: true });
  assert.deepEqual(f.commands("event"), []);
  f.choose(0);
  await settled();
  f.tag().listeners.load();
  f.window.listeners.appinstalled(new Event("appinstalled"));
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view"]);
  f.window.listeners.appinstalled({ isTrusted: true });
  f.window.listeners.appinstalled({ isTrusted: true });
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view", "pwa_install"]);
});

test("the page view categorizes known HTTPS hosts and omits the referrer itself", async () => {
  for (const [referrer, source] of [
    ["https://medium.com/path?private=fixture", "medium"],
    ["https://web.whatsapp.com/", "whatsapp"],
    ["https://www.google.com.br/url", "google"],
    ["https://linkedin.com.evil.invalid/", "direct_or_unknown"],
    ["https://fixture@github.com/", "direct_or_unknown"],
    ["http://github.com/", "direct_or_unknown"],
    ["", "direct_or_unknown"],
  ]) {
    const f = fixture({ referrer, choice: preference("granted") });
    await settled();
    f.tag().listeners.load();
    const [, , params] = f.commands("event")[0];
    assert.equal(params.traffic_source, source);
    assert.equal(params.page_referrer, "");
    assert.equal(params.page_location, origin + "/");
  }
});

test("successful actions are accepted only once by the cycle that was active during the gesture", async () => {
  class TrustedClick extends Event {
    get isTrusted() { return true; }
  }
  const f = fixture({ rss: true, choice: preference("granted") });
  await settled();
  f.tag().listeners.load();
  assert.equal(f.action("rss_copy", new Event("click")), undefined);
  assert.equal(f.action("article_search", new TrustedClick("click")), undefined);
  const completed = f.action("rss_copy", new TrustedClick("click"));
  completed();
  completed();
  const pending = f.action("rss_copy", new TrustedClick("click"));
  f.navigator.serviceWorker.controller = f.makeController();
  f.navigator.serviceWorker.listeners.controllerchange();
  await settled();
  assert.equal(f.availability(), "available");
  pending();
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view", "rss_copy"]);
});

test("language changes consume an online navigation receipt only on the expected document", async () => {
  const session = new Map();
  const choice = preference("granted");
  const source = fixture({ lang: "en", url: origin + "/en/", choice, session });
  await settled();
  source.tag().listeners.load();
  source.click(origin + "/es/", { targetLanguage: "es", isTrusted: false });
  assert.equal(session.size, 0);
  source.click(origin + "/es/", { targetLanguage: "es" });
  assert.equal(session.size, 1);
  const arrival = { lang: "es-419", url: origin + "/es/", referrer: origin + "/en/", choice, session };
  const target = fixture(arrival);
  await settled();
  target.tag().listeners.load();
  assert.deepEqual(target.commands("event").map(([, name]) => name), ["page_view", "language_change"]);
  const reopened = fixture(arrival);
  await settled();
  reopened.tag().listeners.load();
  assert.deepEqual(reopened.commands("event").map(([, name]) => name), ["page_view"]);
  source.click(origin + "/es/", { targetLanguage: "es" });
  const offline = fixture({ ...arrival, offline: true });
  assert.equal(session.size, 0);
  assert.equal(offline.tag(), undefined);
});

test("explicit contact paths and the newsletter emit only categorical destinations", async () => {
  const f = fixture({ choice: preference("granted") });
  await settled();
  f.tag().listeners.load();
  f.click("mailto:rodrigodotnet@outlook.com?subject=fixture@example.invalid");
  f.click("https://wa.me/00000000000?text=fixture@example.invalid", { section: ".contact-email-whatsapp" });
  f.click("https://www.linkedin.com/in/rodri-oliveira-dev", { section: ".contact-links" });
  f.click("https://www.linkedin.com/newsletters/caf%C3%A9-com-c%C3%B3digo-6880618748047314945/?fixture=example");
  assert.deepEqual(f.commands("event").slice(1).map(([, name, { destination }]) => [name, destination]), [
    ["contact_click", "email"], ["contact_click", "whatsapp"], ["contact_click", "linkedin"],
    ["newsletter_click", "linkedin"],
  ]);
  assert.doesNotMatch(JSON.stringify(f.commands("event")), /fixture@example\.invalid|00000000000|linkedin\.com/);
});

test("an installed window rejects and cancels a cycle returned by an older worker", async () => {
  const f = fixture({ installed: true, choice: preference("granted"), pwaProtocol: "3" });
  await settled();
  assert.equal(f.preference(), "granted");
  assert.equal(f.availability(), "incompatible");
  assert.equal(f.tag(), undefined);
  assert.equal(f.cancellations.at(-1).cycle, cycleId(1));
});

test("withdrawal, expiration, storage changes, BFCache and offline discard collection", async () => {
  for (const stop of [
    (f) => f.choose(2), (f) => f.expire(), (f) => f.store(preference("denied")),
    (f) => f.store(null, null), (f) => f.window.listeners.pagehide({ persisted: true }),
    (f) => f.window.listeners.offline(),
    (f) => { f.navigator.onLine = false; f.document.listeners.visibilitychange(); },
  ]) {
    const f = fixture({ choice: preference("granted") });
    await settled();
    f.store(preference("granted"), "unrelated");
    const initialTag = f.tag();
    initialTag.listeners.load();
    assert.equal(f.window[disable], false);
    stop(f);
    assert.equal(f.window[disable], true);
    f.window.listeners.pageshow({ persisted: true });
    f.click("https://github.com/rodri-oliveira-dev");
    assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view"]);
    assert.equal(initialTag.removed, f.stored()?.decision === "granted" && f.stored().expires > Date.now() ? undefined : true);
  }
});

test("the controlling Worker can check live consent and stop an already loaded tag", async () => {
  const f = fixture({ choice: preference("granted") });
  await settled();
  f.tag().listeners.load();
  const worker = f.navigator.serviceWorker;
  const responses = [];
  const port = { postMessage: (value) => responses.push(value), close() {} };
  const message = { source: worker.controller, data: { type: key, action: "consent", cycle: cycleId(1) }, ports: [port] };
  worker.listeners.message({ ...message, source: {} });
  worker.listeners.message(message);
  assert.deepEqual(responses, [true]);
  worker.listeners.message({ ...message, data: { type: key, reason: "edge-denied", cycle: cycleId(1) }, ports: [] });
  assert.equal(f.window[disable], true);
  assert.equal(f.cookies.length, 0);
  worker.listeners.message(message);
  assert.deepEqual(responses, [true, "document-paused"]);
  worker.listeners.controllerchange();
  assert.equal(f.tag(), undefined);
  f.choose(2);
  assert.equal(f.cookies.length, 4);
});

test("withdrawal survives reloads and a timed-out preference returns to the prompt", () => {
  const f = fixture({ choice: preference("granted") });
  f.choose(2);
  const second = fixture({ lang: "en", choice: JSON.stringify(f.stored()) });
  assert.equal(second.status(), "You withdrew your consent. Analytics is currently off.");
  second.expire();
  assert.equal(second.status(), "Your consent expired. Choose whether to allow analytics.");
  assert.equal(second.preference(), "expired");
  assert.equal(second.tag(), undefined);
});

test("transient failures use bounded rechecks and never replay a view or an interaction", async () => {
  let result;
  const f = fixture({ choice: preference("granted"), debug: true, probeHandler: async (_, count) => {
    if (result === "network") throw new TypeError("synthetic fetch failure");
    return new Response(null, { status: result ? 404 : 204, headers: {
      "X-Portfolio-Analytics": key, "X-Portfolio-Analytics-Protocol": "3", "X-Portfolio-Analytics-Cycle": cycleId(count),
      ...(result && { "X-Portfolio-Analytics-Diagnostic": result }),
    } });
  } });
  await settled();
  const tag = f.tag();
  tag.listeners.load();
  const worker = f.navigator.serviceWorker;
  const fail = (reason) => worker.listeners.message({ source: worker.controller, data: { type: key, reason, cycle: cycleId(f.probes()) }, ports: [] });
  result = "edge-timeout";
  fail("transport-timeout");
  assert.equal(f.diagnostic(), "transport-timeout");
  assert.equal(f.window[disable], true);
  f.click("https://github.com/rodri-oliveira-dev");
  for (const delay of [1000, 3000, 10000]) {
    assert.equal(f.retry(), delay);
    f.runRetry();
    await settled();
    assert.equal(f.diagnostic(), "edge-timeout");
  }
  assert.equal(f.retry(), undefined);
  result = null;
  f.window.listeners.online();
  await settled();
  assert.equal(f.tag(), tag);
  assert.equal(f.window[disable], false);
  const receipts = [];
  const port = { postMessage: (value) => receipts.push(value), close() {} };
  for (const cycle of [cycleId(1), cycleId(f.probes())]) {
    worker.listeners.message({ source: worker.controller, data: { type: key, action: "consent", cycle }, ports: [port] });
  }
  assert.deepEqual(receipts, ["document-paused", true]);
  worker.listeners.message({ source: worker.controller,
    data: { type: key, reason: "edge-denied", cycle: cycleId(1) }, ports: [] });
  assert.equal(f.window[disable], false);
  f.click("https://github.com/rodri-oliveira-dev");
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view", "professional_link_click"]);
  fail("edge-denied");
  const probes = f.probes();
  f.window.listeners.online();
  worker.listeners.controllerchange();
  f.choose(0);
  await settled();
  assert.equal(f.probes(), probes);
  assert.equal(f.diagnostic(), "edge-denied");
  assert.equal(f.window[disable], true);
});

test("installed controller replacement disregards a stale authorization and resumes once", async () => {
  const attempts = [];
  const f = fixture({ installed: true, choice: preference("granted"), probeHandler: ({ signal, headers }) => {
    assert.equal(headers.Accept, "application/vnd.portfolio.analytics-pwa-v1");
    return new Promise((resolve) => attempts.push({ signal, resolve }));
  } });
  const worker = f.navigator.serviceWorker;
  const oldController = worker.controller;
  worker.controller = f.makeController();
  worker.listeners.controllerchange();
  assert.equal(attempts[0].signal.aborted, true);
  const allow = (number) => new Response(null, { status: 204, headers: {
    "X-Portfolio-Analytics": key, "X-Portfolio-Analytics-Protocol": "4", "X-Portfolio-Analytics-Cycle": cycleId(number),
  } });
  attempts[0].resolve(allow(1));
  await settled();
  assert.equal(f.tag(), undefined);
  attempts[1].resolve(allow(2));
  await settled();
  const tag = f.tag();
  tag.listeners.load();
  worker.listeners.message({ source: oldController, data: { type: key, reason: "edge-denied", cycle: cycleId(1) }, ports: [] });
  assert.equal(f.window[disable], false);

  worker.controller = f.makeController();
  worker.listeners.controllerchange();
  assert.equal(f.window[disable], true);
  attempts[2].resolve(allow(3));
  await settled();
  assert.equal(f.tag(), tag);
  assert.equal(f.window[disable], false);
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view"]);
});

test("a registered worker must control the page and finish activation before probing", async () => {
  const f = fixture({ debug: true });
  const worker = f.navigator.serviceWorker;
  const candidate = worker.controller;
  worker.controller = null;
  f.choose(0);
  assert.equal(f.diagnostic(), "worker-unavailable");
  assert.equal(f.probes(), 0);

  candidate.state = "activating";
  worker.controller = candidate;
  worker.listeners.controllerchange();
  assert.equal(f.probes(), 0);
  assert.equal(f.tag(), undefined);

  candidate.state = "activated";
  candidate.listeners.statechange();
  await settled();
  f.tag().listeners.load();
  assert.equal(f.probes(), 1);
  assert.equal(f.availability(), "available");
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view"]);
});

test("revoking during recovery cancels the outgoing and late replacement cycles", async () => {
  const pending = Promise.withResolvers();
  const allow = (number) => new Response(null, { status: 204, headers: {
    "X-Portfolio-Analytics": key, "X-Portfolio-Analytics-Protocol": "3", "X-Portfolio-Analytics-Cycle": cycleId(number),
  } });
  let recovery;
  const f = fixture({ choice: preference("granted"), probeHandler: ({ signal }, count) => {
    if (count === 1) return allow(count);
    recovery = signal;
    return pending.promise;
  } });
  await settled();
  f.tag().listeners.load();
  const worker = f.navigator.serviceWorker;
  const post = (data, ports = []) => worker.listeners.message({
    source: worker.controller, data: { type: key, ...data }, ports,
  });
  post({ reason: "transport-timeout", cycle: cycleId(1) });
  f.runRetry();
  f.choose(2);
  assert.equal(f.cookies.length, 4);
  assert.equal(recovery.aborted, true);
  pending.resolve(allow(2));
  await settled();
  const receipts = [];
  const port = { postMessage: (value) => receipts.push(value), close() {} };
  post({ action: "consent", cycle: cycleId(1) }, [port]);
  post({ action: "consent", cycle: cycleId(2) }, [port]);
  assert.deepEqual(receipts, ["consent-revoked", "consent-revoked"]);
  assert.deepEqual(f.cancellations.map(({ cycle }) => cycle), [cycleId(1), cycleId(2)]);
  f.window.listeners.online();
  assert.equal(f.probes(), 2);
  assert.equal(f.window[disable], true);
  assert.deepEqual(f.commands("event").map(([, name]) => name), ["page_view"]);
});

test("a fresh explicit grant replaces the revoked document without reviving its cycle", async () => {
  const f = fixture();
  assert.equal(f.preference(), "absent");
  f.choose(0);
  await settled();
  f.tag().listeners.load();
  assert.equal(f.preference(), "granted");
  assert.equal(f.availability(), "available");
  f.choose(2);
  assert.deepEqual(f.cancellations.map((entry) => entry.cycle), [cycleId(1)]);
  assert.equal(f.preference(), "revoked");
  assert.equal(f.window[disable], true);
  f.choose(0, false);
  assert.equal(f.reloads(), 0);
  f.choose(0);
  f.choose(0);
  assert.equal(f.reloads(), 1);
  assert.equal(f.probes(), 1);
  assert.equal(f.commands("event").length, 1);
  assert.equal(f.window[disable], true);
  assert.equal(f.tag(), undefined);
});

test("a deferred explicit grant is discarded when another tab revokes before reconnect", async () => {
  const f = fixture({ choice: preference("granted") });
  await settled();
  f.tag().listeners.load();
  f.choose(2);
  f.navigator.onLine = false;
  f.choose(0);
  assert.equal(f.preference(), "granted");
  assert.equal(f.availability(), "offline");
  assert.equal(f.reloads(), 0);
  f.store(preference("revoked"));
  f.navigator.onLine = true;
  f.window.listeners.online();
  assert.equal(f.reloads(), 0);
  assert.equal(f.window[disable], true);
  assert.equal(f.probes(), 1);
});
