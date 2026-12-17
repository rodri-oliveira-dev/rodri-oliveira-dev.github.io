const assert = require("node:assert/strict");
const puppeteer = require("puppeteer");
const { selectedUrls } = require("./accessibility-urls.cjs");
const defaultUrls = selectedUrls();
const urls = process.env.SITE_ORIGIN
  ? defaultUrls.map((url) => new URL(new URL(url).pathname, process.env.SITE_ORIGIN).href)
  : defaultUrls;
const home = new URL("/", urls[0]).href;
const results = require("./accessibility-results.cjs").createResults("Contrast preferences");

(async () => {
  const browser = await puppeteer.launch({ headless: true, args: ["--no-sandbox", "--disable-dev-shm-usage"] });
  try {
    const page = await browser.newPage();
    const palette = "#appearance-toggle";
    const contrast = "#contrast-preference";
    const state = () => page.$eval("html", (root) => [root.dataset.theme, root.dataset.contrast]);
    const choose = async (theme) => {
      await page.click(palette);
      await page.click(`#appearance-options [value="${theme}"]`);
      await page.keyboard.press("Escape");
    };
    await page.setViewport({ width: 390, height: 844 });
    await page.goto(home);
    await page.evaluate(() => localStorage.setItem("portfolio-contrast", "normal"));
    for (const url of urls) {
      await results.run(url + " | appearance and persistence", async () => {
        await page.goto(url, { waitUntil: "load" });
        await page.waitForSelector(palette, { visible: true });
        for (const width of [320, 360, 390, 768, 1024, 1440]) {
          await page.setViewport({ width, height: 844 });
          const rect = await page.$eval(palette, (el) => el.getBoundingClientRect().toJSON());
          assert.ok(rect.width === 44 && rect.height === 44 && rect.left >= 0 && rect.right <= width + 1,
            `${url} at ${width}px: ${JSON.stringify(rect)}`);
        }
        await page.setViewport({ width: 390, height: 844 });
        await choose("light");
        assert.deepEqual(await state(), ["light", "normal"]);
        await page.click(palette);
        await page.click(contrast);
        await page.keyboard.press("Escape");
        assert.deepEqual(await state(), ["light", "high"]);
        await page.reload({ waitUntil: "load" });
        assert.deepEqual(await state(), ["light", "high"]);
        await choose("dark");
        assert.deepEqual(await state(), ["dark", "high"]);
        await page.click(palette);
        await page.click(contrast);
        await page.keyboard.press("Escape");
        assert.deepEqual(await state(), ["dark", "normal"]);
      });
    }
    if (urls.includes(home)) await results.run("Keyboard, system preferences and legacy storage", async () => {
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
        assert.deepEqual(await state(), ["dark", "high"]);
        await page.focus(palette);
        await page.keyboard.press("Enter");
        assert.equal(await page.evaluate(() => document.activeElement.value), "dark");
        await page.keyboard.press("ArrowDown");
        assert.deepEqual(await state(), ["light", "high"]);
        await page.keyboard.press("Tab");
        assert.equal(await page.evaluate(() => document.activeElement.id), "contrast-preference");
        await page.keyboard.press("Space");
        assert.deepEqual(await state(), ["light", "normal"]);
        await page.keyboard.press("Escape");
        assert.equal(await page.evaluate(() => document.activeElement.id), "appearance-toggle");
        await emulate("dark", "more");
        await page.waitForFunction(() => document.documentElement.dataset.theme === "dark");
        assert.deepEqual(await state(), ["dark", "normal"]);
        await page.evaluate(() => window.dispatchEvent(new StorageEvent("storage", {
          key: "portfolio-contrast", newValue: "high", storageArea: localStorage,
        })));
        assert.deepEqual(await state(), ["dark", "normal"]);
      } finally {
        await session.detach();
        await page.evaluate(() => {
          localStorage.removeItem("portfolio-theme");
          localStorage.removeItem("portfolio-contrast");
        });
      }
    });
  } finally { await browser.close(); results.finish(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
