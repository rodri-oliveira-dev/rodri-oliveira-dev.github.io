const { test } = require("node:test");
const assert = require("node:assert/strict");
const full = require("../../.pa11yci.cjs");
const modulePath = require.resolve("./pa11y-editorial.cjs");

function select(urls) {
  const previous = process.env.EDITORIAL_URLS;
  try {
    if (urls === undefined) delete process.env.EDITORIAL_URLS;
    else process.env.EDITORIAL_URLS = JSON.stringify(urls);
    delete require.cache[modulePath];
    return require(modulePath);
  } finally {
    if (previous === undefined) delete process.env.EDITORIAL_URLS;
    else process.env.EDITORIAL_URLS = previous;
  }
}

test("editorial scope keeps full Pa11y defaults, runner set and exact local URLs", () => {
  const urls = ["http://127.0.0.1:8080/en/", "http://127.0.0.1:8080/en/publications/"];
  const result = select(urls);
  assert.deepEqual(result.defaults, full.defaults);
  assert.deepEqual(result.urls, urls);
  assert.equal(result.defaults.standard, "WCAG2AA");
  assert.deepEqual(result.defaults.runners, ["axe", "htmlcs"]);
  assert.ok(full.urls.length > urls.length);
});

test("empty, duplicate, external, unknown and noneditorial URLs cannot reduce scope", () => {
  const home = "http://127.0.0.1:8080/";
  for (const urls of [undefined, null, [], [home, home], ["https://example.invalid/"],
    ["http://127.0.0.1:8080/servicos/"], ["http://127.0.0.1:8080/unknown/"], home]) {
    assert.throws(() => select(urls), /Invalid proven editorial accessibility scope/);
  }
});
