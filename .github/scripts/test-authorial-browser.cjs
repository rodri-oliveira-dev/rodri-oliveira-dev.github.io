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

function writeArticle(id, translation, language, slug, status, date, body, options = {}) {
  const folder = path.join(fixture, "content", "articles", language);
  fs.mkdirSync(folder, { recursive: true });
  const { title = id, description = "Descrição " + id, tags = ["arquitetura"], cover } = options;
  const text = ["---", "id: " + id, "translation_id: " + translation, "title: " + JSON.stringify(title),
    "description: " + JSON.stringify(description), "language: " + language, "slug: " + slug,
    'author: "Rodrigo de Oliveira"', "tags:", ...tags.map((tag) => "  - " + tag), "published_at: " + date,
    "status: " + status, ...(cover ? [`cover_image: "${cover}"`, 'cover_alt: "Capa de teste"'] : []),
    "---", "", body, ""].join("\n");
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
const visibleCards = ".authorial-card:not([hidden])";

async function chooseLanguage(page, selector) {
  const toggle = await page.$("#language-toggle:not([hidden])");
  if (toggle) await toggle.click();
  await Promise.all([page.waitForNavigation({ waitUntil: "domcontentloaded" }), page.click(selector)]);
}

async function checkDiscovery(browser, origin) {
  const page = await browser.newPage();
  const index = origin + "/artigos/";
  const search = "#article-search";
  const tag = "#article-tag";
  const status = ".authorial-result-tools [role=status]";
  const value = (selector) => page.$eval(selector, (node) => node.value);
  const go = (query) => page.goto(index + query, { waitUntil: "domcontentloaded" });
  const checkCount = async (expected) => {
    await page.waitForFunction((selector, total) => document.querySelectorAll(selector).length === total, {}, visibleCards, expected);
    assert.equal(await count(page, visibleCards), expected);
    assert.equal(await text(page, status), expected === 1 ? "1 artigo encontrado" : `${expected} artigos encontrados`);
  };

  for (const [query, expected] of [["C#", 2], ["csharp", 2], ["C Sharp", 2], ["DOMÍNIO", 1],
    ["dominio", 1], ["tipos complexos", 1], ["Complex Types", 1], [".NET", 2], ["dotnet", 2],
    ["C++", 1], ["rascunho", 0], ["", 2]]) {
    await go("?q=" + encodeURIComponent(query));
    await checkCount(expected);
  }
  for (const params of ["?tag=unknown", "?q=C%23&q=anything&tag=ddd&tag=sistemas", "?q=%00", "?q=" + "x".repeat(161)]) {
    await go(params);
    assert.equal(page.url(), index);
    await checkCount(2);
  }
  await go("?q=" + encodeURIComponent("<img src=x onerror=alert(1)>"));
  await checkCount(0);
  assert.equal(await count(page, "img[src=x]"), 0);
  await go("?q=C%23&tag=sistemas");
  await page.select(tag, "ddd");
  assert.equal(page.url(), index + "?q=C%23&tag=ddd");
  await checkCount(1);
  await page.goBack();
  assert.equal(await value(tag), "sistemas");
  await page.goForward();
  assert.equal(await value(tag), "ddd");
  await page.reload({ waitUntil: "domcontentloaded" });
  assert.equal(await value(search), "C#");
  assert.equal(await value(tag), "ddd");
  assert.equal(await count(page, `${visibleCards} [data-topic=ddd][aria-current=true]`), 1);

  const open = `${visibleCards} [data-article-open=title]`;
  await page.focus(open);
  await page.keyboard.press("Enter");
  await page.waitForSelector(".authorial-reading");
  const article = index + "primeiro/";
  assert.equal(page.url(), article);
  assert.equal(await value(".authorial-actions-end [data-share-url]"), "https://rodrioliveira.com/artigos/primeiro/");
  await page.waitForFunction(() => document.querySelector(".authorial-back a").href.endsWith("?q=C%23&tag=ddd"));
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.focus(".authorial-back a");
  await Promise.all([page.waitForNavigation(), page.keyboard.press("Enter")]);
  assert.equal(page.url(), index + "?q=C%23&tag=ddd");
  await page.waitForFunction((selector) => document.activeElement.matches(selector), {}, open);
  await page.goForward();
  assert.equal(page.url(), article);
  await page.goBack();
  assert.equal(page.url(), index + "?q=C%23&tag=ddd");
  await page.waitForFunction((selector) => document.activeElement.matches(selector), {}, open);

  await page.focus(`${visibleCards} [data-topic="domain-events"]`);
  await page.keyboard.press("Enter");
  const topicUrl = index + "?q=C%23&tag=domain-events";
  await page.waitForFunction((url) => location.href === url, {}, topicUrl);
  assert.equal(await page.evaluate(() => location.href), topicUrl);
  await checkCount(1);
  await page.focus(tag);
  await page.keyboard.press("End");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("tag") === "sistemas");
  await page.focus(search);
  await page.keyboard.press("End");
  await page.keyboard.type(" sem correspondência");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("q") === "C# sem correspondência");
  await page.evaluate(() => history.back());
  await page.waitForFunction(() => new URL(location.href).searchParams.get("q") === "C#");
  assert.equal(await value(search), "C#");
  assert.equal(await value(tag), "sistemas");
  await page.evaluate(() => history.forward());
  await page.waitForFunction(() => new URL(location.href).searchParams.get("q") === "C# sem correspondência");
  assert.equal(await count(page, ".authorial-no-results:not([hidden])"), 1);
  await checkCount(0);
  await page.focus("[data-clear-filters]");
  await page.keyboard.press("Enter");
  await checkCount(2);
  assert.equal(page.url(), index);
  assert.equal(await page.evaluate(() => document.activeElement.id), "article-search");

  const direct = await browser.newPage();
  await direct.goto(article);
  assert.equal(await direct.$eval(".authorial-back a", (link) => link.href), index);
  await direct.close();
  await page.goto(article);
  assert.equal(await page.$eval(".authorial-back a", (link) => link.href), index);
  await Promise.all([page.waitForNavigation(), page.click('[data-topic="domain-events"]')]);
  assert.equal(page.url(), index + "?tag=domain-events");
  await chooseLanguage(page, '.language-switcher a[lang="en"]');
  assert.equal(page.url(), origin + "/en/articles/");
  assert.equal(await text(page, status), "1 article found");
  await page.close();
}

(async () => {
  let browser;
  let server;
  try {
    const cover = "/assets/images/articles/domain-events/cover.webp";
    const fixtureCover = path.join(fixture, cover.slice(1));
    fs.mkdirSync(path.dirname(fixtureCover), { recursive: true });
    fs.copyFileSync(path.join(root, cover.slice(1)), fixtureCover);
    writeArticle("primeiro-pt", "domain-events", "pt-BR", "primeiro", "published", "2026-12-01",
      "## Leitura\n\nTexto inicial em português.\n\n| Coluna | Valor |\n| --- | --- |\n| A | B |\n\n```js\nconsole.log('leitura');\n```",
      { title: "primeiro-pt: Eventos de domínio e " + "uma sequência de termos ".repeat(4).trim(),
        tags: ["arquitetura", "csharp", "ddd", "domain-events", "assunto-com-identificador-extraordinariamente-longo"] });
    writeArticle("primeiro-en", "domain-events", "en", "first", "published", "2026-12-01", "## Reading\n\nInitial text in English.");
    writeArticle("primeiro-es", "domain-events", "es-419", "primero", "published", "2026-12-01", "## Lectura\n\nTexto inicial en español.");
    writeArticle("segundo-pt", "ef-core-11-complex-types", "pt-BR", "segundo", "published", "2026-12-02", "## Mais\n\nOutro texto.",
      { tags: ["sistemas", "csharp", "complex-types"], cover, description: "Comparação com C++ em uma descrição longa. ".repeat(7).trim() });
    writeArticle("oculto-pt", "hidden", "pt-BR", "oculto", "draft", "2026-12-03", "## Rascunho\n\nNão publicar.");
    execFileSync(python, [...pythonArgs, path.join(root, ".github/scripts/render-authorial-articles.py"), "--root", fixture]);
    execFileSync(python, [...pythonArgs, path.join(root, ".github/scripts/render-authorial-articles.py"),
      "--root", path.join(fixture, "empty")]);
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
    await checkDiscovery(browser, origin);
    for (const width of [320, 360, 390, 768, 900, 901, 1024, 1440, 1920]) {
      const page = await browser.newPage();
      await page.setViewport({ width, height: 900 });
      await page.evaluateOnNewDocument(() => {
        Object.defineProperty(navigator.clipboard, "writeText", {
          value: async () => { throw new Error("Fixture exercises the clipboard fallback"); },
        });
      });
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await page.goto(origin + "/artigos/", { waitUntil: "domcontentloaded" });
      assert.equal(await count(page, ".authorial-card"), 2);
      assert.equal(await text(page, ".authorial-card:first-child h2"), "segundo-pt");
      assert.equal(await count(page, 'a[href="/publicacoes/"]'), 0);
      assert.equal(await count(page, ".authorial-card:nth-child(2) .authorial-thumbnail"), 0);
      await page.waitForFunction(() => document.querySelector(".authorial-thumbnail img")?.naturalWidth > 0);
      const thumbnail = await page.$eval(".authorial-thumbnail", (node) => ({
        width: node.getBoundingClientRect().width, height: node.getBoundingClientRect().height,
        extraTabStop: node.tabIndex >= 0 || node.firstElementChild.tabIndex >= 0,
      }));
      assert.ok(Math.abs(thumbnail.width / thumbnail.height - 1.5) < 0.03);
      assert.equal(thumbnail.extraTabStop, false);
      assert.ok(width < 768 ? thumbnail.width <= 104 : thumbnail.width >= 180 && thumbnail.width <= 220);
      if (width === 320 || width === 390) {
        await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
        const zoomed = await page.evaluate(() => {
          const matches = [...document.querySelectorAll("main h1, main h2, .authorial-tag, .authorial-controls input, .authorial-controls select")];
          return matches.every((node) => {
            const rect = node.getBoundingClientRect();
            return rect.left >= 0 && rect.right <= innerWidth && rect.height > 0;
          });
        });
        assert.equal(zoomed, true, `Text enlargement at ${width}px`);
        await page.evaluate(() => { document.documentElement.style.fontSize = ""; });
      }
      await page.type("#article-search", "primeiro");
      await page.waitForFunction((selector) => document.querySelectorAll(selector).length === 1, {}, visibleCards);
      await page.evaluate(() => { const field = document.querySelector("#article-search"); field.value = ""; field.dispatchEvent(new Event("input")); });
      await page.select("#article-tag", "arquitetura");
      assert.equal(await count(page, ".authorial-card:not([hidden])"), 1);
      await page.type("#article-search", "not found");
      await page.waitForSelector(".authorial-no-results:not([hidden])");
      await page.goto(origin + "/artigos/primeiro/", { waitUntil: "domcontentloaded" });
      assert.equal(await text(page, ".authorial-body h2"), "Leitura");
      assert.equal(await count(page, '.authorial-body pre[tabindex="0"][aria-label]'), 1);
      assert.equal(await count(page, '.authorial-body table[tabindex="0"][aria-label]'), 1);
      await page.focus(".authorial-body pre");
      assert.equal(await page.evaluate(() => document.activeElement.matches(".authorial-body pre")), true);
      assert.equal(await count(page, 'a[lang="en"][href="/en/articles/first/"]'), 1);
      assert.equal(await count(page, 'a[lang="es-419"][href="/es/articulos/primero/"]'), 1);
      assert.equal(await count(page, ".authorial-related a"), 1);
      await page.focus(".authorial-actions-start [data-copy]");
      await page.keyboard.press("Enter");
      await page.waitForFunction(() => document.querySelector("[data-share-status]").textContent.length > 0);
      assert.equal((await text(page, "[data-share-status]")).length > 0, true);
      await chooseLanguage(page, '.language-switcher a[lang="en"][href="/en/articles/first/"]');
      assert.equal(await text(page, ".authorial-body h2"), "Reading");
      await page.goto(origin + "/es/articulos/primero/", { waitUntil: "domcontentloaded" });
      assert.equal(await text(page, ".authorial-body h2"), "Lectura");
      assert.equal(await count(page, 'a[lang="pt-BR"][href="/artigos/primeiro/"]'), 1);
      await page.goto(origin + "/artigos/segundo/", { waitUntil: "domcontentloaded" });
      assert.equal(await count(page, 'a[lang="es-419"][href="/es/articulos/"]'), 1);
      await page.goto(origin + "/artigos/primeiro/", { waitUntil: "domcontentloaded" });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, "overflow at " + width);
      if (width <= 900) {
        await page.click(".mobile-nav-toggle");
        assert.equal(await count(page, '.mobile-nav-panel a[href="/artigos/"]'), 1);
      }
      assert.deepEqual(errors, [], "browser errors at " + width);
      for (const [home, index] of [["/", "/artigos/"], ["/en/", "/en/articles/"], ["/es/", "/es/articulos/"]]) {
        await page.goto(origin + home, { waitUntil: "domcontentloaded" });
        assert.equal(await count(page, `.nav a[href="${index}"]`), 1, `${home} article navigation`);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true,
          `${home} overflow at ${width}`);
        if (width <= 900) {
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
    const blocked = await browser.newPage();
    await blocked.evaluateOnNewDocument(() => {
      for (const name of ["sessionStorage", "localStorage"]) {
        Object.defineProperty(window, name, { get() { throw new Error("Storage unavailable"); } });
      }
    });
    await blocked.setRequestInterception(true);
    let blockSearchModule = true;
    blocked.on("request", (request) => {
      if (new URL(request.url()).pathname === cover ||
          (blockSearchModule && request.url().includes("/authorial-search-"))) return request.abort();
      return request.continue();
    });
    await blocked.goto(origin + "/artigos/?q=C%23");
    await blocked.waitForSelector("[data-search-notice]:not([hidden])");
    assert.equal(await count(blocked, visibleCards), 2);
    assert.equal(await count(blocked, ".authorial-thumbnail"), 1);
    assert.equal(await count(blocked, ".authorial-thumbnail img"), 0);
    await blocked.click(".authorial-card [data-article-open=title]");
    await blocked.waitForSelector(".authorial-reading");
    assert.equal(await blocked.$eval(".authorial-back a", (link) => link.getAttribute("href")), "/artigos/");
    await blocked.goBack();
    assert.match(blocked.url(), /\?q=C%23$/);
    assert.equal(await count(blocked, visibleCards), 2);
    await blocked.goto(origin + "/artigos/?q=console.log+console.log");
    await blocked.waitForSelector("[data-search-notice]:not([hidden])");
    assert.equal(await count(blocked, visibleCards), 0);
    blockSearchModule = false;
    await blocked.evaluate(() => window.dispatchEvent(new Event("online")));
    await blocked.waitForSelector('[data-article-open="match"]:not([hidden])');
    assert.equal(await count(blocked, visibleCards), 1);
    assert.equal(await blocked.$eval('[data-article-open="match"]:not([hidden])', (link) => link.hash), "#section-leitura");
    await blocked.goto(origin + "/empty/artigos/");
    assert.equal(await count(blocked, ".authorial-empty"), 1);
    assert.equal(await count(blocked, ".authorial-controls, .authorial-card"), 0);
    assert.equal(await blocked.$eval('meta[name="robots"]', (meta) => meta.content), "noindex,follow");
    await blocked.close();
    const withoutJs = await browser.newPage();
    await withoutJs.setJavaScriptEnabled(false);
    for (const [route, total] of [["/artigos/", 2], ["/en/articles/", 1], ["/es/articulos/", 1]]) {
      await withoutJs.goto(origin + route + "?q=rascunho&tag=nao-existe");
      assert.equal(await count(withoutJs, visibleCards), total);
      assert.equal(await count(withoutJs, ".authorial-summary"), total);
      const visibleActions = await withoutJs.$$eval("[data-article-open]", (links) => links
        .filter((link) => link.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }))
        .map((link) => link.dataset.articleOpen));
      assert.equal(visibleActions.filter((action) => action === "title").length, total);
      assert.equal(visibleActions.filter((action) => action === "read").length, total);
      assert.equal(visibleActions.includes("continue"), false);
      assert.equal(await count(withoutJs, ".authorial-controls[hidden]"), 1);
    }
    await withoutJs.goto(origin + "/artigos/primeiro/");
    assert.equal((await text(withoutJs, ".authorial-body")).includes("Texto inicial em português."), true);
    await withoutJs.goto(origin + "/es/articulos/primero/");
    assert.equal((await text(withoutJs, ".authorial-body")).includes("Texto inicial en español."), true);
    await withoutJs.close();
    console.log("Article discovery passed at nine widths, including aliases, history, text enlargement, blocked storage, and no-JavaScript indexes and reading.");
  } finally {
    if (browser) await browser.close();
    if (server) await new Promise((resolve) => server.close(resolve));
    fs.rmSync(fixture, { recursive: true, force: true });
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
