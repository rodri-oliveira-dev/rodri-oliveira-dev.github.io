"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const playwright = require("playwright");

const browserName = process.env.PWA_BROWSER || "chromium";
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
const evidence = process.env.AUTHORIAL_EVIDENCE_DIR;
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d{1,5}$/);
assert.ok(["chromium", "firefox", "webkit"].includes(browserName));
const catalog = require("../../assets/data/authorial-articles.json");
const languages = [
  { lang: "pt-BR", folder: "/artigos/", library: "/biblioteca-offline/", libraryTitle: "Minha biblioteca", publications: "/publicacoes/", external: "Publicações externas", breadcrumb: "Caminho de navegação", back: "Voltar aos artigos", index: "Artigos", copy: "Copiar código", copied: "Código copiado." },
  { lang: "en", folder: "/en/articles/", library: "/en/offline-library/", libraryTitle: "My library", breadcrumb: "Breadcrumb", back: "Back to articles", index: "Articles", copy: "Copy code", copied: "Code copied." },
  { lang: "es-419", folder: "/es/articulos/", library: "/es/biblioteca-offline/", libraryTitle: "Mi biblioteca", breadcrumb: "Ruta de navegación", back: "Volver a los artículos", index: "Artículos", copy: "Copiar código", copied: "Código copiado." },
];
const editions = ["domain-events", "ef-core-11-complex-types"].flatMap((key) => languages.map((language) => {
  const id = `${key}-${language.lang.split("-")[0]}`;
  const article = catalog.find((item) => item.id === id && item.language === language.lang);
  assert.ok(article, `Missing reading fixture: ${id}`);
  const html = fs.readFileSync(path.resolve(__dirname, "../..", "." + article.url, "index.html"), "utf8");
  const revision = html.match(/data-reading-revision="([0-9a-f]{64})"/)[1];
  return { ...language, key, url: article.url, source: `${id}.md`, revision };
}));
async function setHighContrast(page, value) {
  await page.locator("#appearance-toggle").click();
  await page.locator("#contrast-preference").setChecked(value);
  await page.keyboard.press("Escape");
}

const widths = [320, 360, 390, 768, 900, 901, 1024, 1440, 1920];
const listCard = ".authorial-card:not([hidden])";
const settleRendering = (page) => page.evaluate(() =>
  new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
const readingKey = (edition) => "authorial-reading-v1:" + edition.lang + ":" + edition.url + ":" + edition.revision;

async function readPartially(page, edition) {
  const id = await page.locator(".authorial-body h2").nth(3).evaluate((heading) => {
    heading.closest(".authorial-body").focus({ preventScroll: true });
    heading.scrollIntoView({ behavior: "instant", block: "start" });
    scrollBy({ top: 35, behavior: "instant" });
    return heading.id;
  });
  await page.keyboard.press("ArrowDown");
  await page.waitForFunction((key) => JSON.parse(localStorage.getItem(key))?.section === 4, readingKey(edition));
  return id;
}

async function relatedArticleUrls(page, edition) {
  const urls = await page.locator("[data-authorial-next]").evaluateAll((links) =>
    links.map((link) => link.getAttribute("href")));
  assert.ok(urls.length > 0, `Expected related articles for ${edition.url}`);
  assert.equal(new Set(urls).size, urls.length, `Duplicate related articles for ${edition.url}`);
  for (const url of urls) {
    assert.ok(url !== edition.url && catalog.some((article) => article.url === url && article.language === edition.lang),
      `Expected a different published article in ${edition.lang}: ${url}`);
  }
  return urls;
}

async function checkContinuity(page, edition) {
  const index = origin + edition.folder + "?q=C%23&tag=ddd";
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(index);
  const card = page.locator(".authorial-card", { has: page.locator(`a[href="${edition.url}"]`) });
  const requests = [];
  const recordRequest = (request) => requests.push(request);
  page.on("request", recordRequest);
  await card.locator('[data-article-open="title"]').press("Enter");
  assert.equal(await page.locator("[data-reading-controls]").isVisible(), false);
  await page.waitForLoadState("load");
  const section = await readPartially(page, edition);
  assert.deepEqual(requests.filter((request) => ["fetch", "xhr"].includes(request.resourceType())).map((request) => request.url()), []);
  assert.equal(await page.evaluate(() => window.notificationPrompts), 0);
  const saved = await page.evaluate((key) => localStorage.getItem(key), readingKey(edition));
  await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
  await page.reload();
  if (evidence && edition.lang === "pt-BR") {
    await page.locator("[data-resume]").focus();
    await page.screenshot({ path: path.join(evidence, "grupo-3-retomada-390.png") });
  }
  await page.setViewportSize({ width: 768, height: 900 });
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  await settleRendering(page);
  await page.locator("[data-resume]").press("Enter");
  await page.waitForFunction((id) => document.querySelector("[data-authorial-toc] [aria-current=location]")?.hash === "#" + id, section);
  assert.equal(new URL(page.url()).hash, "");
  assert.ok(await page.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth));
  await page.evaluate(() => document.documentElement.style.removeProperty("font-size"));
  assert.equal(await page.evaluate(() => window.notificationPrompts), 0);
  await page.goBack();
  await page.waitForURL(index);
  assert.equal(await card.locator("[data-reading-state]").isVisible(), true);
  assert.equal(await card.locator('[data-article-open="continue"]').isVisible(), true);
  const localOnly = "FixtureReadingStatusNotInPublishedText";
  await card.locator("[data-reading-state]").evaluate((state, text) => { state.textContent = text; }, localOnly);
  await page.locator("#article-search").fill(localOnly);
  await page.locator(".authorial-no-results:not([hidden])").waitFor();
  await page.goto(index);
  if (evidence && edition.lang === "pt-BR") {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: path.join(evidence, "grupo-3-lista-390.png") });
  }
  await card.locator('[data-article-open="continue"]').press("Enter");
  await page.waitForFunction((id) => document.querySelector("[data-authorial-toc] [aria-current=location]")?.hash === "#" + id, section);
  const related = await relatedArticleUrls(page, edition);
  const endLink = page.locator(".authorial-back a");
  assert.equal(await page.locator(".authorial-notifications").count(), 0);
  assert.equal(await page.locator('.site-footer a[href="/notificacoes/"]').count(), 0);
  await page.keyboard.press("End");
  await page.waitForFunction((key) => JSON.parse(localStorage.getItem(key))?.percent === 100, readingKey(edition));
  await endLink.focus();
  await page.waitForFunction(() => document.activeElement.matches(".authorial-back a"));
  assert.equal(await page.locator(".authorial-progress").evaluate((progress) => progress.value), 100);
  assert.deepEqual(requests.map((request) => request.url()).filter((url) =>
    /\/(?:web-push|subscriptions?|subscribe|notificacoes)(?:\/|$)/i.test(new URL(url).pathname)), []);
  assert.equal(await page.evaluate(() => window.notificationPrompts), 0);
  page.off("request", recordRequest);
  if (evidence && edition.lang === "pt-BR") {
    await page.screenshot({ path: path.join(evidence, "grupo-3-encerramento-390.png") });
  }
  for (const [position, url] of related.entries()) {
    if (position > 0) {
      await card.locator('[data-article-open="title"]').press("Enter");
      await page.waitForURL(origin + edition.url);
    }
    await page.locator(`[data-authorial-next][href="${url}"]`).press("Enter");
    await page.waitForURL(origin + url);
    assert.equal(await endLink.getAttribute("href"), index);
    await endLink.press("Enter");
    await page.waitForURL(index);
    assert.equal(await card.locator("[data-reading-state]").isVisible(), true);
    assert.equal(await card.locator('[data-article-open="continue"]').isVisible(), false);
  }
  await card.locator("[data-reading-state]").evaluate((state, text) => { state.textContent = text; }, localOnly);
  await page.locator("#article-search").fill(localOnly);
  await page.locator(".authorial-no-results:not([hidden])").waitFor();
  await page.goto(index);
  await page.evaluate(({ key, saved }) => localStorage.setItem(key, saved), { key: readingKey(edition), saved });
  const second = await page.context().newPage();
  try {
    await second.goto(origin + edition.url + "#" + section);
    await second.waitForFunction((id) =>
      document.querySelector("[data-authorial-toc] [aria-current=location]")?.hash === "#" + id &&
      document.getElementById(id).getBoundingClientRect().top >=
        document.querySelector(".site-header").getBoundingClientRect().bottom - 1,
    section, { timeout: 5000 });
    assert.equal(await second.locator("[data-resume]").isVisible(), false);
    await second.goto(origin + edition.url + "index.html");
    assert.equal(await second.locator("[data-resume]").isVisible(), true);
    assert.ok(await second.evaluate(() => scrollY < 300));
    await second.locator("[data-clear-progress]").press("Enter");
    await second.waitForFunction(() => document.activeElement.matches("[data-progress-status]"));
    await page.waitForFunction(() => document.querySelectorAll("[data-reading-state]:not([hidden])").length === 0);
    await second.evaluate(({ key, saved }) => localStorage.setItem(key + "-old", saved), { key: readingKey(edition), saved });
    await second.reload();
    assert.equal(await second.locator("[data-reading-controls]").isVisible(), false);
    for (const record of ["{", saved.replace(/"section":\d+/, '"section":9999')]) {
      await second.evaluate(({ key, record }) => localStorage.setItem(key, record), { key: readingKey(edition), record });
      await second.reload();
      assert.equal(await second.locator("[data-reading-controls]").isVisible(), false);
    }
    const other = editions.find((item) => item.key === edition.key && item.lang !== edition.lang);
    await second.evaluate(({ key, saved }) => localStorage.setItem(key, saved), { key: readingKey(edition), saved });
    await second.goto(origin + other.url);
    assert.equal(await second.locator("[data-reading-controls]").isVisible(), false);
  } finally {
    await second.evaluate((key) => {
      localStorage.removeItem(key);
      localStorage.removeItem(key + "-old");
    }, readingKey(edition));
    await second.close();
  }
}

async function checkMenu(page, language, width, current) {
  const { compact, installed } = await page.locator("html").evaluate((root) => ({
    compact: root.classList.contains("compact-header"),
    installed: root.classList.contains("pwa-standalone"),
  }));
  if (width === 390) assert.ok(compact);
  if (width === 1440) assert.equal(compact, false);
  const installedNav = page.locator(".installed-nav");
  const bottom = await installedNav.isVisible();
  const toggle = page.locator(".mobile-nav-toggle");
  assert.equal(await toggle.isVisible(), compact && !bottom);
  assert.equal(await page.locator(".site-header .nav").isVisible(), !compact);
  if (bottom) await installedNav.getByRole("button").click();
  else if (compact) await toggle.click();
  const menu = page.locator(compact ? ".mobile-nav-panel" : ".site-header .nav");
  const local = (bottom ? installedNav : menu).getByRole("link", { name: language.index, exact: true });
  assert.equal(await local.getAttribute("aria-current"), current);
  assert.ok(await local.isVisible());
  const presentation = await local.evaluate((link) => {
    const { backgroundColor, borderRadius, textDecorationLine } = getComputedStyle(link);
    return { backgroundColor, borderRadius, textDecorationLine };
  });
  assert.equal(presentation.textDecorationLine, installed && !bottom ? "underline" : "none");
  if (!installed) {
    assert.notEqual(presentation.backgroundColor, "rgba(0, 0, 0, 0)");
    assert.ok(parseFloat(presentation.borderRadius) > 0);
  }
  assert.equal(await menu.locator('a[href="/publicacoes/"]').count(), 0);
  assert.equal(await menu.locator('a[href="/notificacoes/"]').count(), 0);
  assert.equal(await page.locator(".nav-notifications").getAttribute("href"),
    "/notificacoes/" + ({ "pt-BR": "", en: "?lang=en", "es-419": "?lang=es" })[language.lang]);
  assert.equal(await page.locator(".language-switcher a[aria-current=page]").getAttribute("lang"), language.lang);
  if (compact) await page.keyboard.press("Escape");
}

async function captureIssue480(page, lang, name) {
  if (!evidence) return;
  const viewport = page.viewportSize();
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({ path: path.join(evidence, `${lang}-${name}-${width}.png`) });
  }
  await page.setViewportSize(viewport);
}

async function checkSearchHighlights(page, language) {
  await page.goto(origin + language.folder + "?q=C%C3%93NTAINER");
  const card = page.locator(listCard).filter({ has: page.locator('a[data-article-open="title"][href*="dev-containers"]') });
  for (const selector of ["h2", ".authorial-summary", ".authorial-tags", "[data-search-match]"]) {
    const mark = card.locator(selector + " mark").first();
    await mark.waitFor();
    assert.match(await mark.textContent(), /^container$/i);
  }
  const title = card.locator('a[data-article-open="title"]');
  assert.match(await title.textContent(), /Dev Containers/);
  assert.equal(await title.evaluate((link) => getComputedStyle(link).textDecorationLine), "none");
  const read = card.locator('a[data-article-open="read"]');
  assert.match(await read.getAttribute("aria-label"), /Dev Containers/);
  assert.ok(await read.locator('svg[aria-hidden="true"]').isVisible());
  await page.emulateMedia({ media: "print" });
  assert.deepEqual(await read.locator("svg").evaluate((svg) => {
    const style = getComputedStyle(svg);
    return [style.width, style.height, style.fill, style.stroke !== "none"];
  }), ["21px", "21px", "none", true]);
  await page.emulateMedia({ media: null });
  await captureIssue480(page, language.lang, "busca");
  await page.locator("#article-search").fill("container .NET");
  await page.waitForFunction((selector) => {
    const marks = [...document.querySelectorAll(selector)].map((mark) => mark.textContent);
    return marks.includes("Container") && marks.includes(".NET");
  }, listCard + " h2 mark", { timeout: 5000 });
  await page.locator("#article-search").fill("C#");
  await page.waitForFunction((selector) => [...document.querySelectorAll(selector)].some((mark) => mark.textContent === "C#"),
    listCard + " .authorial-tags mark", { timeout: 5000 });
  await page.locator("#article-search").fill("<mark>");
  await page.locator(".authorial-no-results:not([hidden])").waitFor();
  await page.locator("[data-clear-filters]").press("Enter");
  assert.equal(await page.locator(".authorial-list mark").count(), 0);
}

async function checkLibraryUrl(page, language) {
  const edition = editions.find(({ lang, key }) => lang === language.lang && key === "ef-core-11-complex-types");
  const filter = page.locator("#reading-status");
  const favoriteKey = "authorial-favorite-v1:" + language.lang + ":" + edition.source.replace(/\.md$/, "");
  const progressKey = readingKey(edition);
  await page.evaluate(({ favoriteKey, progressKey }) => {
    localStorage.setItem(favoriteKey, "1");
    localStorage.setItem(progressKey, JSON.stringify({ percent: 42, section: 1, offset: .25 }));
  }, { favoriteKey, progressKey });
  const favorites = origin + language.library + "?status=favorites";
  const catalogStatus = origin + language.folder + "?status=favorites";
  const catalogFavorites = origin + language.folder + "?q=EF+Core&status=favorites";
  await page.goto(origin + language.folder + "?utm_source=fixture");
  await filter.selectOption("favorites");
  await page.waitForURL(catalogStatus);
  await page.goto(catalogFavorites + "&utm_source=fixture");
  await page.waitForURL(catalogFavorites);
  assert.equal(await filter.inputValue(), "favorites");
  assert.equal(await page.locator(listCard).count(), 1);
  await page.goto(origin + language.library + "?utm_source=fixture");
  await filter.selectOption("favorites");
  await page.waitForURL(favorites);
  await page.context().setOffline(true);
  try {
    await page.goto(catalogFavorites);
    assert.equal(await filter.inputValue(), "favorites");
    assert.equal(await page.locator(listCard).count(), 1);
    const libraryAlias = origin + language.library + "index.html?status=favorites";
    await page.goto(libraryAlias);
    await page.reload();
    assert.equal(page.url(), libraryAlias);
    assert.equal(await filter.inputValue(), "favorites");
    assert.equal(await page.locator("[data-personal-items] li:visible").count(), 1);
    await page.goto(favorites);
    await page.reload();
    assert.equal(await page.locator("h1").textContent(), language.libraryTitle);
    assert.equal(await filter.inputValue(), "favorites");
    assert.equal(await page.locator("[data-pwa-institutional]").count(), 0);
    const row = page.locator("[data-personal-items] li:visible");
    assert.equal(await row.count(), 1);
    assert.equal(await row.locator("progress").evaluate((progress) => progress.value), 42);
    assert.ok(await row.locator(`a[href="${edition.url}#continue-reading"]`).isVisible());
    assert.equal(await page.locator('[data-library-count="favorites"]').textContent(), "1");
    assert.equal(await page.locator('[data-library-count="partial"]').textContent(), "1");
    await captureIssue480(page, language.lang, "biblioteca");
    await row.locator("[data-favorite]").press("Space");
    assert.equal(await row.count(), 0);
    assert.equal(await page.locator('[data-library-count="favorites"]').textContent(), "0");
    assert.ok(await filter.evaluate((element) => document.activeElement === element));
    await filter.selectOption("partial");
    assert.equal(await row.count(), 1);
    assert.equal(new URL(page.url()).search, "?status=partial");
    await page.goBack();
    assert.equal(await filter.inputValue(), "favorites");
    await page.goto(favorites + "&status=partial");
    assert.equal(await filter.inputValue(), "");
    assert.equal(new URL(page.url()).search, "");
  } finally {
    await page.context().setOffline(false);
    await page.evaluate((key) => localStorage.removeItem(key), progressKey);
  }
}

async function checkIndex(page, language, width) {
  await page.waitForFunction(() => Boolean(document.querySelector('link[href="/assets/css/authorial.css"]')?.sheet));
  await settleRendering(page);
  const trace = await page.evaluate(() => {
    const title = document.querySelector("main h1");
    const first = document.querySelector("main h2");
    const thumbnail = document.querySelector(".authorial-thumbnail");
    const { width: imageWidth, height: imageHeight } = thumbnail.getBoundingClientRect();
    const elements = [...document.querySelectorAll("main h1, main h2, main input, main select, .authorial-thumbnail")];
    return {
      heading: parseFloat(getComputedStyle(title).fontSize),
      top: first.getBoundingClientRect().top,
      padding: parseFloat(getComputedStyle(title.closest("main")).paddingBlockStart),
      imageWidth, imageHeight,
      fits: elements.every((element) => {
        const rect = element.getBoundingClientRect();
        return rect.left >= 0 && rect.right <= innerWidth;
      }),
      scrollWidth: document.scrollingElement.scrollWidth,
    };
  });
  const context = `${browserName} ${language.lang} index at ${width}px`;
  assert.ok(trace.fits && trace.scrollWidth <= width, `${context} ${JSON.stringify(trace)}`);
  assert.ok(Math.abs(trace.imageWidth / trace.imageHeight - 1.5) < 0.03, context);
  if (width >= 768) assert.ok(trace.imageWidth >= 180 && trace.imageWidth <= 220, context);
  assert.equal(await page.locator(`.site-footer a[href="${language.folder}"]`).count(), 0, context);
  assert.equal(await page.locator(".authorial-thumbnail").first().getAttribute("aria-hidden"), "true", context);
  assert.equal(await page.locator(".authorial-thumbnail[data-lazy] img").first().getAttribute("loading"), "lazy", context);
  const utilityHeading = Math.min(40, Math.max(28, 24 + width * .0125));
  assert.ok(Math.abs(trace.heading - utilityHeading) <= .5, `${context}: H1 ${trace.heading}px`);
  if (width >= 901) {
    assert.ok(trace.padding >= 40 && trace.padding <= 48, JSON.stringify(trace));
  }
  if (width === 1363 && language.lang === "pt-BR") {
    assert.ok(trace.top <= 400, JSON.stringify(trace));
    console.log(`PT-BR at 1363×936 (${browserName}): H1 ${trace.heading}px, first H2 ${trace.top.toFixed(2)}px, padding ${trace.padding}px, cover ${trace.imageWidth.toFixed(2)}px.`);
  }
  assert.deepEqual(await page.evaluate(() => window.violations), [], context);
}

async function palette(page) {
  await settleRendering(page);
  return page.evaluate(() => {
    const style = (selector) => getComputedStyle(document.querySelector(selector));
    const luminance = (rgb) => rgb.match(/\d+(?:\.\d+)?/g).slice(0, 3)
      .map((value) => Number(value) / 255)
      .map((value) => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4)
      .reduce((total, value, index) => total + value * [.2126, .7152, .0722][index], 0);
    const background = style("body").backgroundColor;
    const header = style(".site-header").backgroundColor;
    const ratio = (foreground, surface) => {
      const pair = [luminance(foreground), luminance(surface)].sort((first, second) => second - first);
      return (pair[0] + .05) / (pair[1] + .05);
    };
    const pairs = [[".brand", header], [".authorial-lead", background], [".authorial-tag", background]];
    if (document.querySelector("#article-search")) {
      pairs.push(["#article-search", style("#article-search").backgroundColor],
        ["#article-tag", style("#article-tag").backgroundColor]);
    }
    return {
      theme: [style("html").colorScheme, background, header, style("body").color],
      contrast: Object.fromEntries(pairs.map(([selector, surface]) => [selector, ratio(style(selector).color, surface)])),
      focus: ratio(getComputedStyle(document.querySelector(".authorial-tag:focus") ||
        document.querySelector(".authorial-tag")).outlineColor, background),
    };
  });
}

async function checkJourney(page, language, theme) {
  const index = origin + language.folder;
  const query = index + "?q=C%23&tag=ddd";
  const open = page.locator(`${listCard} [data-article-open="title"]`).first();
  await page.goto(index, { waitUntil: "load" });
  await page.emulateMedia({ colorScheme: theme === "light" ? "light" : "dark" });
  if (theme === "high") await setHighContrast(page, true);
  const expectedBackground = { light: "rgb(248, 250, 252)", dark: "rgb(17, 26, 45)", high: "rgb(0, 0, 0)" }[theme];
  await page.waitForFunction((color) => getComputedStyle(document.body).backgroundColor === color, expectedBackground);
  const first = await palette(page);
  assert.equal(first.theme[0], theme === "high" ? "dark" : theme);
  await page.goto(query, { waitUntil: "load" });
  assert.equal(await page.locator(listCard).count(), 2, query);
  assert.equal(await page.locator("#article-search").inputValue(), "C#");
  assert.equal(await page.locator("#article-tag").inputValue(), "ddd");
  const chip = page.locator(`${listCard} [data-topic=ddd]`).first();
  await chip.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  assert.equal(await chip.evaluate((tag) => getComputedStyle(tag).outlineWidth), "3px");
  const focused = await palette(page);
  assert.ok(focused.focus >= 3, JSON.stringify(focused));
  await page.locator("#article-search").focus();
  if (evidence) await page.screenshot({ path: path.join(evidence, `${language.lang}-index-${theme}.png`) });
  const permalink = await open.getAttribute("href");
  await open.press("Enter");
  await page.waitForURL(origin + permalink);
  await page.locator(".authorial-reading h1").waitFor();
  await checkMenu(page, language, 1363, "location");
  const reading = await palette(page);
  assert.deepEqual(reading.theme, first.theme, `${language.lang} ${theme}`);
  if (evidence) await page.screenshot({ path: path.join(evidence, `${language.lang}-reading-${theme}.png`) });
  await page.locator(".authorial-toc summary").press("Enter");
  await page.locator(".authorial-toc nav a").nth(1).press("Enter");
  await page.waitForFunction(() => /^#section-/.test(location.hash) && history.state?.authorialSectionSteps === 1);
  const back = page.locator(".authorial-back a");
  assert.equal(await back.getAttribute("href"), query);
  await back.press("Enter");
  await page.waitForURL(query);
  await page.waitForFunction(() => document.activeElement.matches("[data-article-open=title]"));
  const returned = await palette(page);
  assert.deepEqual(returned.theme, first.theme, `${language.lang} ${theme}`);
  for (const stage of [first, reading, returned]) {
    for (const [selector, ratio] of Object.entries(stage.contrast)) {
      assert.ok(ratio >= 4.5, `${language.lang} ${theme} ${selector} ${ratio.toFixed(2)}:1`);
    }
  }
  if (evidence) await page.screenshot({ path: path.join(evidence, `${language.lang}-return-${theme}.png`) });
  await page.locator("[data-clear-filters]").press("Enter");
  assert.equal(page.url(), index);
  if (theme === "high") await setHighContrast(page, false);
}

async function checkColumn(page, width, context, standalone = false) {
  const trace = await page.evaluate(() => {
    const root = document.documentElement;
    const reading = document.querySelector(".authorial-reading");
    const rect = (element) => element.getBoundingClientRect();
    const blocks = [...reading.querySelectorAll(".authorial-code")];
    const prose = reading.querySelectorAll("article > header > :not([hidden]), .authorial-body > :is(p, ul, ol, blockquote, h2, h3, h4, hr)");
    const paragraph = rect(reading.querySelector(".authorial-body > p"));
    const misaligned = [...prose, ...blocks].filter((element) => {
      const { left, right } = rect(element);
      return Math.abs(left - paragraph.left) >= 1 || Math.abs(right - paragraph.right) >= 1;
    });
    return {
      installed: root.classList.contains("pwa-standalone"),
      rem: parseFloat(getComputedStyle(root).fontSize),
      available: rect(reading.querySelector("article")).width,
      column: paragraph.width,
      scrollWidth: document.scrollingElement.scrollWidth,
      misaligned: misaligned.map((element) => element.className || element.tagName),
      contained: blocks.length > 0 && blocks.every((block) => {
        const pre = block.querySelector("pre");
        return rect(block).width <= paragraph.width && block.scrollWidth <= block.clientWidth &&
          getComputedStyle(pre).overflowX === "auto" && getComputedStyle(pre.querySelector("code")).whiteSpace === "pre";
      }),
    };
  });
  assert.equal(trace.installed, standalone, `Installed context: ${context}`);
  const limit = !standalone && width >= 901 ? 52 : 42;
  const expected = Math.min(trace.available, limit * trace.rem);
  assert.ok(Math.abs(trace.column - expected) < 1, `Column ${trace.column}px, expected ${expected}px: ${context}`);
  assert.deepEqual(trace.misaligned, [], `Both edges must align with the text: ${context}`);
  assert.ok(trace.contained, `Code must scroll inside the reading column: ${context}`);
  assert.ok(trace.scrollWidth <= width, `Page overflow: ${context}`);
}

async function checkInstalledColumns(context, errors) {
  const page = await context.newPage();
  page.on("pageerror", (error) => errors.push(error.message));
  // Mirror test-pwa-installed.cjs so site.js selects the installed layout at startup.
  await page.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true, configurable: true }));
  try {
    for (const edition of editions) {
      const response = await page.goto(origin + edition.url, { waitUntil: "load" });
      assert.equal(response.status(), 200);
      await page.locator("html.pwa-standalone .authorial-reading").waitFor();
      for (const width of widths) {
        await page.setViewportSize({ width, height: 900 });
        await page.waitForFunction((expected) => {
          const article = document.querySelector(".authorial-reading article").getBoundingClientRect();
          const paragraph = document.querySelector(".authorial-body > p").getBoundingClientRect();
          const limit = 42 * parseFloat(getComputedStyle(document.documentElement).fontSize);
          return innerWidth === expected && Math.abs(paragraph.width - Math.min(article.width, limit)) < 1;
        }, width);
        await settleRendering(page);
        await checkColumn(page, width, `${browserName} ${edition.url} ${width}px standalone`, true);
        assert.notEqual(await page.locator(".authorial-toc").evaluate((el) => getComputedStyle(el).position), "sticky");
      }
      assert.deepEqual(await page.evaluate(() => window.violations), [], `CSP violations for installed ${edition.url}`);
    }
    for (const language of languages) {
      for (const width of [390, 1024, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        await page.goto(origin + language.folder);
        await page.locator("html.pwa-standalone .authorial-index").waitFor();
        await checkIndex(page, language, width);
        await checkMenu(page, language, width, "page");
      }
      await checkInstalledReturn(page, language);
    }
  } finally {
    await page.close();
  }
}

async function checkInstalledReturn(page, language) {
  const query = origin + language.folder + "?q=C%23&tag=ddd";
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto(query);
  const open = page.locator(`${listCard} [data-article-open="title"]`).first();
  const permalink = await open.getAttribute("href");
  await open.press("Enter");
  await page.waitForURL(origin + permalink);
  const articles = page.locator('.installed-nav a[data-destination="articles"]');
  await articles.waitFor();
  assert.equal(await articles.getAttribute("aria-current"), "location", language.lang);
  assert.equal(await articles.getAttribute("href"), query, language.lang);
  await articles.press("Enter");
  await page.waitForURL(query);
  await page.waitForFunction(() => document.activeElement.matches("[data-article-open=title]"));
  assert.equal(await articles.getAttribute("aria-current"), "page", language.lang);
  assert.equal(await page.locator("#article-search").inputValue(), "C#");
  assert.equal(await page.locator("#article-tag").inputValue(), "ddd");
}

async function checkLayout(page, width, edition, theme) {
  const context = `${browserName} ${edition.url} ${width}px ${theme}`;
  const colorScheme = theme === "high" ? "dark" : theme;
  const minColors = theme === "high" ? 3 : 4;
  // The viewport, color scheme and inherited token colors can settle in separate frames.
  await page.waitForFunction(({ colorScheme, minColors }) => {
    if (getComputedStyle(document.documentElement).colorScheme !== colorScheme) return false;
    const colors = [...document.querySelectorAll('.authorial-code code [class^="syntax-"]')]
      .map((token) => getComputedStyle(token).color);
    return new Set(colors).size >= minColors;
  }, { colorScheme, minColors }, { timeout: 5000 }).catch(async (error) => {
    const layout = await page.evaluate(() => ({
      viewport: innerWidth,
      scheme: getComputedStyle(document.documentElement).colorScheme,
      compact: matchMedia("(max-width: 640px)").matches,
      contrast: document.documentElement.dataset.contrast,
    }));
    throw new Error(`Article layout did not settle at ${context}: ${JSON.stringify(layout)}`, { cause: error });
  });
  const breadcrumb = page.getByRole("navigation", { name: edition.breadcrumb, exact: true });
  assert.equal(await breadcrumb.getByRole("list").count(), 1);
  const label = edition.index;
  const index = breadcrumb.getByRole("link", { name: label, exact: true });
  assert.equal(await breadcrumb.getByRole("link").count(), 2, context);
  assert.equal(await breadcrumb.locator("li:first-child a svg").count(), 1);
  if (await index.count() !== 1) throw new Error(`Breadcrumb label ${label} at ${context}\n${await breadcrumb.ariaSnapshot()}`);
  assert.equal(await index.getAttribute("href"), edition.folder);
  assert.equal(await breadcrumb.locator('[aria-current="page"]').isVisible(), true);
  const iconAction = page.locator(".authorial-actions-start [data-copy]");
  await iconAction.waitFor();
  const action = await iconAction.evaluate((button) => {
    const icon = button.querySelector("svg");
    return { name: button.getAttribute("aria-label"), width: button.offsetWidth, height: button.offsetHeight,
      iconVisible: getComputedStyle(icon).display !== "none",
      labelVisible: getComputedStyle(button.querySelector(".action-label")).display !== "none" };
  });
  assert.ok(action.name);
  assert.equal(action.iconVisible, true);
  assert.equal(action.labelVisible, false);
  assert.ok(action.width >= 44 && action.height >= 44);
  const trace = await page.evaluate(() => {
    const h1 = document.querySelector(".authorial-reading h1");
    const code = document.querySelector(".authorial-code pre");
    const paragraph = document.querySelector(".authorial-body > p");
    const breadcrumb = document.querySelector(".authorial-reading .authorial-breadcrumbs");
    const rect = (element) => element.getBoundingClientRect().toJSON();
    const luminance = (rgb) => rgb.match(/\d+(?:\.\d+)?/g).slice(0, 3)
      .map(Number).map((value) => value / 255)
      .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
      .reduce((total, value, channel) => total + value * [0.2126, 0.7152, 0.0722][channel], 0);
    const background = luminance(getComputedStyle(code).backgroundColor);
    const colors = new Set([...document.querySelectorAll('.authorial-code code [class^="syntax-"]')]
      .map((token) => getComputedStyle(token).color));
    const ratios = [...colors].map((color) => {
      const foreground = luminance(color);
      return (Math.max(foreground, background) + 0.05) / (Math.min(foreground, background) + 0.05);
    });
    const blocks = [...document.querySelectorAll(".authorial-code pre")];
    return {
      font: parseFloat(getComputedStyle(h1).fontSize),
      scheme: getComputedStyle(document.documentElement).colorScheme,
      scrollWidth: document.scrollingElement.scrollWidth,
      h1: rect(h1), code: rect(code), paragraph: rect(paragraph), breadcrumb: rect(breadcrumb),
      colors: colors.size, contrast: Math.min(...ratios),
      scrollableCode: blocks.some((block) => block.scrollWidth > block.clientWidth),
    };
  });
  assert.equal(trace.scheme, colorScheme, context);
  assert.ok(trace.font >= 26 && trace.font <= 48, `${context}: H1 ${trace.font}px`);
  assert.ok(trace.scrollWidth <= width && trace.code.right <= width && trace.h1.right <= width, `Page overflow: ${context}`);
  assert.ok(Math.abs(trace.h1.left - trace.paragraph.left) < 2, `Prose alignment: ${context}`);
  assert.ok(Math.abs(trace.h1.left - trace.breadcrumb.left) < 2, `Breadcrumb alignment: ${context}`);
  await checkColumn(page, width, context);
  if (width === 1920) {
    const contents = page.locator(".authorial-toc");
    assert.equal(await contents.evaluate((el) => getComputedStyle(el).position), "sticky");
    const body = await page.locator(".authorial-body").boundingBox();
    const sidebar = await contents.boundingBox();
    assert.ok(sidebar.x > body.x + body.width, "The table of contents must fit outside the reading area");
  }
  if (width === 320) assert.ok(trace.scrollableCode, `Oversized code should scroll inside its frame: ${context}`);
  assert.ok(trace.colors >= minColors && trace.contrast >= 4.5,
    `Syntax color and contrast: ${context}, ${trace.colors} colors at ${trace.contrast.toFixed(2)}:1 minimum`);
}

async function copyFromKeyboard(page, edition) {
  const original = fs.readFileSync(path.resolve(__dirname, `../../content/articles/${edition.lang}/${edition.source}`), "utf8")
    .replaceAll("\r\n", "\n").match(/^```csharp\n([\s\S]*?)^```/m)[1];
  const firstBlock = page.locator(".authorial-code").first();
  const button = firstBlock.getByRole("button", { name: edition.copy, exact: true });
  const code = firstBlock.locator("pre > code");
  assert.equal(await code.textContent(), original);
  assert.equal(await firstBlock.locator(".authorial-code-header span").textContent(), "C#");
  await button.press("Enter");
  await page.waitForFunction((expected) => window.copiedCode === expected, original);
  await page.waitForFunction((expected) => document.querySelector(".authorial-code-status").textContent === expected, edition.copied);
  await page.evaluate(() => { window.rejectCopy = true; });
  await button.press("Space");
  await page.waitForFunction(() => document.activeElement.matches(".authorial-code pre"));
  assert.equal(await page.evaluate(() => window.getSelection().getRangeAt(0).cloneContents().textContent), original);
  assert.equal(await code.locator("..").evaluate((pre) => getComputedStyle(pre).outlineWidth), "3px");
  const status = firstBlock.getByRole("status");
  assert.equal(await status.textContent(), await status.getAttribute("data-copy-help"));
  await page.evaluate(() => { window.rejectCopy = false; });
}

async function checkDiagram(page, position = 0) {
  const figure = page.locator("[data-authorial-figure]").nth(position);
  await figure.scrollIntoViewIfNeeded();
  await figure.focus();
  await settleRendering(page);
  const scroll = await page.evaluate(() => scrollY);
  await figure.press("Enter");
  const dialog = page.locator(".authorial-figure-dialog");
  await dialog.waitFor();
  await page.waitForFunction(() => document.activeElement.matches("[data-close-figure]"));
  assert.equal(await dialog.locator("img").getAttribute("alt"), await figure.locator("img").getAttribute("alt"));
  await page.waitForFunction(() => document.querySelector(".authorial-figure-stage img").naturalWidth >= 660);
  await page.keyboard.press("Tab");
  assert.ok(await dialog.evaluate((element) => element.contains(document.activeElement)));
  const stage = dialog.locator(".authorial-figure-stage");
  assert.equal(await stage.evaluate((element) => element.localName), "figure");
  assert.equal(await stage.getAttribute("aria-label"), await dialog.getAttribute("aria-label"));
  if (await stage.evaluate((element) => element.scrollWidth > element.clientWidth)) {
    assert.equal(await stage.evaluate((element) => element === document.activeElement), true);
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(() => document.querySelector(".authorial-figure-stage").scrollLeft > 0);
  }
  assert.ok(await dialog.evaluate((element) => element.getBoundingClientRect().right <= innerWidth &&
    element.getBoundingClientRect().bottom <= innerHeight));
  await page.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  await page.waitForFunction(() => document.activeElement.matches("[data-authorial-figure]") &&
    !document.documentElement.classList.contains("authorial-figure-open"));
  if (await page.evaluate(() => Math.abs(scrollY - scroll)) > 2) {
    throw new Error("Closing the diagram moved the page away from its trigger");
  }
}

async function checkReadingTools(page, edition) {
  const articleUrl = origin + edition.url;
  const headings = page.locator(".authorial-body h2[id]");
  const compact = page.locator(".authorial-toc");
  const fragment = await compact.locator("nav a").nth(3).getAttribute("href");
  const tocLinks = await compact.locator("nav a").evaluateAll((links) => links.map((link) => link.hash.slice(1)));
  assert.deepEqual(tocLinks, await headings.evaluateAll((items) => items.map((item) => item.id)));
  assert.equal(new Set(tocLinks).size, tocLinks.length);
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForFunction(() => document.querySelector(".authorial-progress").value === 0);
  assert.equal(await page.locator("link[rel=canonical]").getAttribute("href"), "https://rodrioliveira.com" + edition.url);

  await page.goto(articleUrl + fragment);
  await page.waitForFunction((hash) => {
    const target = document.getElementById(hash.slice(1)).getBoundingClientRect();
    return target.top >= document.querySelector(".site-header").getBoundingClientRect().bottom && target.top < 250;
  }, fragment);
  await page.locator(`[data-authorial-toc] a[href="${fragment}"][aria-current=location]`).waitFor({ state: "attached" });
  await page.goBack();
  await page.waitForURL(articleUrl);
  await page.goForward();
  await page.waitForURL(articleUrl + fragment);
  await compact.locator("summary").press("Enter");
  const destination = await compact.locator("nav a").nth(1).getAttribute("href");
  await compact.locator("nav a").nth(1).press("Enter");
  await page.waitForURL(articleUrl + destination);
  await page.waitForFunction(() => document.activeElement.id === location.hash.slice(1));
  await page.waitForFunction(() => {
    const { value } = document.querySelector(".authorial-progress");
    return value > 0 && value < 100;
  });
  await page.evaluate(() => scrollBy({ top: document.querySelector(".authorial-body").getBoundingClientRect().bottom - innerHeight - 10 }));
  await page.waitForFunction(() => {
    const { value } = document.querySelector(".authorial-progress");
    return value > 99 && value < 100;
  });
  await page.evaluate(() => scrollBy({ top: document.querySelector(".authorial-body").getBoundingClientRect().bottom - innerHeight + 1 }));
  await page.waitForFunction(() => document.querySelector(".authorial-progress").value === 100);
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForFunction(() => document.querySelector(".authorial-progress").value === 0);

  for (const placement of ["start", "end"]) {
    const actions = page.locator(`.authorial-actions-${placement}`);
    const url = "https://rodrioliveira.com" + edition.url;
    const field = actions.locator("[data-share-url]");
    const copy = actions.locator("[data-copy]");
    const share = actions.locator("[data-share]");
    assert.equal(await field.isVisible(), false);
    await copy.press("Enter");
    assert.equal(await page.evaluate(() => window.copiedCode), url);
    assert.equal(await actions.locator("[data-share-status]").textContent(),
      await actions.locator("[data-share-status]").getAttribute("data-copied"));
    await share.press("Enter");
    assert.equal(await page.evaluate(() => window.sharedArticle.url), url);
    assert.equal(await actions.locator("[data-share-status]").textContent(), "");
    assert.equal(await share.evaluate((el) => el === document.activeElement), true);
    await page.evaluate(() => { window.rejectCopy = true; });
    await copy.press("Enter");
    await page.waitForFunction(() => document.activeElement.matches("[data-share-url]"));
    assert.equal(await field.evaluate((el) => el.readOnly), true);
    assert.equal(await field.evaluate((el) => el.value.slice(el.selectionStart, el.selectionEnd)), url);
    await page.evaluate(() => { window.rejectCopy = false; });
    await copy.press("Enter");
    await field.waitFor({ state: "hidden" });
  }
  const figures = page.locator("[data-authorial-figure]");
  if (edition.key === "domain-events") {
    assert.equal(await figures.count(), 3);
    for (let position = 0; position < 3; position += 1) await checkDiagram(page, position);
    await figures.first().press("Enter");
    await page.locator(".authorial-figure-dialog").waitFor();
    if (evidence) await page.screenshot({ path: path.join(evidence, `${edition.lang}-diagram-390-keyboard.png`) });
    await page.evaluate(() => {
      document.querySelector(".authorial-figure-dialog").close();
      document.querySelector(".authorial-actions-end [data-copy]").focus();
    });
    await page.waitForFunction(() => !document.documentElement.classList.contains("authorial-figure-open"));
    assert.equal(await page.evaluate(() => document.activeElement.matches(".authorial-actions-end [data-copy]")), true);
  } else {
    assert.equal(await figures.count(), 0);
    assert.equal(await page.locator(".authorial-figure-dialog").count(), 0);
  }
}

async function checkWithoutJavaScript(browser) {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  try {
    const page = await context.newPage();
    const url = origin + editions[0].url;
    if (browserName === "webkit") {
      await page.route(url, async (route) => {
        const response = await route.fetch();
        await route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
      });
    }
    await page.goto(url);
    assert.equal(await page.locator(".authorial-progress").isVisible(), false);
    assert.equal(await page.locator(".authorial-narration").count(), 0);
    assert.equal(await page.locator(".authorial-text-layout").evaluate((element) => getComputedStyle(element).paddingBlockStart), "0px");
    assert.equal(await page.locator("[data-copy]:visible, [data-share]:visible, .pwa-save-action").count(), 0);
    assert.equal(await page.locator("[data-share-url]:visible").inputValue(), "https://rodrioliveira.com" + editions[0].url);
    await page.locator(".authorial-toc summary").press("Enter");
    const link = page.locator(".authorial-toc nav a").nth(1);
    const fragment = await link.getAttribute("href");
    await link.press("Enter");
    await page.waitForURL(url + fragment);
    assert.ok(await page.locator("[data-authorial-figure]").first().getAttribute("href"));
    await relatedArticleUrls(page, editions[0]);
    assert.equal(await page.locator(".authorial-notifications").isVisible(), false);
    assert.equal(await page.locator(".authorial-back a").count(), 1);
  } finally {
    await context.close();
  }
}

async function checkTouchAndStorage(browser) {
  const context = await browser.newContext({
    hasTouch: true, isMobile: true, viewport: { width: 844, height: 390 }, serviceWorkers: "block",
  });
  await context.addInitScript(() => {
    CacheStorage.prototype.open = async () => { throw new DOMException("Fixture quota exceeded", "QuotaExceededError"); };
    Object.defineProperty(window, "localStorage", { get() { throw new DOMException("Fixture storage denied", "SecurityError"); } });
    Object.defineProperty(navigator, "share", { value: undefined });
    Object.defineProperty(navigator, "clipboard", { value: undefined });
  });
  try {
    const page = await context.newPage();
    await page.goto(origin + editions[0].url);
    assert.equal(await page.locator(".pwa-save-action:visible, [data-share]:visible").count(), 0);
    await page.locator(".authorial-actions-start [data-copy]").tap();
    await page.locator(".authorial-actions-start [data-share-url]").waitFor();
    const figure = page.locator("[data-authorial-figure]").first();
    await figure.tap();
    const dialog = page.locator(".authorial-figure-dialog");
    await dialog.waitFor();
    await dialog.locator("[data-close-figure]").tap();
    await page.waitForFunction(() => document.activeElement.matches("[data-authorial-figure]"));
    await page.evaluate(() => {
      document.querySelector(".authorial-body").textContent = "Leitura breve.";
      document.querySelector(".authorial-cover").remove();
      document.querySelector(".authorial-toc").remove();
      scrollTo(0, 0);
    });
    await page.waitForFunction(() => document.querySelector(".authorial-progress").value === 100);
    assert.equal(await page.locator("[data-reading-controls]").isVisible(), false);
  } finally {
    await context.close();
  }
}

async function verifyCatalogAndPreferences(browser) {
  const context = await browser.newContext({ serviceWorkers: "allow", viewport: { width: 390, height: 900 } });
  try {
    await context.addInitScript(() => {
      window.persistenceRequests = 0;
      const mode = localStorage.getItem("fixture-persistence");
      Object.defineProperty(navigator, "storage", { value: {
        ...(mode !== "no-status" ? { async persisted() {
          if (mode === "broken-status") throw new Error("Status unavailable");
          return localStorage.getItem("fixture-persistence") === "granted";
        } } : {}),
        ...(mode !== "no-request" ? { async persist() {
          window.persistenceRequests += 1;
          if (mode === "broken-request") throw new Error("Request unavailable");
          if (mode === "deny") return false;
          localStorage.setItem("fixture-persistence", "granted");
          return true;
        } } : {}),
      } });
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (key, value) {
        if (window.failFavorites && key.startsWith("authorial-favorite-v1:")) throw new DOMException("Fixture", "QuotaExceededError");
        return set.call(this, key, value);
      };
    });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (error) => {
      // WebKit reports expected resource failures and canceled loopback imports as page errors.
      const loopbackFailure = ["Response served by service worker is an error", "Cannot load .", "Context is stopped"];
      if (browserName !== "webkit" || !loopbackFailure.includes(error.message)) errors.push(error.message);
    });
    const requested = [];
    page.on("request", (request) => {
      if (request.url().includes("/authorial-search-")) requested.push(request.url());
    });
    await page.goto(origin + "/");
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 25000 });
    assert.deepEqual(requested, []);
    await context.setOffline(true);
    for (const language of languages) {
      await page.goto(origin + language.folder + "?q=C%23&tag=ddd");
      assert.equal(await page.locator("html").getAttribute("lang"), language.lang);
      assert.equal(await page.locator("#article-search").inputValue(), "C#");
      await page.locator(listCard + " [data-copy-state]:visible").first().waitFor();
    }
    await context.setOffline(false);
    for (const language of languages) {
      await page.goto(origin + language.folder + "?q=IDomainEvent");
      const match = page.locator(listCard + ' [data-article-open="match"]:visible');
      await match.first().waitFor();
      const destination = new URL(await match.first().getAttribute("href"), origin);
      assert.match(destination.hash, /^#section-/);
      if (browserName === "webkit") {
        // The byte-for-byte loopback article keeps its HTTPS upgrade CSP.
        const pageResponse = await context.request.get(destination.origin + destination.pathname);
        assert.ok((await pageResponse.text()).includes(`id="${destination.hash.slice(1)}"`));
        continue;
      }
      await match.first().press("Enter");
      await page.waitForURL(destination.href);
      assert.equal(await page.locator(destination.hash).count(), 1);
      await page.goBack();
      await match.first().waitFor();
    }
    await context.setOffline(true);
    for (const language of languages) {
      await page.goto(origin + language.folder + "?q=IDomainEvent+IDomainEvent");
      await page.locator(listCard + ' [data-article-open="match"]:visible').first().waitFor();
    }
    await context.setOffline(false);

    for (const language of languages) {
      await checkSearchHighlights(page, language);
      await checkLibraryUrl(page, language);
    }

    const library = origin + "/en/offline-library/";
    const english = editions.find((edition) => edition.lang === "en" && edition.key === "domain-events");
    await page.goto(library);
    assert.equal(await page.locator("[data-persistent-storage] button").isVisible(), false);
    assert.equal(await page.evaluate(() => window.persistenceRequests), 0);
    await page.goto(origin + english.folder);
    const indexFavorite = page.locator(".authorial-card", { has: page.locator(`a[href="${english.url}"]`) })
      .locator("[data-favorite]");
    await page.evaluate(() => { window.failFavorites = true; });
    await indexFavorite.press("Enter");
    assert.equal(await indexFavorite.getAttribute("aria-pressed"), "false");
    await page.locator("[data-favorite-feedback]:not(:empty)").waitFor();
    await page.evaluate(() => { window.failFavorites = false; });
    await indexFavorite.press("Enter");
    assert.equal(await indexFavorite.getAttribute("aria-pressed"), "true");
    if (browserName === "webkit") {
      await page.goto(library);
      await page.locator("[data-personal-library] #reading-status").selectOption("favorites");
      await page.locator(`[data-personal-items] h3 a[href="${english.url}"]:visible`).waitFor();
      await page.locator("[data-clear-favorites]").press("Enter");
      assert.equal(await page.locator("[data-personal-items] li:visible").count(), 0);
      assert.deepEqual(errors, []);
      console.log("webkit: offline catalogs, search fragments and local favorites verified.");
      return;
    }
    const article = await context.newPage();
    await article.goto(origin + english.url);
    const articleFavorite = article.locator("[data-favorite]");
    assert.equal(await articleFavorite.getAttribute("aria-pressed"), "true");
    await articleFavorite.press("Enter");
    await page.waitForFunction((path) => document.querySelector(`.authorial-card a[href="${path}"]`)
      .closest(".authorial-card").querySelector("[data-favorite]").getAttribute("aria-pressed") === "false", english.url);
    const save = article.locator(".authorial-actions-start .pwa-save-action");
    await save.press("Enter");
    await article.locator(".pwa-save-action.is-saved").first().waitFor();
    await page.locator(".authorial-card [data-copy-state]:visible").first().waitFor();
    await indexFavorite.press("Enter");
    await article.close();
    await page.goto(library);
    await page.locator("[data-personal-library] #reading-status").selectOption("favorites");
    await page.locator(`[data-personal-items] h3 a[href="${english.url}"]:visible`).waitFor();
    await page.locator("[data-clear-favorites]").press("Enter");
    assert.equal(await page.locator("[data-personal-items] li:visible").count(), 0);
    await page.locator("[data-personal-library] #reading-status").selectOption("downloaded");
    await page.locator(`[data-personal-items] h3 a[href="${english.url}"]:visible`).waitFor();
    const persist = page.locator("[data-persistent-storage] button");
    const status = page.locator("[data-persistent-status]");
    for (const [mode, state] of [["deny", "denied"], ["broken-request", "error"], ["request", "granted"]]) {
      await page.evaluate((value) => localStorage.setItem("fixture-persistence", value), mode);
      await page.reload();
      await persist.waitFor();
      assert.equal(await page.evaluate(() => window.persistenceRequests), 0);
      await persist.press("Enter");
      await persist.waitFor({ state: "hidden" });
      assert.equal(await status.textContent(), await status.getAttribute("data-" + state));
      assert.equal(await page.evaluate(() => window.persistenceRequests), 1);
    }
    for (const [mode, state] of [["granted", "granted"], ["no-request", "default"], ["broken-status", "error"], ["no-status", null]]) {
      await page.evaluate((value) => localStorage.setItem("fixture-persistence", value), mode);
      await page.reload();
      await page.locator("[data-pwa-saved] li a").first().waitFor();
      if (state) {
        await status.waitFor();
        assert.equal(await status.textContent(), await status.getAttribute("data-" + state));
      }
      assert.equal(await persist.isVisible(), false);
      assert.equal(await page.evaluate(() => window.persistenceRequests), 0);
    }
    await context.setOffline(true);
    await page.goto(origin + english.url);
    assert.equal(await page.locator(".authorial-reading h1").count(), 1);
    await page.goto(library);
    await page.locator("[data-personal-library] #reading-status").selectOption("downloaded");
    const downloaded = page.locator(`[data-personal-items] h3 a[href="${english.url}"]:visible`);
    await downloaded.waitFor();
    await page.locator("[data-pwa-saved] li button").first().press("Enter");
    await page.locator("[data-pwa-saved] li button").first().waitFor({ state: "hidden" });
    await downloaded.waitFor({ state: "hidden" });
    assert.deepEqual(errors, []);
    console.log(`${browserName}: offline catalogs, search fragments, favorites across tabs and persistence fixtures verified.`);
  } finally { await context.close(); }
}

function mockNarration() {
  const engine = new EventTarget();
  engine.voices = [];
  engine.calls = [];
  engine.cancels = 0;
  engine.getVoices = () => engine.voices;
  engine.speak = (utterance) => {
    if (engine.current) throw new Error("Overlapping utterances");
    engine.current = utterance;
    engine.lateEnd = utterance.onend;
    engine.lateError = utterance.onerror;
    engine.calls.push({ text: utterance.text, rate: utterance.rate, lang: utterance.lang,
      voice: utterance.voice.voiceURI, local: utterance.voice.localService });
  };
  engine.finish = (event = "onend") => {
    const utterance = engine.current;
    engine.current = null;
    utterance[event]?.();
  };
  engine.cancel = () => {
    engine.cancels += 1;
    engine.current = null;
    engine.lateError?.();
  };
  Object.defineProperty(window, "speechSynthesis", { value: engine, configurable: true });
  Object.defineProperty(window, "SpeechSynthesisUtterance", {
    value: class { constructor(text) { this.text = text; } }, configurable: true,
  });
  window.narrationMock = engine;
  window.narrationViolations = [];
  document.addEventListener("securitypolicyviolation", (event) => window.narrationViolations.push(event.violatedDirective));
}

async function checkNarration(browser) {
  const context = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce" });
  await context.addInitScript(mockNarration);
  if (browserName === "webkit") {
    await context.route(origin + "/**", async (route) => {
      if (!route.request().isNavigationRequest()) return route.continue();
      const response = await route.fetch();
      return route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
    });
  }
  const page = await context.newPage();
  const panel = page.locator(".authorial-narration");
  const primary = panel.locator("button").first();
  const stop = panel.locator("button").last();
  const status = panel.getByRole("status");
  const strings = {
    "pt-BR": ["Narração local", "Ouvir artigo", "Pausar", "Retomar", "Parar", "Velocidade", "Nenhuma voz local", "Narração concluída"],
    en: ["Local narration", "Listen to article", "Pause", "Resume", "Stop", "Speed", "No local voice", "Narration complete"],
    "es-419": ["Narración local", "Escuchar artículo", "Pausar", "Reanudar", "Detener", "Velocidad", "No hay una voz local", "Narración terminada"],
  };
  try {
    await page.setViewportSize({ width: 390, height: 844 });
    const script = origin + "/assets/js/authorial.js";
    let releaseScript;
    const waitForRelease = new Promise((resolve) => { releaseScript = resolve; });
    await page.route(script, async (route) => { await waitForRelease; await route.continue(); });
    try {
      await page.goto(origin + editions[0].url, { waitUntil: "commit" });
      const layout = page.locator(".authorial-text-layout");
      await page.waitForFunction(() => {
        const container = document.querySelector(".authorial-text-layout");
        const cover = document.querySelector(".authorial-cover");
        const styles = [...document.querySelectorAll('link[rel="stylesheet"]')];
        return container && cover?.complete && cover.naturalWidth > 0 &&
          styles.every((link) => link.sheet) && parseFloat(getComputedStyle(container).paddingBlockStart) > 0;
      });
      const textOffset = () => layout.evaluate((element) => {
        const cover = document.querySelector(".authorial-cover").getBoundingClientRect();
        const narration = element.previousElementSibling;
        const padding = parseFloat(getComputedStyle(element).paddingBlockStart);
        return {
          offset: element.getBoundingClientRect().top - cover.bottom + padding,
          padding,
          ready: element.hasAttribute("data-narration-ready"),
          panelHeight: narration?.matches(".authorial-narration") ? narration.getBoundingClientRect().height : 0,
        };
      });
      const before = await textOffset();
      releaseScript();
      await panel.locator("summary").waitFor();
      await settleRendering(page);
      const after = await textOffset();
      assert.ok(Math.abs(before.offset - after.offset) <= 1,
        `Mounting the closed panel moved the body: ${JSON.stringify({ before, after })}`);
    } finally {
      releaseScript();
      await page.unroute(script);
    }
    for (const edition of editions.slice(0, languages.length)) {
      const [title, play, pause, resume, stopLabel, speed, unavailable, finished] = strings[edition.lang];
      const alternate = { "pt-BR": "pt-PT", en: "en-US", "es-419": "es-MX" }[edition.lang];
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(origin + edition.url);
      const summary = panel.locator("summary");
      assert.equal(await summary.textContent(), title);
      assert.equal(await primary.textContent(), play);
      await summary.press("Enter");
      await page.waitForFunction((message) => document.querySelector('.authorial-narration [role="status"]').textContent.startsWith(message), unavailable);
      assert.equal(await primary.isVisible(), false);
      assert.ok(await page.locator(".authorial-body h2").first().isVisible());
      await page.evaluate(({ locale, variant }) => {
        const engine = window.narrationMock;
        engine.voices = [
          { lang: locale, voiceURI: "remote", localService: false, default: true },
          { lang: locale, voiceURI: "unknown" },
          { lang: "de-DE", voiceURI: "incompatible", localService: true },
        ];
        engine.dispatchEvent(new Event("voiceschanged"));
        window.addFixtureVoice = () => {
          engine.voices.push({ lang: variant, voiceURI: "variant", localService: true, default: true });
          engine.dispatchEvent(new Event("voiceschanged"));
        };
      }, { locale: edition.lang, variant: alternate });
      assert.equal(await primary.isVisible(), false);
      await page.evaluate(() => window.addFixtureVoice());
      const rate = panel.getByLabel(speed, { exact: true });
      assert.equal(await primary.textContent(), play);
      assert.equal(await stop.textContent(), stopLabel);
      assert.equal(await rate.inputValue(), "1");
      assert.equal(await page.evaluate(() => window.narrationMock.calls.length), 0);

      // Larger type and all required widths, with native keyboard focus and touch-size controls.
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 844 });
        await page.emulateMedia({ colorScheme: width < 768 ? "dark" : "light" });
        assert.ok(await panel.evaluate((element) => {
          const bounds = element.getBoundingClientRect();
          return [...element.querySelectorAll("button, select, summary")].every((control) => {
            const rect = control.getBoundingClientRect();
            return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1 && rect.height >= 24;
          });
        }));
      }
      await page.locator("html").evaluate((root) => { root.style.fontSize = "200%"; });
      await page.setViewportSize({ width: 320, height: 844 });
      assert.ok(await panel.evaluate((element) => element.scrollWidth <= element.clientWidth + 1));
      await page.locator("html").evaluate((root) => root.style.removeProperty("font-size"));
      if (evidence) {
        await page.setViewportSize({ width: 390, height: 844 });
        await panel.scrollIntoViewIfNeeded();
        await panel.screenshot({ path: path.join(evidence, `narration-${edition.lang}.png`) });
      }

      await primary.press("Enter");
      const first = await page.evaluate(() => window.narrationMock.calls[0]);
      assert.deepEqual([first.voice, first.lang, first.local], ["variant", alternate, true]);
      assert.equal(await primary.textContent(), pause);
      assert.ok(await primary.evaluate((button) => button === document.activeElement && getComputedStyle(button).outlineStyle !== "none"));
      await primary.press("Space");
      assert.equal(await primary.textContent(), resume);
      await rate.selectOption("1.25");
      await page.evaluate(() => { window.oldEnd = window.narrationMock.lateEnd; });
      await primary.press("Enter");
      await page.evaluate(() => window.oldEnd());
      const resumed = await page.evaluate(() => window.narrationMock.calls.at(-1));
      assert.equal(await page.evaluate(() => window.narrationMock.calls.length), 2);
      assert.deepEqual([resumed.text, resumed.rate], [first.text, 1.25]);
      await rate.selectOption("1.5");
      await page.evaluate(() => window.narrationMock.finish());
      assert.equal(await page.evaluate(() => window.narrationMock.calls.at(-1).rate), 1.5);
      await stop.press("Enter");
      assert.equal(await primary.textContent(), play);

      await page.evaluate((locale) => {
        const engine = window.narrationMock;
        engine.voices.push({ lang: locale, voiceURI: "exact", localService: true });
        const body = document.querySelector(".authorial-body");
        const node = (tag, text) => Object.assign(document.createElement(tag), { textContent: text });
        const list = node("ul", "");
        const parent = node("li", "Parent item.");
        const children = node("ul", "");
        children.append(node("li", "Nested item."));
        const table = node("table", "");
        const row = table.createTBody().insertRow();
        row.append(node("th", "Table header must be skipped."));
        row.insertCell().append(node("p", "Table data must be skipped."));
        table.createCaption().textContent = "Table caption.";
        parent.append(children, " Tail item.", table, " After the table.");
        list.append(parent);
        const longText = "A complete sentence. ".repeat(28) + "A long token " + "😀".repeat(115);
        const hidden = node("p", "Hidden prose.");
        hidden.hidden = true;
        body.prepend(node("h3", "Heading reads first."), node("p", longText), list,
          node("pre", "SOURCE_CODE_MUST_NOT_BE_SPOKEN"), node("figcaption", "Useful caption."), hidden);
        engine.calls.length = 0;
      }, edition.lang);
      const readings = await page.evaluate(() => {
        const engine = window.narrationMock;
        document.querySelector(".narration-controls button").click();
        for (let step = 0; step < 600 && engine.current; step += 1) engine.finish();
        return engine.calls;
      });
      assert.equal(await status.textContent(), `${finished}.`);
      assert.equal(readings[0].text, "Heading reads first.");
      assert.ok(readings[1].text.endsWith("sentence."));
      assert.ok(readings.every((item) => item.voice === "exact" && item.local && item.lang === edition.lang && item.text.length <= 220));
      const text = readings.map((item) => item.text).join(" ");
      assert.doesNotMatch(text, /Table (header|data) must be skipped\./);
      assert.match(text, /Parent item\. Nested item\. Tail item\. Table caption\. After the table\. Useful caption\./);
      assert.doesNotMatch(text, /SOURCE_CODE_MUST_NOT_BE_SPOKEN|Hidden prose\.|[\uD800-\uDFFF]/u);
      assert.deepEqual(await page.evaluate(() => window.narrationViolations), []);
      await primary.press("Enter");
      await page.evaluate(() => window.narrationMock.finish("onerror"));
      assert.equal(await primary.textContent(), play);
      assert.ok((await status.textContent()).length > 0);
      await primary.press("Enter");
      await summary.press("Enter");
      await page.waitForFunction(() => window.narrationMock.current === null);
      await summary.press("Enter");
      assert.equal(await primary.textContent(), resume);
      await primary.press("Enter");
      await page.evaluate(() => {
        window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
        window.narrationMock.lateEnd();
        window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
      });
      assert.equal(await primary.textContent(), play);
      assert.equal(await page.evaluate(() => window.narrationMock.current), null);
      await primary.press("Enter");
      await page.evaluate(() => {
        window.addEventListener("pagehide", () => {
          sessionStorage.setItem("narration-test-pagehide", String(window.narrationMock.current === null));
        }, { once: true });
      });
      await page.goto(origin + edition.folder);
      assert.equal(await page.evaluate(() => sessionStorage.getItem("narration-test-pagehide")), "true");
      await page.evaluate(() => sessionStorage.removeItem("narration-test-pagehide"));
      assert.equal(await panel.count(), 0);
    }
  } finally {
    await context.close();
  }

  const unsupported = await browser.newPage({ serviceWorkers: "block" });
  try {
    await unsupported.addInitScript(() => Object.defineProperty(window, "speechSynthesis", { value: undefined }));
    if (browserName === "webkit") {
      await unsupported.route(origin + editions[0].url, async (route) => {
        const response = await route.fetch();
        return route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
      });
    }
    await unsupported.goto(origin + editions[0].url);
    await unsupported.locator(".authorial-narration summary").press("Enter");
    assert.equal(await unsupported.locator(".authorial-narration [role=status]").textContent(), "Este navegador não oferece narração.");
    assert.equal(await unsupported.locator(".authorial-narration button").count(), 0);
    assert.ok(await unsupported.locator(".authorial-body h2").first().isVisible());
  } finally {
    await unsupported.context().close();
  }
}

async function checkOpeningActions(page, edition) {
  const viewport = page.viewportSize();
  await page.evaluate((key) => localStorage.setItem(key, JSON.stringify({
    section: 1, offset: 0.25, percent: 5,
  })), readingKey(edition));
  await page.reload({ waitUntil: "load" });
  const actions = page.locator(".authorial-actions-start");
  const legend = await actions.locator("legend").textContent();
  assert.ok(legend);
  assert.equal(await page.getByRole("group", { name: legend, exact: true }).count(), 1);
  const status = page.locator("output[data-progress-status]");
  assert.equal(await status.getAttribute("aria-live"), "polite");
  for (const width of [1440, 320, 360, 390]) {
    await page.setViewportSize({ width, height: 900 });
    const selectors = [".pwa-save-action", "[data-copy]", "[data-share]", "[data-favorite]", "[data-resume]", "[data-clear-progress]"];
    for (const selector of selectors) await actions.locator(selector).waitFor();
    const geometry = await actions.evaluate((group, selectors) => [...group.querySelectorAll(selectors.join(", "))]
      .map((control) => ({
        action: selectors.find((selector) => control.matches(selector)),
        box: control.getBoundingClientRect().toJSON(),
      })), selectors);
    assert.deepEqual(geometry.map(({ action }) => action), selectors);
    for (const { action, box } of geometry) {
      assert.ok(box.width >= 44 && box.height >= 44, `${action} target at ${width}px`);
      assert.ok(box.left >= 0 && box.right <= width, `${action} fits at ${width}px`);
      if (width === 1440) assert.ok(Math.abs(box.y - geometry[0].box.y) <= 1, `${action} shares the wide row`);
    }
    assert.match(await actions.locator("[data-resume-percent]").textContent(), /5\s*%/);
  }
  await actions.locator("[data-share]").press("Enter");
  assert.equal(await page.evaluate(() => window.sharedArticle.url), "https://rodrioliveira.com" + edition.url);
  await actions.locator("[data-clear-progress]").press("Enter");
  await page.waitForFunction(() => document.activeElement.matches("output[data-progress-status]"));
  await actions.locator("[data-resume]").waitFor({ state: "hidden" });
  await actions.locator("[data-share]").waitFor();
  await page.setViewportSize(viewport);
}

async function verifyOffline(browser) {
  const context = await browser.newContext({ serviceWorkers: "allow", permissions: ["clipboard-read", "clipboard-write"] });
  try {
    await context.addInitScript(mockNarration);
    await context.addInitScript(() => {
      Object.defineProperty(navigator, "share", { value: async (data) => { window.sharedArticle = data; } });
      Object.defineProperty(navigator, "canShare", { value: () => true });
    });
    const page = await context.newPage();
    const url = origin + editions[0].url;
    // Start the same way as the PWA fixtures. The saved article stays byte-for-byte intact.
    await page.route(origin + "/", async (route) => {
      const response = await route.fetch();
      await route.fulfill({ response, body: (await response.text()).replace("; upgrade-insecure-requests", "") });
    }, { times: 1 });
    await page.goto(origin + "/", { waitUntil: "load" });
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
    await page.goto(url, { waitUntil: "load" });
    await checkOpeningActions(page, editions[0]);
    const saveTop = page.locator(".authorial-actions-start .pwa-save-action");
    const saveEnd = page.locator(".authorial-actions-end .pwa-save-action");
    await saveTop.waitFor();
    await saveEnd.waitFor();
    assert.equal(await saveTop.getAttribute("aria-label"), "Salvar para ler offline");
    assert.deepEqual(await page.evaluate(() => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]")), []);
    await page.evaluate(() => {
      const worker = navigator.serviceWorker.controller;
      const send = worker.postMessage.bind(worker);
      window.saves = 0;
      worker.postMessage = (message, ports) => {
        if (message.type === "PWA_SAVE") {
          window.saves += 1;
          window.completeSave = () => send(message, ports);
        } else send(message, ports);
      };
    });
    await saveTop.press("Enter");
    await page.evaluate(() => {
      document.querySelector(".authorial-actions-end .pwa-save-action").click();
      const send = window.completeSave;
      delete navigator.serviceWorker.controller.postMessage;
      send();
    });
    await page.waitForFunction((route) => JSON.parse(localStorage.getItem("pwa-saved-pages-v1") || "[]")
      .some((item) => item.path === route), new URL(url).pathname);
    await page.getByRole("button", { name: "Remover cópia offline", exact: true }).first().waitFor();
    assert.equal(await saveEnd.getAttribute("aria-label"), "Remover cópia offline");
    assert.equal(await page.evaluate(() => window.saves), 1);
    assert.equal(await page.locator(".pwa-reading li a").count(), 1);
    const section = await readPartially(page, editions[0]);
    await context.setOffline(true);
    await page.goto(origin + "/biblioteca-offline/", { waitUntil: "load" });
    const savedArticle = page.locator(`[data-pwa-saved] a[href="${editions[0].url}#continue-reading"]`);
    await savedArticle.waitFor();
    const removeSaved = page.locator("[data-pwa-saved] li button");
    for (const control of [savedArticle, removeSaved]) {
      const previous = await control.elementHandle();
      await control.evaluate((element) => {
        element.focus();
        window.dispatchEvent(new StorageEvent("storage", { key: "pwa-saved-pages-v1" }));
      });
      await page.waitForFunction((element) => !element.isConnected, previous);
      assert.ok(await control.evaluate((element) => document.activeElement === element));
      await previous.dispose();
    }
    await savedArticle.evaluate((link, key) => {
      link.focus();
      window.fixtureReadingProgress = localStorage.getItem(key);
      localStorage.setItem(key, '{"percent":100}');
      window.dispatchEvent(new StorageEvent("storage", { key: "pwa-saved-pages-v1" }));
    }, readingKey(editions[0]));
    const savedTitle = page.locator(`[data-pwa-saved] a[href="${editions[0].url}"]`);
    await page.waitForFunction((path) => document.activeElement.getAttribute("href") === path, editions[0].url);
    assert.ok(await savedTitle.evaluate((title) => title === document.activeElement));
    await page.evaluate((key) => {
      localStorage.setItem(key, window.fixtureReadingProgress);
      window.dispatchEvent(new StorageEvent("storage", { key }));
    }, readingKey(editions[0]));
    await savedArticle.waitFor();
    await savedArticle.evaluate(async (link, url) => {
      const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
      window.fixtureSavedResponse = await cache.match(url);
      await cache.delete(url);
      link.focus();
      link.click();
    }, url);
    await page.getByText("Esta cópia offline não está mais disponível.").waitFor();
    assert.equal(page.url(), origin + "/biblioteca-offline/");
    assert.equal(await savedArticle.count(), 0);
    await page.evaluate(async (url) => {
      const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
      await cache.put(url, window.fixtureSavedResponse);
    }, url);
    await page.reload();
    await savedArticle.waitFor();
    await context.setOffline(false);
    const updatingTab = await context.newPage();
    try {
      // A second navigation lets the real worker compare the saved digest against the live fixture.
      const cdp = await context.newCDPSession(updatingTab);
      await cdp.send("Emulation.setScriptExecutionDisabled", { value: true });
      await page.bringToFront();
      await savedArticle.focus();
      await page.evaluate(async (url) => {
        const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
        const response = await cache.match(url);
        window.fixtureSavedResponse = response.clone();
        const headers = new Headers(response.headers);
        headers.set("x-pwa-saved-digest", "0".repeat(64));
        await cache.put(url, new Response(response.body, { headers }));
      }, url);
      const live = await updatingTab.goto(url);
      assert.equal(live.status(), 200);
      assert.equal(live.fromServiceWorker(), true);
      await savedArticle.waitFor({ state: "detached" });
      assert.ok(await page.locator("[data-pwa-saved]").evaluate((list) => document.activeElement === list));
      assert.equal(await page.locator(`[data-pwa-saved] a[href="${editions[0].url}"]`).count(), 0);
      await page.evaluate(async (url) => {
        const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
        await cache.put(url, window.fixtureSavedResponse);
      }, url);
    } finally {
      await updatingTab.close();
    }
    await context.setOffline(true);
    await page.reload();
    await savedArticle.waitFor();
    if (evidence) {
      await savedArticle.scrollIntoViewIfNeeded();
      await savedArticle.focus();
      await page.screenshot({ path: path.join(evidence, "grupo-3-biblioteca-offline.png") });
    }
    const [response] = await Promise.all([page.waitForNavigation({ waitUntil: "load" }), savedArticle.press("Enter")]);
    assert.equal(response.fromServiceWorker(), true, "The saved article should be served by the Service Worker");
    assert.equal(response.status(), 200);
    await page.waitForFunction((id) => document.querySelector("[data-authorial-toc] [aria-current=location]")?.hash === "#" + id, section);
    const code = page.locator(".authorial-code pre > code").first();
    assert.ok((await code.locator("span").count()) > 0);
    const token = code.locator("span").first();
    assert.notEqual(await token.evaluate((span) => getComputedStyle(span).color), await code.evaluate((item) => getComputedStyle(item).color));
    await page.getByRole("button", { name: editions[0].copy, exact: true }).first().click();
    await page.waitForFunction(() => document.querySelector(".authorial-code-status").textContent === "Código copiado.");
    const pasted = await page.evaluate(() => navigator.clipboard.readText());
    assert.equal(pasted.replaceAll("\r\n", "\n"), await code.textContent());

    const narration = page.locator(".authorial-narration");
    await page.evaluate(() => window.narrationMock.voices.push({ lang: "pt-BR", voiceURI: "offline", localService: true }));
    await narration.locator("summary").press("Enter");
    const storage = () => page.evaluate(() => ({ ...localStorage }));
    const beforeNarration = await storage();
    await narration.evaluate((element) => {
      element.querySelector("button").click();
      window.narrationMock.finish();
      element.querySelector("button:last-of-type").click();
    });
    assert.deepEqual(await page.evaluate(() => window.narrationMock.calls.map((item) => item.voice)), ["offline", "offline"]);
    assert.deepEqual(await storage(), beforeNarration);
    assert.deepEqual(await page.evaluate(() => window.narrationViolations), []);
    await narration.locator("summary").press("Enter");

    // A worker update may serve the new CSS alongside HTML saved by an older release.
    await page.evaluate(() => document.documentElement.classList.replace("authorial-page", "authorial-article"));
    await page.emulateMedia({ colorScheme: "light", contrast: "no-preference" });
    await page.locator("#appearance-toggle").click();
    await page.locator('#appearance-options [value="system"]').check();
    await page.keyboard.press("Escape");
    await checkLayout(page, page.viewportSize().width, editions[0], "light");
    await page.emulateMedia({ colorScheme: "dark" });
    await setHighContrast(page, true);
    await checkLayout(page, page.viewportSize().width, editions[0], "high");
    await checkDiagram(page);
    await page.keyboard.press("End");
    await page.waitForFunction((key) => JSON.parse(localStorage.getItem(key))?.percent === 100, readingKey(editions[0]));
    await page.locator("[data-clear-progress]").press("Enter");
    await page.waitForFunction((key) => {
      const value = JSON.parse(localStorage.getItem(key));
      return value?.reset && value.percent === undefined;
    }, readingKey(editions[0]));
    assert.equal(await saveTop.getAttribute("aria-label"), "Remover cópia offline");
    assert.ok(await page.evaluate(async (url) => {
      const cache = await caches.open("rodrigo-portfolio-pwa-saved-v1");
      return Boolean(await cache.match(url));
    }, url));
    await page.keyboard.press("End");
    await page.waitForFunction((key) => JSON.parse(localStorage.getItem(key))?.percent === 100, readingKey(editions[0]));
    await saveEnd.press("Enter");
    await page.getByText("Removido da leitura offline.", { exact: true }).waitFor();
    assert.equal(await saveTop.getAttribute("aria-label"), "Salvar para ler offline");
    assert.equal(await saveEnd.getAttribute("aria-label"), "Salvar para ler offline");
    assert.equal(await page.locator(".pwa-reading li a").count(), 0);
    assert.equal(await saveEnd.evaluate((button) => button === document.activeElement), true);
    assert.ok(await page.evaluate((key) => localStorage.getItem(key), readingKey(editions[0])));
    await saveTop.press("Enter");
    await page.getByText("Não foi possível concluir o download. Tente novamente com conexão.", { exact: true }).waitFor();
    assert.equal(await saveTop.getAttribute("aria-label"), "Salvar para ler offline");
  } finally {
    await context.close();
  }
}

(async () => {
  if (evidence) fs.mkdirSync(evidence, { recursive: true });
  const browser = await playwright[browserName].launch();
  try {
    await checkNarration(browser);
    await verifyCatalogAndPreferences(browser);
    const context = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce", contrast: "no-preference" });
    const external = [];
    const errors = [];
    await context.addInitScript(() => localStorage.setItem("portfolio-theme", "system"));
    await context.route("**/*", async (route) => {
      if (new URL(route.request().url()).origin !== origin) {
        external.push(route.request().url());
        return route.abort();
      }
      if (browserName === "webkit" && route.request().isNavigationRequest()) {
        // WebKit can upgrade the fixture's loopback subresources to HTTPS.
        const response = await route.fetch();
        const body = (await response.text()).replace("; upgrade-insecure-requests", "");
        return route.fulfill({ response, body });
      }
      return route.continue();
    });
    await context.addInitScript(() => {
      window.violations = [];
      window.notificationPrompts = 0;
      if ("Notification" in window) Notification.requestPermission = async () => {
        window.notificationPrompts += 1;
        return "denied";
      };
      document.addEventListener("securitypolicyviolation", (event) => window.violations.push(event.effectiveDirective));
      Object.defineProperty(navigator.clipboard, "writeText", { value: async (value) => {
        if (window.rejectCopy) throw new Error("Clipboard permission denied in fixture");
        window.copiedCode = value;
      } });
      Object.defineProperty(navigator, "share", { value: async (data) => {
        window.sharedArticle = data;
        throw new DOMException("Cancelled in fixture", "AbortError");
      } });
      Object.defineProperty(navigator, "canShare", { value: () => true });
    });
    let page;
    for (const width of widths) {
      page = await context.newPage();
      page.on("pageerror", (error) => errors.push(error.message));
      await page.setViewportSize({ width, height: 900 });
      for (const language of languages) {
        await page.goto(origin + language.folder, { waitUntil: "load" });
        await checkIndex(page, language, width);
        if ([390, 1024, 1440].includes(width)) await checkMenu(page, language, width, "page");
      }
      for (const edition of editions) {
        await page.emulateMedia({ colorScheme: "dark" });
        const response = await page.goto(origin + edition.url, { waitUntil: "load" });
        assert.equal(response.status(), 200);
        assert.equal(await page.locator("html").getAttribute("lang"), edition.lang);
        assert.equal(await page.getByRole("heading", { level: 1 }).count(), 1);
        for (const theme of ["dark", "light"]) {
          await page.emulateMedia({ colorScheme: theme });
          await checkLayout(page, width, edition, theme);
          if (evidence && edition.key === "domain-events" && [390, 768, 1440].includes(width)) {
            await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
            await page.screenshot({ path: path.join(evidence, `${edition.lang}-${width}-${theme}.png`) });
            if (edition.lang === "pt-BR" && width === 1440) {
              await page.locator(".authorial-code").first().screenshot({ path: path.join(evidence, `codigo-${theme}.png`) });
            }
          }
          if (evidence && edition.key === "ef-core-11-complex-types" && edition.lang === "pt-BR" && width === 1440) {
            await page.locator(".authorial-code pre > code").evaluateAll((blocks) => {
              const snippet = blocks.find((code) => code.textContent.trim().startsWith("builder.HasKey(")) || blocks[0];
              snippet.scrollIntoView({ block: "center", behavior: "instant" });
            });
            await page.screenshot({ path: path.join(evidence, `ef-core-coluna-${theme}.png`) });
          }
        }
        if (width === 390) {
          await copyFromKeyboard(page, edition);
          await page.goto(origin + edition.url, { waitUntil: "load" });
          await checkReadingTools(page, edition);
        }
        if (width === 320 || width === 1440) {
          await page.evaluate(() => {
            const longTitle = "Título extenso com palavras e um identificador ".repeat(6) + "Identificador".repeat(12);
            document.querySelector(".authorial-reading h1").textContent = longTitle;
            document.querySelector(".authorial-breadcrumbs [aria-current='page'] span").textContent = longTitle;
          });
          await checkLayout(page, width, edition, "light");
          {
            assert.ok(await page.locator(".authorial-breadcrumbs [aria-current='page'] span")
              .evaluate((item) => item.scrollWidth > item.clientWidth));
          }
        }
        assert.deepEqual(await page.evaluate(() => window.violations), [], `CSP violations for ${edition.lang} at ${width}px`);
      }
      if (width !== widths.at(-1)) await page.close();
    }
    await page.emulateMedia({ colorScheme: "dark" });
    await setHighContrast(page, true);
    await checkLayout(page, widths.at(-1), editions.at(-1), "high");
    const highColor = await page.locator(".syntax-keyword").first().evaluate((token) => getComputedStyle(token).color);
    await setHighContrast(page, false);
    await page.emulateMedia({ colorScheme: "light" });
    await page.waitForFunction((previous) => document.documentElement.dataset.contrast === "normal" &&
      getComputedStyle(document.querySelector(".syntax-keyword")).color !== previous, highColor);
    await checkLayout(page, widths.at(-1), editions.at(-1), "light");
    await checkInstalledColumns(context, errors);
    await page.setViewportSize({ width: 1363, height: 936 });
    await page.emulateMedia({ colorScheme: "light" });
    await page.goto(origin + languages[0].folder, { waitUntil: "load" });
    await checkIndex(page, languages[0], 1363);
    if (evidence) await page.screenshot({ path: path.join(evidence, "pt-BR-index-1363-after.png") });
    for (const language of languages) {
      for (const theme of ["light", "dark", "high"]) await checkJourney(page, language, theme);
    }
    for (const language of languages) await checkContinuity(page, editions.find((item) => item.lang === language.lang));
    assert.deepEqual(errors, []);
    assert.deepEqual(external, [], "Article UI must use only local resources");
    await context.close();
    await checkWithoutJavaScript(browser);
    if (browserName === "chromium") {
      await checkTouchAndStorage(browser);
      await verifyOffline(browser);
    }
    console.log(`${browserName}: two articles, three languages, ${widths.length} widths, browser and standalone layouts, both themes, syntax colors, keyboard copy, CSP and local resources verified.`);
    if (browserName === "chromium") console.log("Chromium: saved article, syntax styles and clipboard verified offline.");
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(browserName, error); process.exitCode = 1; });
