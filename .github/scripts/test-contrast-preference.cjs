const assert = require("node:assert/strict");
const puppeteer = require("puppeteer");
const { selectedUrls } = require("./accessibility-urls.cjs");
const defaultUrls = selectedUrls();
const urls = process.env.SITE_ORIGIN
  ? defaultUrls.map((url) => new URL(new URL(url).pathname, process.env.SITE_ORIGIN).href)
  : defaultUrls;
const home = new URL("/", urls[0]).href;
const results = require("./accessibility-results.cjs").createResults("Contrast preferences");
const palette = "#appearance-toggle";
const contrast = "#contrast-preference";
const panel = "#appearance-options";
const state = (page) => page.$eval("html", (root) => [root.dataset.theme, root.dataset.contrast]);

async function isolatedPage(browser, check) {
  const context = await browser.createBrowserContext();
  try {
    const page = await context.newPage();
    await page.setViewport({ width: 390, height: 844 });
    await check(page);
  } finally {
    await context.close();
  }
}

async function openPage(page, url) {
  const { identifier } = await page.evaluateOnNewDocument(() => {
    localStorage.setItem("portfolio-contrast", "normal");
  });
  await page.goto(url, { waitUntil: "load" });
  await page.removeScriptToEvaluateOnNewDocument(identifier);
}

async function clickControl(page, selector) {
  const element = await page.waitForSelector(selector, { visible: true });
  try {
    await element.scrollIntoView();
    const point = await page.waitForFunction(async (target) => {
      const first = target.getBoundingClientRect();
      await new Promise(requestAnimationFrame);
      const second = target.getBoundingClientRect();
      const x = second.x + second.width / 2;
      const y = second.y + second.height / 2;
      if (!target.matches(":disabled") && second.width && second.height
          && first.x === second.x && first.y === second.y
          && first.width === second.width && first.height === second.height
          && target.contains(document.elementFromPoint(x, y))) return { x, y };
      return false;
    }, { polling: "raf" }, element);
    try {
      const { x, y } = await point.jsonValue();
      await page.mouse.click(x, y);
    } finally {
      await point.dispose();
    }
  } finally {
    await element.dispose();
  }
}

async function selectOption(page, selector, beforeClick) {
  await clickControl(page, palette + '[aria-expanded="false"]');
  await page.waitForSelector(palette + '[aria-expanded="true"]');
  await page.waitForSelector(panel, { visible: true });
  await beforeClick?.();
  await clickControl(page, `${panel}:not([hidden]) ${selector}`);
  await page.keyboard.press("Escape");
  await page.waitForSelector(palette + '[aria-expanded="false"]');
}

async function mockOfflineAvailabilityOnReload(page) {
  await page.evaluateOnNewDocument(() => {
    const worker = navigator.serviceWorker;
    Object.defineProperty(worker, "controller", { value: null, configurable: true });
    window.completeAvailabilityCheck = () => {
      Object.defineProperty(worker, "controller", {
        value: { postMessage: (message, [port]) => {
          if (message.type === "PWA_AVAILABILITY") {
            port.postMessage({ type: "PWA_AVAILABILITY_RESULT", available: message.paths });
            port.close();
          }
        } },
      });
      worker.dispatchEvent(new Event("controllerchange"));
    };
  });
}

(async () => {
  const browser = await puppeteer.launch({ headless: true, args: ["--no-sandbox", "--disable-dev-shm-usage"] });
  try {
    for (const url of urls) {
      await results.run(url + " | appearance and persistence", () => isolatedPage(browser, async (page) => {
        await openPage(page, url);
        const choose = (theme, beforeClick) => selectOption(page, `[value="${theme}"]`, beforeClick);
        await page.waitForSelector(palette, { visible: true });
        for (const width of [320, 360, 390, 768, 1024, 1440]) {
          await page.setViewport({ width, height: 844 });
          const rect = await page.$eval(palette, (el) => el.getBoundingClientRect().toJSON());
          assert.ok(rect.width === 44 && rect.height === 44 && rect.left >= 0 && rect.right <= width + 1,
            `${url} at ${width}px: ${JSON.stringify(rect)}`);
        }
        await page.setViewport({ width: 390, height: 844 });
        await choose("light");
        assert.deepEqual(await state(page), ["light", "normal"]);
        await selectOption(page, contrast);
        assert.deepEqual(await state(page), ["light", "high"]);
        const offline = new URL(url).pathname.endsWith("/offline.html");
        if (offline) await mockOfflineAvailabilityOnReload(page);
        await page.reload({ waitUntil: "load" });
        assert.deepEqual(await state(page), ["light", "high"]);
        await choose("dark", offline ? async () => {
          assert.equal(await page.$$eval("[data-pwa-institutional] li", (rows) => rows.length), 0);
          await page.evaluate(() => window.completeAvailabilityCheck());
          await page.waitForFunction(() => document.querySelectorAll("[data-pwa-institutional] li").length === 5);
          assert.equal(await page.evaluate(() => document.activeElement.value), "light");
        } : undefined);
        assert.deepEqual(await state(page), ["dark", "high"]);
        await selectOption(page, contrast);
        assert.deepEqual(await state(page), ["dark", "normal"]);
      }));
    }
    await results.run("Failed scenario leaves the next route independent", async () => {
      const failure = new Error("deliberate scenario failure");
      await assert.rejects(isolatedPage(browser, async (page) => {
        await openPage(page, urls[0]);
        await selectOption(page, '[value="light"]');
        await selectOption(page, contrast);
        assert.deepEqual(await state(page), ["light", "high"]);
        throw failure;
      }), (error) => error === failure);
      await isolatedPage(browser, async (page) => {
        await openPage(page, urls[1] || urls[0]);
        assert.deepEqual(await state(page), ["dark", "normal"]);
        assert.equal(await page.evaluate(() => localStorage.getItem("portfolio-theme")), null);
      });
    });
    if (urls.includes(home)) await results.run("Keyboard, system preferences and legacy storage", () => isolatedPage(browser, async (page) => {
      await page.goto(home);
      const session = await page.createCDPSession();
      try {
        const emulate = (color, contrast) => session.send("Emulation.setEmulatedMedia", {
          features: [{ name: "prefers-color-scheme", value: color }, { name: "prefers-contrast", value: contrast }],
        });
        await emulate("light", "more");
        await page.evaluate(() => {
          localStorage.removeItem("portfolio-theme");
          localStorage.setItem("portfolio-contrast", "system");
        });
        await page.reload();
        assert.deepEqual(await state(page), ["dark", "high"]);
        await page.focus(palette);
        await page.keyboard.press("Enter");
        assert.equal(await page.evaluate(() => document.activeElement.value), "dark");
        await page.keyboard.press("ArrowDown");
        assert.deepEqual(await state(page), ["light", "high"]);
        await page.keyboard.press("Tab");
        assert.equal(await page.evaluate(() => document.activeElement.id), "contrast-preference");
        await page.keyboard.press("Space");
        assert.deepEqual(await state(page), ["light", "normal"]);
        await page.keyboard.press("Escape");
        assert.equal(await page.evaluate(() => document.activeElement.id), "appearance-toggle");
        await emulate("dark", "more");
        await page.waitForFunction(() => document.documentElement.dataset.theme === "dark");
        assert.deepEqual(await state(page), ["dark", "normal"]);
        await page.evaluate(() => window.dispatchEvent(new StorageEvent("storage", {
          key: "portfolio-contrast", newValue: "high", storageArea: localStorage,
        })));
        assert.deepEqual(await state(page), ["dark", "normal"]);
      } finally {
        await session.detach();
      }
    }));
  } finally { await browser.close(); results.finish(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
