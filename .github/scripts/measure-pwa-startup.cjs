"use strict";

// Synthetic, conventional navigation only. This does not measure OS splash or
// an installed PWA cold start. Run the same script and browser on both trees.
const { chromium } = require("playwright");
const { spawn } = require("node:child_process");
const net = require("node:net");
const http = require("node:http");
const path = require("node:path");

const root = path.resolve(process.argv[2] || ".");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const port = () => new Promise((resolve, reject) => {
  const socket = net.createServer();
  socket.once("error", reject);
  socket.listen(0, "127.0.0.1", () => {
    const value = socket.address().port;
    socket.close(() => resolve(value));
  });
});
const ready = (origin) => new Promise((resolve) => {
  http.get(origin + "/", (response) => { response.resume(); resolve(response.statusCode === 200); })
    .on("error", () => resolve(false));
});
const median = (values) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];

(async () => {
  const selectedPort = await port();
  const origin = "http://127.0.0.1:" + selectedPort;
  const server = spawn(process.platform === "win32" ? "python" : "python3", [
    path.resolve(__dirname, "serve-test-site.py"), "--port", String(selectedPort), "--bind", "127.0.0.1", "--directory", root
  ], { cwd: root, stdio: "ignore", windowsHide: true });
  try {
    for (let i = 0; i < 40 && !(await ready(origin)); i += 1) await delay(100);
    if (!(await ready(origin))) throw new Error("Local site did not start");
    const browser = await chromium.launch({ headless: true });
    try {
      const samples = [];
      for (let i = 0; i < 3; i += 1) {
        const context = await browser.newContext({ serviceWorkers: "block" });
        const page = await context.newPage();
        await page.addInitScript(() => {
          window.__pwaPaint = { lcp: 0, cls: 0 };
          new PerformanceObserver((entries) => {
            for (const entry of entries.getEntries()) window.__pwaPaint.lcp = entry.startTime;
          }).observe({ type: "largest-contentful-paint", buffered: true });
          new PerformanceObserver((entries) => {
            for (const entry of entries.getEntries())
              if (!entry.hadRecentInput) window.__pwaPaint.cls += entry.value;
          }).observe({ type: "layout-shift", buffered: true });
        });
        await page.goto(origin + "/", { waitUntil: "load" });
        await delay(500);
        const sample = await page.evaluate(() => {
          const navigation = performance.getEntriesByType("navigation")[0];
          const resources = performance.getEntriesByType("resource");
          const fcp = performance.getEntriesByType("paint").find((entry) => entry.name === "first-contentful-paint");
          return {
            ttfbMs: Math.round(navigation.responseStart),
            fcpMs: Math.round(fcp?.startTime || 0),
            lcpMs: Math.round(window.__pwaPaint.lcp),
            cls: Number(window.__pwaPaint.cls.toFixed(4)),
            requests: resources.length + 1,
            transferBytes: Math.round(navigation.transferSize + resources.reduce((sum, entry) => sum + entry.transferSize, 0))
          };
        });
        samples.push(sample);
        await context.close();
      }
      const summary = Object.fromEntries(Object.keys(samples[0]).map((key) => [key, median(samples.map((sample) => sample[key]))]));
      process.stdout.write(JSON.stringify({ root, samples, median: summary }) + "\n");
    } finally { await browser.close(); }
  } finally { server.kill(); }
})().catch((error) => { process.stderr.write(String(error.stack || error) + "\n"); process.exitCode = 1; });
