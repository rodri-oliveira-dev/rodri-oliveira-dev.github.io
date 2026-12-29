const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");
const { loadSiteDomain } = require("./site-domain.cjs");
const ROOT = path.resolve(__dirname, "../..");
const CANONICAL_ORIGIN = loadSiteDomain().canonicalOrigin;
function execute(file, context, options = {}) {
  const filename = path.join(ROOT, "assets/js", file);
  vm.runInNewContext(fs.readFileSync(filename, "utf8"), context, { filename, ...options });
}
function element() {
  return {
    dataset: {}, attrs: {}, children: [], events: {},
    setAttribute(key, value) { this.attrs[key] = value; },
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children.flatMap((child) => child.tag === "fragment" ? child.children : [child]); },
    get childElementCount() { return this.children.filter((child) => typeof child === "object").length; },
    get textContent() { return this.children.map((child) => typeof child === "string" ? child : child.textContent).join(""); },
    set textContent(value) { this.children = value ? [String(value)] : []; },
    after(child) { this.next = child; },
    addEventListener(event, handler) { this.events[event] = handler; },
    classList: { add() {}, toggle() {} },
  };
}

const decorativeIcon = () => Object.assign(element(), { tag: "svg" });

function authorialDiscovery(address, { reading = false, referrer = "", storage = new Map(), progress,
  searchIndex, online = true } = {}) {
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
  const notice = node({ dataset: { unavailable: "metadata only", limited: "showing {count}" } });
  const results = node({ querySelector: (selector) => ({
    '[role="status"]': status, "[data-clear-filters]": clear, "[data-search-notice]": notice,
  })[selector] });
  const cover = node({ dataset: { cover: "/assets/cover.webp" }, hasAttribute: () => false });
  const lateCover = node({ dataset: { cover: "/assets/other.webp" }, hasAttribute: () => true });
  const cards = searchIndex ? Object.entries(searchIndex.records).map(([pathname, [revision]]) => {
    const title = node({ pathname });
    const excerpt = node();
    const link = node();
    const box = node({ firstElementChild: excerpt, querySelector: (selector) => selector === "a" ? link : excerpt });
    return node({
      dataset: { search: "Published edition", tags: "ddd", readingRevision: revision },
      querySelector: (selector) => ({
        '[data-article-open="title"]': title, "[data-search-match]": box,
      })[selector],
      box, excerpt, link, title,
    });
  }) : [
    node({ dataset: { search: "Eventos de domínio csharp .NET", tags: "ddd" } }),
    node({ dataset: { search: "C++ e Outbox", tags: "outbox" } }),
  ];
  const chip = node({ dataset: { topic: "ddd" }, closest: () => cards[0] });
  const open = node({ pathname: article, dataset: { articleOpen: "title" },
    closest: (selector) => selector === "[hidden]" && !cards[0].hidden ? null : cards[0] });
  const next = node({ pathname: index + "outra-leitura/" });
  const readingState = node();
  const resumeReading = node({ pathname: article, hidden: true });
  if (progress) Object.assign(cards[0].dataset, { readingRevision: "rev", readingSections: "1" });
  if (!searchIndex) {
    cards[0].querySelector = (selector) => ({
      "[data-reading-state]": readingState, '[data-article-open="continue"]': resumeReading,
      '[data-article-open="title"]': open,
    })[selector];
    cards[1].querySelector = () => null;
  }
  const list = {
    children: [...cards],
    get firstElementChild() { return this.children[0]; },
    insertBefore(card, before) {
      this.children.splice(this.children.indexOf(card), 1);
      this.children.splice(before ? this.children.indexOf(before) : this.children.length, 0, card);
    },
  };
  for (const card of cards) {
    card.parentElement = list;
    card.querySelectorAll = () => [];
    Object.defineProperty(card, "nextElementSibling", { get: () => list.children[list.children.indexOf(card) + 1] });
  }
  const back = node({ pathname: index, href: index });
  const empty = node();
  const document = {
    referrer,
    createElement: () => node(),
    createDocumentFragment: () => node({ tag: "fragment" }),
    documentElement: { lang: "pt-BR" },
    querySelector: (selector) => ({
      "#article-search": search, "#article-tag": topic, ".authorial-controls": node(),
      ".authorial-no-results": empty, ".authorial-result-tools": results,
      "[data-search-revision]": searchIndex && node({ dataset: { searchRevision: searchIndex.revision } }),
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
  const timers = new Map();
  let timerId = 0;
  const navigator = { onLine: online };
  execute("authorial.js", { document, window, URL, location, history, sessionStorage, navigator, portfolioIcon: decorativeIcon,
    localStorage: { getItem: (key) => progress?.get(key) },
    performance: { getEntriesByType: () => [{ type: "navigate" }] },
    requestAnimationFrame: (callback) => callback(),
    setTimeout: (callback) => { timers.set(++timerId, callback); return timerId; },
    clearTimeout: (id) => { timers.delete(id); },
    Image: function Image() { return node({ remove() { this.removed = true; } }); },
  }, searchIndex ? { importModuleDynamically: vm.constants.USE_MAIN_CONTEXT_DEFAULT_LOADER } : {});
  const flush = () => {
    for (const [id, callback] of timers) { timers.delete(id); callback(); }
  };
  return { search, topic, status, notice, navigator, clear, chip, open, back, next, empty, cards, cover, lateCover, readingState, resumeReading,
    entries, events, window, history, location, storage, move, flush };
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
  view.flush();
  assert.equal(view.cards[0].hidden, true);
  records.set(key, '{"percent":100}');
  view.events.storage({ key: null });
  assert.equal(view.readingState.textContent, "Leitura concluída · 100%");
  assert.equal(view.resumeReading.hidden, true);
});

test("the personal library combines verified downloads, progress and independent favorites", async () => {
  const downloaded = "/artigos/baixado/";
  const waiting = "/artigos/pendente/";
  const revision = "a".repeat(64);
  const otherRevision = "b".repeat(64);
  const favorite = "authorial-favorite-v1:pt-BR:pendente";
  const progress = "authorial-reading-v1:pt-BR:" + waiting + ":body";
  const storage = new Map([[favorite, "1"], ["authorial-favorite-v1:en:pendente", "1"]]);
  const events = {};
  const documentEvents = {};
  const node = (extra = {}) => Object.assign(element(), {
    closest() { return null; },
    focus() { document.activeElement = this; },
    contains(item) { return this === item || this.children.some((child) => child.contains?.(item)); },
  }, extra);
  const list = node();
  const downloadedCount = node({ dataset: { libraryCount: "downloaded" },
    toggleAttribute(key, active) { if (active) this.attrs[key] = ""; else delete this.attrs[key]; } });
  const filter = node({ value: "", options: ["", "favorites", "partial", "finished", "downloaded"].map(value => ({ value })),
    closest: () => filter });
  const empty = node();
  const clear = node();
  const feedback = node({ dataset: { cleared: "cleared", error: "error" } });
  const data = node({ dataset: { authorialCopies: JSON.stringify({
    [revision]: { id: "baixado", revision: "body", sections: 2, title: "Baixado", url: CANONICAL_ORIGIN + downloaded },
    [otherRevision]: { id: "pendente", revision: "body", sections: 2, title: "Pendente", url: CANONICAL_ORIGIN + waiting },
  }) } });
  const region = node({
    dataset: { empty: "empty", unreadLabel: "unread", favoriteLabel: "Favorite",
      copyAvailable: "available", copyOnline: "online", copyUnknown: "unknown" },
    querySelector: (selector) => ({
      "#reading-status": filter, "[data-personal-empty]": empty, "[data-personal-items]": list,
      "[data-favorite-feedback]": feedback, "[data-clear-favorites]": clear,
    })[selector],
    querySelectorAll: (selector) => ({
      "[data-favorite]": list.children.map((row) => row.children[4].children[2]),
      "[data-library-count]": [downloadedCount],
    })[selector] ?? [],
  });
  const document = {
    documentElement: { lang: "pt-BR" },
    querySelector: (selector) => ({
      "[data-authorial-copies]": data, "[data-personal-library]": region,
    })[selector],
    createElement: () => node(),
    addEventListener(name, callback) { documentEvents[name] = callback; },
  };
  const listen = (name, callback) => {
    const previous = events[name];
    events[name] = (...args) => { previous?.(...args); return callback(...args); };
  };
  let available = [[downloaded, revision]];
  const worker = { postMessage(message, [port]) {
    assert.equal(message.type, "PWA_ARTICLE_COPIES");
    port.onmessage({ data: { type: "PWA_ARTICLE_COPIES_RESULT", available } });
  } };
  let writesBlocked = false;
  const location = new URL(CANONICAL_ORIGIN + "/biblioteca-offline/?utm_source=fixture#main");
  const changeUrl = (_, __, url) => { location.href = url; };
  execute("authorial.js", {
    document, URL, setTimeout, clearTimeout, Event, location, portfolioIcon: decorativeIcon,
    history: { replaceState: changeUrl, pushState: changeUrl },
    window: { addEventListener: listen, dispatchEvent(event) { events[event.type](); } },
    localStorage: {
      getItem: (key) => storage.get(key) ?? null, key: (index) => [...storage.keys()][index],
      get length() { return storage.size; },
      setItem(key, value) { if (writesBlocked) throw Error("Fixture quota"); storage.set(key, value); },
      removeItem(key) { storage.delete(key); },
    },
    navigator: { serviceWorker: { controller: worker, addEventListener: listen } },
    MessageChannel: class {
      constructor() { this.port1 = { close() {} }; this.port2 = this.port1; }
    },
  });
  const settle = () => new Promise((resolve) => setImmediate(resolve));
  assert.equal(downloadedCount.textContent, "unknown");
  assert.ok("data-unverified" in downloadedCount.attrs);
  await settle();
  assert.equal(downloadedCount.textContent, "1");
  assert.ok(!("data-unverified" in downloadedCount.attrs));
  const [offline, personal] = list.children;
  const [heading, state, bar, copy, actions] = personal.children;
  const [link] = heading.children;
  const button = actions.children[2];
  assert.equal(link.href, waiting);
  assert.equal(state.textContent, "unread");
  assert.equal(copy.textContent, "online");
  assert.equal(offline.children[3].textContent, "available");
  assert.equal(button.attrs["aria-pressed"], "true");
  filter.value = "downloaded";
  filter.events.change();
  assert.equal(location.search + location.hash, "?status=downloaded#main");
  assert.equal(personal.hidden, true);
  assert.equal(offline.hidden, false);
  filter.value = "partial";
  storage.set(progress, '{"percent":40,"section":1,"offset":0.5}');
  events.storage({ key: progress });
  assert.equal(personal.hidden, false);
  assert.match(state.textContent, /40%/);
  assert.equal(bar.value, 40);
  filter.value = "finished";
  storage.set(progress, '{"percent":100}');
  events.storage({ key: progress });
  assert.equal(state.textContent, "Leitura concluída · 100%");
  filter.value = "favorites";
  filter.events.change();
  button.focus();
  button.events.click();
  assert.equal(personal.hidden, true);
  assert.equal(document.activeElement, filter);
  writesBlocked = true;
  button.events.click();
  assert.equal(feedback.textContent, "error");
  assert.equal(button.attrs["aria-pressed"], "false");
  writesBlocked = false;
  button.events.click();
  assert.equal(button.attrs["aria-pressed"], "true");
  clear.events.click();
  assert.equal(storage.has(favorite), false);
  assert.equal(storage.has(progress), true);
  assert.equal(storage.get("authorial-favorite-v1:en:pendente"), "1");
  storage.set(favorite, '{"old":true}');
  events.storage({ key: favorite });
  assert.equal(empty.textContent, "empty");
  available = [{ malformed: true }];
  filter.value = "finished";
  documentEvents.visibilitychange();
  await settle();
  assert.equal(copy.textContent, "unknown");
  assert.equal(offline.hidden, true);
  assert.equal(downloadedCount.textContent, "unknown");
  filter.value = "downloaded";
  filter.events.change();
  assert.equal(empty.textContent, "unknown");
  available = [];
  await events.controllerchange();
  assert.equal(downloadedCount.textContent, "0");
  assert.equal(empty.textContent, "empty");
  available = [[downloaded, revision]];
  await events.controllerchange();
  filter.value = "downloaded";
  filter.events.change();
  assert.equal(offline.hidden, false);
});

test("full text uses a compatible index offline, deduplicates terms and degrades on revision mismatch", async () => {
  const index = require("../../assets/js/authorial-search-pt-br.mjs");
  const url = "https://example.test/artigos/?q=IDomainEvent+IDomainEvent";
  const lookup = async (condition) => {
    for (let attempt = 0; attempt < 100 && !condition(); attempt++) {
      await new Promise((resolve) => setTimeout(resolve, 10));
    }
    assert.ok(condition());
  };
  const view = authorialDiscovery(url, { searchIndex: index, online: false });
  assert.equal(view.cover.children.length, 0);
  const article = view.cards.find(({ title }) => title.pathname === "/artigos/eventos-de-dominio/");
  await lookup(() => Boolean(article.link.href));
  assert.equal(view.notice.hidden, true);
  view.navigator.onLine = true;
  view.events.online();
  assert.equal(view.cover.children.length, 1);
  assert.equal(article.hidden, false);
  assert.match(article.link.href, /^\/artigos\/eventos-de-dominio\/#section-/);
  assert.match(article.excerpt.textContent, /IDomainEvent/i);
  view.search.value = "Modelando eventos";
  view.search.events.input();
  view.flush();
  assert.match(article.excerpt.textContent, /modelando/i);
  view.search.value = "fixture completely absent";
  view.search.events.input();
  view.flush();
  assert.equal(view.empty.hidden, false);
  const stale = authorialDiscovery(url, { searchIndex: { ...index, revision: "stale" } });
  await lookup(() => stale.notice.textContent === "metadata only");
  stale.events.online();
  assert.equal(stale.empty.hidden, false);
});

test("localized full-text indexes match their published catalogs and section anchors", () => {
  const catalog = require("../../assets/data/authorial-articles.json");
  const editions = [
    ["pt-BR", "artigos", require("../../assets/js/authorial-search-pt-br.mjs")],
    ["en", "en/articles", require("../../assets/js/authorial-search-en.mjs")],
    ["es-419", "es/articulos", require("../../assets/js/authorial-search-es-419.mjs")],
  ];
  for (const [language, folder, index] of editions) {
    const listing = fs.readFileSync(path.join(ROOT, folder, "index.html"), "utf8");
    assert.equal(index.version, 1);
    assert.equal(index.language, language);
    assert.ok(listing.includes(`data-search-revision="${index.revision}"`), folder);
    if (index.records === null) {
      assert.equal(index.revision, "", folder);
      continue;
    }
    const published = catalog.filter((item) => item.language === language).map((item) => item.url);
    assert.deepEqual(Object.keys(index.records).sort(), published.sort());
    for (const [route, [revision, passages]] of Object.entries(index.records)) {
      const article = fs.readFileSync(path.join(ROOT, route.slice(1), "index.html"), "utf8");
      assert.ok(article.includes(`data-reading-revision="${revision}"`), route);
      assert.ok(passages.length > 0, route);
      for (const [fragment] of passages) {
        if (fragment) assert.ok(article.includes(`<h2 id="${fragment}"`), `${route}#${fragment}`);
      }
    }
  }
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
  const resume = node({ textContent: "Continue reading", querySelector: () => null });
  const clear = node();
  const progressStatus = node({ dataset: { cleared: "Cleared", failed: "Unavailable" } });
  const controls = node({ querySelector: selectors({ "[data-resume]": resume, "[data-clear-progress]": clear }),
    contains: (item) => item === resume || item === clear });
  let boxTop = 140, boxHeight = 1200;
  const section = node({ id: "section-example", hasAttribute: () => true,
    scrollIntoView(options) { this.scrollOptions = options; },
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
    document, window, navigator, AbortController, crypto: webcrypto, getComputedStyle: () => ({ scrollPaddingTop: "76px" }),
    requestAnimationFrame: (callback) => frames.push(callback),
    ResizeObserver: class { constructor(callback) { measure = callback; } observe() {} },
    location: { pathname: "/en/articles/reading/", hash, search: "" },
    history: { replaceState() {} },
    localStorage: storage,
    performance: { getEntriesByType: () => [{ type: navigation }], now: () => 10 },
    setTimeout: () => 1, clearTimeout: () => {},
  }));
  return {
    document, window, classes, contents, media, progress, section, sectionLink, copy, share, status, actions, url, navigator,
    close, stage, diagram, label, figure, controls, resume, clear, progressStatus, documentEvents,
    layout(top, height = boxHeight) { boxTop = top; boxHeight = height; measure(); },
    flush(count = 1) {
      assert.equal(frames.length, count);
      for (const callback of frames.splice(0, count)) callback();
    },
  };
}

test("a fresh article fragment aligns after setup without interrupting scrolling or history restoration", () => {
  const selected = { hash: "#section-example" };
  const direct = readingTools(selected);
  direct.window.events.pageshow({ persisted: false });
  direct.flush(2);
  assert.equal(direct.section.scrollOptions?.block, "start");
  assert.equal(direct.section.scrollOptions?.behavior, "instant");

  const interrupted = readingTools(selected);
  interrupted.window.events.wheel();
  interrupted.window.events.pageshow({ persisted: false });
  interrupted.flush(2);
  assert.equal(interrupted.section.scrollOptions, undefined);

  const restored = readingTools({ ...selected, navigation: "back_forward" });
  restored.window.events.pageshow({ persisted: true });
  restored.flush();
  assert.equal(restored.section.scrollOptions, undefined);
});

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
function headerFixture({ pathname = "/test/", lang = "pt-BR", resume = false, withLanguage = true,
  placement = "header", saved = {}, systemContrast = false, blocked = false, withMedia = true, sections = [] } = {}) {
  const nodes = [], events = {}, documentEvents = {}, media = new Map();
  const use = (map, name, handler) => (map[name] ??= []).push(handler);
  const fire = (map, name, event) => map[name]?.forEach((handler) => handler(event));
  const make = (tag) => {
    const node = element();
    const style = new Map();
    node.tag = tag;
    node.classList = { add() {}, remove() {}, toggle() {}, contains: (value) => node.className?.split(" ").includes(value) };
    node.getAttribute = (key) => node.attrs[key] ?? null;
    node.hasAttribute = (key) => Object.hasOwn(node.attrs, key);
    node.getClientRects = () => node.hidden ? [] : [{}];
    node.getBoundingClientRect = () => ({ left: 0, right: 0 });
    node.removeAttribute = (key) => delete node.attrs[key];
    node.style = { getPropertyValue: (key) => style.get(key) ?? "", setProperty: (key, value) => style.set(key, value) };
    node.matches = (selector) => selector === node.tag || selector === "." + node.className;
    node.closest = (selector) => node.matches(selector) ? node : node.parentElement?.closest(selector) ?? null;
    node.append = (...items) => {
      for (const item of items) {
        if (item && typeof item === "object") {
          const siblings = item.parentElement?.children;
          if (siblings?.includes(item)) siblings.splice(siblings.indexOf(item), 1);
          item.parentElement = node;
        }
        node.children.push(item);
      }
    };
    node.appendChild = (item) => { node.append(item); return item; };
    node.prepend = (item) => { node.append(item); node.children.unshift(node.children.pop()); };
    const insert = (offset, item) => {
      const siblings = node.parentElement.children;
      item.parentElement = node.parentElement;
      siblings.splice(siblings.indexOf(node) + offset, 0, item);
    };
    node.before = (item) => insert(0, item);
    node.after = (item) => insert(1, item);
    node.replaceChildren = (...items) => { node.children.length = 0; node.append(...items); };
    node.contains = (target) => node === target || node.children.some((child) => child.contains?.(target));
    node.focus = () => { document.activeElement = node; };
    node.querySelectorAll = (selector) => node.children.flatMap((child) => {
      const matches = (selector === "a" && child.tag === "a") || (selector.includes("lang") && child.lang) ||
        (selector === 'a[href^="#"]' && child.tag === "a" && child.getAttribute("href")?.startsWith("#"));
      return [...(matches ? [child] : []), ...(child.querySelectorAll?.(selector) || [])];
    });
    node.querySelector = (selector) => {
      if (selector === "svg") return node.children.find((child) => child.tag === "svg");
      if (selector === ".nav-notifications") return node.children.find((child) => child.classList?.contains("nav-notifications"));
      return node.querySelectorAll(selector)[0] ?? null;
    };
    node.cloneNode = (deep = false) => {
      const copy = Object.assign(make(tag), { href: node.href, className: node.className });
      copy.attrs = { ...node.attrs };
      if (deep) copy.append(...node.children.map((child) => child.cloneNode?.(true) || child));
      return copy;
    };
    nodes.push(node);
    return node;
  };
  const body = make("body"), header = make("header"), controls = make("div"), nav = make("nav");
  const language = make("div"), footer = make("footer"), offline = make("main");
  header.getBoundingClientRect = () => ({ height: 64 });
  controls.getBoundingClientRect = () => ({ right: 390 });
  nav.getBoundingClientRect = () => ({ right: 640 });
  header.append(controls);
  body.append(header, footer, offline);
  const contact = Object.assign(make("a"), { href: "/#contact", textContent: "Contato" });
  const bell = Object.assign(make("a"), { href: "/notificacoes/", className: "nav-notifications" });
  nav.append(contact);
  const targets = new Map();
  for (const [id, label] of sections) {
    const hash = "#" + id;
    const link = Object.assign(make("a"), { href: "https://example.test" + pathname + hash, hash, textContent: label });
    link.setAttribute("href", hash);
    nav.append(link);
    const target = Object.assign(make("section"), { id, getBoundingClientRect: () => ({ top: 100, bottom: 420 }) });
    targets.set(id, target);
  }
  controls.append(nav, bell);
  if (withLanguage) {
    language.setAttribute("aria-label", "Idioma");
    for (const [code, href] of [["pt-BR", "/"], ["en", "/en/"], ["es-419", "/es/"]]) {
      language.append(Object.assign(make("a"), { lang: code, href }));
    }
    controls.append(language);
  }
  const storage = {
    getItem(key) { if (blocked) throw Error("storage unavailable"); return saved[key]; },
    setItem(key, value) { if (blocked) throw Error("storage unavailable"); saved[key] = value; },
  };
  const root = { lang, clientWidth: 800, dataset: {}, style: { setProperty() {} }, classList: { add() {}, toggle() {} } };
  const document = {
    readyState: "loading", activeElement: null, body, documentElement: root, getElementById: (id) => targets.get(id) ?? null,
    querySelectorAll: () => [],
    createElement: make, createElementNS(namespaceURI, tag) { return Object.assign(make(tag), { namespaceURI }); },
    querySelector(selector) {
      return ({
        ".site-header": header, ".nav": nav,
        ".language-switcher": withLanguage ? language : null,
        ".site-footer .footer-inner": footer, ".header-inner": placement === "header" ? controls : null,
        "main[data-pwa-offline], .footer-inner, .resume-footer": { offline, footer }[placement],
      })[selector] ?? null;
    },
    addEventListener: (name, fn) => use(documentEvents, name, fn),
  };
  body.insertBefore = (child) => body.append(child);
  const window = {
    navigator: { standalone: resume }, location: { pathname, search: "", hash: "", href: "https://example.test" + pathname },
    clearTimeout() {},
    addEventListener: (name, fn) => use(events, name, fn),
  };
  if (withMedia) window.matchMedia = (query) => {
    if (!media.has(query)) media.set(query, {
      matches: query.includes("prefers-contrast") && systemContrast,
      addEventListener(name, fn) { this[name] = fn; },
    });
    return media.get(query);
  };
  const context = vm.createContext({ window, document, URL, localStorage: storage });
  execute("contrast.js", context);
  return { context, document, root, nodes, header, controls, nav, footer, offline, body, language, saved, storage, media,
    fireWindow: (name, event) => fire(events, name, event),
    fireDocument: (name, event) => fire(documentEvents, name, event) };
}

test("mobile navigation keeps notifications outside the menu and has a language fallback", () => {
  for (const withLanguage of [true, false]) {
    const app = headerFixture({ withLanguage });
    execute("site.js", app.context);
    const toggle = app.nodes.find((node) => node.className?.includes("mobile-nav-toggle"));
    const panel = app.nodes.find((node) => node.id === "mobile-navigation");
    const language = app.nodes.find((node) => node.id === "header-language-options");
    assert.equal(app.controls.children[0], toggle);
    assert.equal(panel.children[0].querySelectorAll("a").length, 6);
    assert.equal(panel.children.at(-1).className, "installed-more-offline");
    assert.ok(!panel.querySelectorAll("a").some((node) => node.href === "/notificacoes/"));
    assert.equal(language.children.length, 3);
    assert.deepEqual(app.footer.children.map((link) => link.href), ["/#install-help"]);
    const notification = app.controls.children.at(-1);
    assert.equal(notification.href, "/notificacoes/");
    assert.equal(notification.children[0].namespaceURI, "http://www.w3.org/2000/svg");
  }
});

test("home anchors select the same Web destination in desktop and compact navigation", () => {
  for (const installed of [false, true]) {
    const app = headerFixture({ pathname: "/en/", lang: "en", resume: installed });
    execute("site.js", app.context);
    const desktop = app.nav.querySelectorAll("a");
    const compact = app.nodes.find((node) => node.className === "mobile-primary-nav").querySelectorAll("a");
    for (const link of desktop) {
      link.hash = new URL(link.getAttribute("href"), "https://example.test").hash;
    }
    for (const hash of ["", "#projects", "#contact", ""]) {
      app.context.window.location.hash = hash;
      app.fireWindow("hashchange");
      const location = Boolean(hash) && !installed;
      const destination = "/en/" + (location ? hash : "");
      for (const links of [desktop, compact]) {
        const selected = links.filter((link) => link.hasAttribute("aria-current"));
        assert.deepEqual(selected.map((link) => [link.getAttribute("href"), link.getAttribute("aria-current")]),
          [[destination, location ? "location" : "page"]]);
      }
    }
  }
});

test("case study scrollers enter and leave tab order as their content and viewport change", () => {
  for (const withResizeObserver of [true, false]) {
    const scroller = (clientWidth, scrollWidth) => ({
      clientWidth, scrollWidth, tabAttribute: 0,
      get tabIndex() { return this.tabAttribute ?? -1; },
      set tabIndex(value) { this.tabAttribute = value; },
      removeAttribute(name) { assert.equal(name, "tabindex"); delete this.tabAttribute; },
      addEventListener(event, handler) { assert.equal(event, "blur"); this.blur = handler; },
    });
    const code = scroller(300, 520), table = scroller(720, 720);
    const events = {}, fontEvents = {};
    const resizeTargets = [], mutationTargets = [];
    let resized, mutated;
    const document = {
      querySelectorAll: () => [code, table],
      querySelector: () => null,
      getElementById: () => null,
      documentElement: { lang: "pt-BR" },
      fonts: { addEventListener(name, handler) { fontEvents[name] = handler; } },
    };
    const window = {
      matchMedia: () => ({ matches: false }),
      addEventListener(name, handler) { events[name] = handler; },
    };
    const ResizeObserver = withResizeObserver ? class {
      constructor(handler) { resized = handler; }
      observe(target) { resizeTargets.push(target); }
    } : undefined;
    const MutationObserver = class {
      constructor(handler) { mutated = handler; }
      observe(target, options) {
        mutationTargets.push(target);
        assert.equal(options.characterData && options.childList && options.subtree, true);
      }
    };
    execute("site.js", { document, window, ResizeObserver, MutationObserver });
    assert.deepEqual(mutationTargets, [code, table]);
    assert.deepEqual(resizeTargets, withResizeObserver ? [code, table] : []);
    assert.equal(code.tabIndex, 0);
    assert.equal(table.tabIndex, -1);
    document.activeElement = code;
    code.clientWidth = 600;
    table.clientWidth = 360;
    (resized || events.resize)();
    assert.equal(code.tabIndex, -1);
    assert.equal(code.tabAttribute, -1, "programmatic focus survives loss of overflow");
    document.activeElement = null;
    code.blur();
    assert.equal(code.tabAttribute, undefined, "the temporary stop is removed after focus leaves");
    assert.equal(table.tabIndex, 0);
    table.blur();
    assert.equal(table.tabAttribute, 0, "scrollable regions remain available on the next visit");
    table.scrollWidth = 360;
    mutated();
    assert.equal(table.tabIndex, -1);
    code.scrollWidth = 610;
    fontEvents.loadingdone();
    assert.equal(code.tabIndex, 0);
    code.clientWidth = 640;
    events.pageshow();
    assert.equal(code.tabIndex, -1);
  }
});

test("header fit recalculates once per frame on size and content changes", () => {
  const app = headerFixture();
  const classes = new Map();
  const pending = [];
  const observed = [];
  let resize;
  let mutate;
  app.root.classList.toggle = (name, value) => classes.set(name, value);
  app.context.window.requestAnimationFrame = (callback) => pending.push(callback);
  app.context.ResizeObserver = class {
    constructor(callback) { resize = callback; }
    observe(target) { observed.push(target); }
  };
  app.context.MutationObserver = class {
    constructor(callback) { mutate = callback; }
    observe(target, options) {
      assert.equal(target, app.controls);
      assert.equal(options.childList && options.subtree && options.characterData, true);
    }
  };

  execute("site.js", app.context);
  assert.deepEqual(observed, [app.header, app.controls, app.nav]);
  assert.equal(app.root.style.scrollPaddingTop, "80px");
  assert.equal(classes.get("compact-header"), true);
  app.controls.getBoundingClientRect = () => ({ right: 800 });
  app.header.getBoundingClientRect = () => ({ height: 72 });
  const toggle = app.controls.children[0];
  toggle.closest = () => null;
  toggle.matches = (selector) => selector === ".mobile-nav-toggle";
  toggle.focus();
  resize();
  mutate();
  assert.equal(pending.length, 1);
  pending.shift()();
  assert.equal(classes.get("compact-header"), false);
  assert.equal(app.root.style.scrollPaddingTop, "88px");
  assert.equal(app.document.activeElement, app.nav.querySelector("a"));

  app.nav.getBoundingClientRect = () => ({ right: 850 });
  mutate();
  pending.shift()();
  assert.equal(classes.get("compact-header"), true);
  assert.equal(app.document.activeElement, toggle);
});

test("desktop section disclosure preserves links and focus across dismissal and layout changes", () => {
  const sections = [["atuacao", "Focus areas"], ["abordagem", "Approach"]];
  const app = headerFixture({ pathname: "/en/services/", lang: "en", sections });
  app.controls.getBoundingClientRect = () => ({ right: 800 });
  app.context.window.requestAnimationFrame = (callback) => { callback(); return 0; };
  execute("site.js", app.context);

  const trigger = app.nodes.find((node) => node.className === "desktop-submenu-toggle");
  const panel = app.nodes.find((node) => node.id === trigger.getAttribute("aria-controls"));
  const [heading, list] = panel.children;
  const desktopLink = list.querySelector("a");
  const mobileToggle = app.controls.children[0];
  const mobilePanel = app.nodes.find((node) => node.id === "mobile-navigation");
  const mobileLink = mobilePanel.children[1].querySelector("a");
  assert.equal(trigger.parentElement.children[0].getAttribute("href"), "/en/services/");
  assert.equal(trigger.getAttribute("aria-label"), "Sections for Services");
  assert.equal(heading.textContent, "On this page");
  assert.equal(list.getAttribute("aria-labelledby"), heading.id);
  assert.deepEqual(list.querySelectorAll("a").map((link) => [link.getAttribute("href"), link.textContent]),
    sections.map(([id, label]) => ["#" + id, label]));
  assert.equal(panel.hidden, true);

  trigger.events.click();
  assert.equal(panel.hidden, false);
  assert.equal(trigger.getAttribute("aria-expanded"), "true");
  desktopLink.focus();
  app.fireDocument("click", { target: app.footer });
  assert.equal(panel.hidden, true);
  assert.equal(app.document.activeElement, trigger);

  trigger.events.click();
  desktopLink.focus();
  app.controls.getBoundingClientRect = () => ({ right: 390 });
  app.fireWindow("resize");
  assert.equal(panel.hidden, true);
  assert.equal(app.document.activeElement, mobileToggle);

  mobileToggle.events.click();
  mobileLink.closest = (selector) => selector.includes("#mobile-navigation") ? mobilePanel : null;
  mobileLink.focus();
  app.controls.getBoundingClientRect = () => ({ right: 800 });
  app.fireWindow("resize");
  assert.equal(mobilePanel.hidden, true);
  assert.equal(panel.hidden, false);
  assert.equal(app.document.activeElement, desktopLink);
  app.fireDocument("keydown", { key: "Escape", preventDefault() {} });
  assert.equal(panel.hidden, true);
  assert.equal(trigger.getAttribute("aria-expanded"), "false");
  assert.equal(app.document.activeElement, trigger);
});

test("notification UI translates the existing route and preserves the Portuguese fallback", () => {
  for (const [query, language, title, heading] of [
    ["?lang=en", "en", "Manage notifications", "Manage your notifications"],
    ["?lang=es", "es-419", "Gestionar notificaciones", "Administra tus notificaciones"],
    ["?lang=unknown", "pt-BR", "Gerenciar notificações", "Gerencie suas notificações"],
  ]) {
    const nodes = [{ data: " Gerencie suas notificações " }, { data: " " }];
    const notice = Object.assign(element(), { href: CANONICAL_ORIGIN + "/privacidade-web-push/" });
    const events = {};
    const document = {
      documentElement: { lang: "pt-BR" }, title: "Gerenciar notificações | Rodrigo de Oliveira", body: {},
      addEventListener(name, listener) { events[name] = listener; },
      createTreeWalker() {
        let index = 0;
        return { nextNode() { return (this.currentNode = nodes[index++]); } };
      },
      querySelectorAll(selector) { return selector.startsWith("a[href=") ? [notice] : []; },
    };
    execute("web-push-language.js", {
      document, NodeFilter: { SHOW_TEXT: 4 }, URL, URLSearchParams, location: new URL(CANONICAL_ORIGIN + "/notificacoes/" + query),
    });
    events.DOMContentLoaded();
    assert.equal(document.documentElement.lang, language);
    assert.equal(document.title, title + " | Rodrigo de Oliveira");
    assert.equal(nodes[0].data, " " + heading + " ");
    assert.equal(notice.attrs.href, language === "pt-BR" ? undefined : "/privacidade-web-push/" + query);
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
  const trigger = node(), close = node(), native = node(), toggle = node(), help = node(), projectsHeading = node();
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
  const card = { id: "home-screen-install", hidden: true, events: {},
    nextElementSibling: { querySelector: (selector) => selector === "h2" ? projectsHeading : null },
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
  return { document, card, trigger, close, native, toggle, help, environment, environmentFallback, projectsHeading,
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

test("closing the inline invitation returns focus to the relevant part of the page", () => {
  const options = { navigator: { userAgent: "Mozilla/5.0 (iPhone) Safari/604.1" } };
  const automatic = installationCard(options);
  assert.equal(automatic.trigger.attrs["aria-controls"], automatic.card.id);
  assert.equal(automatic.trigger.attrs["aria-expanded"], "true");
  automatic.toggle.focus();
  automatic.card.events.keydown({ key: "Escape", preventDefault() {} });
  assert.equal(automatic.trigger.attrs["aria-expanded"], "false");
  assert.equal(automatic.projectsHeading.tabIndex, -1);
  assert.equal(automatic.document.activeElement, automatic.projectsHeading);

  const manual = installationCard(options);
  assert.equal(manual.card.hidden, false, "the automatic invitation is already open");
  manual.trigger.events.click();
  assert.equal(manual.document.activeElement, manual.toggle);
  manual.close.events.click();
  assert.equal(manual.document.activeElement, manual.trigger);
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
test("resume shell keeps its installed destinations and returns menu focus to the opener", () => {
  for (const [pathname, lang, offline] of [
    ["/curriculo/", "pt-BR", "/biblioteca-offline/"],
    ["/en/resume/", "en", "/en/offline-library/"],
    ["/es/curriculo/", "es-419", "/es/biblioteca-offline/"],
  ]) {
    const app = headerFixture({ pathname, lang, resume: true });
    execute("site.js", app.context);
    const panel = app.nodes.find((node) => node.id === "mobile-navigation");
    const nav = app.nodes.find((node) => node.className === "installed-nav");
    assert.equal(nav.children.length, 5);
    assert.equal(nav.children[3].href, pathname);
    assert.equal(nav.children[3].attrs["aria-current"], "page");
    assert.ok(panel.children.some((link) => link.href === offline));
    assert.ok(panel.querySelectorAll("a").some((link) => link.getAttribute("href") === pathname));
    const more = nav.children[4];
    more.events.click();
    assert.equal(more.attrs["aria-expanded"], "true");
    assert.equal(panel.hidden, false);
    assert.equal(app.document.activeElement, panel.children[0].querySelector("a"));
    app.fireDocument("keydown", { key: "Escape", preventDefault() {} });
    assert.equal(panel.hidden, true);
    assert.equal(more.attrs["aria-expanded"], "false");
    assert.equal(app.document.activeElement, more);
    more.events.click();
    more.events.click();
    assert.equal(panel.hidden, true);
    app.fireWindow("pageshow", { persisted: false });
  }
});

test("appearance retains explicit contrast and follows system color only in automatic mode", () => {
  const app = headerFixture({ systemContrast: true });
  app.fireDocument("DOMContentLoaded");
  const radio = app.nodes.find((node) => node.name === "portfolio-theme" && node.value === "system");
  const high = app.nodes.find((node) => node.id === "contrast-preference");
  assert.equal(app.root.dataset.theme, "dark");
  assert.equal(high.checked, true);
  radio.events.change();
  assert.equal(app.root.dataset.theme, "light");
  assert.equal(app.saved["portfolio-theme"], "system");
  high.checked = false;
  high.events.change();
  assert.equal(app.saved["portfolio-contrast"], "normal");
  const systemTheme = app.media.get("(prefers-color-scheme: dark)");
  systemTheme.matches = true;
  systemTheme.change();
  assert.equal(app.root.dataset.theme, "dark");
  assert.equal(app.root.dataset.contrast, "normal");
  app.saved["portfolio-contrast"] = "high";
  app.fireWindow("storage", { key: "portfolio-contrast", storageArea: {} });
  assert.equal(app.root.dataset.contrast, "normal");
  app.fireWindow("storage", { key: "portfolio-contrast", storageArea: app.storage });
  assert.equal(app.root.dataset.contrast, "high");
  app.saved["portfolio-contrast"] = "system";
  app.media.get("(prefers-contrast: more)").matches = false;
  app.fireWindow("pageshow", { persisted: true });
  assert.equal(app.root.dataset.contrast, "normal");
});

test("appearance works with unavailable storage or media in every layout", () => {
  for (const placement of ["header", "offline", "footer", "body"]) {
    const app = headerFixture({ lang: "es-419", placement, blocked: true, withMedia: false });
    app.fireDocument("DOMContentLoaded");
    const trigger = app.nodes.find((node) => node.id === "appearance-toggle");
    const high = app.nodes.find((node) => node.id === "contrast-preference");
    const host = placement === "header" ? app.controls : app[placement];
    assert.equal(trigger.attrs["aria-label"], "Apariencia");
    assert.equal(trigger.parentElement.parentElement, host);
    assert.equal(high.checked, false);
    high.checked = true;
    high.events.change();
    assert.equal(app.root.dataset.contrast, "high");
    app.fireWindow("pageshow", { persisted: true });
    assert.equal(app.root.dataset.contrast, "high");
  }
});
test("service worker registration is optional, secure and retries a transient failure", async () => {
  for (const mode of ["unsupported", "insecure", "success", "rejection", "policy"]) {
    let listener, options, calls = 0, retry;
    const window = { isSecureContext: mode !== "insecure", addEventListener(name, handler, config) {
      if (["pageshow", "online", "offline"].includes(name)) return;
      assert.equal(name, "load"); listener = handler; options = config;
    }, sessionStorage: { getItem: () => "1" } };
    if (mode === "policy") window.trustedTypes = { createPolicy() { throw new TypeError("policy rejected"); } };
    const document = { documentElement: { lang: "pt-BR", dataset: {} }, visibilityState: "visible",
      createElement(tag) {
        const node = { setAttribute() {} };
        if (tag === "img") Object.defineProperty(node, "src", { set() { setImmediate(() => node.onload?.()); } });
        return node;
      },
      querySelector() { return null; },
      addEventListener(name) {
      assert.equal(name, "visibilitychange");
    } };
    const navigator = mode === "unsupported" ? {} : { onLine: true, serviceWorker: { addEventListener() {}, register(url, config) {
      calls++; assert.equal(url, "/sw.js"); assert.equal(config.scope, "/");
      assert.equal(config.updateViaCache, "none");
      return mode === "rejection" && calls === 1 ? Promise.reject(Error("unavailable")) : Promise.resolve({ addEventListener() {} });
    } } };
    execute("pwa-register.js", { window, navigator, document,
      setTimeout(callback, delay) { assert.equal(delay, 5000); retry = callback; return 1; },
      clearTimeout() {},
    });
    if (mode === "policy") {
      assert.equal(document.documentElement.dataset.pwaWorkerDiagnostic, "policy-blocked");
      assert.equal(calls, 0);
      continue;
    }
    if (mode === "unsupported" || mode === "insecure") { assert.equal(listener, undefined); continue; }
    assert.equal(options.once, true);
    listener();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(calls, 1);
    if (mode === "rejection") {
      assert.equal(document.documentElement.dataset.pwaWorkerDiagnostic, "registration-failed");
      retry();
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(calls, 2);
    }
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
      active: {}, waiting, addEventListener(name, handler) { registrationEvents[name] = handler; }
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
    const startInstallation = () => {
      let stateChange;
      const installing = {
        state: "installing",
        addEventListener(_, handler) { stateChange = handler; },
        removeEventListener() { stateChange = undefined; }
      };
      registration.installing = installing;
      registrationEvents.updatefound();
      return (state) => {
        installing.state = state;
        stateChange();
      };
    };
    registration.waiting = null;
    const finishSuperseded = startInstallation();
    const finishReplacement = startInstallation();
    const previousMessage = body.children.at(-1).children[0].textContent;
    finishSuperseded("redundant");
    assert.equal(body.children.at(-1).children[0].textContent, previousMessage,
      "a superseded install must not show a failure while another installs");
    registration.installing = null;
    finishReplacement("redundant");
    const failure = body.children.at(-1);
    assert.ok(failure.children[0].textContent.includes(lang === "en" ? "failed" : lang === "es-419" ? "Falló" : "falhou"));
    registration.waiting = waiting;
    startInstallation()("installed");
    assert.equal(failure.removed, true);
    const recovered = body.children.at(-1);
    assert.equal(recovered.children[0].textContent, expected);
    startInstallation()("redundant");
    assert.equal(recovered.removed, undefined, "a later failed install preserves a valid waiting update");
    assert.equal(recovered.children[1].removed, undefined);
    recovered.children[2].events.click();
    assert.equal(recovered.removed, true);
  }
});

async function offlineFixture(pathname, { article = false, unavailable = false, savedArticle, storage } = {}) {
  const asset = "/assets/brand/android-icon-192x192.png";
  const responses = new Map();
  let index = null, root;
  const worker = { requests: 0, fails: false };
  const events = {};
  const notifications = [];
  const blockedVerifications = [];
  const documentEvents = {};
  let scheduledCheck;
  let cacheUnavailable = unavailable;
  let verificationUnavailable = false;
  const makeNode = (tag) => ({
    tag, children: [], events: {}, attrs: {},
    classList: { add() {}, toggle() {} },
    get firstElementChild() { return this.children[0]; },
    get childElementCount() { return this.children.length; },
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
  const storagePanel = makeNode("section");
  const storageButton = makeNode("button");
  const storageStatus = makeNode("p");
  storageStatus.dataset = { default: "best effort", granted: "granted", denied: "denied", error: "error" };
  storagePanel.querySelector = (selector) => selector === "button" ? storageButton : storageStatus;
  storagePanel.hidden = storageButton.hidden = true;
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
    documentElement: { lang: "pt-BR", dataset: {} }, body, title: "Local study", hidden: false, activeElement: body, readyState: "loading",
    addEventListener(name, handler) { documentEvents[name] = handler; },
    createElement: makeNode,
    createElementNS: (_, tag) => makeNode(tag),
    createDocumentFragment: () => makeNode("fragment"),
    querySelector(selector) {
      if (savedArticle) {
        if (selector === "[data-pwa-library]") return body;
        if (selector === "[data-pwa-saved]") return savedList;
        if (selector === "[data-pwa-saved-status]") return savedStatus;
        if (selector === "[data-persistent-storage]") return storagePanel;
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
  const navigator = { storage, serviceWorker: { addEventListener(name, handler) { worker[name] = handler; },
    controller: { postMessage(message, ports) {
    assert.equal(message.path, pathname);
    assert.deepEqual(Array.from(message.assets), [asset]);
    worker.requests += 1;
    if (!worker.fails) {
      responses.set(pathname, true);
      responses.set(asset, true);
    }
    setImmediate(() => ports[0].postMessage({ type: "PWA_SAVE_RESULT", ok: !worker.fails, bytes: 120, reason: worker.reason }));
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
      dispatchEvent(event) { notifications.push(event.type); },
      authorialReading: savedArticle && {
        read: () => readingRecord, progressText: (record) => String(record.percent),
        continueHash: "#continue-reading", continueReading: "Continuar de onde parei",
        onProgressChange(handler) { events.progress = handler; },
        async verifiedCopies() {
          const blocked = blockedVerifications.shift();
          if (blocked) await blocked();
          if (cacheUnavailable || verificationUnavailable) return null;
          const revision = responses.get(savedArticle);
          return new Map(revision && responses.has(asset) ? [[savedArticle, revision]] : []);
        },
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
    URL, Response, performance, Event
  };
  execute("contrast.js", context);
  execute("offline-reading.js", context);
  await new Promise(resolve => setImmediate(resolve));
  return { asset, responses, hero, slots, context, worker, events, documentEvents, savedList, savedStatus, notifications,
    storagePanel, storageButton, storageStatus,
    setReadingRecord: (value) => { readingRecord = value; }, nextCopyCheck: () => scheduledCheck,
    setCacheUnavailable: (value) => { cacheUnavailable = value; },
    setVerificationUnavailable: (value) => { verificationUnavailable = value; },
    blockNextVerification() {
      let entered;
      let release;
      const ready = new Promise((resolve) => { entered = resolve; });
      const wait = new Promise((resolve) => { release = resolve; });
      blockedVerifications.push(() => { entered(); return wait; });
      return { ready, release };
    },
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
  assert.equal(top.attrs["aria-label"], "Salvar para ler offline");
  const saving = top.events.click();
  assert.equal(end.attrs["aria-disabled"], "true");
  await end.events.click();
  await saving;
  assert.equal(view.worker.requests, 1);
  assert.equal(view.index().length, 1);
  assert.equal(top.attrs["aria-label"], "Remover cópia offline");
  assert.equal(end.attrs["aria-label"], "Remover cópia offline");
  assert.equal(topStatus.textContent, "Disponível para leitura offline.");
  assert.equal(endStatus.textContent, "");
  await list.children[0].children[1].events.click();
  assert.equal(end.focused, true);
  assert.equal(top.attrs["aria-label"], "Salvar para ler offline");
  assert.equal(endStatus.textContent, "Removido da leitura offline.");
  assert.equal(view.responses.has(pathname), false);
  assert.deepEqual(view.index(), []);

  view.worker.fails = true;
  await end.events.click();
  assert.equal(view.worker.requests, 2);
  assert.equal(top.attrs["aria-label"], "Salvar para ler offline");
  assert.match(endStatus.textContent, /Não foi possível/);
  view.worker.reason = "revision";
  await end.events.click();
  assert.equal(endStatus.textContent, "Ative a atualização do PWA antes de salvar esta edição.");
  view.events.pageshow({ persisted: true });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(end.attrs["aria-label"], "Salvar para ler offline");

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

test("verification timeout preserves the copy and focus and allows two retries", async () => {
  const article = "/artigos/eventos/";
  const view = await offlineFixture("/biblioteca-offline/", { savedArticle: article });
  const controls = () => view.savedList.children[0].children;
  controls()[0].focus();
  view.setVerificationUnavailable(true);
  await view.nextCopyCheck()();
  assert.equal(controls()[0].tag, "span");
  assert.match(controls()[0].textContent, /Não foi possível confirmar/);
  assert.equal(view.context.document.activeElement, controls()[1]);
  assert.equal(view.responses.has(article), true);
  await view.nextCopyCheck()();
  await view.nextCopyCheck()();
  assert.equal(view.nextCopyCheck(), undefined);
  view.setVerificationUnavailable(false);
  await view.events.focus();
  assert.equal(controls()[0].tag, "a");
  assert.equal(view.context.document.activeElement, controls()[1]);
  await controls()[1].events.click();
  assert.deepEqual(view.notifications, ["pwa-saved-pages-change"]);
});

test("the library requests persistence only for a confirmed copy after an explicit action", async () => {
  const path = "/biblioteca-offline/";
  const savedArticle = "/artigos/eventos/";
  let requests = 0;
  const persist = async () => { requests += 1; return true; };
  for (const [storage, status, hidden] of [
    [{ persist }, undefined, true],
    [{ persisted: async () => true, persist }, "granted", true],
    [{ persisted: async () => false }, "best effort", true],
    [{ persisted: async () => { throw new Error("Fixture"); }, persist }, "error", true],
  ]) {
    const view = await offlineFixture(path, { savedArticle, storage });
    assert.equal(view.storageButton.hidden, hidden);
    assert.equal(view.storageStatus.textContent, status);
    assert.equal(requests, 0);
  }
  for (const [settle, status] of [
    [() => true, "granted"], [() => false, "denied"], [() => { throw new Error("Fixture"); }, "error"],
  ]) {
    requests = 0;
    const view = await offlineFixture(path, { savedArticle, storage: {
      persisted: async () => false,
      persist: async () => { requests += 1; return settle(); },
    } });
    assert.equal(view.storageButton.hidden, false);
    assert.equal(requests, 0);
    view.storageButton.focus();
    await Promise.all([view.storageButton.events.click(), view.storageButton.events.click()]);
    assert.equal(requests, 1);
    assert.equal(view.storageButton.hidden, true);
    assert.equal(view.storageStatus.textContent, status);
    assert.equal(view.context.document.activeElement, view.storageStatus);
    view.responses.delete(savedArticle);
    await view.events.focus();
    assert.equal(view.storagePanel.hidden, true);
    assert.equal(requests, 1);
  }
});

test("a superseded confirmation cannot request persistent storage", async () => {
  const savedArticle = "/artigos/eventos/";
  let requests = 0;
  const view = await offlineFixture("/biblioteca-offline/", { savedArticle, storage: {
    persisted: async () => false,
    persist: async () => { requests += 1; return true; },
  } });
  const first = view.blockNextVerification();
  const clicked = view.storageButton.events.click();
  await first.ready;
  const next = view.blockNextVerification();
  const refreshed = view.events.focus();
  await next.ready;
  first.release();
  await clicked;
  assert.equal(requests, 0);
  view.responses.delete(savedArticle);
  next.release();
  await refreshed;
  assert.equal(view.storagePanel.hidden, true);
});


test("RSS copy announces success and selects the fallback only when needed", async () => {
  const button = element();
  const address = Object.assign(element(), {
    value: "https://rodrioliveira.com/en/articles/feed.xml",
    focus() { this.focused = true; },
    select() { this.selected = true; },
  });
  const fallback = Object.assign(element(), { querySelector: () => address });
  const status = Object.assign(element(), { dataset: { copied: "Address copied.", copyFailed: "Copy the address." } });
  const feed = { querySelector: (selector) =>
    ({ button, "[data-rss-fallback]": fallback, "[role=status]": status })[selector] };
  const written = [];
  const navigator = { clipboard: { async writeText(value) { written.push(value); } } };
  const context = vm.createContext({ feed, navigator });
  execute("site.js", context);
  vm.runInContext("mountRssCopy(feed)", context);
  assert.equal(button.hidden, false);
  assert.equal(fallback.hidden, true);
  await button.events.click();
  assert.deepEqual(written, [address.value]);
  assert.equal(status.textContent, "Address copied.");
  assert.equal(fallback.hidden, true);

  navigator.clipboard = undefined;
  await button.events.click();
  assert.equal(status.textContent, "Copy the address.");
  assert.equal(fallback.hidden, false);
  assert.equal(fallback.open, true);
  assert.equal(address.focused && address.selected, true);
});

test("installed PDF waits for a new gesture, saves the original bytes and handles errors", async () => {
  const filename = "rodrigo-de-oliveira.pdf";
  const download = Object.assign(element(), { href: CANONICAL_ORIGIN + "/en/resume/" + filename, download: filename });
  const siteHeader = element();
  const messages = [];
  const downloads = [];
  const activeTimers = new Map();
  let timerId = 0;
  let pdfPort;
  const shared = [];
  const navigator = {
    userActivation: { isActive: false },
    canShare: () => true,
    async share({ files }) { shared.push(files[0]); },
    serviceWorker: { controller: {
      postMessage(message, [port]) {
        messages.push(message.type);
        pdfPort = port;
      },
    } },
  };
  const context = vm.createContext({
    download, siteHeader, navigator, MessageChannel, File, Blob, ArrayBuffer, Error,
    window: {
      addEventListener() {},
      setTimeout(callback) { activeTimers.set(++timerId, callback); return timerId; },
      clearTimeout(id) { activeTimers.delete(id); },
    },
    URL: {
      createObjectURL(blob) { downloads.push(blob); return "blob:fixture"; },
      revokeObjectURL(url) { downloads.push(url); },
    },
  });
  execute("site.js", context);
  context.document = {
    createElement: (tag) => Object.assign(element(),
      tag === "a" ? { download: "", click() { downloads.push(this.download); } } : {}),
  };
  const button = vm.runInContext("mountResumeSave(download, siteHeader, SITE_LANGUAGE_LABELS.en)", context);
  const feedback = siteHeader.next;
  assert.equal(button.textContent, "Save PDF");
  assert.equal(button.hidden, true);
  const action = button.events.click({});
  assert.deepEqual(messages, ["PWA_RESUME_PDF"]);
  let prevented = false;
  await button.events.click({ preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  const bytes = new TextEncoder().encode("%PDF-1.7 fixture").buffer;
  pdfPort.postMessage(bytes, [bytes]);
  pdfPort.close();
  await action;
  assert.equal(shared.length, 0);
  assert.equal(button.dataset.resumeDownload, undefined);
  assert.match(feedback.textContent, /PDF ready/);

  navigator.userActivation.isActive = true;
  await button.events.click({});
  assert.equal(feedback.textContent, "");
  assert.equal(shared[0].name, filename);
  assert.equal(shared[0].type, "application/pdf");
  assert.equal(await shared[0].text(), "%PDF-1.7 fixture");
  assert.equal(button.dataset.resumeDownload, download.href);
  navigator.share = async () => { throw new DOMException("Dismissed", "AbortError"); };
  await button.events.click({});
  assert.equal(feedback.textContent, "");

  navigator.canShare = () => false;
  await button.events.click({});
  assert.equal(downloads[1], filename);
  assert.equal(downloads[0].type, "application/octet-stream");
  assert.equal(await downloads[0].text(), "%PDF-1.7 fixture");
  for (const callback of activeTimers.values()) callback();
  assert.equal(downloads[2], "blob:fixture");

  navigator.onLine = false;
  navigator.serviceWorker.controller = null;
  const offlineButton = vm.runInContext("mountResumeSave(download, siteHeader, SITE_LANGUAGE_LABELS.en)", context);
  await offlineButton.events.click({});
  assert.match(siteHeader.next.textContent, /Connect to the internet/);
  navigator.onLine = true;
  await offlineButton.events.click({});
  assert.match(siteHeader.next.textContent, /Could not prepare/);
  navigator.serviceWorker.controller = { postMessage() { throw new Error("Worker changed"); } };
  await offlineButton.events.click({});
  assert.match(siteHeader.next.textContent, /Could not prepare/);
});
