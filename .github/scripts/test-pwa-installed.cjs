"use strict";

const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const http = require("node:http");
const net = require("node:net");
const path = require("node:path");
const fs = require("node:fs");
const { chromium, firefox, webkit } = require("playwright");

const root = path.resolve(__dirname, "../..");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function verifyWebCurrent(link) {
  const state = await link.evaluate((item) => {
    const style = getComputedStyle(item);
    return {
      filled: style.backgroundColor !== "rgba(0, 0, 0, 0)" && style.backgroundColor !== "transparent",
      rounded: parseFloat(style.borderRadius) > 0,
      decoration: style.textDecorationLine,
    };
  });
  assert.deepEqual(state, { filled: true, rounded: true, decoration: "none" });
}

async function verifyIntegratedHeader(browser, origin, engineName) {
  const evidence = process.env.PWA_EVIDENCE_DIR;
  if (evidence) fs.mkdirSync(evidence, { recursive: true });
  const context = await browser.newContext({ reducedMotion: "reduce", serviceWorkers: "block" });
  await context.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: {
      writeText: async (value) => {
        if (window.rejectClipboard) throw Error("Clipboard unavailable");
        window.clipboardValue = value;
      }
    } });
  });
  try {
    const page = await context.newPage();
    await page.route("**/*", async (route) => {
      const request = route.request();
      if (!request.url().startsWith(origin + "/") || request.url().startsWith(origin + "/api/")) return route.abort();
      if (engineName !== "webkit" || request.resourceType() !== "document") return route.continue();
      const response = await route.fetch();
      await route.fulfill({ response, body: (await response.text()).replace(/; upgrade-insecure-requests/g, "") });
    });
    for (const [home, resume, services, articles, query, navigation, pageNavigation, downloadLabel, panelTitle] of [
      ["/", "/curriculo/", "/servicos/", "/artigos/", "", "Navegação principal", "Nesta página", "Baixar currículo em PDF", "Gerencie suas notificações"],
      ["/en/", "/en/resume/", "/en/services/", "/en/articles/", "?lang=en", "Main navigation", "On this page", "Download PDF resume", "Manage your notifications"],
      ["/es/", "/es/curriculo/", "/es/servicios/", "/es/articulos/", "?lang=es", "Navegación principal", "En esta página", "Descargar currículum en PDF", "Administra tus notificaciones"],
    ]) {
      const locale = home.split("/")[1] || "pt";
      await page.setViewportSize({ width: 320, height: 844 });
      await page.goto(origin + resume);
      await page.evaluate((theme) => localStorage.setItem("portfolio-theme", theme), locale === "en" ? "light" : "dark");
      await page.reload();
      const download = page.getByRole("link", { name: downloadLabel, exact: true });
      assert.equal(await download.getAttribute("download"), "rodrigo-de-oliveira.pdf");
      assert.equal(await download.evaluate((link) => link.pathname), resume + "rodrigo-de-oliveira.pdf");
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 844 });
        const box = await download.boundingBox();
        assert.ok(box?.width >= 44 && box.height >= 44 && box.x + box.width <= width);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
      }
      const desktop = page.getByRole("navigation", { name: navigation, exact: true });
      await desktop.waitFor({ state: "visible" });
      const destinations = [home, resume, home + "#projects", articles,
        services, home + "#contact"];
      const desktopLinks = desktop.locator(".desktop-nav-list > li > a");
      assert.deepEqual(await desktopLinks.evaluateAll((links) => links.map((link) => link.getAttribute("href"))), destinations);
      const current = desktop.locator('.desktop-nav-list > li > a[aria-current="page"]');
      assert.equal(await current.getAttribute("href"), resume);
      assert.equal(await desktopLinks.locator("svg:visible").count(), 0);
      assert.ok(await desktopLinks.evaluateAll((links) => links.every((link) => {
        const { width, height } = link.getBoundingClientRect();
        return width >= 24 && height >= 24;
      })));
      await verifyWebCurrent(current);
      const other = desktopLinks.first();
      const background = (link) => link.evaluate((item) => getComputedStyle(item).backgroundColor);
      const idle = await background(other);
      await other.hover();
      assert.notEqual(await background(other), idle);
      assert.notEqual(await background(other), await background(current));
      await page.keyboard.press("Tab");
      await current.focus();
      assert.ok(await current.evaluate((link) =>
        link.matches(":focus-visible") && getComputedStyle(link).outlineStyle === "solid"));
      const submenuToggle = desktop.locator(".desktop-submenu-toggle");
      assert.equal(await submenuToggle.locator("..").locator(":scope > a").getAttribute("href"), resume);
      const submenu = desktop.getByRole("list", { name: pageNavigation, exact: true });
      await submenuToggle.press("Enter");
      await submenu.waitFor({ state: "visible" });
      await submenu.getByRole("link").first().focus();
      await page.keyboard.press("Escape");
      assert.equal(await submenuToggle.getAttribute("aria-expanded"), "false");
      await page.waitForFunction(() => document.activeElement.matches(".desktop-submenu-toggle"));
      if (locale === "pt") {
        await submenuToggle.click();
        const experience = submenu.locator('a[href="#experiencia"]');
        await experience.click();
        await page.waitForFunction(() =>
          window.location.hash === "#experiencia" &&
          document.querySelector(".desktop-submenu [aria-current=location]")?.hash === "#experiencia");
        await page.goto(origin + resume);
      }
      await page.setViewportSize({ width: 390, height: 844 });
      if (evidence) await page.screenshot({ path: path.join(evidence, `ux-resume-${locale}.png`) });
      await page.setViewportSize({ width: 1440, height: 844 });
      await page.goto(origin + home + "#projects");
      assert.equal(await desktop.locator('.desktop-nav-list [aria-current="location"]').getAttribute("href"), home + "#projects");
      assert.equal(await submenuToggle.count(), 0);
      await page.goto(origin + home + "case-studies/portfolio/");
      assert.equal(await submenuToggle.locator("..").locator(":scope > a[aria-current=location]").getAttribute("href"), home + "#projects");
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(origin + services);
      const servicesHero = page.locator(".services-hero .hero-actions");
      assert.deepEqual(await servicesHero.locator("a").evaluateAll((links) =>
        links.map((link) => link.getAttribute("href"))), ["#atuacao"]);
      assert.equal(await page.locator('#contato a[href^="mailto:"]').count(), 1);
      if (evidence) await page.locator(".services-hero").screenshot({ path: path.join(evidence, `ux-services-${locale}-mobile.png`) });
      const menu = page.locator("#mobile-navigation");
      await page.locator(".mobile-nav-toggle").press("Enter");
      const primary = menu.getByRole("navigation", { name: navigation, exact: true });
      const contextual = menu.getByRole("navigation", { name: pageNavigation, exact: true });
      await primary.waitFor({ state: "visible" });
      assert.deepEqual(await primary.locator("a").evaluateAll((links) => links.map((link) => link.getAttribute("href"))), destinations);
      const compactCurrent = primary.locator('[aria-current="page"]');
      assert.equal(await compactCurrent.getAttribute("href"), services);
      assert.equal(await primary.locator("a svg:visible").count(), 0);
      await verifyWebCurrent(compactCurrent);
      assert.equal(await page.locator(".resume-download").count(), 0);
      if (evidence) await page.screenshot({ path: path.join(evidence, `ux-navigation-${locale}.png`) });
      const compactAnchor = contextual.locator("a").first();
      const fragment = await compactAnchor.getAttribute("href");
      await compactAnchor.focus();
      await page.setViewportSize({ width: 1660, height: 844 });
      await page.waitForFunction((href) => document.activeElement.closest(".desktop-submenu:not([hidden])") &&
        document.activeElement.getAttribute("href") === href, fragment);
      await page.keyboard.press("Escape");
      await page.waitForFunction(() => document.activeElement.matches(".desktop-submenu-toggle"));
      await page.setViewportSize({ width: 390, height: 844 });
      await page.waitForFunction(() => document.activeElement.matches(".mobile-nav-toggle"));
      await page.keyboard.press("Enter");
      await contextual.locator("a").first().press("Enter");
      await page.waitForURL(origin + services + "#atuacao");
      assert.equal(await menu.isHidden(), true);
      await page.waitForFunction(() => document.activeElement?.id === "atuacao");
      await menu.locator('.contextual-nav [aria-current="location"]').waitFor({ state: "attached" });
      await page.locator(".mobile-nav-toggle").click();
      await primary.locator("a").first().click();
      await page.waitForURL(origin + home);
      const actions = page.locator(".hero-content .hero-actions > a");
      const bookRoute = { pt: "/livros/", en: "/en/books/", es: "/es/libros/" }[locale] + "engenharia-dotnet/";
      assert.deepEqual(await actions.evaluateAll((links) => links.map((link) => link.getAttribute("href"))),
        ["#projects", resume, "#contact", bookRoute]);
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 844 });
        const geometry = await actions.evaluateAll((links) => links.map((link) => {
          const { x, y, width, height } = link.getBoundingClientRect();
          const { backgroundColor, color, fontSize, fontWeight, borderRadius } = getComputedStyle(link);
          return { x, y, width, height, backgroundColor, color, fontSize, fontWeight, borderRadius };
        }));
        const styles = new Set(geometry.map(({ x, y, width, ...style }) => JSON.stringify(style)));
        assert.equal(styles.size, 1, `${locale} CTA styling at ${width}px`);
        assert.ok(geometry.every((box) => box.x >= 0 && box.x + box.width <= width + 1 && box.height >= 44));
        const rows = new Set(geometry.map(({ y }) => y)).size;
        assert.ok(rows <= 2, `${locale} CTA rows at ${width}px`);
        if (width <= 390) assert.equal(rows, 2, `${locale} mobile CTA alignment`);
        if (evidence && [390, 1440].includes(width)) {
          await page.locator(".hero-content").screenshot({ path: path.join(evidence, `ux-home-${locale}-${width}.png`) });
        }
      }
      const contact = actions.nth(2);
      if (engineName === "webkit") {
        // The WebKit fixture skips links during Tab navigation with its default preferences.
        await contact.focus();
      } else {
        await actions.first().focus();
        await page.keyboard.press("Tab");
        await page.keyboard.press("Tab");
      }
      assert.ok(await contact.evaluate((link) => document.activeElement === link));
      await page.keyboard.press("Enter");
      await page.waitForURL(origin + home + "#contact");
      await page.waitForFunction(() =>
        document.querySelector('.desktop-nav-list a[aria-current="location"]')?.hash === "#contact");
      await page.setViewportSize({ width: 390, height: 844 });
      const homeToggle = page.locator(".mobile-nav-toggle");
      await homeToggle.waitFor({ state: "visible" });
      await homeToggle.press("Enter");
      const compactContact = primary.locator('[aria-current="location"]');
      assert.equal(await compactContact.getAttribute("href"), home + "#contact");
      await verifyWebCurrent(compactContact);
      await page.goto(origin + home);
      await actions.last().press("Enter");
      await page.waitForURL(origin + bookRoute);
      await page.setViewportSize({ width: 1440, height: 844 });
      await page.goto(origin + home);
      const privacy = page.locator(".analytics-notice");
      await privacy.locator("[data-analytics]").waitFor({ state: "attached" });
      assert.equal(await privacy.locator(":scope > p").count(), 0);
      assert.deepEqual(await privacy.locator("details").evaluateAll((nodes) => nodes.map((node) => node.open)), [false, false]);
      assert.ok((await privacy.boundingBox()).height <= 120, `${locale} compact privacy disclosures`);
      const disclosure = privacy.locator("summary").first();
      await disclosure.press("Enter");
      assert.ok(await privacy.locator('a[href^="mailto:"]').isVisible());
      assert.ok((await privacy.boundingBox()).width >= 880, `${locale} desktop privacy reading width`);
      const rss = page.locator('.newsletter-actions a[href$="/rss/#newsletter"]');
      assert.equal(await rss.count(), 1);
      assert.equal(await page.locator('.site-header a[href$="feed.xml"]').count(), 0);
      if (evidence && locale === "en") {
        await page.locator("#writing .section-heading").screenshot({ path: path.join(evidence, "ux-rss-en.png") });
        await privacy.screenshot({ path: path.join(evidence, "ux-privacy-en-desktop.png") });
        await page.setViewportSize({ width: 390, height: 844 });
        await privacy.screenshot({ path: path.join(evidence, "ux-privacy-en-mobile.png") });
      }
      await page.goto(origin + articles);
      const articleActions = page.locator(".authorial-catalog-actions");
      const articleFeed = articleActions.locator('a[href$="/rss/"]');
      assert.equal(await articleFeed.getAttribute("href"), articles + "rss/");
      assert.match(await articleFeed.textContent(), /RSS/);
      assert.ok(await articleFeed.isVisible());
      assert.equal(await articleActions.getByRole("link").count(), 2);
      if (evidence) await articleActions.locator("..").screenshot({ path: path.join(evidence, `ux-article-rss-${locale}.png`) });
      await page.setViewportSize({ width: 390, height: 844 });
      await articleFeed.press("Enter");
      await page.waitForURL(origin + articles + "rss/");
      assert.equal(await page.locator(".pwa-save-action").count(), 0, "RSS utilities are precached and have no article save control");
      await page.locator("#articles button").waitFor({ state: "visible" });
      await page.evaluate(() => { window.rejectClipboard = false; });
      const address = page.locator("#articles input");
      assert.equal(await address.isVisible(), false);
      assert.equal(await page.locator(".rss-feed a[href$='feed.xml']").count(), 0);
      assert.deepEqual(await page.locator('link[rel="alternate"][type="application/rss+xml"]').evaluateAll(
        (links) => links.map((link) => new URL(link.href).pathname).sort()), [articles + "feed.xml", "/newsletter/feed.xml"].sort());
      assert.equal(await address.inputValue(), "https://rodrioliveira.com" + articles + "feed.xml");
      assert.equal(await address.getAttribute("readonly"), "");
      const feed = page.locator("#articles");
      await feed.getByRole("button").press("Enter");
      assert.equal(await page.evaluate(() => window.clipboardValue), await address.inputValue());
      assert.equal(await feed.getByRole("status").textContent(), await feed.getByRole("status").getAttribute("data-copied"));
      await page.evaluate(() => { window.rejectClipboard = true; });
      await feed.getByRole("button").press("Enter");
      assert.equal(await feed.getByRole("status").textContent(), await feed.getByRole("status").getAttribute("data-copy-failed"));
      for (const width of [320, 360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 844 });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      }
      assert.equal(await address.isVisible(), true);
      assert.equal(await address.evaluate((input) =>
        document.activeElement === input && input.selectionStart === 0 && input.selectionEnd === input.value.length), true);
      await page.locator("[data-site-back]").press("Enter");
      await page.waitForURL(origin + articles);
      await page.goto(origin + articles + "rss/");
      await page.locator("[data-site-back]").press("Enter");
      await page.waitForURL(origin + articles);
      const homeUrl = origin + home;
      await page.goto(homeUrl);
      await page.locator(".hero-content .hero-actions > a").nth(1).press("Enter");
      await page.waitForURL(origin + resume);
      assert.equal(await page.locator(".resume-download").getAttribute("download"), "rodrigo-de-oliveira.pdf");
      await page.locator(".skip-link").press("Enter");
      await page.waitForFunction(() => location.hash.length > 1 && history.state?.siteBackDepth === 1);
      await page.locator("[data-site-back]").press("Enter");
      await page.waitForURL(homeUrl);
      await page.locator(".nav-notifications").click();
      await page.waitForURL(origin + "/notificacoes/" + query);
      await page.getByRole("heading", { level: 1, name: panelTitle }).waitFor();
      assert.equal(await page.locator('[data-web-push-activate]').isHidden(), true);
      const notice = page.locator(".web-push-privacy-link a");
      assert.equal(await notice.getAttribute("href"), "/privacidade-web-push/" + query);
      await notice.click();
      await page.waitForURL(origin + "/privacidade-web-push/" + query);
      assert.equal(await page.locator("html").getAttribute("lang"), { pt: "pt-BR", en: "en", es: "es-419" }[locale]);
      await page.setViewportSize({ width: 320, height: 240 });
      await page.waitForFunction(() => document.documentElement.classList.contains("compact-header"));
      await page.locator(".mobile-nav-toggle").click();
      await menu.waitFor({ state: "visible" });
      const panel = await menu.evaluate((element) => ({
        open: !element.hidden,
        scrollable: element.scrollHeight > element.clientHeight,
        fits: element.getBoundingClientRect().bottom <= innerHeight,
        overflow: getComputedStyle(element).overflowY,
      }));
      assert.equal(panel.open && panel.fits, true, JSON.stringify(panel));
      if (panel.scrollable) assert.match(panel.overflow, /auto|scroll/);
      await page.keyboard.press("Escape");
    }
  } finally {
    await context.close();
  }
}

async function verifyMenuFocusOnResize(page, url) {
  const toggle = page.locator(".mobile-nav-toggle");
  const more = page.locator(".installed-nav button");
  const menu = page.locator("#mobile-navigation");
  const focusIs = (selector) => page.waitForFunction((target) => document.activeElement.matches(target), selector);

  await page.setViewportSize({ width: 800, height: 900 });
  await page.goto(url);
  for (const closeFirst of [true, false]) {
    await toggle.press("Enter");
    await menu.waitFor();
    await page.waitForFunction(() => document.activeElement.closest("#mobile-navigation"));
    if (closeFirst) {
      await page.keyboard.press("Escape");
      await focusIs(".mobile-nav-toggle");
    }
    await page.setViewportSize({ width: 600, height: 900 });
    await focusIs(".installed-nav button");
    assert.equal(await more.getAttribute("aria-expanded"), "false");
    assert.equal(await toggle.isVisible(), false);
    await more.press("Enter");
    await menu.waitFor();
    await page.keyboard.press("Escape");
    await focusIs(".installed-nav button");
    await page.setViewportSize({ width: 800, height: 900 });
    await focusIs(".mobile-nav-toggle");
    assert.equal(await toggle.getAttribute("aria-expanded"), "false");
  }

  const desktopLink = page.locator(".site-header .nav a").first();
  if (await desktopLink.count()) {
    for (const [width, trigger] of [[800, ".mobile-nav-toggle"], [600, ".installed-nav button"]]) {
      await page.setViewportSize({ width: 1660, height: 900 });
      await desktopLink.waitFor({ state: "visible" });
      await desktopLink.focus();
      await page.setViewportSize({ width, height: 900 });
      await focusIs(trigger);
      assert.equal(await desktopLink.isVisible(), false);
    }
  }
}

async function captureNavigationStyle(page, widths) {
  const snapshots = [];
  for (const width of widths) {
    await page.setViewportSize({ width, height: 844 });
    await page.waitForFunction((bottom) => document.documentElement.classList.contains("pwa-bottom-nav") === bottom, width <= 700);
    snapshots.push(await page.evaluate(() => {
      const style = (selector, properties) => {
        const computed = getComputedStyle(document.querySelector(selector));
        return properties.map((property) => computed.getPropertyValue(property));
      };
      return {
        canvas: style("body", ["color", "background-color"]),
        header: style(".site-header", ["background-color", "border-bottom-color", "position"]),
        brandColor: style(".brand", ["color"])[0],
        controls: style("#appearance-toggle", ["width", "height", "border-radius", "color", "background-color", "border-color"]),
        bar: style(".installed-nav", ["display", "background-color", "border-top-color"]),
        current: style(".installed-nav [aria-current]", ["color", "background-color", "text-decoration-line"]),
        viewportFits: document.documentElement.scrollWidth <= innerWidth + 1,
      };
    }));
  }
  return snapshots;
}

async function verifyThemes(page, origin, home, resume) {
  const widths = [320, 360, 390, 768, 1024, 1440];
  for (const [theme, contrast, canvas, chrome] of [
    ["dark", "normal", "rgb(17, 26, 45)", "rgb(7, 11, 20)"],
    ["light", "normal", "rgb(248, 250, 252)", "rgb(248, 250, 252)"],
    ["dark", "high", "rgb(0, 0, 0)", "rgb(0, 0, 0)"],
    ["light", "high", "rgb(255, 255, 255)", "rgb(255, 255, 255)"],
  ]) {
    await page.evaluate(([theme, contrast]) => {
      localStorage.setItem("portfolio-theme", theme);
      localStorage.setItem("portfolio-contrast", contrast);
    }, [theme, contrast]);
    await page.goto(origin + home);
    const expected = await captureNavigationStyle(page, widths);
    await page.goto(origin + resume);
    const actual = await captureNavigationStyle(page, widths);
    assert.deepEqual(actual, expected, `${resume} shared shell in ${theme}/${contrast}`);
    for (const [index, appearance] of actual.entries()) {
      assert.equal(appearance.canvas[1], canvas);
      assert.equal(appearance.header[0], chrome);
      assert.equal(appearance.brandColor, appearance.canvas[0]);
      assert.equal(appearance.viewportFits, true);
      assert.equal(appearance.bar[0], widths[index] <= 700 ? "grid" : "none");
      assert.equal(appearance.current[2], "none");
    }
    const brand = page.locator(".brand");
    await brand.hover();
    assert.equal(await brand.evaluate((link) => getComputedStyle(link).color), actual.at(-1).canvas[0],
      `${resume} brand remains readable on hover in ${theme}/${contrast}`);
    await page.mouse.move(0, 0);
    const evidence = process.env.PWA_EVIDENCE_DIR;
    if (evidence) {
      fs.mkdirSync(evidence, { recursive: true });
      await page.setViewportSize({ width: 390, height: 844 });
      await page.screenshot({ path: path.join(evidence, `resume-${resume.split("/").filter(Boolean).join("-")}-${theme}-${contrast}.png`) });
    }
  }
  await page.evaluate(() => {
    localStorage.removeItem("portfolio-theme");
    localStorage.removeItem("portfolio-contrast");
  });
  await page.setViewportSize({ width: 390, height: 844 });
}

async function verifyMotion(page) {
  const openers = [
    [".installed-nav button", "mobile-navigation", 250],
    ["#language-toggle", "header-language-options", 180],
    ["#appearance-toggle", "appearance-options", 180],
  ];
  for (const [opener, id, duration] of openers) {
    await page.evaluate(() => window.disclosureAnimations.length = 0);
    await page.locator(opener).press("Enter");
    await page.waitForFunction((id) => window.disclosureAnimations.some((entry) => entry.id === id), id);
    assert.deepEqual(await page.evaluate((id) => [...new Set(window.disclosureAnimations
      .filter((entry) => entry.id === id).map((entry) => entry.duration))], id), [duration]);
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#" + id).isHidden(), true);
    assert.equal(await page.locator(opener).evaluate((element) => element === document.activeElement), true);
  }

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.waitForFunction(() => matchMedia("(prefers-reduced-motion: reduce)").matches &&
    !matchMedia("(prefers-reduced-motion: no-preference)").matches);
  await page.evaluate(() => window.disclosureAnimations.length = 0);
  for (const [opener, id] of openers) {
    await page.locator(opener).press("Enter");
    assert.equal(await page.locator("#" + id).isVisible(), true);
    assert.equal(await page.locator(opener).getAttribute("aria-expanded"), "true");
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#" + id).isHidden(), true);
  }
  assert.deepEqual(await page.evaluate(() => window.disclosureAnimations), []);
  await page.emulateMedia({ reducedMotion: "no-preference" });
}

(async () => {
  const port = await new Promise((resolve, reject) => {
    const socket = net.createServer();
    socket.once("error", reject);
    socket.listen(0, "127.0.0.1", () => {
      const value = socket.address().port;
      socket.close(() => resolve(value));
    });
  });
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(process.env.PWA_PYTHON || (process.platform === "win32" ? "python" : "python3"), [
    ".github/scripts/serve-test-site.py", "--port", String(port), "--bind", "127.0.0.1", "--directory", root,
  ], { cwd: root, stdio: "ignore", windowsHide: true });
  try {
    let ready = false;
    for (let i = 0; i < 40; i++) {
      ready = await new Promise((resolve) => http.get(origin + "/", (res) => {
        res.resume(); resolve(res.statusCode === 200);
      }).on("error", () => resolve(false)));
      if (ready) break;
      await delay(100);
    }
    assert.equal(ready, true, "local fixture starts");
    const engineName = ["chromium", "firefox", "webkit"].includes(process.env.PWA_TEST_ENGINE)
      ? process.env.PWA_TEST_ENGINE : "chromium";
    const browser = await { chromium, firefox, webkit }[engineName].launch({ headless: true });
    try {
      await verifyIntegratedHeader(browser, origin, engineName);
      const context = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
      if (engineName === "webkit") {
        await context.route("**/*", async (route) => {
          if (route.request().resourceType() !== "document") return route.continue();
          try {
            const response = await route.fetch();
            const body = (await response.text()).replace(/; upgrade-insecure-requests/g, "");
            await route.fulfill({ response, body });
          } catch {
            await route.abort().catch(() => {});
          }
        });
      }
      await context.addInitScript(() => {
        Object.defineProperty(navigator, "standalone", { value: true, configurable: true });
        window.disclosureAnimations = [];
        const animate = Element.prototype.animate;
        Element.prototype.animate = function (keyframes, timing) {
          if (["mobile-navigation", "header-language-options", "appearance-options"].includes(this.id)) {
            window.disclosureAnimations.push({ id: this.id, duration: timing.duration });
          }
          return animate.call(this, keyframes, timing);
        };
      });
      await context.addInitScript(() => {
        Object.defineProperty(navigator.serviceWorker, "controller", { configurable: true, value: {
          postMessage(message, [port] = []) {
            if (message.type !== "PWA_RESUME_PDF") return;
            const bytes = new TextEncoder().encode("%PDF-1.7 fixture").buffer;
            port.postMessage(bytes, [bytes]);
          },
        } });
        Object.defineProperty(navigator, "canShare", { configurable: true, value: ({ files }) =>
          !window.disableNativeFileShare && files.length === 1 && files[0] instanceof File });
        Object.defineProperty(navigator, "share", { configurable: true, value: async ({ files }) => {
          window.sharedPdf = { name: files[0].name, type: files[0].type, content: await files[0].text() };
        } });
      });
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      for (const [home, articles, offline, resume] of [
        ["/", "/artigos/", "/biblioteca-offline/", "/curriculo/"],
        ["/en/", "/en/articles/", "/en/offline-library/", "/en/resume/"],
        ["/es/", "/es/articulos/", "/es/biblioteca-offline/", "/es/curriculo/"],
      ]) {
        await page.goto(origin + home);
        assert.equal(await page.locator(".installed-nav").isVisible(), true,
          `${home} standalone navigation; class=${await page.locator("html").getAttribute("class")}; errors=${errors.join(" | ")}`);
        assert.equal(await page.locator(".mobile-nav-toggle").isVisible(), false);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').count(), 1);
        assert.equal(await page.locator('.installed-nav a[data-destination="articles"]').getAttribute("href"), articles);
        assert.equal(await page.locator('.installed-nav a').count(), 4);
        assert.equal(await page.locator('.installed-nav a[data-destination="offline"]').count(), 0);
        if (engineName === "chromium") {
          await page.emulateMedia({ forcedColors: "active" });
          const active = page.locator('.installed-nav a[aria-current="page"]');
          assert.deepEqual(await active.evaluate((link) => {
            const { outlineStyle, textDecorationLine } = getComputedStyle(link);
            return [outlineStyle, textDecorationLine];
          }), ["solid", "none"]);
          await page.emulateMedia({ forcedColors: "none" });
        }
        assert.equal(await page.locator('.installed-nav a[data-destination="resume"]').getAttribute("href"), resume);
        await page.locator(".installed-nav button").click();
        const installedPrimary = page.locator("#mobile-navigation .mobile-primary-nav");
        assert.equal(await installedPrimary.locator("a svg:visible").count(), 6);
        assert.equal(await installedPrimary.locator("a[aria-current]").evaluate((link) =>
          getComputedStyle(link).textDecorationLine), "underline");
        assert.equal(await page.locator("#mobile-navigation").getAttribute("aria-hidden"), "false");
        await page.locator(`#mobile-navigation a[href="${offline}"]`).waitFor({ state: "visible" });
        assert.doesNotMatch(await page.locator("#mobile-navigation").textContent(), /Publicações|Publications|Publicaciones/);
        assert.equal(await page.locator(`#mobile-navigation a[href="${resume}"]`).isVisible(), true,
          "The complete main navigation is available from installed mode");
        await page.keyboard.press("Escape");
        assert.equal(await page.locator("#mobile-navigation").getAttribute("aria-hidden"), "true");
        assert.equal(await page.evaluate(() => document.activeElement?.matches(".installed-nav button")), true,
          "Escape restores focus to the More button that opened the menu");
        await page.goto(origin + articles);
        assert.equal(await page.locator(".installed-nav").count(), 1,
          `${articles} nav created; page errors: ${errors.join(" | ")}`);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').count(), 1,
          `${articles} active state; page errors: ${errors.join(" | ")}`);
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "articles");
        await page.goto(origin + resume);
        const saveLabel = { "/": "Salvar PDF", "/en/": "Save PDF", "/es/": "Guardar PDF" }[home];
        const save = page.getByRole("button", { name: saveLabel, exact: true });
        await save.waitFor({ state: "visible" });
        assert.equal(await page.locator("a.resume-download").isVisible(), false);
        await save.press("Enter");
        await page.waitForFunction(() => window.sharedPdf || document.querySelector(".resume-download-feedback").textContent);
        if (!await page.evaluate(() => Boolean(window.sharedPdf))) await save.press("Enter");
        await page.waitForFunction(() => Boolean(window.sharedPdf));
        assert.deepEqual(await page.evaluate(() => window.sharedPdf),
          { name: "rodrigo-de-oliveira.pdf", type: "application/pdf", content: "%PDF-1.7 fixture" });
        assert.equal(page.url(), origin + resume);
        assert.equal(context.pages().length, 1);
        if (engineName === "chromium") {
          await page.evaluate(() => { window.disableNativeFileShare = true; });
          const downloadEvent = page.waitForEvent("download");
          await save.press("Enter");
          const file = await downloadEvent;
          assert.equal(file.suggestedFilename(), "rodrigo-de-oliveira.pdf");
          assert.equal(fs.readFileSync(await file.path(), "utf8"), "%PDF-1.7 fixture");
          assert.equal(page.url(), origin + resume);
        }
        assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "resume");
        const resumeColors = () => page.evaluate(() => ({
          canvas: getComputedStyle(document.body).backgroundColor,
          paper: getComputedStyle(document.querySelector(".sheet")).backgroundColor,
          ink: getComputedStyle(document.body).color,
          columns: getComputedStyle(document.querySelector(".columns")).display,
          navigation: getComputedStyle(document.querySelector(".site-header")).display,
        }));
        assert.equal((await resumeColors()).canvas, "rgb(17, 26, 45)", `${resume} screen canvas`);
        assert.equal((await resumeColors()).paper, "rgb(26, 38, 59)");
        assert.equal((await resumeColors()).ink, "rgb(237, 242, 255)");
        const assertSkipLinkHover = async (expectedText, expectedBackground) => {
          const skip = page.locator(".skip-link");
          await skip.focus();
          await skip.hover();
          assert.equal(await skip.evaluate(link => getComputedStyle(link).color), expectedText,
            `${resume} skip link text on hover`);
          assert.equal(await skip.evaluate(link => getComputedStyle(link).backgroundColor), expectedBackground,
            `${resume} skip link background on hover`);
          await page.mouse.move(0, 0);
          await skip.evaluate(link => link.blur());
        };
        await assertSkipLinkHover("rgb(17, 26, 45)", "rgb(237, 242, 255)");
        const contrastToggle = page.locator("#contrast-preference");
        await page.locator("#appearance-toggle").click();
        await contrastToggle.check();
        await page.keyboard.press("Escape");
        assert.equal((await resumeColors()).canvas, "rgb(0, 0, 0)");
        assert.equal((await resumeColors()).ink, "rgb(255, 255, 255)");
        await assertSkipLinkHover("rgb(0, 0, 0)", "rgb(255, 255, 255)");
        await page.emulateMedia({ media: "print" });
        const print = await resumeColors();
        assert.equal(print.canvas, "rgb(255, 255, 255)");
        assert.equal(print.paper, "rgb(255, 255, 255)");
        assert.equal(print.ink, "rgb(21, 37, 55)");
        assert.equal(print.columns, "block");
        assert.equal(print.navigation, "none");
        assert.equal(await page.locator(".installed-nav").isVisible(), false);
        await page.emulateMedia({ media: "screen" });
        await page.locator("#appearance-toggle").click();
        await contrastToggle.uncheck();
        await page.keyboard.press("Escape");
        for (const width of [320, 360, 390, 768, 1024, 1440]) {
          await page.setViewportSize({ width, height: 844 });
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
            true, `${resume} ${width}px no horizontal overflow`);
        }
        await page.locator(".header-context summary").waitFor({ state: "visible" });
        const installedDesktop = page.locator(".desktop-nav-list > li > a");
        assert.equal(await installedDesktop.locator("svg:visible").count(), 6);
        const installedCurrent = page.locator(".desktop-nav-list > li > a[aria-current]");
        assert.equal(await installedCurrent.evaluate((link) => getComputedStyle(link).textDecorationLine), "underline");
        assert.equal(await page.locator(".desktop-submenu-toggle").isVisible(), false);
        await page.locator(".header-context summary").press("Enter");
        assert.ok(await page.locator(".header-context a").first().isVisible());
        await page.keyboard.press("Escape");
        await page.setViewportSize({ width: 390, height: 844 });
        if (process.env.PWA_EVIDENCE_DIR && home === "/") {
          fs.mkdirSync(process.env.PWA_EVIDENCE_DIR, { recursive: true });
          await page.screenshot({ path: path.join(process.env.PWA_EVIDENCE_DIR, "resume-standalone.png") });
        }
        await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
        await page.locator(".installed-nav button").click();
        const offlineLink = page.locator(`#mobile-navigation a[href="${offline}"]`);
        assert.equal(await offlineLink.isVisible(), true);
        const menuViewport = await page.locator("#mobile-navigation").evaluate((menu) => {
          const { top, bottom } = menu.getBoundingClientRect();
          return top >= 0 && bottom <= innerHeight;
        });
        assert.equal(menuViewport, true, "The installed menu opens above the bottom bar even after scrolling");
        await page.keyboard.press("Escape");
        assert.equal(await page.evaluate(() => document.activeElement?.matches(".installed-nav button")), true);
        await page.goto(origin + offline);
        assert.equal(await page.locator('.installed-nav button[aria-current="page"]').count(), 1);
        await page.locator(".installed-nav button").click();
        assert.equal(await page.locator(`#mobile-navigation a[href="${offline}"][aria-current="page"]`).count(), 1);
        if (home === "/") {
          await page.goto(origin + "/servicos/");
          assert.equal(await page.locator(".installed-nav button.has-current-page").count(), 1);
          await page.locator(".installed-nav button").click();
          await page.locator('#mobile-navigation a[href="#atuacao"]').click();
          await page.waitForURL(origin + "/servicos/#atuacao");
          assert.equal(new URL(page.url()).hash, "#atuacao", "mobile anchor updates the URL");
          await page.locator('#mobile-navigation a[href="#atuacao"][aria-current="location"]').waitFor({ state: "attached" });
          assert.equal(await page.locator('#mobile-navigation a[href="/servicos/"][aria-current="page"]').count(), 1);
          await page.goto(origin + "/servicos/#atuacao");
          await page.locator('#mobile-navigation a[href="#atuacao"][aria-current="location"]').waitFor({ state: "attached" });
        }
        await verifyMenuFocusOnResize(page, origin + articles);
        await verifyMenuFocusOnResize(page, origin + resume);
        await page.setViewportSize({ width: 390, height: 844 });
      }
      await page.goto(origin + "/");
      await page.locator("#language-toggle").click();
      await page.locator('.language-switcher a[lang="en"]').click();
      assert.equal(await page.evaluate(() => localStorage.getItem("pwa-explicit-language-v1")), "en");
      // Headless WebKit drops a synthetic Cache Storage response on navigation;
      // its route/UI checks remain valid, while real Safari needs device testing.
      if (engineName !== "webkit") {
        await page.evaluate(async () => {
          const cache = await caches.open("installed-language-fixture");
          await cache.put("/en/", new Response("cached localized home", { headers: { "Content-Type": "text/html" } }));
        });
        await page.goto(origin + "/");
        await page.waitForURL(origin + "/en/");
        await page.evaluate(() => caches.delete("installed-language-fixture"));
      }
      await page.goto(origin + "/");
      await page.waitForTimeout(350);
      assert.equal(new URL(page.url()).pathname, "/", "uncached preferred home leaves the current page available");
      await page.goto(origin + "/#projects");
      assert.equal(new URL(page.url()).hash, "#projects", "deep link keeps its destination");
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "projects");
      await page.goto(origin + "/artigos/");
      await page.goBack();
      assert.equal(new URL(page.url()).hash, "#projects", "back restores the deep link");
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "projects");
      await page.goForward();
      assert.equal(await page.locator('.installed-nav a[aria-current="page"]').getAttribute("data-destination"), "articles");
      for (const [width, height] of [[320, 700], [360, 760], [375, 812], [390, 844], [393, 852], [430, 932], [640, 400], [768, 900], [1024, 768], [1440, 900], [1920, 1080]]) {
        await page.setViewportSize({ width, height });
        const visible = width <= 700 && height >= 480;
        await page.locator(".installed-nav").waitFor({ state: visible ? "visible" : "hidden" });
        const stable = await page.evaluate(async () => {
          const modes = new Set();
          for (let frame = 0; frame < 8; frame++) {
            await new Promise(requestAnimationFrame);
            modes.add(document.documentElement.classList.contains("compact-header"));
          }
          return modes.size === 1;
        });
        assert.equal(stable, true, "fitting must use the full brand width in both layouts");
        const brand = page.locator(".site-header .brand");
        assert.equal(await brand.count(), 1);
        assert.equal(await brand.locator(".brand-symbol").isVisible(), true);
        const opener = page.locator(".mobile-nav-toggle");
        if (await opener.isVisible()) {
          const [logo, menu] = await Promise.all([brand.boundingBox(), opener.boundingBox()]);
          assert.ok(logo.x + logo.width <= menu.x, "the installed brand stays left of the compact menu");
        }
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true, `${width} no horizontal overflow`);
      }
      const desktopHeader = await page.locator(".site-header").evaluate((header) => {
        const bounds = (selector) => header.querySelector(selector).getBoundingClientRect();
        const brand = bounds(".brand");
        const navigation = bounds(".nav");
        const languages = bounds(".language-switcher");
        const links = [...header.querySelectorAll(".lang-link")].map((link) => link.getBoundingClientRect());
        const theme = bounds(".appearance-picker button");
        const notifications = bounds(".nav-notifications");
        const center = (rect) => rect.top + rect.height / 2;
        return {
          order: brand.right < navigation.left && navigation.right <= languages.left,
          contained: links.length === 3 && links.every(({ left, right }) => left >= languages.left && right <= languages.right),
          aligned: [theme, notifications].every((rect) => Math.abs(center(rect) - center(languages)) < 1),
          current: header.querySelector(".language-switcher [aria-current=page]")?.textContent,
        };
      });
      assert.deepEqual(desktopHeader, { order: true, contained: true, aligned: true, current: "PT" });
      await page.setViewportSize({ width: 800, height: 900 });
      await page.locator(".mobile-nav-toggle").click();
      await page.locator('#mobile-navigation a[href="/curriculo/"]').waitFor({ state: "visible" });
      assert.equal(await page.locator('#mobile-navigation a[href="/curriculo/"]').isVisible(), true,
        "resume remains in More when the installed bottom bar is hidden");
      assert.equal(await page.locator(".installed-more-offline").isVisible(), true,
        "offline remains in More at tablet width");
      await page.setViewportSize({ width: 1660, height: 900 });
      await page.locator(".site-header .nav").waitFor({ state: "visible" });
      assert.equal(await page.locator(".mobile-nav-toggle").isVisible(), false);
      assert.equal(await page.locator(".mobile-nav-toggle").getAttribute("aria-expanded"), "false");
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(origin + "/en/");
      await page.evaluate(() => {
        document.documentElement.style.scrollBehavior = "auto";
        window.scrollTo(0, document.documentElement.scrollHeight);
      });
      await page.waitForFunction(() => document.querySelector(".site-footer").getBoundingClientRect().top < innerHeight);
      const footer = await page.locator(".site-footer").boundingBox();
      const bar = await page.locator(".installed-nav").boundingBox();
      assert.ok(footer && bar && footer.y < bar.y,
        `footer remains above the fixed bar when scrolled to end: footer=${JSON.stringify(footer)}, bar=${JSON.stringify(bar)}`);
      await page.goto(origin + "/");
      await verifyMotion(page);
      for (const [home, resume] of [["/", "/curriculo/"], ["/en/", "/en/resume/"], ["/es/", "/es/curriculo/"]]) {
        await verifyThemes(page, origin, home, resume);
      }
      const evidence = process.env.PWA_EVIDENCE_DIR;
      if (evidence) {
        fs.mkdirSync(evidence, { recursive: true });
        await page.evaluate(() => localStorage.removeItem("pwa-explicit-language-v1"));
        await page.goto(origin + "/");
        await page.screenshot({ path: path.join(evidence, "standalone-mobile.png"), fullPage: false });
        await page.locator(".installed-nav button").click();
        await page.waitForTimeout(250);
        await page.screenshot({ path: path.join(evidence, "standalone-more.png"), fullPage: false });
        await page.goto(origin + "/");
      }
      assert.deepEqual(errors, []);
      await context.close();

      const normal = await browser.newPage({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
      if (engineName === "webkit") {
        await normal.route("**/*", async (route) => {
          if (route.request().resourceType() !== "document") return route.continue();
          const response = await route.fetch();
          await route.fulfill({ response, body: (await response.text()).replace(/; upgrade-insecure-requests/g, "") });
        });
      }
      await normal.addInitScript(() => {
        Object.defineProperty(navigator, "userAgent", { value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1", configurable: true });
      });
      await normal.goto(origin + "/");
      assert.equal(await normal.locator(".installed-nav").isVisible(), false, "browser keeps conventional navigation");
      assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), true,
        "recognized browser opens installation invitation automatically");
      assert.equal(await normal.locator("#home-screen-install-help").isVisible(), false,
        "automatic invitation keeps instructions collapsed");
      assert.equal(await normal.evaluate(() => document.activeElement === document.body), true,
        "automatic invitation does not capture focus");
      await normal.keyboard.press("Tab");
      assert.equal(await normal.evaluate(() => document.querySelector("#home-screen-install").contains(document.activeElement)), false,
        "keyboard navigation does not jump into the invitation");
      assert.equal(await normal.evaluate(() => getComputedStyle(document.body).overflowY !== "hidden"), true,
        "page scrolling remains available");
      assert.equal(await normal.locator("dialog:modal").count(), 0, "no modal or backdrop");
      const normalSurface = await normal.locator("#home-screen-install").evaluate((card) => getComputedStyle(card).backgroundColor);
      await normal.evaluate(() => { document.documentElement.dataset.contrast = "high"; });
      const highContrastSurface = await normal.locator("#home-screen-install").evaluate((card) => getComputedStyle(card).backgroundColor);
      assert.notEqual(highContrastSurface, normalSurface, "card follows the high-contrast site tokens");
      await normal.evaluate(() => { document.documentElement.dataset.contrast = "normal"; });
      await normal.locator(".home-screen-install-toggle").click();
      assert.equal(await normal.locator("#home-screen-install-help").isVisible(), true);
      assert.equal(await normal.locator('[data-guide="ios-safari"]:not([hidden])').count(), 1);
      await normal.locator(".home-screen-install-dismiss").click();
      for (const route of ["/en/", "/es/", "/"]) {
        await normal.goto(origin + route);
        assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), false,
          "invitation does not repeat within the same tab session");
      }
      await normal.locator("#install-help").click();
      assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), true);
      assert.equal(await normal.locator("#home-screen-install-help").isVisible(), false);
      await normal.locator(".home-screen-install-toggle").click();
      assert.equal(await normal.locator('[data-guide]:not([hidden])').count(), 1,
        "only one environment guide is visible");
      await normal.locator(".home-screen-install-environment summary").click();
      await normal.locator("#install-environment").selectOption("ios-safari");
      assert.equal(await normal.locator('[data-guide="ios-safari"]:not([hidden])').count(), 1);
      if (process.env.PWA_EVIDENCE_DIR) {
        fs.mkdirSync(process.env.PWA_EVIDENCE_DIR, { recursive: true });
        await normal.screenshot({ path: path.join(process.env.PWA_EVIDENCE_DIR, "install-card.png") });
      }
      for (const [width, height] of [[320, 700], [360, 760], [390, 844], [768, 900], [1024, 768], [1440, 900], [1920, 1080], [640, 400]]) {
        await normal.setViewportSize({ width, height });
        const bounds = await normal.locator("#home-screen-install").boundingBox();
        assert.ok(bounds && bounds.width <= 360 && bounds.x >= 0 && bounds.x + bounds.width <= width + 1,
          `${width}x${height} installation card remains in viewport`);
        assert.equal(await normal.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true,
          `${width}x${height} installation card creates no horizontal overflow`);
      }
      await normal.keyboard.press("Escape");
      assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), false);
      assert.equal(await normal.evaluate(() => document.activeElement?.id), "install-help");
      await normal.evaluate(() => {
        window.syntheticInstallCalls = 0;
        const event = new Event("beforeinstallprompt", { cancelable: true });
        event.prompt = () => { window.syntheticInstallCalls++; return Promise.resolve(); };
        event.userChoice = Promise.resolve({ outcome: "dismissed" });
        window.dispatchEvent(event);
      });
      await normal.locator("#install-help").click();
      assert.equal(await normal.locator(".home-screen-install-native").isVisible(), true);
      await normal.locator(".home-screen-install-native").click();
      await normal.waitForFunction(() => document.querySelector(".home-screen-install-native").hidden);
      assert.equal(await normal.evaluate(() => window.syntheticInstallCalls), 1);
      assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), true,
        "manual instructions remain after prompt dismissal");
      await normal.evaluate(() => window.dispatchEvent(new Event("appinstalled")));
      assert.equal(await normal.locator("#home-screen-install").evaluate((card) => !card.hidden), false);
      assert.equal(await normal.locator("#install-help").isVisible(), false);
      // Fresh session, platform-specific automatic invitation, no native prompt.
      for (const [ua, guide, route, installed] of [
        ["Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1", "ios-safari", "/", false],
        ["Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130.0.0.0 Mobile Safari/537.36", "android-chrome", "/en/", false],
        ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36", "desktop-chromium", "/es/", false],
        ["Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15", "mac-safari", "/", false],
        ["Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0", null, "/", false],
        ["Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1", null, "/", true],
      ]) {
        const candidate = await browser.newPage({ serviceWorkers: "block" });
        try {
          if (engineName === "webkit") {
            await candidate.route("**/*", async (intercept) => {
              if (intercept.request().resourceType() !== "document") return intercept.continue();
              const response = await intercept.fetch();
              await intercept.fulfill({ response, body: (await response.text()).replace(/; upgrade-insecure-requests/g, "") });
            });
          }
          await candidate.addInitScript(({ ua, installed }) => {
            Object.defineProperty(navigator, "userAgent", { value: ua, configurable: true });
            Object.defineProperty(navigator, "platform", { value: /Macintosh/.test(ua) ? "MacIntel" : /iPhone/.test(ua) ? "iPhone" : /Android/.test(ua) ? "Linux armv8l" : "Win32", configurable: true });
            Object.defineProperty(navigator, "userAgentData", { value: undefined, configurable: true });
            Object.defineProperty(navigator, "standalone", { value: installed, configurable: true });
          }, { ua, installed });
          await candidate.goto(origin + route);
          assert.equal(await candidate.locator("#home-screen-install").evaluate((card) => !card.hidden), Boolean(guide));
          if (guide) assert.equal(await candidate.locator('[data-guide="' + guide + '"]:not([hidden])').count(), 1,
            `${route} ${guide} ${ua}: ${JSON.stringify(await candidate.locator('[data-guide]').evaluateAll((nodes) => nodes.filter((node) => !node.hidden).map((node) => node.dataset.guide)))}`);
          if (installed) assert.equal(await candidate.locator("#install-help").isVisible(), false);
          assert.equal(await candidate.locator(".home-screen-install-native").isVisible(), false,
            "native action stays hidden without beforeinstallprompt");
        } finally { await candidate.close(); }
      }
      await normal.close();

      if (engineName === "chromium") {
        const noScriptContext = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
        const noScriptPage = await noScriptContext.newPage();
        await noScriptPage.goto(origin + "/");
        assert.equal(await noScriptPage.locator("#install-help").isVisible(), false);
        await noScriptPage.locator(".install-help-fallback > summary").click();
        await noScriptPage.locator(".install-help-fallback details").first().locator("summary").click();
        assert.equal(await noScriptPage.locator(".install-help-fallback details").first().locator("p").isVisible(), true,
          "installation instructions remain available by manual platform choice without JavaScript");
        await noScriptPage.setViewportSize({ width: 320, height: 700 });
        assert.equal(await noScriptPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true,
          "manual installation help fits a narrow screen without JavaScript");
        await noScriptContext.close();
        const offlineContext = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "allow" });
        await offlineContext.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true, configurable: true }));
        const offlinePage = await offlineContext.newPage();
        await offlinePage.goto(origin + "/");
        await offlinePage.waitForFunction(() => Boolean(navigator.serviceWorker.controller), null, { timeout: 20000 });
        await offlinePage.evaluate(() => localStorage.setItem("pwa-explicit-language-v1", "en"));
        await offlineContext.setOffline(true);
        await offlinePage.goto(origin + "/");
        await offlinePage.waitForURL(origin + "/en/");
        assert.equal(await offlinePage.locator("html").getAttribute("lang"), "en", "offline launch uses cached preferred language");
        await offlinePage.locator('.hero-actions a[href="/en/books/engenharia-dotnet/"]').click();
        await offlinePage.waitForURL(origin + "/en/books/engenharia-dotnet/");
        assert.equal(await offlinePage.locator("html").getAttribute("lang"), "en",
          "the localized book action remains usable offline from the installed home");
        await offlinePage.goto(origin + "/en/");
        await offlinePage.locator(".installed-nav button").click();
        await offlinePage.locator('#mobile-navigation a[href="/en/offline-library/"]').click();
        await offlinePage.waitForURL(origin + "/en/offline-library/");
        assert.equal(await offlinePage.locator("h1").textContent(), "My library",
          "offline library remains reachable through More without network");
        await offlinePage.goto(origin + "/en/articles/rss/");
        assert.equal(await offlinePage.locator("#articles input").inputValue(), "https://rodrioliveira.com/en/articles/feed.xml");
        assert.equal(await offlinePage.locator('.installed-nav [aria-current="page"]').getAttribute("data-destination"), "articles");
        await offlinePage.locator("[data-site-back]").press("Enter");
        await offlinePage.waitForURL(origin + "/en/articles/");
        await offlinePage.goto(origin + "/es/publicaciones/");
        await offlinePage.waitForURL(origin + "/es/articulos/");
        await offlineContext.close();
      }
      process.stdout.write(`Installed navigation and localized routes passed in ${engineName} simulation; cached language redirect ${engineName === "webkit" ? "requires physical validation" : "passed"}\n`);
    } finally { await browser.close(); }
  } finally { server.kill(); }
})().catch((error) => { process.stderr.write(String(error.stack || error) + "\n"); process.exitCode = 1; });
