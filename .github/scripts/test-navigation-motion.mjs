import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";

function fixture(t, { legacy = false } = {}) {
  const calls = [];
  const rootClasses = new Set();
  let listener;
  const register = (event, handler) => { listener = handler ?? event; };
  let reduced = false;
  const tokens = new Map([
    ["--motion-normal", "180ms"], ["--motion-slow", "250ms"], ["--motion-offset", "4px"],
  ]);

  const animate = (panel, keyframes, options) => {
    let complete;
    let fail;
    const animation = {
      cancelled: false,
      cancel() { this.cancelled = true; },
      then(resolve, reject) {
        complete = resolve;
        fail = reject;
      },
      finish() { complete(); },
      reject() { fail(new Error("Animation interrupted")); },
    };
    calls.push({ panel, keyframes, options, animation });
    return animation;
  };

  const globals = {
    Motion: { animate },
    matchMedia: (query) => {
      assert.equal(query, "(prefers-reduced-motion: reduce)");
      // A browser can return a fresh value before older query handles reflect
      // the change. A disclosure must use the preference at activation time.
      return { matches: reduced, [legacy ? "addListener" : "addEventListener"]: register };
    },
    document: { documentElement: { classList: { contains: (name) => rootClasses.has(name) } } },
    getComputedStyle: () => ({ getPropertyValue: (name) => tokens.get(name) || "" }),
  };
  for (const [name, value] of Object.entries(globals)) {
    const previous = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, configurable: true });
    t.after(() => {
      if (previous) Object.defineProperty(globalThis, name, previous);
      else delete globalThis[name];
    });
  }

  return {
    calls, tokens, rootClasses,
    panel: (menu = false) => ({
      hidden: false,
      classList: { contains: (name) => menu && name === "mobile-nav-panel" },
    }),
    setReduced(value) {
      reduced = value;
      listener();
    },
  };
}

test("disclosure animation uses screen tokens and cancels the previous playback on close or reopen", async (t) => {
  const view = fixture(t);
  const { updateNavigationMotion } = await import("../../assets/js/navigation-motion.mjs");
  const menu = view.panel(true);
  const picker = view.panel();

  updateNavigationMotion(menu, false);
  menu.hidden = true;
  updateNavigationMotion(menu, true);
  assert.equal(view.calls.length, 0);

  menu.hidden = false;
  view.rootClasses.add("pwa-bottom-nav");
  updateNavigationMotion(menu, true);
  updateNavigationMotion(picker, true);
  const [bottom, selector] = view.calls;
  assert.deepEqual(bottom.keyframes, { opacity: [0.9, 1], transform: ["translateY(4px)", "translateY(0)"] });
  assert.equal(bottom.options.duration, 0.25);
  assert.equal(selector.keyframes.transform[0], "translateY(-4px)");
  assert.equal(selector.options.duration, 0.18);

  updateNavigationMotion(menu, true);
  assert.equal(bottom.animation.cancelled, true);
  await setImmediate();
  bottom.animation.finish();
  await setImmediate();
  updateNavigationMotion(menu, false);
  assert.equal(view.calls[2].animation.cancelled, true, "a stale completion leaves the replacement cancellable");

  selector.animation.finish();
  await setImmediate();
  updateNavigationMotion(picker, false);
  assert.equal(selector.animation.cancelled, false, "closing a completed animation has no playback to cancel");

  view.tokens.delete("--motion-normal");
  updateNavigationMotion(picker, true);
  assert.equal(view.calls.length, 3);
  view.tokens.set("--motion-normal", "0ms");
  updateNavigationMotion(picker, true);
  assert.equal(view.calls.length, 3);
});

test("a live reduced-motion change cancels current animations and suppresses future playback", async (t) => {
  const view = fixture(t, { legacy: true });
  const { updateNavigationMotion } = await import("../../assets/js/navigation-motion.mjs?legacy");
  const menu = view.panel(true);
  const picker = view.panel();

  updateNavigationMotion(menu, true);
  updateNavigationMotion(picker, true);
  view.setReduced(true);
  assert.ok(view.calls.every(({ animation }) => animation.cancelled));
  updateNavigationMotion(menu, true);
  assert.equal(view.calls.length, 2);

  view.setReduced(false);
  updateNavigationMotion(menu, true);
  assert.equal(view.calls.length, 3);
  assert.equal(view.calls[2].options.duration, 0.18, "the top menu uses the regular duration");
  await setImmediate();
  view.calls[2].animation.reject();
  await setImmediate();
  updateNavigationMotion(menu, false);
  assert.equal(view.calls[2].animation.cancelled, false);
});
