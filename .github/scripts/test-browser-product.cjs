const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { loadSiteDomain } = require("./site-domain.cjs");
const ROOT = path.resolve(__dirname, "../..");
const CANONICAL_ORIGIN = loadSiteDomain().canonicalOrigin;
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

function authorialDiscovery(address, { reading = false, referrer = "", storage = new Map() } = {}) {
  const node = (properties = {}) => Object.assign(element(), properties, {
    removeAttribute(key) { delete this.attrs[key]; },
    focus() { this.focused = true; },
  });
  const location = new URL(address);
  const index = "/artigos/";
  const article = index + "eventos/";
  const search = node({ value: "" });
  const topic = node({ value: "", options: ["", "ddd", "outbox"].map((value) => ({ value })) });
  const status = node({ textContent: "", dataset: { one: "{count} artigo", many: "{count} artigos" } });
  const clear = node();
  const results = node({ querySelector: (selector) => selector === '[role="status"]' ? status : clear });
  const cover = node({ dataset: { cover: "/assets/cover.webp" }, hasAttribute: () => false });
  const lateCover = node({ dataset: { cover: "/assets/other.webp" }, hasAttribute: () => true });
  const cards = [
    node({ dataset: { search: "Eventos de domínio csharp .NET", tags: "ddd" } }),
    node({ dataset: { search: "C++ e Outbox", tags: "outbox" } }),
  ];
  const chip = node({ dataset: { topic: "ddd" }, closest: () => cards[0] });
  const open = node({ pathname: article, dataset: { articleOpen: "title" }, closest: () => cards[0] });
  const back = node({ pathname: index, href: index });
  const empty = node();
  const document = {
    referrer,
    documentElement: { lang: "pt-BR" },
    querySelector: (selector) => ({
      "#article-search": search, "#article-tag": topic, ".authorial-controls": node(),
      ".authorial-no-results": empty, ".authorial-result-tools": results,
    })[selector],
    querySelectorAll: (selector) => ({
      ".authorial-thumbnail": reading ? [] : [cover, lateCover],
      ".authorial-list .authorial-card": reading ? [] : cards,
      ".authorial-list [data-topic]": [chip],
      "[data-article-open]": [open],
      "[data-authorial-back]": reading ? [back] : [],
    })[selector] ?? [],
  };
  const entries = [{ state: null, url: address }];
  let active = 0;
  const change = (state, url) => {
    location.href = new URL(url ?? location.href, location);
    entries[active] = { state, url: location.href };
  };
  const events = {};
  const window = {
    scrollY: 45, scrollTo({ top }) { this.restored = top; },
    addEventListener(name, handler) { events[name] = handler; },
  };
  const move = (offset) => {
    const entry = entries[active + offset];
    if (!entry) return;
    active += offset;
    change(entry.state, entry.url);
    events.popstate?.();
  };
  const history = {
    get state() { return entries[active].state; },
    replaceState(state, _, url) { change(state, url); },
    pushState(state, _, url) { entries.splice(++active); change(state, url); },
    back: () => { history.returned = true; move(-1); },
  };
  const sessionStorage = {
    setItem: (key, value) => storage.set(key, value),
    getItem: (key) => storage.get(key) ?? null,
    removeItem: (key) => storage.delete(key),
  };
  let pending;
  execute("authorial.js", { document, window, URL, location, history, sessionStorage,
    performance: { getEntriesByType: () => [{ type: "navigate" }] },
    requestAnimationFrame: (callback) => callback(),
    setTimeout: (callback) => { pending = callback; },
    clearTimeout: () => { pending = null; },
    Image: function Image() { return node({ remove() { this.removed = true; } }); },
  });
  return { search, topic, status, clear, chip, open, back, empty, cards, cover, lateCover,
    entries, events, window, history, location, storage, move, flush: () => pending?.() };
}

test("article discovery filters shared URLs, retains the journey, and treats covers as optional", () => {
  const origin = "https://example.test";
  const initial = origin + "/artigos/?q=C%23&tag=ddd";
  const view = authorialDiscovery(initial);
  const click = { button: 0, preventDefault() { this.prevented = true; } };
  assert.deepEqual(view.cards.map((card) => card.hidden), [false, true]);
  assert.equal(view.status.textContent, "1 artigo");
  assert.equal(view.chip.attrs["aria-current"], "true");
  assert.equal(view.cover.children[0].loading, "eager");
  const image = view.lateCover.children[0];
  assert.equal(image.loading, "lazy");
  image.events.error();
  assert.equal(image.removed, true);

  view.open.events.click({ ...click, ctrlKey: true });
  assert.equal(view.storage.size, 0);
  view.open.events.click(click);
  const article = authorialDiscovery(origin + view.open.pathname, { reading: true, referrer: initial, storage: view.storage });
  assert.equal(article.back.href, initial);
  article.back.events.click(click);
  assert.equal(article.history.returned, true);
  article.events.pageshow({ persisted: true });
  assert.equal(view.storage.size, 0);
  const direct = authorialDiscovery(origin + view.open.pathname, { reading: true, storage: view.storage });
  assert.equal(direct.back.href, "/artigos/");
  view.events.pageshow({ persisted: true });
  assert.equal(view.open.focused, true);
  assert.equal(view.window.restored, 45);

  view.search.value = "C# ";
  view.search.events.input();
  view.search.value = "C# m";
  view.search.events.input();
  view.search.value = "C# missing";
  view.search.events.input();
  view.flush();
  assert.equal(view.entries.length, 2);
  assert.equal(view.status.textContent, "0 artigos");
  assert.equal(view.empty.hidden, false);
  view.move(-1);
  assert.equal(view.location.href, initial);
  view.search.value = "C++";
  view.search.events.input();
  view.topic.value = "outbox";
  view.topic.events.change();
  assert.deepEqual(view.cards.map((card) => card.hidden), [true, false]);
  view.chip.events.click(click);
  assert.equal(view.topic.focused, true);
  assert.match(view.location.search, /q=C%2B%2B&tag=ddd/);
  view.clear.events.click();
  assert.equal(view.location.search, "");
  assert.equal(view.status.textContent, "2 artigos");
  assert.equal(view.search.focused, true);
  const invalid = authorialDiscovery(origin + "/artigos/?q=C%23&q=csharp&tag=invalid");
  assert.equal(invalid.location.search, "");
});

test("the 404 only localizes known first path segments", () => {
  const cases = [
    ["/en", "en", "Page not found", "Skip to content", "/en/", "Home", "/en/articles/", "Explore articles"],
    ["/en/deep/path", "en", "Page not found", "Skip to content", "/en/", "Home", "/en/articles/", "Explore articles"],
    ["/es", "es-419", "Página no encontrada", "Saltar al contenido", "/es/", "Inicio", "/es/articulos/", "Explorar artículos"],
    ["/es/articulos/ausente/", "es-419", "Página no encontrada", "Saltar al contenido", "/es/", "Inicio", "/es/articulos/", "Explorar artículos"],
  ];
  for (const [pathname, lang, title, skip, home, homeLabel, articles, articlesLabel] of cases) {
    const nodes = {
      ".hero-actions .primary": {},
      ".hero-actions .secondary": {},
      ".hero-copy": {},
      ".skip-link": {},
      ".brand": {},
      "#error-title": {},
    };
    const document = {
      documentElement: { lang: "pt-BR" },
      getElementById: (id) => nodes[`#${id}`],
      querySelector: (selector) => nodes[selector],
    };
    const location = { pathname, search: "?marker=query", hash: "#marker" };
    execute("not-found.js", { window: { location }, document });
    assert.equal(document.documentElement.lang, lang, pathname);
    assert.equal(document.title, title + " | Rodrigo de Oliveira");
    assert.equal(nodes["#error-title"].textContent, title);
    assert.match(nodes[".hero-copy"].textContent, /^(The address|Es posible)/);
    assert.equal(nodes[".skip-link"].textContent, skip);
    assert.equal(nodes[".brand"].href, home);
    assert.deepEqual(nodes[".hero-actions .primary"], { textContent: homeLabel, href: home });
    assert.deepEqual(nodes[".hero-actions .secondary"], { textContent: articlesLabel, href: articles });
  }

  for (const pathname of ["/", "/portugues/", "/english/", "/es-419/", "/EN/", "/%65n/", "/404.html"]) {
    const document = { documentElement: { lang: "pt-BR" }, title: "Página não encontrada" };
    execute("not-found.js", { window: { location: { pathname } }, document });
    assert.deepEqual(document, { documentElement: { lang: "pt-BR" }, title: "Página não encontrada" }, pathname);
  }
});
function siteNavigation({ withLanguageSwitcher }) {
  const created = [];
  const makeElement = (tagName = "div") => {
    const node = element();
    node.tagName = tagName.toUpperCase();
    node.appendChild = (child) => { node.children.push(child); return child; };
    node.getAttribute = (key) => node.attrs[key] ?? null;
    node.removeAttribute = (key) => { delete node.attrs[key]; };
    node.querySelectorAll = (selector) => selector === "a"
      ? node.children.filter((child) => child.tagName === "A") : [];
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
    body: { insertBefore() {} },
    documentElement: { lang: "pt-BR", classList: { add() {}, toggle() {} }, style: {} },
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
    querySelectorAll() { return []; },
    addEventListener() {},
  };
  const media = { matches: false, addEventListener() {} };
  const window = {
    matchMedia: () => media,
    navigator: {},
    location: { pathname: "/test/", search: "", hash: "", href: "https://example.test/test/" },
    clearTimeout() {},
    setTimeout() { return 1; },
    requestAnimationFrame() {},
    addEventListener() {},
  };
  execute("site.js", { document, window, URL });
  return { created, desktopNav, headerInner, languageSwitcher, footer };
}
test("mobile navigation initializes with and without a language switcher", () => {
  for (const withLanguageSwitcher of [true, false]) {
    const app = siteNavigation({ withLanguageSwitcher });
    const toggle = app.created.find((node) => node.className === "mobile-nav-toggle");
    const panel = app.created.find((node) => node.className === "mobile-nav-panel");
    assert.ok(toggle);
    assert.ok(panel);
    assert.equal(panel.children.length, 5);
    assert.equal(panel.children.at(-1).className, "installed-more-offline");
    assert.equal(app.footer.children.length, 2);
    assert.equal(app.footer.children[0].href, "/notificacoes/");
    assert.equal(app.footer.children[1].href, "/#install-help");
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
function installationCard({ navigator = { userAgent: "" }, standalone = false, session = new Map() } = {}) {
  const events = {}, mediaEvents = {};
  const document = { activeElement: null, getElementById(id) { return id === "home-screen-install" ? card : trigger; } };
  const node = () => ({ hidden: false, attrs: {}, events: {},
    addEventListener(name, callback) { this.events[name] = callback; },
    setAttribute(name, value) { this.attrs[name] = value; },
    getAttribute(name) { return this.attrs[name]; },
    removeAttribute(name) { delete this.attrs[name]; },
    focus() { document.activeElement = this; },
    blur() { document.activeElement = null; },
  });
  const trigger = node(), close = node(), native = node(), toggle = node(), help = node();
  const environment = node(), environmentFallback = node();
  toggle.dataset = { openLabel: "How to install", closeLabel: "Hide instructions" };
  toggle.attrs["aria-expanded"] = "false";
  environment.value = "auto";
  const keys = ["unknown", "ios-safari", "ios-other", "android-chrome", "android-other",
    "desktop-chromium", "mac-safari", "desktop-unsupported"];
  const guides = keys.map((key) => ({ dataset: { guide: key }, hidden: true }));
  const controls = { ".home-screen-install-dismiss": close, ".home-screen-install-native": native,
    ".home-screen-install-toggle": toggle, "#home-screen-install-help": help,
    "#install-environment": environment, ".home-screen-install-environment": environmentFallback };
  const card = { hidden: true, events: {},
    querySelector(selector) { return controls[selector]; },
    querySelectorAll() { return guides; },
    addEventListener(name, callback) { this.events[name] = callback; },
    contains(value) { return Object.values(controls).includes(value); },
  };
  help.hidden = true;
  const media = { matches: standalone, addEventListener(name, callback) { mediaEvents[name] = callback; } };
  const window = { navigator, matchMedia() { return media; },
    sessionStorage: { getItem(key) { return session.get(key); }, setItem(key, value) { session.set(key, value); } },
    addEventListener(name, callback) { events[name] = callback; } };
  execute("home-screen-install.js", { document, window });
  return { document, card, trigger, close, native, toggle, help, environment, environmentFallback,
    guides, events, media, mediaEvents, session };
}
test("installation card offers contextual guidance without moving focus and supports manual selection", () => {
  const app = installationCard({ navigator: { userAgent: "Mozilla/5.0 (iPhone) AppleWebKit/605.1 Safari/604.1" } });
  assert.equal(app.card.hidden, false);
  assert.equal(app.help.hidden, true);
  assert.equal(app.guides.find((guide) => !guide.hidden).dataset.guide, "ios-safari");
  assert.equal(app.document.activeElement, null);
  app.toggle.events.click();
  assert.equal(app.help.hidden, false);
  assert.equal(app.toggle.attrs["aria-expanded"], "true");
  app.close.events.click();
  assert.equal(app.card.hidden, true);
  app.trigger.events.click();
  assert.equal(app.card.hidden, false);
  assert.equal(app.help.hidden, true);
  assert.equal(app.document.activeElement, app.toggle);
  app.toggle.events.click();
  app.environment.value = "android-other";
  app.environment.events.change();
  assert.equal(app.guides.find((guide) => !guide.hidden).dataset.guide, "android-other");
  app.close.events.click();
  assert.equal(app.card.hidden, true);
  assert.equal(app.document.activeElement, app.trigger);
  const translated = installationCard({ navigator: { userAgent: "Mozilla/5.0 (iPhone) Safari/604.1" }, session: app.session });
  assert.equal(translated.card.hidden, true, "invitation stays closed after language navigation");
  const restored = installationCard({ navigator: { userAgent: "Mozilla/5.0 (iPhone) Safari/604.1" } });
  restored.events.pageshow({ persisted: true });
  assert.equal(restored.card.hidden, true, "BFCache does not restore the invitation");
  const unknown = installationCard();
  assert.equal(unknown.guides.find((guide) => !guide.hidden).dataset.guide, "unknown");
  unknown.trigger.events.click();
  unknown.toggle.events.click();
  assert.equal(unknown.environmentFallback.open, true);
  unknown.card.events.keydown({ key: "Escape", preventDefault() {} });
  assert.equal(unknown.card.hidden, true);
  assert.equal(unknown.document.activeElement, unknown.trigger);
});
test("native installation uses one visitor gesture and hides offers after installation", async () => {
  const app = installationCard({ navigator: { userAgent: "Mozilla/5.0 (Windows NT 10.0) Chrome/120 Safari/537" } });
  let prompted = 0, prevented = 0;
  const event = { preventDefault() { prevented++; }, prompt() { prompted++; return Promise.resolve(); },
    userChoice: Promise.resolve({ outcome: "dismissed" }) };
  app.events.beforeinstallprompt(event);
  assert.equal(prevented, 1);
  assert.equal(app.native.hidden, false);
  app.trigger.events.click();
  await app.native.events.click();
  assert.equal(prompted, 1);
  assert.equal(app.native.hidden, true);
  await app.native.events.click();
  assert.equal(prompted, 1);
  app.events.appinstalled();
  assert.equal(app.trigger.hidden, true);
  assert.equal(app.card.hidden, true);
  app.events.pageshow();
  const installed = installationCard({ standalone: true });
  assert.equal(installed.trigger.hidden, true);
  installed.trigger.events.click();
  assert.equal(installed.card.hidden, true);
  installed.events.beforeinstallprompt(event);
  assert.equal(installed.native.hidden, true);
  installed.media.matches = false;
  installed.mediaEvents.change();
  assert.equal(installed.trigger.hidden, false);
  const afterInstall = installationCard({ session: app.session });
  assert.equal(afterInstall.trigger.hidden, true);
});
test("failed native installation leaves manual guidance and restores focus", async () => {
  const app = installationCard();
  app.events.beforeinstallprompt({ preventDefault() {}, prompt() { return Promise.reject(Error("blocked")); },
    userChoice: Promise.resolve() });
  app.native.focus();
  await app.native.events.click();
  assert.equal(app.native.hidden, true);
  assert.equal(app.document.activeElement, app.toggle);
  assert.equal(app.native.attrs["aria-disabled"], undefined);
});
function resumeInstalledNavigation(pathname, language = "pt-BR") {
  const events = {}, documentEvents = {}, bodyChildren = [];
  const makeNode = (tagName) => {
    const classes = new Set();
    const node = { tagName: tagName.toUpperCase(), children: [], attrs: {}, dataset: {}, events: {},
      classList: { toggle(name, enabled) { if (enabled) classes.add(name); else classes.delete(name); },
        contains(name) { return classes.has(name); } },
      setAttribute(name, value) { this.attrs[name] = value; },
      getAttribute(name) { return this.attrs[name] ?? null; },
      removeAttribute(name) { delete this.attrs[name]; },
      appendChild(child) { this.children.push(child); return child; },
      addEventListener(name, handler) { this.events[name] = handler; },
      querySelectorAll(selector) { return selector === "a" ? this.children.filter((child) => child.tagName === "A") : []; },
      querySelector(selector) { return selector === "a" ? this.querySelectorAll("a")[0] ?? null : null; },
      focus() { document.activeElement = this; },
    };
    return node;
  };
  const document = { activeElement: null, documentElement: { lang: language, classList: { toggle() {} } },
    body: { appendChild(node) { bodyChildren.push(node); }, insertBefore(node) { bodyChildren.push(node); } },
    getElementById() { return null; }, createElement: makeNode,
    querySelector() { return null; }, querySelectorAll() { return []; },
    addEventListener(name, handler) { documentEvents[name] = handler; },
  };
  const media = { matches: true, addEventListener() {} };
  const window = { navigator: { standalone: true }, matchMedia() { return media; },
    location: { pathname, hash: "", search: "", href: "https://example.test" + pathname },
    addEventListener(name, handler) { events[name] = handler; } };
  execute("site.js", { document, window, URL });
  return { document, window, events, documentEvents, panel: bodyChildren[0], nav: bodyChildren[1] };
}
test("resume shell has five installed destinations and an accessible More panel", () => {
  for (const [route, language, offline] of [
    ["/curriculo/", "pt-BR", "/biblioteca-offline/"],
    ["/en/resume/", "en", "/en/offline-library/"],
    ["/es/curriculo/", "es-419", "/es/biblioteca-offline/"],
  ]) {
    const app = resumeInstalledNavigation(route, language);
    assert.equal(app.nav.children.length, 5);
    assert.equal(app.nav.children[3].href, route);
    assert.equal(app.nav.children[3].attrs["aria-current"], "page");
    assert.equal(app.panel.children[0].href, offline);
    assert.ok(!app.panel.children.some((link) => link.href === route));
    const more = app.nav.children[4];
    more.events.click();
    assert.equal(more.attrs["aria-expanded"], "true");
    assert.equal(app.panel.attrs["aria-hidden"], "false");
    assert.equal(app.document.activeElement, app.panel.children[0]);
    app.documentEvents.keydown({ key: "Escape", preventDefault() {} });
    assert.equal(more.attrs["aria-expanded"], "false");
    assert.equal(app.document.activeElement, more);
    more.events.click();
    more.events.click();
    assert.equal(app.panel.attrs["aria-hidden"], "true");
    app.events.pageshow();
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
      if (["pageshow", "online", "offline"].includes(name)) return;
      assert.equal(name, "load"); listener = handler; options = config;
    } };
    const document = { documentElement: { lang: "pt-BR" },
      createElement(tag) {
        const node = { setAttribute() {} };
        if (tag === "img") Object.defineProperty(node, "src", { set() { setImmediate(() => node.onload?.()); } });
        return node;
      },
      querySelector() { return null; },
      addEventListener(name) {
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

test("assisted update announces a waiting worker and reloads only after visitor action", async () => {
  for (const [lang, expected, tabs, integrity] of [
    ["pt-BR", "Uma nova versão está disponível.", "Feche as outras abas do portfólio e tente novamente.", "Não foi possível verificar esta atualização. A versão atual continua disponível; tente novamente com conexão."],
    ["en", "A new version is available.", "Close other portfolio tabs, then try again.", "This update could not be verified. The current version remains available; try again while online."],
    ["es-419", "Hay una nueva versión disponible.", "Cierra las otras pestañas del portafolio y vuelve a intentarlo.", "No se pudo verificar esta actualización. La versión actual sigue disponible; inténtalo con conexión."]
  ]) {
    const windowEvents = {}, workerEvents = {}, registrationEvents = {}, created = [];
    let reloads = 0, badgeClears = 0, policy, probeOutcome = true;
    const probes = [];
    const makeNode = (tag) => ({
      tag, children: [], events: {}, attrs: {},
      setAttribute(key, value) { this.attrs[key] = value; },
      addEventListener(name, handler) { this.events[name] = handler; },
      append(...items) { this.children.push(...items); },
      appendChild(item) { this.children.push(item); },
      querySelector(selector) { return this.children.find(item => item.tag === selector); },
      remove() { this.removed = true; }
    });
    const body = makeNode("body");
    const document = {
      documentElement: { lang }, body, visibilityState: "visible",
      createElement(tag) {
        const node = makeNode(tag);
        if (tag === "img") Object.defineProperty(node, "src", { set(value) {
          probes.push(value);
          const outcome = probeOutcome;
          setImmediate(() => outcome ? node.onload?.() : node.onerror?.());
        } });
        created.push(node);
        return node;
      },
      querySelector() { return null; },
      addEventListener(name, handler) {
        assert.equal(name, "visibilitychange");
        const previous = this.visibilityHandler;
        this.visibilityHandler = previous ? (...args) => { previous(...args); handler(...args); } : handler;
      }
    };
    const waiting = { messages: [], postMessage(message) { this.messages.push(message); } };
    const registration = {
      waiting, addEventListener(name, handler) { registrationEvents[name] = handler; }
    };
    const navigator = {
      async clearAppBadge() { badgeClears += 1; },
      serviceWorker: {
        controller: {}, addEventListener(name, handler) { workerEvents[name] = handler; },
        register(url) { assert.equal(url, "/sw.js"); return Promise.resolve(registration); }
      }
    };
    const window = {
      isSecureContext: true,
      trustedTypes: { createPolicy(name, rules) { assert.equal(name, "pwa-worker"); policy = rules; return rules; } },
      location: { reload() { reloads += 1; } },
      addEventListener(name, handler) {
        const previous = windowEvents[name];
        windowEvents[name] = previous ? (...args) => { previous(...args); handler(...args); } : handler;
      }
    };
    execute("pwa-register.js", {
      window, navigator, document, Promise, setTimeout, clearTimeout
    });
    assert.throws(() => policy.createScriptURL("/other.js"), /Unsupported worker URL/);
    windowEvents.load();
    await new Promise(resolve => setImmediate(resolve));
    const notice = body.children[0];
    assert.equal(notice.children[0].textContent, expected);
    assert.equal(notice.attrs.role, "status");
    assert.equal(reloads, 0);
    workerEvents.message({ data: { type: "PWA_ACTIVATION_DEFERRED", reason: "tabs" } });
    assert.equal(notice.children[0].textContent, tabs);
    workerEvents.message({ data: { type: "PWA_ACTIVATION_DEFERRED", reason: "integrity" } });
    assert.equal(notice.children[0].textContent, integrity);
    notice.children[1].events.click();
    assert.equal(waiting.messages[0].type, "PWA_ACTIVATE");
    workerEvents.controllerchange();
    workerEvents.controllerchange();
    assert.equal(reloads, 1);
    assert.equal(notice.removed, true);
    windowEvents.pageshow({ persisted: false });
    document.visibilityHandler();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(badgeClears, 2);
    assert.ok(probes.length >= 2);
    assert.ok(probes.every((value) => value.startsWith("/favicon.svg?pwa-network-check=")));
    assert.equal(created.find((node) => node.className === "pwa-connection").textContent, "");
    assert.equal(created.find((node) => node.className === "pwa-connection").hidden, true);
    const connection = created.find((node) => node.className === "pwa-connection");
    probeOutcome = false;
    windowEvents.offline();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(connection.hidden, false);
    assert.ok(connection.textContent.length > 20);
    probeOutcome = true;
    windowEvents.online();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(connection.hidden, false, "reconnection remains briefly visible");
    assert.equal(connection.textContent, lang === "en" ? "Connected" : "Conectado");
    probeOutcome = false;
    windowEvents.offline();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(connection.hidden, false);
    const installingEvents = {};
    registration.installing = { state: "redundant", addEventListener(name, handler) {
      installingEvents[name] = handler;
    } };
    registration.waiting = null;
    registrationEvents.updatefound();
    installingEvents.statechange();
    const failure = body.children.at(-1);
    assert.ok(failure.children[0].textContent.includes(lang === "en" ? "failed" : lang === "es-419" ? "Falló" : "falhou"));
    registration.waiting = waiting;
    registration.installing.state = "installed";
    registrationEvents.updatefound();
    installingEvents.statechange();
    assert.equal(failure.removed, true);
    const recovered = body.children.at(-1);
    assert.equal(recovered.children[0].textContent, expected);
    registration.installing.state = "redundant";
    registrationEvents.updatefound();
    installingEvents.statechange();
    assert.equal(recovered.removed, undefined, "a later failed install preserves a valid waiting update");
    assert.equal(recovered.children[1].removed, undefined);
    recovered.children[2].events.click();
    assert.equal(recovered.removed, true);
  }
});

test("offline reading saves, lists and removes only a local case study", async () => {
  const pathname = "/case-studies/adr-guard/";
  const asset = "/assets/brand/android-icon-192x192.png";
  const responses = new Map();
  let index = null, root;
  const makeNode = (tag) => ({
    tag, children: [], events: {}, attrs: {},
    setAttribute(key, value) { this.attrs[key] = value; },
    addEventListener(key, handler) { this.events[key] = handler; },
    append(...nodes) { this.children.push(...nodes); },
    appendChild(node) { this.children.push(node); },
    replaceChildren(...nodes) { this.children = nodes; },
    before(node) { root = node; }
  });
  const footer = makeNode("footer");
  const hero = makeNode("div");
  const document = {
    documentElement: { lang: "pt-BR" }, body: makeNode("body"), title: "Local study",
    createElement: makeNode,
    querySelector(selector) {
      if (selector === "footer") return footer;
      if (selector === ".case-study-hero .container") return hero;
      if (selector === "main h1") return { textContent: "Local study" };
      return null;
    },
    querySelectorAll(selector) { return selector === "main img[src]" ? [{ src: CANONICAL_ORIGIN + asset }] : []; }
  };
  const cache = {
    async keys() { return [...responses.keys()]; },
    async match(path) { return responses.has(path) ? new Response("<h1>Local study</h1>", {
      headers: { "content-type": path.includes("/case-studies/") ? "text/html" : "image/png",
        "x-pwa-saved-assets": path.includes("/case-studies/") ? JSON.stringify([asset]) : "[]" }
    }) : undefined; },
    async delete(path) { return responses.delete(path); }
  };
  const navigator = { serviceWorker: { controller: { postMessage(message, ports) {
    assert.equal(message.path, pathname);
    assert.deepEqual(Array.from(message.assets), [asset]);
    responses.set(pathname, true);
    responses.set(asset, true);
    setImmediate(() => ports[0].postMessage({ type: "PWA_SAVE_RESULT", ok: true, bytes: 120 }));
  } } } };
  class MessageChannel {
    constructor() {
      this.port1 = { onmessage: null, close() {} };
      this.port2 = { postMessage: (data) => this.port1.onmessage({ data }) };
    }
  }
  const context = {
    document, navigator, MessageChannel, location: { pathname, origin: CANONICAL_ORIGIN },
    window: { isSecureContext: true, caches: {} },
    caches: { open: async (name) => { assert.equal(name, "rodrigo-portfolio-pwa-saved-v1"); return cache; } },
    localStorage: { getItem() { return index; }, setItem(key, value) { assert.equal(key, "pwa-saved-pages-v1"); index = value; } },
    setTimeout, clearTimeout, URL, Response
  };
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  const details = root.children[0];
  const save = hero.children[0];
  const list = details.children[2];
  const status = hero.children[1];
  assert.equal(details.children[0].textContent, "Salvos para leitura offline");
  assert.equal(save.hidden, false);
  await save.events.click();
  assert.equal(save.hidden, true);
  assert.equal(status.textContent, "Disponível para leitura offline.");
  assert.equal(list.children[0].children[0].textContent, "Local study");
  assert.equal(JSON.parse(index)[0].path, pathname);
  await list.children[0].children[1].events.click();
  assert.equal(responses.has(pathname), false);
  assert.equal(responses.has(asset), false);
  assert.deepEqual(JSON.parse(index), []);
  assert.equal(save.hidden, false);

  const orphan = "/case-studies/reliable-webhooks/";
  responses.set(orphan, true);
  responses.set(asset, true);
  context.location.pathname = "/";
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  const orphanList = root.children[0].children[2];
  assert.equal(orphanList.children[0].children[0].href, orphan);
  await orphanList.children[0].children[1].events.click();
  assert.equal(responses.has(orphan), false);

  // A blocked localStorage write must not hide a complete saved page.
  responses.set(orphan, true);
  responses.set(asset, true);
  context.localStorage.setItem = () => { throw new Error("storage unavailable"); };
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(root.hidden, false);
  assert.equal(root.children[0].children[2].children[0].children[0].href, orphan);
});
