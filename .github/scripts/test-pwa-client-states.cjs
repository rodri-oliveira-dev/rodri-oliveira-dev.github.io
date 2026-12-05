const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const scripts = path.resolve(__dirname, "../../assets/js");
const run = (name, context) => vm.runInNewContext(
  fs.readFileSync(path.join(scripts, name), "utf8"), context,
  { filename: path.join(scripts, name) });
const tick = () => new Promise((resolve) => setImmediate(resolve));

test("offline fallback lists only routes confirmed by the active worker in each language", async () => {
  for (const [lang, expected] of [
    ["pt-BR", "/biblioteca-offline/"],
    ["en", "/en/offline-library/"],
    ["es-419", "/es/biblioteca-offline/"]
  ]) {
    const rows = [];
    const listeners = {};
    let reply = { type: "PWA_AVAILABILITY_RESULT", available: [expected, "/unknown/"] };
    const list = { replaceChildren() { rows.length = 0; }, appendChild(row) { rows.push(row); } };
    const status = { textContent: "" };
    const retry = { addEventListener(name, callback) { listeners.retry = callback; assert.equal(name, "click"); } };
    const worker = { postMessage(message, ports) {
      assert.equal(message.type, "PWA_AVAILABILITY");
      assert.equal(message.paths.length, 4);
      ports[0].onmessage({ data: reply });
    } };
    const serviceWorker = { controller: worker, addEventListener(name, callback) {
      assert.equal(name, "controllerchange"); listeners.controller = callback;
    } };
    const context = {
      document: { documentElement: { lang }, querySelector(selector) {
        return { "[data-pwa-institutional]": list, "[data-pwa-retry]": retry,
          "[data-pwa-availability-status]": status }[selector] ?? null;
      }, createElement(tag) {
        return { tag, children: [], append(...nodes) { this.children.push(...nodes); } };
      } },
      navigator: { serviceWorker }, window: { addEventListener(name, callback) {
        assert.equal(name, "pageshow"); listeners.pageshow = callback;
      } },
      location: { reload() { listeners.reloaded = true; } },
      MessageChannel: class {
        constructor() { this.port1 = { onmessage: null, close() {} }; this.port2 = this.port1; }
      },
      setTimeout() { return 1; }, clearTimeout() {}
    };
    run("offline-availability.js", context);
    await tick();
    assert.equal(rows.length, 1);
    assert.equal(rows[0].children[0].href, expected);
    assert.equal(status.textContent, "");
    listeners.retry();
    assert.equal(listeners.reloaded, true);

    reply = { type: "unexpected", available: [expected] };
    listeners.pageshow();
    await tick();
    assert.equal(rows.length, 0);
    assert.ok(status.textContent.length > 0);

    serviceWorker.controller = null;
    listeners.controller();
    await tick();
    assert.equal(rows.length, 0);
  }
});

test("offline fallback stays empty when the worker does not reply before the deadline", async () => {
  let deadline;
  const list = { rows: [], replaceChildren() { this.rows = []; }, appendChild(row) { this.rows.push(row); } };
  const status = { textContent: "" };
  run("offline-availability.js", {
    document: { documentElement: { lang: "en" }, querySelector(selector) {
      return selector === "[data-pwa-institutional]" ? list
        : selector === "[data-pwa-availability-status]" ? status : null;
    } },
    navigator: { serviceWorker: { controller: { postMessage() {} }, addEventListener() {} } },
    window: { addEventListener() {} },
    MessageChannel: class { constructor() { this.port1 = { close() {} }; this.port2 = {}; } },
    setTimeout(callback, ms) { assert.equal(ms, 3000); deadline = callback; return 1; }, clearTimeout() {}
  });
  deadline();
  await tick();
  assert.equal(list.rows.length, 0);
  assert.match(status.textContent, /No prepared pages/);
});

test("a stale worker reply cannot erase a newer availability result", async () => {
  const pending = [];
  const listeners = {};
  const list = { rows: [], replaceChildren() { this.rows = []; }, appendChild(row) { this.rows.push(row); } };
  const status = { textContent: "" };
  run("offline-availability.js", {
    document: { documentElement: { lang: "en" }, querySelector(selector) {
      return selector === "[data-pwa-institutional]" ? list
        : selector === "[data-pwa-availability-status]" ? status : null;
    }, createElement() { return { children: [], append(...children) { this.children.push(...children); } }; } },
    navigator: { serviceWorker: { controller: { postMessage(_message, ports) { pending.push(ports[0]); } },
      addEventListener() {} } },
    window: { addEventListener(name, callback) { listeners[name] = callback; } },
    MessageChannel: class { constructor() { this.port1 = { close() {} }; this.port2 = this.port1; } },
    setTimeout() { return 1; }, clearTimeout() {}
  });
  assert.match(status.textContent, /Checking pages/);
  assert.equal(list.rows.length, 0);
  listeners.pageshow();
  pending[1].onmessage({ data: { type: "PWA_AVAILABILITY_RESULT", available: ["/en/offline-library/"] } });
  await tick();
  assert.equal(list.rows[0].children[0].href, "/en/offline-library/");
  pending[0].onmessage({ data: { type: "PWA_AVAILABILITY_RESULT", available: [] } });
  await tick();
  assert.equal(list.rows[0].children[0].href, "/en/offline-library/");
});

test("startup animation runs only on a new standalone home navigation", () => {
  const scenario = ({ pathname = "/en/", mode = true, reduce = false,
    navigation = "navigate", referrer = "", symbol = true, mobile = false } = {}) => {
    const classes = new Set();
    const mobileClasses = new Set();
    let animationEnd;
    let deadline;
    const mark = (set, visible) => ({ classList: {
      add(name) { set.add(name); }, remove(name) { set.delete(name); }
    }, getClientRects() { return visible ? [{}] : []; }, addEventListener(name, callback, options) {
      assert.equal(name, "animationend"); assert.equal(options.once, true); animationEnd = callback;
    } });
    const brandMark = symbol ? mark(classes, !mobile) : null;
    const mobileMark = mobile ? mark(mobileClasses, true) : null;
    const matchMedia = (query) => ({ matches: query.includes("display-mode") ? mode : reduce });
    run("pwa-startup.js", {
      document: { referrer, querySelector(selector) {
        return selector === ".brand-symbol-image" ? brandMark : mobileMark;
      } },
      window: { matchMedia }, matchMedia, navigator: { standalone: false },
      location: { pathname, origin: "https://rodrioliveira.com" },
      performance: { getEntriesByType() { return [{ type: navigation }]; } },
      URL, setTimeout(callback, ms) { assert.equal(ms, 700); deadline = callback; }
    });
    return { classes, mobileClasses, animationEnd, deadline };
  };
  const launch = scenario();
  assert.ok(launch.classes.has("pwa-startup-mark"));
  launch.animationEnd();
  assert.equal(launch.classes.size, 0);
  launch.deadline();
  assert.equal(launch.classes.size, 0);
  const mobileLaunch = scenario({ mobile: true });
  assert.ok(mobileLaunch.mobileClasses.has("pwa-startup-mark"));
  assert.equal(mobileLaunch.classes.size, 0);
  mobileLaunch.animationEnd();
  assert.equal(mobileLaunch.mobileClasses.size, 0);
  for (const options of [
    { pathname: "/case-studies/adr-guard/" }, { mode: false }, { reduce: true },
    { navigation: "reload" }, { referrer: "https://rodrioliveira.com/en/" },
    { referrer: "invalid-url" }, { symbol: false }
  ]) assert.equal(scenario(options).classes.size, 0);
});
