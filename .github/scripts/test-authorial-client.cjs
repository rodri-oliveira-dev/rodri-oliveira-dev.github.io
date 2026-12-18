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
