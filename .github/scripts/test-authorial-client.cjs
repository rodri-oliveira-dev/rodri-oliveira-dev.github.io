"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const filename = path.resolve(__dirname, "../../assets/js/authorial.js");
const source = fs.readFileSync(filename, "utf8");

function element(fields = {}) {
  return {
    hidden: true,
    handlers: {},
    addEventListener(name, handler) { this.handlers[name] = handler; },
    focus() { this.focused = true; },
    select() { this.selected = true; },
    ...fields,
  };
}

function loadNarration(voices, { text = ["Primer segmento."], supported = true } = {}) {
  const controls = {};
  const timers = new Map();
  const pageEvents = {};
  const heading = {};
  const body = { contains: (node) => node === heading };
  const layout = { dataset: {}, before: (details) => { controls.details = details; } };
  const reading = { querySelector: (selector) => ({ ".authorial-body": body, ".authorial-text-layout": layout })[selector] };
  const document = {
    documentElement: { lang: "es-419" },
    querySelector: (selector) => selector === ".authorial-reading" ? reading : null,
    querySelectorAll: () => [],
    createElement: () => {
      const attributes = {};
      const children = [];
      return element({ attributes, children, textContent: "", open: false,
        append: (...nodes) => children.push(...nodes), setAttribute: (name, value) => { attributes[name] = value; } });
    },
    createTreeWalker: () => {
      let cursor = -1;
      return {
        get currentNode() { return { nodeType: 3, data: text[cursor], parentElement: { closest: () => heading } }; },
        nextNode: () => ++cursor < text.length,
      };
    },
  };
  const utterances = [];
  const voiceEvents = new Map();
  const synth = { getVoices: () => voices, speak: (item) => utterances.push(item), cancels: 0, cancel() { this.cancels++; },
    addEventListener: (name, handler) => voiceEvents.set(name, handler),
    removeEventListener: (name) => voiceEvents.delete(name),
  };
  const window = {
    speechSynthesis: synth,
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    addEventListener: (name, handler) => { pageEvents[name] = handler; },
  };
  if (!supported) delete window.SpeechSynthesisUtterance;
  vm.runInNewContext(source, { document, navigator: {}, window, NodeFilter: { SHOW_TEXT: 4, SHOW_ELEMENT: 1 },
    Node: { TEXT_NODE: 3 },
    setTimeout: (callback, delay) => { timers.set(callback, delay); return callback; },
    clearTimeout: (callback) => timers.delete(callback),
  }, { filename });
  assert.equal(layout.dataset.narrationReady, "");
  const [, panel, status] = controls.details.children;
  const [primary, stop] = panel.children;
  controls.details.open = true;
  controls.details.handlers.toggle?.();
  return { utterances, synth, panel, primary, stop, status, timers, pageEvents, voiceEvents };
}

test("narration refuses remote and incompatible voices, including a remote exact match", () => {
  const voices = [{ lang: "es-419", localService: false, default: true }, { lang: "en", localService: true }];
  const { primary, panel, status, utterances } = loadNarration(voices);
  assert.equal(panel.hidden, true);
  assert.match(status.textContent, /No hay una voz local/);
  primary.handlers.click();
  assert.deepEqual(utterances, []);
});

test("narration without an engine offers an explanation and no playback controls", () => {
  const { panel, status, primary } = loadNarration([], { supported: false });
  assert.equal(primary, undefined);
  assert.equal(panel.hidden, true);
  assert.equal(status.textContent, "Este navegador no ofrece narración.");
});

test("narration clears a silent engine and invalidates late callbacks before retry", () => {
  const variant = { lang: "es-MX", voiceURI: "variant", localService: true, default: true };
  const exact = { lang: "es-419", voiceURI: "exact", localService: true };
  const { primary, status, utterances, synth, timers, pageEvents } = loadNarration([variant, exact]);
  assert.deepEqual(utterances, []);
  primary.handlers.click();
  assert.equal(utterances[0].voice, exact);
  assert.equal(utterances[0].text, "Primer segmento.");
  const late = utterances[0].onend;
  const [[timeout, delay]] = timers.entries();
  assert.equal(delay, 90_000);
  timeout();
  assert.equal(synth.cancels, 1);
  assert.match(status.textContent, /No se pudo narrar/);
  primary.handlers.click();
  late();
  assert.equal(utterances.length, 2);
  assert.equal(primary.textContent, "Pausar");
  pageEvents.pagehide();
  assert.equal(synth.cancels, 2);
  assert.equal(timers.size, 0);
});

test("narration advances after each segment and uses the chosen rate after a pause", () => {
  const voice = { lang: "es-MX", voiceURI: "variant", localService: true };
  const prose = "Esta frase termina aquí. ".repeat(13);
  const { primary, panel, stop, status, utterances, synth, pageEvents, voiceEvents } = loadNarration([voice], { text: [prose] });
  primary.handlers.click();
  assert.equal(utterances.length, 1);
  const first = utterances[0].text;
  assert.ok(first.length <= 220 && first.endsWith("aquí."));
  assert.equal(utterances[0].voice, voice);
  primary.handlers.click();
  assert.equal(primary.textContent, "Reanudar");
  const rate = panel.children[2].children[1];
  rate.value = "1.5";
  primary.handlers.click();
  assert.deepEqual([utterances[1].text, utterances[1].rate], [first, 1.5]);
  utterances[1].onend();
  utterances[2].onend();
  assert.equal(status.textContent, "Narración terminada.");
  stop.handlers.click();
  assert.equal(synth.cancels, 1);
  pageEvents.pagehide();
  assert.equal(voiceEvents.has("voiceschanged"), false);
  pageEvents.pageshow({ persisted: true });
  assert.equal(voiceEvents.has("voiceschanged"), true);
  assert.equal(utterances.length, 3);
});

test("a local voice that disappears cancels the active session without speaking a fallback", () => {
  const voice = { lang: "es-419", voiceURI: "exact", localService: true };
  const fallback = { lang: "es-MX", voiceURI: "variant", localService: true };
  const voices = [];
  const { primary, utterances, status, synth, voiceEvents } = loadNarration(voices);
  voices.push(voice, fallback);
  voiceEvents.get("voiceschanged")();
  primary.handlers.click();
  voices.shift();
  voiceEvents.get("voiceschanged")();
  assert.equal(synth.cancels, 1);
  assert.equal(utterances.length, 1);
  assert.match(status.textContent, /No se pudo narrar/);
  primary.handlers.click();
  assert.equal(utterances[1].voice, fallback);
});

function load({ cards = [], nativeShare, clipboard, codeText } = {}) {
  const search = element({ value: "" });
  const topic = element({ value: "" });
  const controls = element();
  const empty = element();
  const share = element();
  const copy = element();
  const url = element({ value: "https://rodrioliveira.com/artigos/teste/" });
  const status = element({ textContent: "", dataset: { copied: "URL copiada.", copyHelp: "Selecione a URL." } });
  const code = { textContent: codeText, parentElement: element() };
  const codeStatus = element({ textContent: "", dataset: { copied: "Code copied.", copyHelp: "Copy selected code." } });
  const codeSelectors = { "pre > code": code, "[role='status']": codeStatus };
  const block = { querySelector(selector) { return codeSelectors[selector] ?? null; } };
  const copyCode = element({ closest(selector) { return selector === ".authorial-code" ? block : null; } });
  const selection = {
    ranges: [{}],
    removeAllRanges() { this.ranges.length = 0; },
    addRange(range) { this.ranges.push(range); },
  };
  const range = { selectNodeContents(node) { this.node = node; } };
  const selectors = {
    "#article-search": search,
    "#article-tag": topic,
    ".authorial-controls": controls,
    ".authorial-no-results": empty,
    "[data-share]": share,
    "[data-copy]": copy,
    "#share-url": url,
    "[data-share-status]": status,
  };
  const document = {
    title: "Artigo de teste",
    querySelector(selector) { return selectors[selector] ?? null; },
    querySelectorAll(selector) {
      if (selector === ".authorial-list .authorial-card") return cards;
      if (selector === "[data-copy-code]" && codeText !== undefined) return [copyCode];
      return [];
    },
    createRange() { return range; },
  };
  const navigator = {};
  const list = {
    children: [...cards],
    get firstElementChild() { return this.children[0]; },
    insertBefore(card, before) {
      this.children.splice(this.children.indexOf(card), 1);
      this.children.splice(before ? this.children.indexOf(before) : this.children.length, 0, card);
    },
  };
  for (const card of cards) {
    card.querySelector = () => null;
    card.querySelectorAll = () => [];
    card.parentElement = list;
    Object.defineProperty(card, "nextElementSibling", { get: () => list.children[list.children.indexOf(card) + 1] });
  }
  if (nativeShare) navigator.share = nativeShare;
  if (clipboard) navigator.clipboard = clipboard;
  const window = { getSelection() { return selection; } };
  vm.runInNewContext(source, { document, navigator, window }, { filename });
  return { search, topic, controls, empty, share, copy, url, status, cards, code, copyCode, codeStatus, selection };
}

test("localized search and tags filter only rendered cards and expose an empty result", () => {
  const cards = [
    element({ textContent: "Arquitetura prática", dataset: { tags: "arquitetura sistemas" } }),
    element({ textContent: "Sistemas resilientes", dataset: { tags: "sistemas" } }),
  ];
  const view = load({ cards });
  assert.equal(view.controls.hidden, false);
  view.search.value = "ARQUITETURA";
  view.search.handlers.input();
  assert.deepEqual(cards.map((card) => card.hidden), [false, true]);
  assert.equal(view.empty.hidden, true);
  view.topic.value = "sistemas";
  view.topic.handlers.change();
  assert.deepEqual(cards.map((card) => card.hidden), [false, true]);
  view.search.value = "não encontrado";
  view.search.handlers.input();
  assert.deepEqual(cards.map((card) => card.hidden), [true, true]);
  assert.equal(view.empty.hidden, false);
  view.search.value = "";
  view.search.handlers.input();
  assert.deepEqual(cards.map((card) => card.hidden), [false, false]);
});

test("native sharing uses the canonical URL and clipboard confirms a copied URL", async () => {
  let payload;
  let copied;
  const view = load({
    nativeShare: async (value) => { payload = value; },
    clipboard: { writeText: async (value) => { copied = value; } },
  });
  assert.equal(view.share.hidden, false);
  assert.equal(view.copy.hidden, false);
  await view.share.handlers.click();
  assert.equal(payload.title, "Artigo de teste");
  assert.equal(payload.url, view.url.value);
  await view.copy.handlers.click();
  assert.equal(copied, view.url.value);
  assert.equal(view.status.textContent, "URL copiada.");
});

test("share dismissal is harmless and failed clipboard selects the visible URL", async () => {
  const view = load({
    nativeShare: async () => { throw new Error("dismissed"); },
    clipboard: { writeText: async () => { throw new Error("unavailable"); } },
  });
  await view.share.handlers.click();
  assert.equal(view.status.textContent, "");
  await view.copy.handlers.click();
  assert.equal(view.url.focused, true);
  assert.equal(view.url.selected, true);
  assert.equal(view.status.textContent, "Selecione a URL.");
});

test("missing optional browser APIs preserve copying and do not expose native sharing", async () => {
  const view = load();
  assert.equal(view.share.hidden, true);
  assert.equal(view.copy.hidden, false);
  await view.copy.handlers.click();
  assert.equal(view.url.selected, true);
  assert.equal(view.status.textContent, "Selecione a URL.");
});

test("code copy sends the untouched snippet and announces localized confirmation", async () => {
  const codeText = '\n\tconst label = "<example>";  \n\n';
  let copied;
  const view = load({ codeText, clipboard: { writeText: async (value) => { copied = value; } } });
  assert.equal(view.copyCode.hidden, false);
  await view.copyCode.handlers.click();
  assert.equal(copied, codeText);
  assert.equal(view.codeStatus.textContent, "Code copied.");
  assert.equal(view.code.parentElement.focused, undefined);
  assert.equal(view.status.textContent, "");
});

test("code copy focuses and selects only code when the clipboard rejects the request", async () => {
  const view = load({ codeText: "\tvalue\n", clipboard: { writeText: async () => { throw new Error("denied"); } } });
  await view.copyCode.handlers.click();
  assert.equal(view.code.parentElement.focused, true);
  assert.equal(view.selection.ranges.length, 1);
  assert.equal(view.selection.ranges[0].node, view.code);
  assert.equal(view.codeStatus.textContent, "Copy selected code.");
});
