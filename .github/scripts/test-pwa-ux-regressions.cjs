"use strict";

const assert = require("node:assert/strict");
const playwright = require("playwright");

const engine = process.env.PWA_BROWSER || "chromium";
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
const languages = [
  ["/", "/biblioteca-offline/"],
  ["/en/", "/en/offline-library/"],
  ["/es/", "/es/biblioteca-offline/"],
];
const widths = [320, 360, 390, 768, 1024, 1440];
const appearances = ["dark", "light"].flatMap(colorScheme =>
  ["no-preference", "more"].map(contrast => ({ colorScheme, contrast })));
const scrollers = ".case-study-code, .case-study-table-wrap";
const countSelector = '[data-library-count="downloaded"]';
const dimensions = width => ({ width, height: width === 320 ? 568 : width === 390 ? 844 : 900 });
const stableLayout = page => page.evaluate(() =>
  new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));

async function testInvitation(page, home) {
  await page.setViewportSize(dimensions(320));
  await page.goto(origin + home);
  const card = page.locator("#home-screen-install");
  const toggle = card.locator(".home-screen-install-toggle");
  const entry = page.locator("#install-help");
  assert.equal(await card.isVisible(), true);
  assert.equal(await page.evaluate(() => document.activeElement === document.body), true);

  const targets = page.locator([
    ".hero-actions a", 'main a[href*="/case-studies/"]', "#writing a", "#contact a",
  ].join(","));
  for (const expanded of [false, true]) {
    if (expanded) await toggle.press("Enter");
    for (const appearance of appearances) {
      await page.emulateMedia(appearance);
      for (const width of widths) {
        await page.setViewportSize(dimensions(width));
        await stableLayout(page);
        const boxes = await targets.evaluateAll(links => {
          const card = document.querySelector("#home-screen-install").getBoundingClientRect();
          return {
            fits: card.width > 0 && card.x >= 0 && card.right <= innerWidth,
            overlap: links.some(link => [...link.getClientRects()].some(rect =>
              rect.left < card.right && rect.right > card.left && rect.top < card.bottom && rect.bottom > card.top)),
          };
        });
        assert.deepEqual(boxes, { fits: true, overlap: false }, home + " invitation at " + width);
      }
    }
    for (const width of [320, 390]) {
      await page.setViewportSize(dimensions(width));
      for (const target of await targets.all()) {
        if (!await target.isVisible()) continue;
        const hit = await target.evaluate(element => {
          element.scrollIntoView({ block: "center", behavior: "instant" });
          element.focus({ preventScroll: true });
          const rect = element.getClientRects()[0];
          return element === document.activeElement && element.contains(
            document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
        });
        assert.equal(hit, true, home + " focused action remains usable at " + width);
      }
    }
  }

  await toggle.focus();
  await page.keyboard.press("Shift+Tab");
  assert.equal(await card.locator(".home-screen-install-dismiss").evaluate(el => el === document.activeElement), true);
  await page.keyboard.press("Tab");
  assert.equal(await toggle.evaluate(el => el === document.activeElement), true);
  await page.keyboard.press("Escape");
  assert.equal(await card.isHidden(), true);
  assert.equal(await page.evaluate(() => document.activeElement.matches("#projects h2")), true);
  await entry.press("Enter");
  assert.equal(await toggle.evaluate(el => el === document.activeElement), true);
  await page.keyboard.press("Escape");
  assert.equal(await card.isHidden(), true);
  assert.equal(await entry.evaluate(el => el === document.activeElement), true);
  await page.reload();
  assert.equal(await card.isHidden(), true, "the automatic offer remains once per tab session");
  console.log(home + ": invitation fits without covering focused actions, including expanded help");
}

async function testStudy(page, route) {
  await page.goto(origin + route);
  await page.emulateMedia({ colorScheme: "dark", contrast: "more" });
  const regions = page.locator(scrollers);
  assert.ok(await regions.count() > 0);
  for (const width of widths) {
    await page.setViewportSize(dimensions(width));
    await stableLayout(page);
    const geometry = await regions.evaluateAll(elements => elements.map(element => ({
      view: element.clientWidth, content: element.scrollWidth,
      tab: element.getAttribute("tabindex"), name: element.getAttribute("aria-label"),
      table: element.classList.contains("case-study-table-wrap"),
    })));
    for (const item of geometry) {
      assert.ok(item.name?.trim(), route + " has localized names for its scrollers");
      assert.equal(item.tab, item.content > item.view ? "0" : null, route + " tab stop at " + width);
    }
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);

    if (![320, 390, 1440].includes(width)) continue;
    const index = geometry.findIndex(item => item.content > item.view && (width !== 390 || item.table));
    if (index === -1) continue;
    const region = regions.nth(index);
    // Use adjacent native controls to exercise sequential focus regardless of link tab preferences.
    await region.evaluate(element => {
      element.scrollIntoView({ block: "center", behavior: "instant" });
      for (const [id, side] of [["before-scroll-test", "before"], ["after-scroll-test", "after"]]) {
        const button = document.createElement("button");
        button.id = id;
        button.textContent = id;
        button.style.position = "absolute";
        element[side](button);
      }
      element.scrollLeft = 0;
      document.querySelector("#before-scroll-test").focus();
    });
    await page.keyboard.press("Tab");
    assert.equal(await region.evaluate(element =>
      element === document.activeElement && getComputedStyle(element).outlineStyle === "solid"), true);
    await page.keyboard.press("ArrowRight");
    const motion = await page.waitForFunction(selector => {
      const element = document.activeElement;
      return element.matches(selector) && element.scrollLeft >= 1 && element.scrollLeft;
    }, scrollers);
    const offset = await motion.jsonValue();
    await motion.dispose();
    assert.ok(offset > 0);
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement.id), "after-scroll-test");
    await page.evaluate(() => document.querySelectorAll("#before-scroll-test, #after-scroll-test")
      .forEach(element => element.remove()));
    console.log(route + " at " + width + ": " + geometry[index].view + "/" + geometry[index].content +
      " px, keyboard scroll +" + offset.toFixed(1) + " px");
  }

  if (route.endsWith("/adr-guard/")) {
    const table = page.locator(".case-study-table-wrap");
    await page.setViewportSize(dimensions(320));
    await stableLayout(page);
    await table.evaluate(element => {
      const next = document.createElement("button");
      next.id = "next-after-resize-test";
      next.textContent = "Next";
      element.after(next);
      element.focus();
    });
    await page.setViewportSize(dimensions(1440));
    await stableLayout(page);
    assert.deepEqual(await table.evaluate(element => ({
      tab: element.getAttribute("tabindex"),
      focus: element === document.activeElement,
      outline: getComputedStyle(element).outlineStyle,
    })), { tab: "-1", focus: true, outline: "solid" }, route + " retains focus when the table fits");
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement.id), "next-after-resize-test");
    assert.equal(await table.getAttribute("tabindex"), null);
    await page.locator("#next-after-resize-test").evaluate(element => element.remove());
    console.log(route + ": widening keeps focus, then Tab continues past the table");
  }

  const code = regions.filter({ has: page.locator("code") }).first();
  await code.evaluate(element => { element.querySelector("code").textContent = "x"; });
  await page.waitForFunction(selector => {
    const first = document.querySelector(selector);
    return first.scrollWidth === first.clientWidth && !first.hasAttribute("tabindex");
  }, scrollers);
}

async function testLibrary(page, route) {
  await page.goto(origin + route);
  const count = page.locator(countSelector);
  assert.equal(await count.getAttribute("data-unverified"), "");
  for (const appearance of appearances) {
    await page.emulateMedia(appearance);
    for (const width of widths) {
      await page.setViewportSize(dimensions(width));
      await stableLayout(page);
      const result = await count.evaluate(element => {
        const text = element.firstChild;
        const range = new Range();
        const splits = [];
        for (const word of text.textContent.matchAll(/\p{L}+/gu)) {
          range.setStart(text, word.index);
          range.setEnd(text, word.index + word[0].length);
          if (range.getClientRects().length > 1) splits.push(word[0]);
        }
        return {
          width: Math.round(element.getBoundingClientRect().width),
          splits, fits: document.documentElement.scrollWidth <= innerWidth,
        };
      });
      assert.deepEqual(result.splits, [], route + " word integrity at " + width);
      assert.equal(result.fits, true);
      if (width === 390 && appearance.colorScheme === "dark" && appearance.contrast === "no-preference")
        console.log(route + ": unverified message measures " + result.width + " px at 390 CSS px");
    }
  }

  await page.evaluate(() => {
    const controller = {
      postMessage(message, [port]) {
        if (message.type !== "PWA_ARTICLE_COPIES") return;
        port.postMessage({ type: "PWA_ARTICLE_COPIES_RESULT", available: window.testAvailableCopies });
      },
    };
    Object.defineProperty(navigator.serviceWorker, "controller", { value: controller });
  });
  const verifyCopies = async (state, expected) => {
    await page.evaluate(state => {
      const metadata = JSON.parse(document.querySelector("[data-authorial-copies]").dataset.authorialCopies);
      const [revision, item] = Object.entries(metadata)[0];
      window.testAvailableCopies = state === "failed" ? null : state === "empty" ? [] :
        [[new URL(item.url).pathname, revision]];
      window.dispatchEvent(new Event(state === "failed" ? "offline" : "online"));
    }, state);
    await page.waitForFunction(({ selector, expected }) => {
      const counter = document.querySelector(selector);
      return expected === null ? counter.hasAttribute("data-unverified") :
        !counter.hasAttribute("data-unverified") && counter.textContent === expected;
    }, { selector: countSelector, expected });
  };
  await verifyCopies("empty", "0");
  await verifyCopies("failed", null);
  await verifyCopies("one", "1");
  assert.equal(await page.locator("[data-personal-items] li:visible").count(), 1);
  console.log(route + ": unavailable, verified zero, error, and one verified copy");
}

(async () => {
  const browser = await playwright[engine].launch();
  try {
    console.log(engine + " " + browser.version());
    for (const [home, library] of languages) {
      const context = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce" });
      try {
        await context.addInitScript(() => {
          Object.defineProperty(navigator, "userAgent", {
            value: "Mozilla/5.0 (iPhone) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1",
          });
          localStorage.setItem("portfolio-theme", "system");
          localStorage.removeItem("portfolio-contrast");
        });
        await context.route("**/*", async route => {
          if (new URL(route.request().url()).origin !== origin) return route.abort();
          if (engine !== "webkit" || !route.request().isNavigationRequest()) return route.continue();
          const response = await route.fetch();
          await route.fulfill({ response, body: (await response.text()).replace(/; upgrade-insecure-requests/g, "") });
        });
        const page = await context.newPage();
        page.setDefaultTimeout(7000);
        await testInvitation(page, home);
        for (const slug of ["adr-guard", "dapper-fluentmap", "reliable-webhooks"])
          await testStudy(page, home + "case-studies/" + slug + "/");
        await testLibrary(page, library);
      } finally {
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
