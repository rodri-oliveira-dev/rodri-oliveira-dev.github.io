"use strict";

// Render the existing RO vector onto a fixed background. Run with the pinned
// Playwright dependency already used by the repository's browser tests.
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../..");
const svg = fs.readFileSync(path.join(root, "assets/brand/ro-architect-mark.svg"), "utf8")
  .replace(/<title[^>]*>.*?<\/title>/s, "")
  .replace(/<desc[^>]*>.*?<\/desc>/s, "")
  .replace(/ role="img" aria-labelledby="[^"]*"/, " aria-hidden=\"true\"");
const targets = [
  { name: "iphone-14-pro-portrait.png", width: 1179, height: 2556, logo: 420 },
  { name: "ipad-pro-12-9-portrait.png", width: 2048, height: 2732, logo: 520 }
];

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    for (const target of targets) {
      const page = await browser.newPage({ viewport: { width: target.width, height: target.height }, deviceScaleFactor: 1 });
      await page.setContent(`<!doctype html><html><head><style>
        html,body{margin:0;width:100%;height:100%;background:#070b14}
        body{display:grid;place-items:center}
        svg{width:${target.logo}px;height:${target.logo}px}
      </style></head><body>${svg}</body></html>`);
      await page.screenshot({ path: path.join(root, "assets/brand", target.name), animations: "disabled" });
      await page.close();
    }
  } finally { await browser.close(); }
})().catch((error) => { process.stderr.write(String(error) + "\n"); process.exitCode = 1; });
