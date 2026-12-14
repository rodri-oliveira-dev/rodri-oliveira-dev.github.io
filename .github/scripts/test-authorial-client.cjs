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

function load({ cards = [], nativeShare, clipboard } = {}) {
  const search = element({ value: "" });
  const topic = element({ value: "" });
  const controls = element();
  const empty = element();
  const share = element();
  const copy = element();
  const url = element({ value: "https://rodrioliveira.com/artigos/teste/" });
  const status = element({ textContent: "", dataset: { copied: "URL copiada.", copyHelp: "Selecione a URL." } });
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
    querySelectorAll(selector) { return selector === ".authorial-list .authorial-card" ? cards : []; },
  };
  const navigator = {};
  if (nativeShare) navigator.share = nativeShare;
  if (clipboard) navigator.clipboard = clipboard;
  vm.runInNewContext(source, { document, navigator }, { filename });
  return { search, topic, controls, empty, share, copy, url, status, cards };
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
