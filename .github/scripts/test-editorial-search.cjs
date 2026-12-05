const test = require("node:test");
const assert = require("node:assert/strict");

function entry(title, platform, summary) {
  return {
    hidden: false,
    querySelector(selector) {
      const text = {
        h2: title,
        ".editorial-meta span": platform,
        "h2 + p": summary
      }[selector];
      return text === undefined ? null : { textContent: text };
    }
  };
}

function mount(entries, ready = true) {
  const field = { value: "", listeners: {}, addEventListener(type, listener) { this.listeners[type] = listener; } };
  const wrapper = { hidden: true };
  const empty = { hidden: true };
  global.document = {
    querySelector(selector) {
      return ready ? {
        "#publication-search": field,
        ".editorial-search": wrapper,
        ".editorial-no-results": empty
      }[selector] : null;
    },
    querySelectorAll() { return entries; }
  };
  const script = require.resolve("../../assets/js/editorial-search.js");
  delete require.cache[script];
  require(script);
  delete global.document;
  return { field, wrapper, empty };
}

test("editorial search matches title, source and summary without accents or case", () => {
  const entries = [entry("Arquitetura e decisões", "LinkedIn", "Resumo técnico"),
    entry("Validation in DDD", "DEV Community", "Domain rules")];
  const { field, wrapper, empty } = mount(entries);
  assert.equal(wrapper.hidden, false);
  field.value = "  DECISOES  ";
  field.listeners.input();
  assert.deepEqual(entries.map((item) => item.hidden), [false, true]);
  field.value = "dev community";
  field.listeners.input();
  assert.deepEqual(entries.map((item) => item.hidden), [true, false]);
  field.value = "resumo";
  field.listeners.input();
  assert.deepEqual(entries.map((item) => item.hidden), [false, true]);
  field.value = "";
  field.listeners.input();
  assert.deepEqual(entries.map((item) => item.hidden), [false, false]);
  assert.equal(empty.hidden, true);
});

test("editorial search shows a localized empty state only when no entry matches", () => {
  const entries = [entry("Architecture", "Hashnode", "")];
  const { field, empty } = mount(entries);
  field.value = "unavailable";
  field.listeners.input();
  assert.equal(entries[0].hidden, true);
  assert.equal(empty.hidden, false);
  field.value = "hashnode";
  field.listeners.input();
  assert.equal(empty.hidden, true);
});

test("editorial search leaves the static list intact when controls are absent", () => {
  const entries = [entry("Architecture", "Hashnode", "")];
  mount(entries, false);
  assert.equal(entries[0].hidden, false);
  const noEntries = mount([]);
  assert.equal(noEntries.wrapper.hidden, true);
  assert.equal(noEntries.field.listeners.input, undefined);
});
