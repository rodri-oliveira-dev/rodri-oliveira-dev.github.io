const assert = require("node:assert/strict");
const puppeteer = require("puppeteer");
const axe = require("axe-core");

const { selectedUrls, responsiveScope } = require("./accessibility-urls.cjs");
const { withBrowserContext } = require("./accessibility-browser-context.cjs");
const ORIGIN = process.env.SITE_ORIGIN || "http://127.0.0.1:8080";
const results = require("./accessibility-results.cjs").createResults("Responsive layout and keyboard navigation");
const keyboardOnly = process.env.RESPONSIVE_KEYBOARD_ONLY === "1";
const navigationOnly = process.env.RESPONSIVE_NAVIGATION_ONLY === "1";
const widths = [320, 360, 390, 768, 1024, 1440];
const portugueseMobileDestinations = [
  "Início", "Currículo", "Projetos", "Artigos", "Serviços", "Contato",
];
const {
  layout: urls, homes, services, navigation, privacy, notifications,
} = responsiveScope(selectedUrls());
const mobileProfiles = [
  {
    name: "iPhone viewport",
    viewport: { width: 390, height: 844, deviceScaleFactor: 1 },
  },
  {
    name: "Android viewport",
    viewport: { width: 412, height: 915, deviceScaleFactor: 1 },
  },
];
const launchBrowser = () => puppeteer.launch({
  headless: true,
  args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
});

async function assertHeaderFit(page, url) {
  await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
  const resize = async (width) => {
    await page.setViewport({ width, height: 900 });
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  };
  await resize(1660);
  await page.goto(ORIGIN + url, { waitUntil: "load" });
  for (const width of [320, 360, 390, 768, 1024, 1280, 1440, 1660, 1920, 1024]) {
    await resize(width);
    const layout = await page.$eval(".fit-header", (header) => {
      const bounds = header.getBoundingClientRect();
      const links = [...header.querySelectorAll(".desktop-nav-list > li > a, .desktop-submenu-toggle")];
      const visible = (element) => Boolean(element.getClientRects().length);
      const centers = links.filter(visible).map((element) => {
        const box = element.getBoundingClientRect();
        return box.top + box.height / 2;
      });
      return {
        compact: document.documentElement.classList.contains("compact-header"),
        toggles: [...header.querySelectorAll(".mobile-nav-toggle")].filter(visible).length,
        oneRow: Math.max(...centers) - Math.min(...centers) <= 1,
        count: centers.length,
        fits: [...header.children].filter(visible)
          .every((element) => element.getBoundingClientRect().right <= bounds.right + 1),
      };
    });
    // Near the crossover, system-font metrics and the scrollbar affect which layout fits.
    if (width !== 1280) assert.equal(layout.compact, width <= 1024, `${url} header mode at ${width}px`);
    assert.equal(layout.toggles, layout.compact ? 1 : 0);
    assert.equal(layout.count, layout.compact ? 0 : 7);
    if (!layout.compact) assert.ok(layout.oneRow, `${url} links share a row at ${width}px`);
    assert.ok(layout.fits, `${url} header at ${width}px`);
  }
  await page.focus(".mobile-nav-toggle");
  await page.keyboard.press("Enter");
  const fragment = await page.$eval("#mobile-navigation .contextual-nav a", (link) => link.getAttribute("href"));
  await page.focus("#mobile-navigation .contextual-nav a");
  await resize(1660);
  assert.equal(await page.evaluate(() => Boolean(document.activeElement.closest(".desktop-submenu:not([hidden])"))), true);
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute("href")), fragment);
  await page.keyboard.press("Escape");
  assert.ok(await page.evaluate(() => document.activeElement.matches(".desktop-submenu-toggle")));
  await resize(1024);
  assert.ok(await page.evaluate(() => document.activeElement.matches(".mobile-nav-toggle")));
  await resize(1440);
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  await page.waitForFunction(() => document.documentElement.classList.contains("compact-header"));
}

async function assertDesktopSubmenu(page, url) {
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(ORIGIN + url, { waitUntil: "load" });
  const toggle = ".desktop-submenu-toggle";
  const panel = ".desktop-submenu";
  assert.equal(await page.$eval(toggle, (button) => button.previousElementSibling.pathname), url);
  const expectedLinks = await page.$$eval("#mobile-navigation .contextual-nav a", (links) => links.map((link) => [link.hash, link.textContent]));
  assert.ok(expectedLinks.length > 0);
  assert.deepEqual(await page.$$eval(panel + " a", (links) => links.map((link) => [link.hash, link.textContent])), expectedLinks);

  for (const theme of ["light", "dark"]) {
    await page.evaluate((value) => localStorage.setItem("portfolio-theme", value), theme);
    await page.reload({ waitUntil: "load" });
    await page.evaluate(axe.source);
    assert.equal(await page.$eval("html", (html) => html.dataset.theme), theme);
    for (const [width, height] of [[1440, 900], [1440, 350], [1920, 900]]) {
      await page.setViewport({ width, height });
      await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
      await page.waitForFunction(() => matchMedia("(prefers-reduced-motion: reduce)").matches);
      await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      await page.waitForSelector(toggle, { visible: true }).catch((cause) => {
        throw new Error(`${url} ${theme} ${width}x${height} did not show the desktop toggle`, { cause });
      });
      await page.focus(toggle);
      await page.evaluate(() => {
        window.dispatchEvent(new Event("resize"));
        return new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      });
      assert.ok(await page.$eval(toggle, (button) => document.activeElement === button), `${url} keeps focus through header measurement`);
      await page.keyboard.press("Space");
      await page.waitForSelector(`${toggle}[aria-expanded="true"]`, { visible: true });
      const geometry = await page.$eval(panel, (submenu) => {
        const bounds = submenu.getBoundingClientRect();
        const button = submenu.previousElementSibling;
        const trigger = button.getBoundingClientRect();
        const link = button.previousElementSibling.getBoundingClientRect();
        const brand = document.querySelector(".brand").getBoundingClientRect();
        const nav = document.querySelector(".nav").getBoundingClientRect();
        const header = document.querySelector(".site-header").getBoundingClientRect();
        const bell = document.querySelector(".nav-notifications").getBoundingClientRect();
        const container = document.querySelector(".header-inner").getBoundingClientRect();
        return {
          belowParent: Math.abs(bounds.left - link.left) < 1 && bounds.top >= header.bottom - 1,
          fits: bounds.right <= document.documentElement.clientWidth && bounds.bottom <= innerHeight,
          noOverflow: document.documentElement.scrollWidth <= innerWidth && submenu.scrollWidth <= submenu.clientWidth,
          grouped: nav.left - brand.right <= 24 && Math.abs(bell.right - container.right) <= 1,
          targetSize: trigger.width >= 24 && trigger.height >= 24,
          focusVisible: button.matches(":focus-visible") && getComputedStyle(button).outlineStyle !== "none",
          controlled: button.getAttribute("aria-controls") === submenu.id,
          reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches && submenu.getAnimations().length === 0,
        };
      });
      for (const [check, pass] of Object.entries(geometry)) assert.ok(pass, `${url} ${theme} ${width}x${height} ${check}`);
      if (width === 1440) {
        const violations = await page.evaluate(async () => {
          const audit = await window.axe.run(".site-header .nav", {
            runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
          });
          return audit.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target) }));
        });
        assert.deepEqual(violations, [], `${url} | axe expanded submenu | ${theme}`);
      }
      await page.keyboard.press("Tab");
      assert.ok(await page.evaluate(() => document.activeElement.matches(".desktop-submenu a")));
      await page.keyboard.press("Escape");
      assert.ok(await page.evaluate(() => document.activeElement.matches(".desktop-submenu-toggle")));
      await page.waitForSelector(panel, { hidden: true });
    }
    await page.click(toggle);
    await page.mouse.click(4, 100);
    await page.waitForSelector(panel, { hidden: true });
    await page.focus(toggle);
    await page.keyboard.press("Enter");
    await page.keyboard.down("Shift");
    await page.keyboard.press("Tab");
    await page.keyboard.up("Shift");
    await page.waitForSelector(panel, { hidden: true });
    assert.equal(await page.evaluate(() => document.activeElement.getAttribute("href")), url);
  }
  // Enter on the parent link follows the route while the arrow controls the panel.
  await Promise.all([page.waitForNavigation(), page.keyboard.press("Enter")]);
  assert.equal(new URL(page.url()).pathname, url);
}

const dismissInstallInvitation = async (page) => {
  if (await page.$eval("#home-screen-install", (card) => !card.hidden))
    await page.click(".home-screen-install-dismiss");
};

const inspectLayout = () => {
  const switcher = document.querySelector("#language-toggle:not([hidden]), .language-switcher:not([hidden]), .language-nav:not([hidden])");
  const rect = switcher?.getBoundingClientRect();
  const heroArtwork = document.querySelector(".hero-artwork")?.getBoundingClientRect();
  const heroActions = document.querySelector(".hero-actions")?.getBoundingClientRect();
  const brokenImages = [...document.images]
    .filter((image) => image.complete && image.naturalWidth === 0)
    .map((image) => image.getAttribute("src"));
  const overflowElements = [...document.querySelectorAll("body *")]
    .filter((element) => {
      const bounds = element.getBoundingClientRect();
      return bounds.right > window.innerWidth + 1 || bounds.left < -1;
    })
    .slice(0, 8)
    .map((element) => {
      const bounds = element.getBoundingClientRect();
      return `${element.tagName.toLowerCase()}.${element.className || ""} [${Math.round(bounds.left)}, ${Math.round(bounds.right)}]`;
    });
  const uncontainedOverflowElements = [...document.querySelectorAll("body *")]
    .filter((element) => {
      const bounds = element.getBoundingClientRect();
      const overflows = bounds.right > window.innerWidth + 1 || bounds.left < -1;
      return overflows && !element.closest(".case-study-code, .case-study-table-wrap");
    })
    .slice(0, 8)
    .map((element) => element.tagName.toLowerCase());
  window.scrollTo(100, 0);
  const horizontalScroll = window.scrollX;
  window.scrollTo(0, 0);
  return {
    documentWidth: document.documentElement.scrollWidth,
    viewportWidth: window.innerWidth,
    switcherVisible: Boolean(rect && rect.width > 0 && rect.height > 0),
    switcherInsideViewport: Boolean(rect && rect.left >= -1 && rect.right <= window.innerWidth + 1),
    languageTargets: [...document.querySelectorAll(".language-switcher a[lang]")].map((link) => link.getAttribute("href")),
    heroArtworkWidth: heroArtwork?.width ?? null,
    heroActionsWidth: heroActions?.width ?? null,
    brokenImages,
    overflowElements,
    uncontainedOverflowElements,
    horizontalScroll,
  };
};

// Check the minimum WCAG 2.4.11 requirement for the sticky header only.
// Use actual keyboard navigation, not scrollIntoView (which could mask a defect).
const assertHeaderDoesNotObscureFocus = async (page, url, width) => {
  const visited = new Set();
  const inspect = () => page.evaluate(() => {
    const target = document.activeElement;
    if (!target || target === document.body || target === document.documentElement) return null;
    const header = document.querySelector(".site-header");
    const bounds = target.getBoundingClientRect();
    const cover = header?.getBoundingClientRect();
    const label = target.getAttribute("aria-label") || target.textContent.trim().slice(0, 80);
    const key = Array.from(document.querySelectorAll("*")).indexOf(target);
    // Header descendants and the higher-z-index skip link are not covered by the header.
    if (!cover || header.contains(target) || target.closest(".skip-link") ||
        bounds.width === 0 || bounds.height === 0 ||
        !["sticky", "fixed"].includes(getComputedStyle(header).position)) {
      return { key, label, obscured: false };
    }
    const fragments = [...target.getClientRects()].filter((rect) => rect.width > 0 && rect.height > 0);
    const obscured = fragments.length > 0 && fragments.every((rect) => {
      const left = Math.max(0, rect.left);
      const right = Math.min(innerWidth, rect.right);
      const top = Math.max(0, rect.top);
      const bottom = Math.min(innerHeight, rect.bottom);
      if (right <= left || bottom <= top) return true;
      return cover.left <= left && cover.right >= right &&
        cover.top <= top && cover.bottom >= bottom;
    });
    const overlapsHeader = fragments.some((rect) =>
      rect.left < cover.right && rect.right > cover.left &&
      rect.top < cover.bottom && rect.bottom > cover.top);
    return { key, label, obscured: obscured && overlapsHeader };
  });
  const check = async (direction) => {
    // Allow native focus scrolling and layout to settle, without forcing scroll.
    await page.evaluate(() => new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const result = await inspect();
    if (result) {
      assert.equal(result.obscured, false,
        `${url} at ${width}px: ${direction} focus hidden by header: ${result.label}`);
    }
    return result;
  };
  let ended = false;
  for (let i = 0; i < 500; i += 1) {
    await page.keyboard.press("Tab");
    const result = await check("Tab");
    // Closing a focused card can leave focus on the body for one Tab press.
    if (!result) {
      if (visited.size > 0) { ended = true; break; }
      continue;
    }
    if (visited.has(result.key)) { ended = true; break; }
    visited.add(result.key);
  }
  assert.ok(ended && visited.size > 0, `${url} at ${width}px: incomplete forward focus traversal`);
  const backwards = new Set();
  await page.keyboard.down("Shift");
  try {
    ended = false;
    for (let i = 0; i < 500; i += 1) {
      await page.keyboard.press("Tab");
      const result = await check("Shift+Tab");
      if (!result) {
        if (backwards.size > 0) { ended = true; break; }
        continue;
      }
      if (backwards.has(result.key)) { ended = true; break; }
      backwards.add(result.key);
    }
  } finally {
    await page.keyboard.up("Shift");
  }
  assert.ok(ended && backwards.size > 0, `${url} at ${width}px: incomplete reverse focus traversal`);
  assert.deepEqual([...visited].filter((key) => !backwards.has(key)), [],
    `${url} at ${width}px: reverse traversal missed forward focus targets`);
};

const assertMobileLinkNavigation = async (page, url, profileName) => {
  const links = await page.$$eval(".mobile-nav-panel a:not(.installed-more-offline)", (elements) =>
    elements.map((link) => link.getAttribute("href")),
  );

  assert.ok(links.length > 0, `${url} exposes mobile navigation links for ${profileName}`);

  for (const [index, href] of links.entries()) {
    if (index > 0) await page.goto(`${ORIGIN}${url}`, { waitUntil: "load" });
    await dismissInstallInvitation(page);
    if (href === "#top") await page.evaluate(() => window.scrollTo(0, 1000));
    await page.click(".mobile-nav-toggle");
    assert.equal(
      await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")),
      "true",
      `${url} opens before selecting ${href} on ${profileName}`,
    );
    await page.waitForFunction(
      () => document.activeElement === document.querySelector(".mobile-nav-panel a"),
      { timeout: 2000 },
    );

    const target = new URL(href, page.url());
    const samePageSection = target.pathname === url && target.hash;
    if (!samePageSection) {
      // Page routes need a full navigation; resume pages have their own header.
      await Promise.all([
        page.waitForNavigation({ waitUntil: "load", timeout: 10000 }),
        page.$eval(`.mobile-nav-panel a[href="${href}"]`, (link) => link.click()),
      ]);
      assert.equal(new URL(page.url()).href, target.href,
        `${url} navigates to ${href} on ${profileName}`);
      if (await page.$(".mobile-nav-toggle")) {
        assert.equal(
          await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")),
          "false",
          `${url} loads ${href} with its mobile menu closed`,
        );
      } else {
        assert.ok(["/curriculo/", "/en/resume/", "/es/curriculo/"].includes(href),
          `${url} only resume pages use a different header`);
        assert.equal((await page.$$("h1")).length, 1, `${href} keeps a single heading`);
      }
      continue;
    }

    await page.$eval(`.mobile-nav-panel a[href="${href}"]`, (link) => link.click());
    await page.waitForFunction(
      (expectedHash) => window.location.hash === expectedHash &&
        document.querySelector(".mobile-nav-toggle").getAttribute("aria-expanded") === "false",
      { timeout: 3000 },
      target.hash,
    );
    await page.waitForFunction(
      (targetId) => {
        const headerBottom = document.querySelector(".site-header").getBoundingClientRect().bottom;
        const target = document.getElementById(targetId);
        const content = [...target.children].find((child) => child.classList.contains("container")) || target;
        return content.getBoundingClientRect().top >= headerBottom - 1;
      },
      { timeout: 3000 },
      target.hash.slice(1),
    );

    assert.equal(
      await page.$eval(".mobile-nav-panel", (nav) => nav.getAttribute("aria-hidden")),
      "true",
      `${url} closes after selecting ${href} on ${profileName}`,
    );
  }
};

async function inspectLayoutInContext(browser, url, width) {
  return withBrowserContext(browser, async (context) => {
    const page = await context.newPage();
    await page.setViewport({ width, height: 900, deviceScaleFactor: 1 });
    await page.goto(`${ORIGIN}${url}`, { waitUntil: "load" });
    let studyViolations;
    if (width === 390 && await page.$("main :is(.case-study-code, .case-study-table-wrap)")) {
      await page.evaluate(axe.source);
      studyViolations = await page.evaluate(async () => {
        const audit = await window.axe.run("main", {
          runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
        });
        return audit.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(node => node.target) }));
      });
    }
    return { result: await page.evaluate(inspectLayout), studyViolations };
  });
}

(async () => {
  let layoutBrowser;
  try {
    for (const width of keyboardOnly || navigationOnly ? [] : widths) {
      for (const url of urls) {
        await results.run(`${url} | layout | ${width}px`, async () => {
          let measurement;
          let loadError;
          for (let attempt = 1; attempt <= 3 && !measurement; attempt += 1) {
            try {
              layoutBrowser ??= await launchBrowser();
              measurement = await inspectLayoutInContext(layoutBrowser, url, width);
            } catch (error) {
              loadError = error;
              // Recreate the process as well as the context after a failed attempt.
              const failedBrowser = layoutBrowser;
              layoutBrowser = undefined;
              // A disconnected process may also reject close; retain the primary error.
              if (failedBrowser) {
                try {
                  await failedBrowser.close();
                } catch {
                  // The failed process is discarded; the next attempt starts a new one.
                }
              }
            }
          }
          if (!measurement) throw new Error(`Failed to load ${url} at ${width}px after 3 attempts`, { cause: loadError });
          const { result, studyViolations } = measurement;
          assert.equal(result.horizontalScroll, 0, `${url} scrolls horizontally at ${width}px (${result.documentWidth}px document): ${result.overflowElements.join(", ")}`);
          assert.ok(result.switcherVisible, `${url} hides the language switcher at ${width}px`);
          assert.ok(result.switcherInsideViewport, `${url} clips the language switcher at ${width}px`);
          if (url === "/notificacoes/") {
            assert.deepEqual(result.languageTargets, ["/notificacoes/", "/notificacoes/?lang=en", "/notificacoes/?lang=es"],
              "The notification page changes language within the same route");
          }
          assert.deepEqual(result.uncontainedOverflowElements, [], `${url} has uncontained overflow at ${width}px`);
          assert.deepEqual(result.brokenImages, [], `${url} has broken images at ${width}px`);
          if (studyViolations) assert.deepEqual(studyViolations, [], `${url} has axe violations at ${width}px`);
          if (width <= 640 && homes.includes(url)) {
            assert.ok(result.heroArtworkWidth, `${url} shows the hero artwork at ${width}px`);
            assert.ok(result.heroActionsWidth, `${url} shows the hero actions at ${width}px`);
            assert.ok(Math.abs(result.heroArtworkWidth - result.heroActionsWidth) <= 1,
              `${url} aligns hero artwork (${result.heroArtworkWidth}px) and actions (${result.heroActionsWidth}px) at ${width}px`);
          }
        });
      }
    }
  } finally {
    await layoutBrowser?.close();
  }

  for (const url of navigationOnly ? [] : homes) {
    await results.run(`${url} | keyboard | 390px`, async () => {
    let completed = false;
    let keyboardError;
    for (let attempt = 1; attempt <= 3 && !completed; attempt += 1) {
      const browser = await launchBrowser();
      try {
        const page = await browser.newPage();
        await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
        await page.goto(`${ORIGIN}${url}`, { waitUntil: "load" });
        await dismissInstallInvitation(page);
        const targets = await page.$$eval(".mobile-nav-toggle, #language-toggle, #appearance-toggle, .nav-notifications", (elements) =>
          elements.map((element) => ({ name: element.textContent.trim() || element.getAttribute("aria-label"), width: element.getBoundingClientRect().width, height: element.getBoundingClientRect().height, top: element.getBoundingClientRect().top })),
        );
        assert.ok(targets.length === 4, `${url} exposes mobile navigation targets`);
        for (const target of targets) {
          assert.ok(target.height === 44 && target.width === 44 && target.top === targets[0].top, `${url} target ${target.name} is ${target.width}x${target.height}px`);
        }
        await page.focus("#language-toggle");
        await page.keyboard.press("Enter");
        assert.equal(await page.$eval("#language-toggle", (button) => button.getAttribute("aria-expanded")), "true");
        assert.equal(await page.evaluate(() => document.activeElement.closest("#header-language-options") !== null), true);
        await page.keyboard.press("Escape");
        assert.equal(await page.evaluate(() => document.activeElement.id), "language-toggle");
        await page.focus(".mobile-nav-toggle");
        await page.keyboard.press("Enter");
        assert.equal(await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")), "true", `${url} keyboard opens menu`);
        assert.equal(await page.$eval(".mobile-nav-panel", (nav) => nav.getAttribute("aria-hidden")), "false", `${url} exposes open menu`);
        await page.waitForFunction(
          () => document.activeElement === document.querySelector(".mobile-nav-panel a"),
          { timeout: 2000 },
        );
        assert.equal(await page.evaluate(() => document.activeElement === document.querySelector(".mobile-nav-panel a")), true, `${url} focuses first menu link`);
        await page.keyboard.press("Escape");
        assert.equal(await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")), "false", `${url} Escape closes menu`);
        assert.equal(await page.evaluate(() => document.activeElement === document.querySelector(".mobile-nav-toggle")), true, `${url} Escape restores focus`);
        await page.keyboard.press("Enter");
        await page.waitForFunction(
          () => document.activeElement === document.querySelector(".mobile-nav-panel a"),
          { timeout: 2000 },
        );
        await page.keyboard.press("Tab");
        await page.keyboard.press("Tab");
        await page.keyboard.press("Enter");
        await page.waitForFunction(() => window.location.hash === "#projects");
        assert.equal(await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")), "false", `${url} keyboard selection closes menu`);
        assert.equal(await page.evaluate(() => document.activeElement?.id), "projects", `${url} keyboard selection focuses its section`);
        completed = true;
      } catch (error) {
        if (error instanceof assert.AssertionError) throw error;
        keyboardError = error;
      } finally {
        await browser.close();
      }
    }
    if (!completed) throw new Error(`Keyboard validation failed for ${url} after 3 attempts`, { cause: keyboardError });
    });
  }

  if (!keyboardOnly) {
    if (privacy) await results.run("/privacidade-web-push/ | mobile navigation with direct notifications", async () => {
      const browser = await launchBrowser();
      try {
        const page = await browser.newPage();
        await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
        await page.goto(`${ORIGIN}/privacidade-web-push/`, { waitUntil: "load" });
        assert.equal(await page.$eval("#language-toggle", (button) => button.textContent), "PT");
        assert.equal(await page.$eval(".nav-notifications", (link) => link.pathname), "/notificacoes/");
        assert.deepEqual(
          await page.$$eval(".mobile-primary-nav a", (links) => links.map((link) => link.textContent.trim())),
          portugueseMobileDestinations,
          "Privacy notice exposes its header links and offline library in the mobile menu",
        );
        await page.focus(".mobile-nav-toggle");
        await page.keyboard.press("Enter");
        await page.waitForFunction(() =>
          document.activeElement === document.querySelector(".mobile-nav-panel a"),
        );
        assert.equal(
          await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")),
          "true",
          "Privacy notice opens its mobile menu from the keyboard",
        );
      } finally {
        await browser.close();
      }
    });

    if (notifications) await results.run("/notificacoes/ | mobile navigation with direct notifications", async () => {
      const browser = await launchBrowser();
      try {
        const page = await browser.newPage();
        await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
        await page.goto(`${ORIGIN}/notificacoes/`, { waitUntil: "load" });
        assert.equal(await page.$eval("#language-toggle", (button) => button.textContent), "PT");
        assert.equal(await page.$eval(".nav-notifications", (link) => link.pathname), "/notificacoes/");
        assert.deepEqual(
          await page.$$eval(".mobile-primary-nav a", (links) => links.map((link) => link.textContent.trim())),
          portugueseMobileDestinations,
          "Notifications page exposes its header links and offline library in the mobile menu",
        );
        await page.focus(".mobile-nav-toggle");
        await page.keyboard.press("Enter");
        await page.waitForFunction(() =>
          document.activeElement === document.querySelector(".mobile-nav-panel a"),
        );
        assert.equal(
          await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")),
          "true",
          "Notifications page opens its mobile menu from the keyboard",
        );
      } finally {
        await browser.close();
      }
    });

    for (const profile of mobileProfiles) {
      for (const url of navigation) {
        await results.run(`${url} | mobile navigation | ${profile.name}`, async () => {
        let completed = false;
        let navigationError;
        for (let attempt = 1; attempt <= 3 && !completed; attempt += 1) {
          let browser;
          try {
            browser = await launchBrowser();
            const page = await browser.newPage();
            await page.setViewport(profile.viewport);
            await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
            await page.goto(`${ORIGIN}${url}`, { waitUntil: "load" });
            await assertMobileLinkNavigation(page, url, profile.name);
            completed = true;
          } catch (error) {
            if (error instanceof assert.AssertionError) throw error;
            navigationError = error;
          } finally {
            await browser?.close();
          }
        }
        if (!completed) {
          throw new Error(`Mobile link validation failed for ${url} on ${profile.name}`, { cause: navigationError });
        }
        });
      }
    }

    if (homes.includes("/")) await results.run("/ | Safari focusout sequence", async () => {
    const browser = await launchBrowser();
    try {
      const page = await browser.newPage();
      await page.setViewport(mobileProfiles[0].viewport);
      await page.goto(`${ORIGIN}/`, { waitUntil: "load" });
      await dismissInstallInvitation(page);
      await page.evaluate(() => {
        const toggle = document.querySelector(".mobile-nav-toggle");
        const link = document.querySelector('.mobile-primary-nav a[href="/#projects"]');
        toggle.focus();
        toggle.click();
        toggle.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: null }));
        if (toggle.getAttribute("aria-expanded") !== "true") {
          throw new Error("Safari focusout closed the menu before click dispatch");
        }
        link.click();
      });
      await page.waitForFunction(() => window.location.hash === "#projects");
      assert.equal(
        await page.$eval(".mobile-nav-toggle", (toggle) => toggle.getAttribute("aria-expanded")),
        "false",
        "Safari null-relatedTarget sequence selects the link and closes the menu",
      );
    } finally {
      await browser.close();
    }
    });
  }
  // Cover representative narrow and wide layouts across every localized route.
  // Reuse one browser; each route starts with a fresh page and native focus order.
  if (!keyboardOnly && services.length) {
    const browser = await launchBrowser();
    try {
      for (const url of services) {
        await results.run(`${url} | header fit and focus between layouts`, async () => {
          const page = await browser.newPage();
          try {
            await assertHeaderFit(page, url);
          } finally {
            await page.close();
          }
        });
        await results.run(`${url} | desktop submenu layout, focus and accessibility`, async () => {
          const page = await browser.newPage();
          try {
            await assertDesktopSubmenu(page, url);
          } finally {
            await page.close();
          }
        });
      }
    } finally {
      await browser.close();
    }
  }
  if (!navigationOnly && (urls.length || homes.length)) {
    const browser = await launchBrowser();
    try {
      for (const width of [320, 390, 768, 1440]) {
        for (const url of (width === 390 || width === 1440 ? urls : homes)) {
          await results.run(`${url} | focus traversal | ${width}px`, async () => {
          const page = await browser.newPage();
          try {
            await page.setViewport({ width, height: 844, deviceScaleFactor: 1 });
            await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
            if (homes.includes(url)) {
              // The browser can offer installation after load, during the traversal.
              await page.evaluateOnNewDocument(() => sessionStorage.setItem("pwa-install-invitation-seen-v1", "true"));
            }
            await page.goto(`${ORIGIN}${url}`, { waitUntil: "load" });
            await assertHeaderDoesNotObscureFocus(page, url, width);
          } finally {
            await page.close();
          }
          });
        }
      }
    } finally {
      await browser.close();
    }
  }
  // Browser emulation checks the contextual card; OS installation still needs devices.
  if (!navigationOnly && homes.length) {
    const browser = await launchBrowser();
    try {
      for (const url of homes) {
        await results.run(url + " | installation card", async () => {
          const page = await browser.newPage();
          try {
            await page.setViewport({ width: 390, height: 844 });
            await page.evaluateOnNewDocument(() => {
              Object.defineProperty(navigator, "userAgent", {
                get: () => "Mozilla/5.0 (iPhone) AppleWebKit/605.1 Safari/604.1"
              });
            });
            await page.goto(ORIGIN + url, { waitUntil: "load" });
            assert.equal(await page.$eval("#home-screen-install", el => !el.hidden), true);
            assert.equal(await page.$eval('[data-guide="ios-safari"]', el => el.hidden), false);
            await page.click(".home-screen-install-dismiss");
            assert.equal(await page.$eval("#home-screen-install", el => !el.hidden), false);
            await page.click("#install-help");
            assert.equal(await page.$eval("#home-screen-install", el => !el.hidden), true);
            assert.equal(await page.$eval('[data-guide="ios-safari"]', el => el.hidden), false);
            assert.equal(await page.$eval('[data-guide="android-chrome"]', el => el.hidden), true);
            await page.click(".home-screen-install-toggle");
            await page.click(".home-screen-install-environment summary");
            await page.select("#install-environment", "android-chrome");
            assert.equal(await page.$eval('[data-guide="android-chrome"]', el => el.hidden), false);
            for (const width of widths) {
              await page.setViewport({ width, height: width < 768 ? 844 : 480 });
              const bounds = await page.$eval("#home-screen-install", el => el.getBoundingClientRect().toJSON());
              assert.ok(bounds.left >= 0 && bounds.right <= width + 1, url + " card fits " + width);
            }
            await page.keyboard.press("Escape");
            assert.equal(await page.$eval("#home-screen-install", el => !el.hidden), false);
            assert.equal(await page.evaluate(() => document.activeElement?.id), "install-help");
          } finally { await page.close(); }
        });
      }
    } finally { await browser.close(); }
  }  // Check service-page anchor navigation through the mobile menu.
  if (!navigationOnly && services.length) {
    const browser = await launchBrowser();
    try {
      for (const servicePath of services) {
        await results.run(`${servicePath} | service anchor navigation`, async () => {
        const page = await browser.newPage();
        try {
          await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
          await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
          await page.goto(`${ORIGIN}${servicePath}`, { waitUntil: "load" });
          await page.focus(".mobile-nav-toggle");
          await page.keyboard.press("Enter");
          await page.waitForFunction(() =>
            document.activeElement === document.querySelector(".mobile-nav-panel a"),
          );
          await page.focus('.mobile-nav-panel a[href="#atuacao"]');
          await page.keyboard.press("Enter");
          await page.waitForFunction(() => window.location.hash === "#atuacao");
          assert.equal(
            await page.$eval(".mobile-nav-toggle", (el) => el.getAttribute("aria-expanded")),
            "false",
            `${servicePath} closes the mobile menu after the section link`,
          );
        } finally {
          await page.close();
        }
        });
      }
    } finally {
      await browser.close();
    }
  }
  results.finish();
  if (process.exitCode) return;
  console.log(keyboardOnly
    ? "Validated keyboard navigation in PT/EN/ES."
    : navigationOnly
      ? "Validated mobile link selection in PT/EN/ES."
      : `Validated ${urls.length} layout routes at ${widths.join(", ")}px and the selected navigation scenarios.`);
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
