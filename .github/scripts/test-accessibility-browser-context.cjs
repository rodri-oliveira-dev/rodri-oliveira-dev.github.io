const assert = require("node:assert/strict");
const { test } = require("node:test");
const { withBrowserContext } = require("./accessibility-browser-context.cjs");

function fixture(closeError) {
  let closed = 0;
  const context = { async close() { closed += 1; if (closeError) throw closeError; } };
  return { context, browser: { async createBrowserContext() { return context; } }, closed: () => closed };
}

test("returns the measurement and closes its context once", async () => {
  const f = fixture();
  const measurement = { result: "ok" };
  assert.equal(await withBrowserContext(f.browser, async (context) => {
    assert.equal(context, f.context);
    return measurement;
  }), measurement);
  assert.equal(f.closed(), 1);
});

test("preserves a navigation or measurement error when close also fails", async () => {
  const primary = new Error("navigation failed");
  const f = fixture(new Error("context close failed"));
  await assert.rejects(withBrowserContext(f.browser, async () => { throw primary; }), (error) => error === primary);
  assert.equal(f.closed(), 1);
});

test("preserves the primary error when cleanup succeeds", async () => {
  const primary = new Error("measurement failed");
  const f = fixture();
  await assert.rejects(withBrowserContext(f.browser, async () => { throw primary; }), (error) => error === primary);
  assert.equal(f.closed(), 1);
});

test("propagates cleanup failure when the measurement succeeds", async () => {
  const cleanup = new Error("context close failed");
  const f = fixture(cleanup);
  await assert.rejects(withBrowserContext(f.browser, async () => "ok"), (error) => error === cleanup);
  assert.equal(f.closed(), 1);
});
