"use strict";

// Four local, distinct shortcut marks on the established RO palette.
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../..");
const glyphs = {
  resume: '<rect x="63" y="47" width="66" height="98" rx="7"/><path d="M77 72h38M77 91h38M77 110h27"/>',
  projects: '<rect x="49" y="51" width="41" height="41" rx="5"/><rect x="102" y="51" width="41" height="41" rx="5"/><rect x="49" y="104" width="41" height="41" rx="5"/><rect x="102" y="104" width="41" height="41" rx="5"/>',
  services: '<circle cx="96" cy="56" r="15"/><circle cx="55" cy="131" r="15"/><circle cx="137" cy="131" r="15"/><path d="M88 69 63 117M104 69l25 48M70 131h52"/>',
  articles: '<path d="M96 59c-14-9-28-11-48-6v83c20-5 34-3 48 6 14-9 28-11 48-6V53c-20-5-34-3-48 6Zm0 0v83M59 75c10-1 17 0 24 4m26 0c7-4 14-5 24-4M59 94c10-1 17 0 24 4m26 0c7-4 14-5 24-4"/>',
};

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    for (const [name, glyph] of Object.entries(glyphs)) {
      const page = await browser.newPage({ viewport: { width: 192, height: 192 }, deviceScaleFactor: 1 });
      await page.setContent(`<!doctype html><html><body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="0 0 192 192" role="img" aria-label="${name}"><rect width="192" height="192" rx="35" fill="#070b14"/><circle cx="96" cy="96" r="76" fill="#10192b" stroke="#7dd3fc" stroke-width="3"/><g fill="none" stroke="#7dd3fc" stroke-width="8" stroke-linecap="round" stroke-linejoin="round">${glyph}</g></svg></body></html>`);
      await page.locator("svg").screenshot({ path: path.join(root, "assets/brand", `shortcut-${name}-192.png`) });
      await page.close();
    }
  } finally { await browser.close(); }
})().catch((error) => { process.stderr.write(String(error) + "\n"); process.exitCode = 1; });
