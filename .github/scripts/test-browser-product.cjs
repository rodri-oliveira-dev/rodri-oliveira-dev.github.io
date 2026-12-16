const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");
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

function authorialDiscovery(address, { reading = false, referrer = "", storage = new Map(), progress } = {}) {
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
  const next = node({ pathname: index + "outra-leitura/" });
  const readingState = node();
  const resumeReading = node({ pathname: article, hidden: true });
  if (progress) {
    Object.assign(cards[0].dataset, { readingRevision: "rev", readingSections: "1" });
    cards[0].querySelector = (selector) => ({
      "[data-reading-state]": readingState, '[data-article-open="continue"]': resumeReading,
      '[data-article-open="title"]': open,
    })[selector];
  }
  cards[1].querySelector = () => null;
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
      "[data-authorial-next]": reading ? [next] : [],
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
    addEventListener(name, handler) {
      const previous = events[name];
      events[name] = (...args) => { previous?.(...args); return handler(...args); };
    },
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
    go: (offset) => { history.returnOffset = offset; move(offset); },
  };
  const sessionStorage = {
    setItem: (key, value) => storage.set(key, value),
    getItem: (key) => storage.get(key) ?? null,
    removeItem: (key) => storage.delete(key),
  };
  let pending;
  execute("authorial.js", { document, window, URL, location, history, sessionStorage,
    localStorage: { getItem: (key) => progress?.get(key) },
    performance: { getEntriesByType: () => [{ type: "navigate" }] },
    requestAnimationFrame: (callback) => callback(),
    setTimeout: (callback) => { pending = callback; },
    clearTimeout: () => { pending = null; },
    Image: function Image() { return node({ remove() { this.removed = true; } }); },
  });
  return { search, topic, status, clear, chip, open, back, next, empty, cards, cover, lateCover, readingState, resumeReading,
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
  article.history.pushState(null, "", "#section-one");
  article.events.hashchange();
  article.history.pushState(null, "", "#section-two");
  article.events.hashchange();
  assert.equal(article.history.state.authorialSectionSteps, 2);
  article.move(-1);
  article.events.hashchange();
  article.back.events.click(click);
  assert.equal(article.history.returnOffset, -2);
  assert.equal(view.storage.size, 0);
  const direct = authorialDiscovery(origin + view.open.pathname, { reading: true, storage: view.storage });
  assert.equal(direct.back.href, "/artigos/");
  article.next.events.click(click);
  const recommendation = authorialDiscovery(origin + article.next.pathname, {
    reading: true, referrer: origin + view.open.pathname, storage: view.storage,
  });
  assert.equal(recommendation.back.href, initial);
  recommendation.back.events.click(click);
  assert.equal(recommendation.history.returned, undefined, "Open the filtered index directly after a recommendation");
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

test("article index updates localized reading state across tabs without adding personal data to search", () => {
  const records = new Map();
  const view = authorialDiscovery("https://example.test/artigos/", { progress: records });
  const key = "authorial-reading-v1:pt-BR:/artigos/eventos/:rev";
  assert.equal(view.readingState.hidden, true);
  records.set(key, '{"percent":50,"section":1,"offset":0.2}');
  view.events.storage({ key });
  assert.match(view.readingState.textContent, /Em leitura.*50%/);
  assert.equal(view.resumeReading.hidden, false);
  view.search.value = "Em leitura";
  view.search.events.input();
  assert.equal(view.cards[0].hidden, true);
  records.set(key, '{"percent":100}');
  view.events.storage({ key: null });
  assert.equal(view.readingState.textContent, "Leitura concluída");
  assert.equal(view.resumeReading.hidden, true);
});

function readingTools({ canShare = true, clipboard = true, storage, hash = "", navigation = "navigate", revision = "rev" } = {}) {
  const node = (properties = {}) => Object.assign(element(), {
    removeAttribute(key) { delete this.attrs[key]; },
    focus() { document.activeElement = this; },
  }, properties);
  const selectors = (properties) => (selector) => properties[selector] ?? null;
  const body = node();
  const classes = new Set();
  const root = { lang: "en", classList: {
    contains: (value) => classes.has(value), add: (value) => classes.add(value), remove: (value) => classes.delete(value),
  } };
  const document = { body, activeElement: body, documentElement: root, title: "Article" };
  const url = node({ value: CANONICAL_ORIGIN + "/en/articles/reading/", select() { this.selected = true; } });
  const copy = node();
  const share = node({ hidden: true });
  const status = node({ dataset: { copied: "Copied", copyHelp: "Copy manually" } });
  const actions = node({ hidden: true, querySelector: selectors({
    "[data-share]": share, "[data-copy]": copy, "[data-share-url]": url, "[data-share-status]": status,
  }) });
  const contents = node({ open: false, contains: (focus) => focus === sectionLink });
  const media = node({ matches: false });
  const progress = node({ hidden: true });
  const sectionLink = node({ hash: "#section-example" });
  const resume = node({ textContent: "Continue reading" });
  const clear = node();
  const progressStatus = node({ dataset: { cleared: "Cleared", failed: "Unavailable" } });
  const controls = node({ querySelector: selectors({ "[data-resume]": resume, "[data-clear-progress]": clear }),
    contains: (item) => item === resume || item === clear });
  let boxTop = 140, boxHeight = 1200;
  const section = node({ id: "section-example", hasAttribute: () => true,
    getBoundingClientRect: () => ({ top: boxTop + 200, bottom: boxTop + 240, height: 40 }) });
  const article = node({
    dataset: storage ? { readingRevision: revision } : {},
    children: [section],
    querySelectorAll: () => [section],
    getBoundingClientRect: () => ({ top: boxTop, height: boxHeight, bottom: boxTop + boxHeight }),
  });
  const bottomNav = { getBoundingClientRect: () => ({ top: 560, height: 40 }) };
  const header = { getBoundingClientRect: () => ({ bottom: 60 }) };
  const close = node();
  const stage = node({
    tabIndex: -1, scrollWidth: 660, clientWidth: 300, scrollHeight: 380, clientHeight: 400,
    replaceChildren(...nodes) { this.children = nodes; },
    scrollTo(x, y) { this.scroll = [x, y]; },
  });
  const diagram = node({
    open: false,
    showModal() { this.open = true; close.focus(); },
    close() { this.open = false; document.activeElement = body; },
    contains: (item) => item === close || item === stage,
    querySelector: selectors({ ".authorial-figure-stage": stage, "[data-close-figure]": close }),
  });
  const label = node({ hidden: true });
  const image = node({ cloneNode: () => node({ src: "/assets/diagram.webp" }) });
  const figure = node({ querySelector: selectors({ "[data-figure-label]": label, img: image }) });
  const reading = node({
    querySelector: selectors({
      ".authorial-toc": contents, ".authorial-progress": progress, ".authorial-body": article,
      ".authorial-figure-dialog": diagram,
      "[data-reading-controls]": controls, "[data-progress-status]": progressStatus,
    }),
    querySelectorAll: (selector) => selector === "[data-authorial-toc] a" ? [sectionLink] : [figure],
  });
  document.querySelector = selectors({ ".authorial-reading": reading, ".site-header": header, ".installed-nav": bottomNav });
  document.querySelectorAll = (selector) => selector === ".authorial-actions-start, .authorial-actions-end" ? [actions] : [];
  const window = node({ scrollY: 1000, innerHeight: 600, matchMedia: () => media,
    scrollBy({ top }) { this.target = top; }, visualViewport: node({ offsetTop: 0, height: 600 }),
    addEventListener(event, handler) {
      const previous = this.events[event];
      this.events[event] = (...args) => { previous?.(...args); return handler(...args); };
    },
  });
  const documentEvents = {};
  document.addEventListener = (name, handler) => { documentEvents[name] = handler; };
  const frames = [];
  let measure;
  const navigator = {
    canShare: () => canShare,
    async share(data) {
      this.shared = data;
      throw new Error("Native dialog cancelled");
    },
  };
  if (clipboard) navigator.clipboard = { async writeText(value) {
    if (navigator.denyCopy) throw new Error("Clipboard denied");
    navigator.copied = value;
  } };
  assert.doesNotThrow(() => execute("authorial.js", {
    document, window, navigator, crypto: webcrypto, getComputedStyle: () => ({ scrollPaddingTop: "76px" }),
    requestAnimationFrame: (callback) => frames.push(callback),
    ResizeObserver: class { constructor(callback) { measure = callback; } observe() {} },
    location: { pathname: "/en/articles/reading/", hash, search: "" },
    history: { replaceState() {} },
    localStorage: storage,
    performance: { getEntriesByType: () => [{ type: navigation }], now: () => 10 },
    setTimeout: () => 1, clearTimeout: () => {},
  }));
  return {
    document, window, classes, contents, media, progress, sectionLink, copy, share, status, actions, url, navigator,
    close, stage, diagram, label, figure, controls, resume, clear, progressStatus, documentEvents,
    layout(top, height = boxHeight) { boxTop = top; boxHeight = height; measure(); },
    flush() { assert.equal(frames.length, 1); frames.shift()(); },
  };
}

test("reading progress preserves an explicit, per-section position and respects clear, revision and history", () => {
  const records = new Map();
  const key = "authorial-reading-v1:en:/en/articles/reading/:rev";
  const storage = {
    getItem(name) { return records.get(name) ?? null; },
    setItem(name, value) { records.set(name, value); },
    removeItem(name) { records.delete(name); },
  };
  const view = readingTools({ storage });
  assert.equal(view.controls.hidden, true);
  view.layout(-290);
  view.flush();
  assert.equal(storage.getItem(key), null, "Layout changes alone do not record a visit");
  view.window.events.keydown({ key: "PageDown", isTrusted: true, target: {} });
  view.window.events.scroll();
  view.flush();
  view.window.events.pagehide();
  const position = JSON.parse(storage.getItem(key));
  assert.equal(position.percent, 50);
  assert.equal(position.section, 1);
  assert.ok(position.offset > 0 && position.offset < 1);
  assert.match(view.resume.textContent, /50%/);
  view.resume.events.click();
  view.flush();
  assert.ok(Number.isFinite(view.window.target));

  const direct = readingTools({ storage, hash: "#section-example" });
  const restored = readingTools({ storage, navigation: "back_forward" });
  assert.equal(direct.resume.hidden, true);
  assert.equal(restored.resume.hidden, true);
  assert.equal(restored.window.target, undefined);
  const explicit = readingTools({ storage, hash: "#continue-reading" });
  explicit.window.events.load();
  explicit.flush();
  explicit.flush();
  assert.ok(Number.isFinite(explicit.window.target));

  view.clear.focus();
  view.clear.events.click();
  const reset = JSON.parse(storage.getItem(key));
  assert.ok(reset.reset);
  assert.equal(reset.percent, undefined);
  assert.equal(view.progressStatus.textContent, "Cleared");
  assert.equal(view.document.activeElement, view.progressStatus);
  restored.window.events.storage({ type: "storage", key });
  assert.equal(restored.controls.hidden, true);

  view.layout(-700);
  view.window.events.wheel({ isTrusted: true });
  view.window.events.scroll();
  view.flush();
  assert.deepEqual(JSON.parse(storage.getItem(key)), { percent: 100, reset: reset.reset });
  assert.equal(view.resume.hidden, true);
  assert.equal(view.progressStatus.textContent, "");
  const earlier = readingTools({ storage, revision: "earlier" });
  assert.equal(earlier.controls.hidden, true);
  earlier.layout(-290);
  earlier.window.events.wheel({ isTrusted: true });
  earlier.window.events.scroll();
  earlier.flush();
  earlier.window.events.pagehide();
  assert.equal(JSON.parse(storage.getItem(key)).percent, 100);
  assert.equal(JSON.parse(storage.getItem(key.replace(":rev", ":earlier"))).percent, 50);
  for (const record of ["{", '{"percent":40,"section":2,"offset":0}']) {
    storage.setItem(key, record);
    assert.equal(readingTools({ storage }).controls.hidden, true);
  }
  const denied = readingTools({ storage: { getItem() { throw Error("Storage denied"); } } });
  denied.clear.events.click();
  assert.equal(denied.progressStatus.textContent, "Unavailable");
});

test("a reset discards another tab's pending write and returning to a tab displays progress saved while hidden", () => {
  const records = new Map();
  const key = "authorial-reading-v1:en:/en/articles/reading/:rev";
  const storage = {
    getItem: (name) => records.get(name) ?? null,
    setItem: (name, value) => records.set(name, value),
  };
  const first = readingTools({ storage });
  const second = readingTools({ storage });
  const scroll = (view) => {
    view.layout(-290);
    view.window.events.wheel({ isTrusted: true });
    view.window.events.scroll();
    view.flush();
  };
  scroll(first);
  scroll(second);
  second.window.events.pagehide();
  second.clear.events.click();
  const cleared = storage.getItem(key);
  assert.equal(JSON.parse(cleared).percent, undefined);
  first.window.events.pagehide(); // The storage event has not reached the first tab yet.
  assert.equal(storage.getItem(key), cleared);

  first.window.events.storage({ type: "storage", key });
  scroll(first);
  first.document.hidden = true;
  first.documentEvents.visibilitychange();
  assert.equal(JSON.parse(storage.getItem(key)).percent, 50);
  assert.equal(first.controls.hidden, true);
  first.document.hidden = false;
  first.documentEvents.visibilitychange();
  assert.equal(first.resume.hidden, false);
  assert.equal(first.window.target, undefined);
});

test("reading tools account for installed navigation, resize, and conditional clipboard access", async () => {
  const view = readingTools();
  assert.equal(view.progress.hidden, false);
  assert.equal(view.progress.value, 0);
  assert.equal(view.sectionLink.attrs["aria-current"], undefined);
  view.media.matches = true;
  view.media.events.change();
  assert.equal(view.contents.open, true);
  view.document.activeElement = view.sectionLink;
  view.media.matches = false;
  view.media.events.change();
  assert.equal(view.contents.open, true, "Narrowing the layout keeps a focused section link visible");

  view.layout(-290);
  view.window.events.scroll();
  view.flush();
  assert.equal(view.progress.value, 50);
  assert.equal(view.sectionLink.attrs["aria-current"], "location");
  view.layout(-635);
  view.flush();
  assert.ok(view.progress.value > 99 && view.progress.value < 100, "The bar fills when the end becomes visible");
  view.layout(-640);
  view.flush();
  assert.equal(view.progress.value, 100);
  view.layout(150, 140);
  view.flush();
  assert.equal(view.progress.value, 100, "A short article fits within the usable viewport");
  assert.equal(view.sectionLink.attrs["aria-current"], undefined);

  assert.equal(view.actions.hidden, false);
  assert.equal(view.url.hidden, true);
  assert.equal(view.share.hidden, false);
  await view.share.events.click();
  assert.equal(view.navigator.shared.url, view.url.value);
  assert.equal(view.status.textContent, "");
  await view.copy.events.click();
  assert.equal(view.navigator.copied, view.url.value);
  assert.equal(view.status.textContent, "Copied");
  view.navigator.denyCopy = true;
  await view.copy.events.click();
  assert.equal(view.status.textContent, "Copy manually");
  assert.equal(view.document.activeElement, view.url);
  assert.equal(view.url.selected, true);
  const unavailable = readingTools({ canShare: false, clipboard: false });
  assert.equal(unavailable.share.hidden, true);
  await unavailable.copy.events.click();
  assert.equal(unavailable.url.hidden, false);
});

test("diagram focus stays in the modal and a queued close respects subsequent focus", () => {
  const view = readingTools();
  const click = { button: 0, preventDefault() { this.prevented = true; } };
  assert.equal(view.label.hidden, false);
  assert.equal(view.figure.attrs["aria-haspopup"], "dialog");
  view.figure.events.click({ ...click, metaKey: true });
  assert.equal(view.diagram.open, false);
  view.figure.events.click(click);
  assert.equal(click.prevented, true);
  assert.equal(view.diagram.open, true);
  assert.equal(view.document.activeElement, view.close);
  assert.deepEqual(view.stage.scroll, [0, 0]);
  assert.equal(view.stage.tabIndex, 0);
  view.diagram.events.keydown({ ...click, key: "Tab", shiftKey: true });
  assert.equal(view.document.activeElement, view.stage);
  view.diagram.events.keydown({ ...click, key: "Tab" });
  assert.equal(view.document.activeElement, view.close);
  view.stage.clientWidth = 680;
  view.stage.children[0].events.load();
  assert.equal(view.stage.tabIndex, -1, "A figure that fits uses only the close control");
  view.close.events.click();
  view.copy.focus();
  view.diagram.events.close();
  assert.equal(view.document.activeElement, view.copy);
  assert.equal(view.classes.has("authorial-figure-open"), false);
  view.figure.events.click(click);
  view.diagram.events.close();
  assert.equal(view.stage.children.length, 1, "A queued event must not clean up a reopened dialog");
  view.close.events.click();
  view.diagram.events.close();
  assert.equal(view.document.activeElement, view.figure);
  assert.equal(view.stage.children.length, 0);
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

async function offlineFixture(pathname, { article = false, unavailable = false, savedArticle } = {}) {
  const asset = "/assets/brand/android-icon-192x192.png";
  const responses = new Map();
  let index = null, root;
  const worker = { requests: 0, fails: false };
  const events = {};
  const documentEvents = {};
  let scheduledCheck;
  let cacheUnavailable = unavailable;
  const makeNode = (tag) => ({
    tag, children: [], events: {}, attrs: {},
    setAttribute(key, value) { this.attrs[key] = value; },
    removeAttribute(key) { delete this.attrs[key]; },
    addEventListener(key, handler) { this.events[key] = handler; },
    append(...nodes) {
      for (const node of nodes) node.parentElement = this;
      this.children.push(...nodes);
    },
    closest() { return this.parentElement?.parentElement; },
    focus() { this.focused = true; document.activeElement = this; },
    appendChild(node) { this.children.push(node); },
    replaceChildren(...nodes) { this.children = nodes.flatMap((node) => node.tag === "fragment" ? node.children : [node]); },
    before(node) { root = node; }
  });
  const footer = makeNode("footer");
  const hero = makeNode("div");
  const savedList = makeNode("ul");
  const savedStatus = makeNode("p");
  const body = makeNode("body");
  let readingRecord = { percent: 40 };
  if (savedArticle) {
    savedList.dataset = { authorialCopies: JSON.stringify({
      revision: { url: CANONICAL_ORIGIN + savedArticle, revision: "body", sections: 3 },
    }) };
    responses.set(savedArticle, "revision");
    responses.set(asset, true);
  }
  const slots = article ? ["start", "end"].map(() => {
    const region = makeNode("div");
    const slot = makeNode("span");
    region.append(slot);
    return slot;
  }) : [];
  const document = {
    documentElement: { lang: "pt-BR" }, body, title: "Local study", hidden: false, activeElement: body,
    addEventListener(name, handler) { documentEvents[name] = handler; },
    createElement: makeNode,
    createDocumentFragment: () => makeNode("fragment"),
    querySelector(selector) {
      if (savedArticle) {
        if (selector === "[data-pwa-library]") return body;
        if (selector === "[data-pwa-saved]") return savedList;
        if (selector === "[data-pwa-saved-status]") return savedStatus;
      }
      if (selector === "footer") return footer;
      if (selector === ".case-study-hero .container") return hero;
      if (selector === "main h1") return { textContent: "Local study" };
      return null;
    },
    querySelectorAll(selector) {
      if (selector === "[data-offline-action]") return slots;
      return selector === "main img[src]" ? [{ src: CANONICAL_ORIGIN + asset }] : [];
    }
  };
  const cache = {
    async keys() { return [...responses.keys()]; },
    async match(path) { return responses.has(path) ? new Response("<h1>Local study</h1>", {
      headers: { "content-type": path === asset ? "image/png" : "text/html",
        "x-pwa-saved-assets": path === asset ? "[]" : JSON.stringify([asset]),
        "x-pwa-saved-revision": String(responses.get(path)) }
    }) : undefined; },
    async delete(path) { return responses.delete(path); }
  };
  const navigator = { serviceWorker: { addEventListener(name, handler) { worker[name] = handler; },
    controller: { postMessage(message, ports) {
    assert.equal(message.path, pathname);
    assert.deepEqual(Array.from(message.assets), [asset]);
    worker.requests += 1;
    if (!worker.fails) {
      responses.set(pathname, true);
      responses.set(asset, true);
    }
    setImmediate(() => ports[0].postMessage({ type: "PWA_SAVE_RESULT", ok: !worker.fails, bytes: 120 }));
  } } } };
  class MessageChannel {
    constructor() {
      this.port1 = { onmessage: null, close() {} };
      this.port2 = { postMessage: (data) => this.port1.onmessage({ data }) };
    }
  }
  const context = {
    document, navigator, MessageChannel,
    location: { pathname, origin: CANONICAL_ORIGIN, assign(url) { this.assigned = url; } },
    window: { isSecureContext: true, caches: {}, addEventListener(name, handler) { events[name] = handler; },
      authorialReading: savedArticle && {
        read: () => readingRecord, progressText: (record) => String(record.percent),
        continueHash: "#continue-reading", continueReading: "Continuar de onde parei",
        onProgressChange(handler) { events.progress = handler; },
      },
    },
    caches: { open: async (name) => {
      assert.equal(name, "rodrigo-portfolio-pwa-saved-v1");
      if (cacheUnavailable) throw new Error("Cache Storage unavailable");
      return cache;
    } },
    localStorage: { getItem() { return index; }, setItem(key, value) { assert.equal(key, "pwa-saved-pages-v1"); index = value; } },
    setTimeout: savedArticle ? (handler) => { scheduledCheck = handler; return handler; } : setTimeout,
    clearTimeout: savedArticle ? () => { scheduledCheck = undefined; } : clearTimeout,
    URL, Response
  };
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  return { asset, responses, hero, slots, context, worker, events, documentEvents, savedList, savedStatus,
    setReadingRecord: (value) => { readingRecord = value; }, nextCopyCheck: () => scheduledCheck,
    setCacheUnavailable: (value) => { cacheUnavailable = value; },
    root: () => root, index: () => JSON.parse(index) };
}

test("offline reading saves, lists and removes only a local case study", async () => {
  const pathname = "/case-studies/adr-guard/";
  const view = await offlineFixture(pathname);
  const { asset, hero, responses, context } = view;
  const details = view.root().children[0];
  const save = hero.children[0];
  const list = details.children[2];
  const status = hero.children[1];
  assert.equal(details.children[0].textContent, "Salvos para leitura offline");
  assert.equal(save.hidden, false);
  await save.events.click();
  assert.equal(save.hidden, true);
  assert.equal(status.textContent, "Disponível para leitura offline.");
  assert.equal(list.children[0].children[0].textContent, "Local study");
  assert.equal(view.index()[0].path, pathname);
  await list.children[0].children[1].events.click();
  assert.equal(responses.has(pathname), false);
  assert.equal(responses.has(asset), false);
  assert.deepEqual(view.index(), []);
  assert.equal(save.hidden, false);

  const orphan = "/case-studies/reliable-webhooks/";
  responses.set(orphan, true);
  responses.set(asset, true);
  context.location.pathname = "/";
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  const orphanList = view.root().children[0].children[2];
  assert.equal(orphanList.children[0].children[0].href, orphan);
  await orphanList.children[0].children[1].events.click();
  assert.equal(responses.has(orphan), false);

  // A blocked localStorage write must not hide a complete saved page.
  responses.set(orphan, true);
  responses.set(asset, true);
  context.localStorage.setItem = () => { throw new Error("storage unavailable"); };
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(view.root().hidden, false);
  assert.equal(view.root().children[0].children[2].children[0].children[0].href, orphan);
});

test("offline article actions share one download and report a failed retry in the active region", async () => {
  const pathname = "/artigos/eventos/";
  const view = await offlineFixture(pathname, { article: true });
  const [top, end] = view.slots.map((slot) => slot.children[0]);
  const [topStatus, endStatus] = view.slots.map((slot) => slot.parentElement.children[1]);
  const list = view.root().children[0].children[2];
  assert.equal(top.textContent, "Salvar para ler offline");
  const saving = top.events.click();
  assert.equal(end.attrs["aria-disabled"], "true");
  await end.events.click();
  await saving;
  assert.equal(view.worker.requests, 1);
  assert.equal(view.index().length, 1);
  assert.equal(top.textContent, "Remover cópia offline");
  assert.equal(end.textContent, "Remover cópia offline");
  assert.equal(topStatus.textContent, "Disponível para leitura offline.");
  assert.equal(endStatus.textContent, "");
  await list.children[0].children[1].events.click();
  assert.equal(end.focused, true);
  assert.equal(top.textContent, "Salvar para ler offline");
  assert.equal(endStatus.textContent, "Removido da leitura offline.");
  assert.equal(view.responses.has(pathname), false);
  assert.deepEqual(view.index(), []);

  view.worker.fails = true;
  await end.events.click();
  assert.equal(view.worker.requests, 2);
  assert.equal(top.textContent, "Salvar para ler offline");
  assert.match(endStatus.textContent, /Não foi possível/);
  view.events.pageshow({ persisted: true });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(end.textContent, "Salvar para ler offline");

  const inaccessible = await offlineFixture(pathname, { article: true, unavailable: true });
  assert.ok(inaccessible.slots.every((slot) => slot.children[0].hidden));
});

test("the library preserves the active control and reconciles invalidated authorial copies while visible", async () => {
  const article = "/artigos/eventos/";
  const view = await offlineFixture("/biblioteca-offline/", { savedArticle: article });
  const { savedList, context, events, documentEvents, responses } = view;
  const controls = () => savedList.children[0].children;
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const enter = { button: 0, preventDefault() { this.defaultPrevented = true; } };

  await controls()[3].events.click(enter);
  assert.equal(context.location.assigned, article + "#continue-reading");
  for (const action of [1, 3]) {
    const original = controls()[action];
    original.focus();
    events.storage({ key: "pwa-saved-pages-v1" });
    await settle();
    assert.notEqual(controls()[action], original);
    assert.equal(context.document.activeElement, controls()[action]);
  }
  await view.nextCopyCheck()();
  assert.equal(controls()[3].hidden, false);
  assert.equal(context.document.activeElement, controls()[3]);

  context.document.hidden = true;
  documentEvents.visibilitychange();
  assert.equal(view.nextCopyCheck(), undefined);
  context.document.hidden = false;
  documentEvents.visibilitychange();
  await settle();
  assert.equal(typeof view.nextCopyCheck(), "function");

  view.setReadingRecord({ percent: 100 });
  events.storage({ key: "pwa-saved-pages-v1" });
  await settle();
  assert.equal(context.document.activeElement, controls()[0]);
  assert.equal(controls()[3].hidden, true);
  view.setReadingRecord({ percent: 40 });
  events.progress();
  controls()[3].focus();
  responses.delete(article);
  await view.nextCopyCheck()();
  assert.deepEqual(view.index(), []);
  assert.equal(context.document.activeElement, savedList);
  assert.equal(savedList.children[0].children.length, 0);
  assert.equal(view.nextCopyCheck(), undefined);

  responses.set(article, "revision");
  view.worker.controllerchange();
  await settle();
  const resume = controls()[3];
  resume.focus();
  context.location.assigned = undefined;
  responses.delete(article);
  await resume.events.click({ ...enter, defaultPrevented: false });
  assert.equal(context.location.assigned, undefined);
  assert.match(view.savedStatus.textContent, /não está mais disponível/);
  assert.equal(view.nextCopyCheck(), undefined);
  responses.set(article, "revision");
  await events.focus();
  assert.equal(controls()[3].hidden, false);
  assert.equal(view.savedStatus.textContent, "");
  view.savedStatus.textContent = "Removendo página salva…";
  await events.focus();
  assert.equal(view.savedStatus.textContent, "Removendo página salva…");
});

test("the library retries a transient cache failure and removes a copy with a missing resource", async () => {
  const article = "/artigos/eventos/";
  const view = await offlineFixture("/biblioteca-offline/", { savedArticle: article });
  const { asset, savedList, savedStatus, responses } = view;

  view.setCacheUnavailable(true);
  await view.nextCopyCheck()();
  assert.match(savedStatus.textContent, /O armazenamento offline está indisponível/);
  assert.equal(typeof view.nextCopyCheck(), "function");
  view.setCacheUnavailable(false);
  await view.nextCopyCheck()();
  assert.equal(savedStatus.textContent, "");
  assert.equal(savedList.children[0].children[3].hidden, false);

  responses.delete(asset);
  assert.equal(responses.has(article), true);
  await view.nextCopyCheck()();
  assert.equal(responses.has(article), false);
  assert.equal(savedList.children[0].children.length, 0);
  assert.equal(view.nextCopyCheck(), undefined);
});
