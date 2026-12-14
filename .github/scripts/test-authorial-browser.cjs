"use strict";
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const puppeteer = require("puppeteer");

const root = path.resolve(__dirname, "../..");
const fixture = fs.mkdtempSync(path.join(os.tmpdir(), "authorial-browser-"));
const python = process.env.EDITORIAL_PYTHON || (process.platform === "win32" ? "py" : "python3");
const pythonArgs = process.platform === "win32" && !process.env.EDITORIAL_PYTHON ? ["-3"] : [];

function writeArticle(id, translation, language, slug, status, date, body, tag = "arquitetura") {
  const folder = path.join(fixture, "content", "articles", language);
  fs.mkdirSync(folder, { recursive: true });
  const text = ["---", "id: " + id, "translation_id: " + translation, 'title: "' + id + '"',
    'description: "Descrição ' + id + '"', "language: " + language, "slug: " + slug,
    'author: "Rodrigo de Oliveira"', "tags:", "  - " + tag, "published_at: " + date,
    "status: " + status, "---", "", body, ""].join("\n");
  fs.writeFileSync(path.join(folder, id + ".md"), text);
}

function fileFor(urlPath) {
  const relative = decodeURIComponent(urlPath).replace(/^\/+/, "");
  const file = relative.endsWith("/") || !path.extname(relative) ? path.join(relative, "index.html") : relative;
  const generated = path.resolve(fixture, file);
  if (generated.startsWith(fixture + path.sep) && fs.existsSync(generated)) return generated;
  const asset = path.resolve(root, file);
  return asset.startsWith(root + path.sep) && fs.existsSync(asset) ? asset : null;
}

const count = (page, selector) => page.$$eval(selector, (nodes) => nodes.length);
const text = (page, selector) => page.$eval(selector, (node) => node.textContent);

(async () => {
  let browser;
  let server;
  try {
    writeArticle("primeiro-pt", "first", "pt-BR", "primeiro", "published", "2026-12-01",
      "## Leitura\n\nTexto inicial em português.\n\n| Coluna | Valor |\n| --- | --- |\n| A | B |\n\n```js\nconsole.log('leitura');\n```");
    writeArticle("primeiro-en", "first", "en", "first", "published", "2026-12-01", "## Reading\n\nInitial text in English.");
    writeArticle("primeiro-es", "first", "es-419", "primero", "published", "2026-12-01", "## Lectura\n\nTexto inicial en español.");
    writeArticle("segundo-pt", "second", "pt-BR", "segundo", "published", "2026-12-02", "## Mais\n\nOutro texto.", "sistemas");
    writeArticle("oculto-pt", "hidden", "pt-BR", "oculto", "draft", "2026-12-03", "## Rascunho\n\nNão publicar.");
    execFileSync(python, [...pythonArgs, path.join(root, ".github/scripts/render-authorial-articles.py"), "--root", fixture]);
    server = http.createServer((request, response) => {
      const file = fileFor(new URL(request.url, "http://localhost").pathname);
      if (!file) { response.writeHead(404); response.end(); return; }
      const ext = path.extname(file);
      const mime = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png" }[ext] || "application/octet-stream";
      let bytes = fs.readFileSync(file);
      if (ext === ".html") bytes = Buffer.from(bytes.toString("utf8").replace("; upgrade-insecure-requests", ""));
      response.writeHead(200, { "Content-Type": mime }); response.end(bytes);
    });
    await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
    const origin = "http://127.0.0.1:" + server.address().port;
    browser = await puppeteer.launch({ headless: true, args: ["--no-sandbox", "--disable-setuid-sandbox"] });
    for (const width of [320, 360, 390, 768, 1024, 1440]) {
      const page = await browser.newPage();
      await page.setViewport({ width, height: 900 });
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await page.goto(origin + "/artigos/", { waitUntil: "domcontentloaded" });
      assert.equal(await count(page, ".authorial-card"), 2);
      assert.equal(await text(page, ".authorial-card:first-child h2"), "segundo-pt");
      assert.equal(await count(page, 'a[href="/publicacoes/"]') > 0, true);
      await page.type("#article-search", "primeiro");
      assert.equal(await count(page, ".authorial-card:not([hidden])"), 1);
      await page.evaluate(() => { const field = document.querySelector("#article-search"); field.value = ""; field.dispatchEvent(new Event("input")); });
      await page.select("#article-tag", "arquitetura");
      assert.equal(await count(page, ".authorial-card:not([hidden])"), 1);
      await page.type("#article-search", "not found");
      assert.equal(await count(page, ".authorial-no-results:not([hidden])"), 1);
      await page.goto(origin + "/artigos/primeiro/", { waitUntil: "domcontentloaded" });
      assert.equal(await text(page, ".authorial-body h2"), "Leitura");
      assert.equal(await count(page, '.authorial-body pre[tabindex="0"][aria-label]'), 1);
      assert.equal(await count(page, '.authorial-body table[tabindex="0"][aria-label]'), 1);
      await page.focus(".authorial-body pre");
      assert.equal(await page.evaluate(() => document.activeElement.matches(".authorial-body pre")), true);
      assert.equal(await count(page, 'a[lang="en"][href="/en/articles/first/"]'), 1);
      assert.equal(await count(page, 'a[lang="es-419"][href="/es/articulos/primero/"]'), 1);
      assert.equal(await count(page, ".authorial-related a"), 0);
      await page.click("[data-copy]");
      await page.waitForFunction(() => document.querySelector("[data-share-status]").textContent.length > 0);
      assert.equal((await text(page, "[data-share-status]")).length > 0, true);
      await Promise.all([
        page.waitForNavigation({ waitUntil: "domcontentloaded" }),
        page.click('a[lang="en"][href="/en/articles/first/"]')
      ]);
      assert.equal(await text(page, ".authorial-body h2"), "Reading");
      await page.goto(origin + "/es/articulos/primero/", { waitUntil: "domcontentloaded" });
      assert.equal(await text(page, ".authorial-body h2"), "Lectura");
      assert.equal(await count(page, 'a[lang="pt-BR"][href="/artigos/primeiro/"]'), 1);
      await page.goto(origin + "/artigos/segundo/", { waitUntil: "domcontentloaded" });
      assert.equal(await count(page, 'a[lang="es-419"][href="/es/articulos/"]'), 1);
      await page.goto(origin + "/artigos/primeiro/", { waitUntil: "domcontentloaded" });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, "overflow at " + width);
      if (width <= 768) {
        await page.click(".mobile-nav-toggle");
        assert.equal(await count(page, '.mobile-nav-panel a[href="/artigos/"]'), 1);
      }
      assert.deepEqual(errors, [], "browser errors at " + width);
      for (const [home, index] of [["/", "/artigos/"], ["/en/", "/en/articles/"], ["/es/", "/es/articulos/"]]) {
        await page.goto(origin + home, { waitUntil: "domcontentloaded" });
        assert.equal(await count(page, `.nav a[href="${index}"]`), 1, `${home} article navigation`);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true,
          `${home} overflow at ${width}`);
        if (width <= 768) {
          await page.click(".mobile-nav-toggle");
          assert.equal(await count(page, `.mobile-nav-panel a[href="${index}"]`), 1,
            `${home} mobile article navigation`);
        }
      }
      await page.close();
    }
    const nativeShare = await browser.newPage();
    await nativeShare.evaluateOnNewDocument(() => {
      window.__sharedArticle = null;
      Object.defineProperty(navigator, "share", {
        value: async (payload) => { window.__sharedArticle = payload; }, configurable: true,
      });
    });
    await nativeShare.goto(origin + "/artigos/primeiro/", { waitUntil: "domcontentloaded" });
    await nativeShare.click("[data-share]");
    await nativeShare.waitForFunction(() => window.__sharedArticle !== null);
    assert.equal(await nativeShare.evaluate(() => window.__sharedArticle.url),
      "https://rodrioliveira.com/artigos/primeiro/");
    await nativeShare.close();
    const withoutJs = await browser.newPage();
    await withoutJs.setJavaScriptEnabled(false);
    await withoutJs.goto(origin + "/artigos/primeiro/");
    assert.equal((await text(withoutJs, ".authorial-body")).includes("Texto inicial em português."), true);
    await withoutJs.goto(origin + "/es/articulos/primero/");
    assert.equal((await text(withoutJs, ".authorial-body")).includes("Texto inicial en español."), true);
    await withoutJs.close();
    console.log("Authorial browser checks passed at six widths, including no-JavaScript reading.");
  } finally {
    if (browser) await browser.close();
    if (server) await new Promise((resolve) => server.close(resolve));
    fs.rmSync(fixture, { recursive: true, force: true });
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
