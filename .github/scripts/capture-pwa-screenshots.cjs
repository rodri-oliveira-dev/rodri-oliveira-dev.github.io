"use strict";
// Run against the local static fixture after visual review of each capture.
const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");

const output = path.resolve(__dirname, "../../assets/screenshots");
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  try {
    for (const [name, width, height, mobile] of [
      ["home-mobile", 390, 844, true],
      ["home-desktop", 1440, 900, false]
    ]) {
      const context = await browser.newContext({
        viewport: { width, height }, deviceScaleFactor: 1, isMobile: mobile, hasTouch: mobile
      });
      try {
        const page = await context.newPage();
        const response = await page.goto(origin + "/", { waitUntil: "networkidle" });
        if (response?.status() !== 200) throw new Error(`Unexpected status for ${name}`);
        const target = path.join(output, `${name}.jpg`);
        await page.screenshot({ path: target, type: "jpeg", quality: 78 });
        process.stdout.write(`${name}: ${width}x${height}, ${fs.statSync(target).size} bytes\n`);
      } finally { await context.close(); }
    }
  } finally { await browser.close(); }
})().catch((error) => { console.error(error); process.exitCode = 1; });
