const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const ROOT = path.resolve(__dirname, "../..");
function execute(file, context) {
  const filename = path.join(ROOT, "assets/js", file);
  vm.runInNewContext(fs.readFileSync(filename, "utf8"), context, { filename });
}
function element() {
  return {
    dataset: {}, attrs: {}, children: [], events: {},
    setAttribute(key, value) { this.attrs[key] = value; },
    append(...children) { this.children.push(...children); },
    after(child) { this.next = child; },
    addEventListener(event, handler) { this.events[event] = handler; },
    classList: { add() {} },
  };
}
function siteNavigation({ withLanguageSwitcher }) {
  const created = [];
  const makeElement = (tagName = "div") => {
    const node = element();
    node.tagName = tagName.toUpperCase();
    node.appendChild = (child) => { node.children.push(child); return child; };
    node.getAttribute = (key) => node.attrs[key] ?? null;
    node.querySelector = (selector) => selector === "a"
      ? node.children.find((child) => child.tagName === "A") ?? null
      : null;
    node.classList = {
      add() {}, toggle() {}, contains(name) { return node.className?.split(" ").includes(name) ?? false; },
    };
    node.contains = (target) => target === node || node.children.includes(target);
    node.focus = () => {};
    node.cloneNode = () => {
      const clone = makeElement(tagName);
      clone.className = node.className;
      clone.textContent = node.textContent;
      clone.attrs = { ...node.attrs };
      clone.href = node.href;
      clone.hreflang = node.hreflang;
      return clone;
    };
    return node;
  };
  const links = ["Notificações", "Contato"].map((label) => {
    const link = makeElement("a");
    link.textContent = label;
    link.cloneNode = () => {
      const clone = makeElement("a");
      clone.textContent = label;
      return clone;
    };
    return link;
  });
  const siteHeader = makeElement("header");
  const headerInner = makeElement("div");
  const brand = makeElement("a");
  const desktopNav = makeElement("nav");
  desktopNav.attrs["aria-label"] = "Navegação principal";
  desktopNav.children.push(...links);
  desktopNav.querySelectorAll = (selector) => selector === "a"
    ? desktopNav.children.filter((child) => child.tagName === "A")
    : [];
  desktopNav.querySelector = (selector) => selector === 'a[href="/notificacoes/"]'
    ? desktopNav.children.find((child) => child.href === "/notificacoes/") ?? null
    : null;
  const footer = makeElement("footer");
  footer.querySelector = (selector) => selector === 'a[href="/notificacoes/"]'
    ? footer.children.find((child) => child.href === "/notificacoes/") ?? null
    : null;
  const languageSwitcher = withLanguageSwitcher ? makeElement("div") : null;
  headerInner.children.push(brand, desktopNav);
  if (languageSwitcher) headerInner.children.push(languageSwitcher);
  Object.defineProperty(headerInner, "firstChild", { get: () => headerInner.children[0] ?? null });
  headerInner.insertBefore = (child, reference) => {
    const index = reference ? headerInner.children.indexOf(reference) : -1;
    if (index < 0) headerInner.children.push(child);
    else headerInner.children.splice(index, 0, child);
    return child;
  };
  siteHeader.contains = (target) => headerInner.children.includes(target);
  const document = {
    activeElement: null,
    documentElement: { lang: "pt-BR", classList: { add() {} } },
    getElementById() { return null; },
    createElement(tagName) { const node = makeElement(tagName); created.push(node); return node; },
    createElementNS(namespaceURI, tagName) {
      const node = makeElement(tagName);
      node.namespaceURI = namespaceURI;
      created.push(node);
      return node;
    },
    querySelector(selector) {
      return {
        ".site-header": siteHeader,
        ".header-inner": headerInner,
        ".nav": desktopNav,
        ".language-switcher": languageSwitcher,
        ".site-footer .footer-inner": footer,
      }[selector] ?? null;
    },
    addEventListener() {},
  };
  const media = { matches: false, addEventListener() {} };
  const window = {
    matchMedia: () => media,
    clearTimeout() {},
    setTimeout() { return 1; },
    requestAnimationFrame() {},
    addEventListener() {},
  };
  execute("site.js", { document, window });
  return { created, desktopNav, headerInner, languageSwitcher, footer };
}
test("mobile navigation initializes with and without a language switcher", () => {
  for (const withLanguageSwitcher of [true, false]) {
    const app = siteNavigation({ withLanguageSwitcher });
    const toggle = app.created.find((node) => node.className === "mobile-nav-toggle");
    const panel = app.created.find((node) => node.className === "mobile-nav-panel");
    assert.ok(toggle);
    assert.ok(panel);
    assert.equal(panel.children.length, 3);
    assert.equal(panel.children.at(-1).className, "nav-notifications");
    assert.equal(app.footer.children.length, 1);
    assert.equal(app.footer.children[0].href, "/notificacoes/");
    const notificationLink = app.desktopNav.children.at(-1);
    const icon = notificationLink.children[0];
    assert.equal(icon.namespaceURI, "http://www.w3.org/2000/svg");
    assert.equal(icon.children[0].namespaceURI, "http://www.w3.org/2000/svg");
    if (withLanguageSwitcher) {
      assert.equal(app.headerInner.children.indexOf(panel) + 1,
        app.headerInner.children.indexOf(app.languageSwitcher));
    } else {
      assert.equal(app.headerInner.children.at(-1), panel);
    }
  }
});
function contrast({ lang = "en", stored = null, matches = false, placement = "language", blocked = false, noMedia = false } = {}) {
  const root = { lang, dataset: {} };
  const header = element(), language = element(), offline = element(), footer = element(), body = element();
  header.matches = () => placement === "header";
  header.querySelector = (selector) => selector.includes("language") && placement === "language" ? language : null;
  const events = {}, mediaEvents = {};
  let value = stored;
  const storage = {
    getItem() { if (blocked) throw Error("storage unavailable"); return value; },
    setItem(key, next) { if (blocked) throw Error("storage unavailable"); value = next; },
  };
  const media = { matches, addEventListener(event, handler) { mediaEvents[event] = handler; } };
  const document = {
    documentElement: root, body,
    createElement: element, createElementNS: element,
    querySelector(selector) {
      if (selector.includes("site-header")) return ["language", "header"].includes(placement) ? header : null;
      if (selector.includes("pwa-offline")) return placement === "offline" ? offline : null;
      return placement === "footer" ? footer : null;
    },
  };
  const window = { addEventListener(event, handler) { events[event] = handler; } };
  if (!noMedia) window.matchMedia = () => media;
  execute("contrast.js", { document, window, localStorage: storage });
  const toggle = language.next || header.children[0] || offline.children[0] || footer.children[0] || body.children[0];
  assert.ok(toggle);
  return { root, toggle, events, media, mediaEvents, storage, value: () => value };
}
test("contrast follows OS until explicit preference and synchronizes across pages", () => {
  const app = contrast({ matches: true });
  assert.equal(app.root.dataset.contrast, "system");
  assert.equal(app.toggle.attrs["aria-checked"], "true");
  assert.equal(app.toggle.attrs["aria-label"], "High contrast");
  app.toggle.events.click();
  assert.equal(app.root.dataset.contrast, "normal");
  assert.equal(app.value(), "normal");
  app.mediaEvents.change();
  assert.equal(app.toggle.attrs["aria-checked"], "false");
  app.toggle.events.click();
  assert.equal(app.value(), "high");
  app.storage.setItem("portfolio-contrast", "normal");
  app.events.storage({ key: "other", storageArea: app.storage });
  assert.equal(app.root.dataset.contrast, "high");
  app.events.storage({ key: "portfolio-contrast", storageArea: {} });
  assert.equal(app.root.dataset.contrast, "high");
  app.events.storage({ key: "portfolio-contrast", storageArea: app.storage });
  assert.equal(app.root.dataset.contrast, "normal");
  app.storage.setItem("portfolio-contrast", "unexpected");
  app.events.pageshow({ persisted: false });
  assert.equal(app.root.dataset.contrast, "normal");
  app.events.pageshow({ persisted: true });
  assert.equal(app.root.dataset.contrast, "system");
});
test("contrast works without storage or media and in all layouts", () => {
  for (const placement of ["header", "offline", "footer", "body"]) {
    const app = contrast({ lang: placement === "header" ? "es" : "pt-BR", placement, blocked: true, noMedia: true });
    assert.equal(app.toggle.attrs["aria-label"], "Alto contraste");
    assert.equal(app.toggle.attrs["aria-checked"], "false");
    app.toggle.events.click();
    assert.equal(app.root.dataset.contrast, "high");
    app.events.storage({ key: null, storageArea: app.storage });
    app.events.pageshow({ persisted: true });
    assert.equal(app.root.dataset.contrast, "high");
  }
});
test("service worker registration is optional, secure and failure tolerant", async () => {
  for (const mode of ["unsupported", "insecure", "success", "rejection"]) {
    let listener, options, calls = 0;
    const window = { isSecureContext: mode !== "insecure", addEventListener(name, handler, config) {
      if (name === "pageshow") return;
      assert.equal(name, "load"); listener = handler; options = config;
    } };
    const document = { documentElement: { lang: "pt-BR" }, addEventListener(name) {
      assert.equal(name, "visibilitychange");
    } };
    const navigator = mode === "unsupported" ? {} : { serviceWorker: { addEventListener() {}, register(url, config) {
      calls++; assert.equal(url, "/sw.js"); assert.equal(config.scope, "/");
      assert.equal(config.updateViaCache, "none");
      return mode === "rejection" ? Promise.reject(Error("unsupported")) : Promise.resolve({ addEventListener() {} });
    } } };
    execute("pwa-register.js", { window, navigator, document });
    if (mode === "unsupported" || mode === "insecure") { assert.equal(listener, undefined); continue; }
    assert.equal(options.once, true);
    listener();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(calls, 1);
  }
});
