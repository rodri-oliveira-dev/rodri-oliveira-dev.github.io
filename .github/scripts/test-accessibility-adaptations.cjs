const assert = require("node:assert/strict");
const puppeteer = require("puppeteer");
const { selectedUrls } = require("./accessibility-urls.cjs");
const ORIGIN = process.env.SITE_ORIGIN || "http://127.0.0.1:8080";
const URL_FILTER = process.env.ACCESSIBILITY_URL_FILTER;
const results = require("./accessibility-results.cjs").createResults("Text adaptations and accessibility tree");

// These checks supplement Pa11y. They are not browser zoom or AT conformance tests.
const inspectContent = () => {
  const isVisible = (element) => element.getClientRects().length > 0 &&
    getComputedStyle(element).visibility === "visible";
  const controls = [...document.querySelectorAll("a[href], button, input, select, textarea, summary, [role=button], [role=link]")]
    .filter(isVisible);
  const main = document.querySelector("main");
  const breadcrumb = main?.matches(".authorial-reading")
    ? main.querySelector(":scope > .container > nav.authorial-breadcrumbs") : null;
  const currentPage = breadcrumb?.querySelector('[aria-current="page"]');
  const currentLabel = currentPage?.querySelector(":scope > span");
  const clipped = [];
  for (const element of document.querySelectorAll("main, header, footer, main *, header *, footer *")) {
    if (!isVisible(element) || element.closest(".case-study-code, .case-study-table-wrap, svg, .visually-hidden")) continue;
    const style = getComputedStyle(element);
    if (style.position === "absolute" || style.position === "fixed") continue;
    const rect = element.getBoundingClientRect();
    const text = [...element.childNodes].some((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
    const deliberateEllipsis = element === currentLabel && style.textOverflow === "ellipsis" &&
      style.whiteSpace === "nowrap" && currentLabel.textContent.trim() === main.querySelector("h1")?.textContent.trim();
    const clipsDescendants =
      (!deliberateEllipsis && ["hidden", "clip"].includes(style.overflowX) && element.scrollWidth > element.clientWidth + 1) ||
      (["hidden", "clip"].includes(style.overflowY) && element.scrollHeight > element.clientHeight + 1);
    const extendsBeyondViewport = (text || controls.includes(element)) && (rect.left < -1 || rect.right > innerWidth + 1);
    const scrollPane = element.parentElement?.closest('.authorial-body :is(pre, table)[tabindex="0"][aria-label]');
    const paneBounds = scrollPane?.getBoundingClientRect();
    const visibleByScrolling = scrollPane && paneBounds.left >= -1 && paneBounds.right <= innerWidth + 1 &&
      scrollPane.getAttribute("aria-label").trim() && ["auto", "scroll"].includes(getComputedStyle(scrollPane).overflowX) &&
      scrollPane.scrollWidth > scrollPane.clientWidth + 1;
    // A container without direct text can still clip its descendants.
    if (clipsDescendants || (extendsBeyondViewport && !visibleByScrolling)) {
      clipped.push(element.tagName + ": " + element.textContent.trim().slice(0, 60));
    }
  }
  const stableText = [];
  if (main) {
    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const actionLabel = node.parentElement?.closest(".action-label, .resume-label, .resume-label-compact");
      // Compare the accessible action names in mainControls and the remaining visible content here.
      if (node.parentElement && isVisible(node.parentElement) && !actionLabel?.closest("button[aria-label]") &&
          !node.parentElement.closest("script, style, .visually-hidden") && !breadcrumb?.contains(node)) {
        const value = node.textContent.replace(/\s+/g, " ").trim();
        if (value) stableText.push(value);
      }
    }
  }
  const describe = element => [element.tagName, element.getAttribute("href"), element.textContent.trim(), element.getAttribute("aria-label")];
  const links = (selector) => [...document.querySelectorAll(selector)].map(describe);
  return {
    stableText,
    mainControls: controls.filter(element => main?.contains(element) && !breadcrumb?.contains(element)).map(describe),
    breadcrumb: breadcrumb ? {
      label: breadcrumb.getAttribute("aria-label"),
      ordered: Boolean(breadcrumb.querySelector("ol")),
      links: controls.filter(element => breadcrumb.contains(element)).map(element => ({
        href: element.getAttribute("href"), label: element.getAttribute("aria-label") || element.innerText.trim(),
      })),
      current: currentPage?.textContent.trim(),
      visibleCurrent: Boolean(currentPage && isVisible(currentPage)),
      hasHomeIcon: Boolean(breadcrumb.querySelector("li:first-child a svg[aria-hidden=true]")),
      currentOverflow: currentLabel && getComputedStyle(currentLabel).textOverflow,
      heading: main.querySelector("h1")?.textContent.trim(),
    } : null,
    viewport: innerWidth,
    documentWidth: document.documentElement.scrollWidth,
    clipped,
    controls: controls.map(describe),
    compact: document.documentElement.classList.contains("compact-header"),
    persistentControls: controls.filter((element) => !element.closest(
      ".site-header :is(.brand, .nav, .header-context, .header-language, .mobile-nav-toggle, .mobile-nav-panel)",
    )).map(describe),
    primaryLinks: links(".site-header .desktop-nav-list > li > a"),
    contextLinks: links(".site-header .desktop-submenu a"),
    languages: links(".site-header .language-switcher a"),
    text: document.querySelector("main")?.innerText.replace(/\s+/g, " ").trim()
  };
};

async function assertLayout(page, url, mode, baseline, reflow = false) {
  const actual = await page.evaluate(inspectContent);
  await results.run(`${url} | ${mode} | horizontal overflow`, () => assert.ok(actual.documentWidth <= actual.viewport + 1, `document ${actual.documentWidth}px / viewport ${actual.viewport}px`));
  await results.run(`${url} | ${mode} | clipped content`, () => assert.deepEqual(actual.clipped, []));
  if (reflow) {
    await results.run(`${url} | ${mode} | main text`, () => assert.deepEqual(actual.stableText, baseline.stableText));
    await results.run(`${url} | ${mode} | main controls`, () => assert.deepEqual(actual.mainControls, baseline.mainControls));
    if (baseline.breadcrumb || actual.breadcrumb) {
      await results.run(`${url} | ${mode} | responsive breadcrumb`, () => {
        const desktop = baseline.breadcrumb;
        const mobile = actual.breadcrumb;
        assert.ok(desktop?.label && mobile?.ordered && desktop.ordered, "Both layouts must have a named, ordered trail");
        assert.equal(mobile.label, desktop.label);
        assert.equal(desktop.links.length, 2);
        assert.deepEqual(mobile.links, desktop.links);
        assert.ok(mobile.links.every(({ label }) => label), "Both breadcrumb links must have accessible names");
        assert.ok(desktop.hasHomeIcon && mobile.hasHomeIcon, "Both layouts include a decorative home icon");
        assert.equal(mobile.currentOverflow, "ellipsis");
        assert.equal(desktop.current, desktop.heading);
        assert.equal(mobile.current, mobile.heading);
        assert.equal(desktop.visibleCurrent, true);
        assert.equal(mobile.visibleCurrent, true);
      });
    }
  } else {
    await results.run(`${url} | ${mode} | main text`, () => assert.equal(actual.text, baseline.text));
    await results.run(`${url} | ${mode} | visible controls`, async () => {
      if (actual.compact === baseline.compact) {
        assert.deepEqual(actual.controls, baseline.controls);
        return;
      }
      assert.ok(actual.compact, "Enlargement can move navigation into the compact panel");
      assert.deepEqual(actual.persistentControls, baseline.persistentControls);
      const visibleLinks = (selector) => page.$$eval(selector, (links) => links
        .filter((link) => link.getClientRects().length && getComputedStyle(link).visibility === "visible")
        .map((link) => [link.tagName, link.getAttribute("href"), link.textContent.trim(), link.getAttribute("aria-label")]));
      await page.focus(".mobile-nav-toggle");
      await page.keyboard.press("Enter");
      assert.deepEqual(await visibleLinks(".mobile-primary-nav a"), baseline.primaryLinks);
      assert.deepEqual(await visibleLinks(".mobile-nav-panel .contextual-nav a"), baseline.contextLinks);
      await page.keyboard.press("Escape");
      await page.focus("#language-toggle");
      await page.keyboard.press("Enter");
      assert.deepEqual(await visibleLinks("#header-language-options a"), baseline.languages);
      await page.keyboard.press("Escape");
    });
  }
}

async function enlargeText(page) {
  // Capture computed sizes before applying overrides, avoiding inherited double scaling.
  await page.evaluate(() => {
    const sizes = [...document.querySelectorAll("body, body *")]
      .filter((element) => !(element instanceof SVGElement))
      .map((element) => [element, parseFloat(getComputedStyle(element).fontSize)]);
    for (const [element, size] of sizes) {
      if (Number.isFinite(size)) element.style.setProperty("font-size", size * 2 + "px", "important");
    }
  });
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function assertAccessibilityTree(page, url) {
  const session = await page.createCDPSession();
  try {
    await session.send("Accessibility.enable");
    const { nodes } = await session.send("Accessibility.getFullAXTree");
    const exposed = nodes.filter((node) => !node.ignored);
    const role = (node) => node.role?.value;
    const name = (node) => String(node.name?.value ?? "").trim();
    assert.equal(exposed.filter((node) => role(node) === "main").length, 1, `${url}: expected one main landmark`);
    const headings = exposed.filter((node) => role(node) === "heading");
    assert.equal(headings.filter((node) => node.properties?.some((p) => p.name === "level" && p.value.value === 1)).length, 1,
      `${url}: expected one exposed level-one heading`);
    const unnamed = exposed.filter((node) =>
      ["heading", "button", "link", "checkbox", "radio", "textbox", "combobox", "switch"].includes(role(node)) && !name(node));
    assert.deepEqual(unnamed.map((node) => role(node)), [], `${url}: unnamed exposed controls or headings`);
  } finally {
    await session.detach();
  }
}

async function assertMobileMenuTree(page, url) {
  const toggle = await page.$(".mobile-nav-toggle");
  if (!toggle) return;
  const session = await page.createCDPSession();
  try {
    await session.send("Accessibility.enable");
    const { root } = await session.send("DOM.getDocument");
    const { nodeId } = await session.send("DOM.querySelector", { nodeId: root.nodeId, selector: ".mobile-nav-toggle" });
    async function check(expected) {
      const { nodes } = await session.send("Accessibility.getPartialAXTree", { nodeId, fetchRelatives: false });
      const node = nodes[0];
      assert.ok(node && !node.ignored && node.role?.value === "button" && node.name?.value, `${url}: mobile menu accessible button`);
      assert.equal(node.properties?.find((p) => p.name === "expanded")?.value.value, expected, `${url}: menu expanded state in AX tree`);
    }
    await check(false);
    await toggle.focus();
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.querySelector(".mobile-nav-toggle").getAttribute("aria-expanded") === "true");
    await check(true);
    await page.keyboard.press("Escape");
    await check(false);
  } finally {
    await session.detach();
    await toggle.dispose();
  }
}

(async () => {
  const urls = selectedUrls();
  const scopedUrls = URL_FILTER
    ? urls.filter((configuredUrl) => new URL(configuredUrl).pathname === URL_FILTER)
    : urls;
  if (!scopedUrls.length) throw new Error(`No accessibility URL matches ${URL_FILTER}`);
  const browser = await puppeteer.launch({
    headless: true,
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
  });
  try {
    await results.run("Clipping inspector regression", async () => {
      const page = await browser.newPage();
      try {
        await page.setContent('<main><div id="clip-fixture" style="height:10px;overflow:hidden"><p style="margin:0">Clipped descendant</p></div></main>');
        const actual = await page.evaluate(inspectContent);
        assert.ok(actual.clipped.some(value => value.startsWith("DIV: Clipped descendant")), "Clipping ancestor must be detected");
        const baseline = actual.stableText;
        await page.$eval("#clip-fixture", el => { el.style.display = "none"; });
        const hidden = await page.evaluate(inspectContent);
        assert.notDeepEqual(hidden.stableText, baseline, "Hidden main text must change the baseline");
      } finally { await page.close(); }
    });
    await results.run("Scrollable article code remains reachable", async () => {
      const page = await browser.newPage();
      try {
        await page.setViewport({ width: 320, height: 480 });
        await page.setContent('<main class="authorial-body"><pre aria-label="Code" tabindex="0" style="overflow-x:auto"><code><span>' +
          'Wide code'.repeat(16) + '</span></code></pre></main>');
        assert.deepEqual((await page.evaluate(inspectContent)).clipped, []);
        await page.$eval("pre", pane => { pane.removeAttribute("tabindex"); });
        assert.ok((await page.evaluate(inspectContent)).clipped.some(value => value.startsWith("SPAN:")),
          "A snippet without a keyboard-reachable pane must still fail");
        await page.$eval("pre", pane => { pane.tabIndex = 0; });
        await page.$eval("pre", pane => { pane.scrollLeft = pane.scrollWidth; });
        assert.ok(await page.$eval("pre", pane => pane.scrollLeft > 0), "The whole snippet must be reachable by scrolling");
        await page.$eval("pre", pane => { pane.style.overflowX = "hidden"; });
        assert.ok((await page.evaluate(inspectContent)).clipped.some(value => value.startsWith("PRE:")),
          "A locally clipped snippet must still fail");
      } finally { await page.close(); }
    });
    await results.run("Responsive contact contract regression", async () => {
      const page = await browser.newPage();
      try {
        await page.setContent('<main><section class="services-hero"><div class="hero-actions"><a href="mailto:test@example.com?subject=Project">Project email</a></div></section><section class="services-cta"><div class="hero-actions"><a href="mailto:test@example.com?subject=Project">Contact email</a></div></section></main>');
        const desktop = await page.evaluate(inspectContent);
        assert.equal(desktop.mainControls.length, 2, "Both service CTAs must be preserved");
        assert.deepEqual(desktop.stableText, ["Project email", "Contact email"]);
        await page.$eval(".services-cta a", el => { el.style.display = "none"; });
        const mobile = await page.evaluate(inspectContent);
        assert.notDeepEqual(mobile.mainControls, desktop.mainControls, "Hidden service CTA must be detected");
        assert.notDeepEqual(mobile.stableText, desktop.stableText, "Hidden service CTA text must be detected");
      } finally { await page.close(); }
    });
    for (const configuredUrl of scopedUrls) {
      const pathname = new URL(configuredUrl).pathname;
      const url = new URL(pathname, ORIGIN).href;
      const library = /^\/(?:biblioteca-offline|en\/offline-library|es\/biblioteca-offline)\/$/.test(pathname);
      const scenario = async (name, width, height, check) => {
        await results.run(url + " | " + name, async () => {
          const page = await browser.newPage();
          try {
            await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
            await page.setViewport({ width, height, deviceScaleFactor: 1 });
            if (library) {
              // Compare identical library states even if the worker takes control between scenarios.
              await page.evaluateOnNewDocument(() => {
                if (navigator.serviceWorker) {
                  Object.defineProperty(navigator.serviceWorker, "controller", { get: () => null });
                }
              });
            }
            await page.goto(url, { waitUntil: "load" });
            // Compare spacing and reflow after the progressive controls are
            // ready, so initialization does not change the baseline mid-test.
            await page.waitForFunction(() => {
              const connection = document.querySelector(".pwa-connection");
              const reading = document.querySelector(".pwa-reading");
              const availability = document.querySelector("[data-pwa-availability-status]");
              const saved = document.querySelector("[data-pwa-library] [data-pwa-saved]");
              const savedStatus = document.querySelector("[data-pwa-saved-status]");
              const eligible = /^\/(?:en\/|es\/)?case-studies\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(location.pathname);
              const catalog = document.querySelector(".authorial-card") && document.querySelector(".authorial-controls");
              const search = catalog?.querySelector("#article-search");
              const readingStatus = catalog?.querySelector("#reading-status");
              const count = catalog && document.querySelector(".authorial-result-tools [role=status]");
              const visible = (element) => element?.getClientRects().length > 0
                && getComputedStyle(element).visibility === "visible";
              const catalogReady = !catalog || (!catalog.hidden && visible(search) && visible(count)
                && (!readingStatus || visible(readingStatus))
                && Boolean(count.textContent.trim()));
              const articleActions = document.querySelector(".authorial-actions-start");
              const csp = document.querySelector('meta[http-equiv="Content-Security-Policy"]')?.content;
              return (!connection || connection.hidden || Boolean(connection.textContent.trim())) &&
                (!eligible || Boolean(reading && !reading.hidden)) &&
                (!availability || !/^(Checking|Verificando)\b/.test(availability.textContent.trim())) &&
                (!saved || saved.childElementCount > 0 || Boolean(savedStatus?.textContent.trim())) &&
                catalogReady && (!articleActions || !articleActions.hidden) &&
                (!csp?.includes("pwa-worker portfolio-analytics;") || document.querySelector("[data-analytics]"));
            });
            if (library) {
              assert.ok(await page.$eval('[data-library-count="downloaded"]', (count) => count.hasAttribute("data-unverified")),
                "Reflow scenarios compare the library with offline availability unverified");
            }
            // The homepage may open the install invitation automatically.
            // Close its modal before inspecting the underlying page tree.
            const invitation = await page.$("#home-screen-install");
            if (invitation && await invitation.evaluate((card) => !card.hidden))
              await page.click(".home-screen-install-dismiss");
            await check(page);
          } finally {
            await page.close();
          }
        });
      };
      let desktopHeading;
      let desktopBaseline;
      await scenario("Desktop accessibility tree", 1280, 900, async page => {
        desktopHeading = await page.$eval("main h1", element => element.innerText.trim());
        desktopBaseline = await page.evaluate(inspectContent);
        await assertAccessibilityTree(page, url);
      });
      await scenario("200% text", 1280, 900, async page => {
        const baseline = await page.evaluate(inspectContent);
        await enlargeText(page);
        await assertLayout(page, url, "200% computed font-size", baseline);
      });
      await scenario("320px reflow", 320, 256, async page => {
        const heading = await page.$eval("main h1", element => element.innerText.trim());
        await results.run(url + " | reflow | primary heading", () => assert.equal(heading, desktopHeading, "Desktop and mobile primary heading must match"));
        assert.ok(desktopBaseline, "Desktop baseline unavailable");
        await assertLayout(page, url, "320px reflow", desktopBaseline, true);
      });
      await scenario("Mobile accessibility tree", 320, 256, page => assertAccessibilityTree(page, url));
      await scenario("Mobile menu accessibility tree", 320, 256, page => assertMobileMenuTree(page, url));
      await scenario("WCAG text spacing", 320, 256, async page => {
        const baseline = await page.evaluate(inspectContent);
        await page.evaluate(() => {
          for (const element of document.querySelectorAll("body, body *")) {
            if (element instanceof SVGElement) continue;
            element.style.setProperty("line-height", "1.5", "important");
            element.style.setProperty("letter-spacing", "0.12em", "important");
            element.style.setProperty("word-spacing", "0.16em", "important");
            if (element.tagName === "P") element.style.setProperty("margin-bottom", "2em", "important");
          }
        });
        await assertLayout(page, url, "WCAG text spacing", baseline);
      });
    }
  } finally {
    await browser.close();
    results.finish();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
