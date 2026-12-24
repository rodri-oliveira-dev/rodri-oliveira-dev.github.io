const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const playwright = require("playwright");

const ROOT = path.resolve(__dirname, "../..");
const POLICY = JSON.parse(fs.readFileSync(path.join(ROOT, ".github/security-edge-policy.json"), "utf8"));
const { rules, matchesCspGroup } = require("./print-security-edge-rules.cjs");
const browserName = process.env.PWA_BROWSER || "chromium";
const cspMode = process.env.EDGE_CSP_MODE || "report";
assert.ok(["report", "enforce"].includes(cspMode));
const origin = process.env.PWA_TEST_ORIGIN || "http://127.0.0.1:8765";
assert.match(origin, /^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/, "browser test origin must be a local fixture");
assert.ok(new URL(origin).port, "browser test origin must use a valid fixture port");
const cspRules = rules().reverse();
const cspHeader = cspMode === "report" ? "content-security-policy-report-only" : "content-security-policy";
const cases = [
  ["/", "institutional"],
  ["/notificacoes/", "notificationGateway"],
  ["/en/", "institutional"],
  ["/es/", "institutional"],
  ["/artigos/", "institutional"],
  ["/en/articles/", "institutional"],
  ["/es/articulos/", "institutional"],
  ["/en/services/", "institutional"],
  ["/index.html", "institutional"],
  ["/en/index.html", "institutional"],
  ["/es/index.html", "institutional"],
  ["/artigos/ef-core-11-tipos-complexos/index.html", "institutional"],
  ["/en/articles/dev-containers-for-dotnet/index.html", "institutional"],
  ["/es/articulos/ef-core-11-tipos-complejos/index.html", "institutional"],
  ["/biblioteca-offline/index.html", "institutional"],
  ["/en/offline-library/index.html", "institutional"],
  ["/es/biblioteca-offline/index.html", "institutional"],
  ["/notificacoes/index.html", "notificationGateway"],
  ["/curriculo/", "resume"],
  ["/en/resume/", "resume"],
  ["/es/curriculo/", "resume"],
  ["/curriculo/index.html", "resume"],
  ["/en/resume/index.html", "resume"],
  ["/es/curriculo/index.html", "resume"],
  ["/offline.html", "offline"],
  ["/en/offline.html", "offline"],
  ["/es/offline.html", "offline"],
  ["/404.html", "notFound"],
  ["/__edge-contract-probe__/", "notFound", 404],
  ["/artigos/__edge-contract-probe__/", "institutional", 404],
  ["/en/articles/__edge-contract-probe__/", "institutional", 404],
  ["/es/articulos/__edge-contract-probe__/", "institutional", 404]
];

function fixtureCsp(rule) {
  const value = cspMode === "report" ? rule.reportOnlyValue : rule.enforcementValue;
  return value.replace(/; upgrade-insecure-requests(?=;|$)/, "");
}

(async () => {
  const browser = await playwright[browserName].launch({ headless: true });
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    await context.route(`${origin}/**`, async (route) => {
      if (route.request().resourceType() !== "document") return route.continue();
      const url = new URL(route.request().url());
      const response = await route.fetch();
      const mediaType = response.headers()["content-type"]?.split(";")[0].trim().toLowerCase();
      const match = cspRules.find((rule) => matchesCspGroup(
        POLICY.htmlClasses[rule.name.slice(4)], url.pathname, response.status(), mediaType));
      if (!match) return route.fulfill({ response });
      const headers = {
        ...response.headers(),
        ...Object.fromEntries(Object.entries(POLICY.baselineRule.headers).map(([key, value]) => [key.toLowerCase(), value])),
        "permissions-policy": POLICY.permissionsPolicyRule.value,
        "strict-transport-security": POLICY.hsts.observed,
        [cspHeader]: fixtureCsp(match)
      };
      // The fixture is HTTP localhost. In production HTTPS this upgrade directive
      // has no navigation effect; WebKit otherwise upgrades the meta-refresh URL.
      // Exercise the redirect page and its fallback link without the timed refresh.
      const body = ["/pt-br/", "/pt-br/index.html"].includes(url.pathname)
        ? (await response.text()).replace(/; upgrade-insecure-requests(?=[";])/, "")
          .replace(/<meta http-equiv="refresh"[^>]*>/, "")
        : undefined;
      await route.fulfill({ response, headers, body });
    });
    const page = await context.newPage();
    await page.addInitScript(() => {
      window.__edgeCspViolations = [];
      document.addEventListener("securitypolicyviolation", (event) => {
        window.__edgeCspViolations.push({ directive: event.effectiveDirective, blocked: event.blockedURI,
          disposition: event.disposition });
      });
    });
    for (const [route, className, status = 200] of cases) {
      const response = await page.goto(origin + route, { waitUntil: "load" });
      assert.equal(response.status(), status, route);
      assert.equal(page.url(), origin + route);
      assert.match(response.headers()["content-type"] || "", /^text\/html\b/, `HTML MIME: ${route}`);
      assert.equal(response.headers()["x-content-type-options"], "nosniff", route);
      assert.equal(response.headers()["x-frame-options"], "DENY", route);
      assert.equal(response.headers()["referrer-policy"], "strict-origin-when-cross-origin", route);
      assert.equal(response.headers()["permissions-policy"], "camera=(), microphone=(), geolocation=()", route);
      assert.equal(response.headers()["strict-transport-security"], POLICY.hsts.observed, route);
      assert.equal(response.headers()[cspHeader], fixtureCsp(cspRules.find((rule) => rule.name === `csp-${className}`)), route);
      assert.ok(await page.locator("main").count(), `main landmark: ${route}`);
      await page.waitForTimeout(100);
      const violations = await page.evaluate(() => window.__edgeCspViolations);
      // Firefox requests an implicit favicon on offline documents. Their existing
      // default-src 'none' meta policy already blocks it; it is not a new header regression.
      const unexpected = violations.filter((item) => item.disposition === cspMode && !(className === "offline" &&
        item.directive === "img-src" && item.blocked === `${origin}/favicon.ico`));
      assert.deepEqual(unexpected, [], `${browserName} ${route} (${className}) candidate CSP violations`);
    }
    const redirectResponses = [];
    page.on("response", (response) => {
      if (new URL(response.url()).pathname === "/pt-br/") redirectResponses.push(response);
    });
    const variant = await page.goto(origin + "/pt-br/index.html", { waitUntil: "load" });
    assert.equal(variant.status(), 200);
    assert.ok(variant.headers()[cspHeader]?.includes("frame-ancestors 'none'"));
    await page.goto(origin + "/pt-br/", { waitUntil: "load" });
    assert.equal(redirectResponses.length, 1, `${browserName}: redirect class response`);
    assert.ok(redirectResponses[0].headers()[cspHeader]?.includes("frame-ancestors 'none'"));
    assert.equal(await page.locator('a[href="/"]').count(), 1, `${browserName}: redirect fallback link`);
    if (browserName !== "webkit") {
      await page.locator('a[href="/"]').click();
      await page.waitForURL(origin + "/");
    }
    await page.route(/\/__edge_probe__\//, async (route) => {
      const mode = new URL(route.request().url()).pathname.split("/").at(-1);
      const meta = mode === "meta" ? "script-src 'none'" : "script-src 'unsafe-inline'";
      const header = mode === "meta" ? "script-src 'unsafe-inline'" : "script-src 'none'";
      await route.fulfill({
        status: 200,
        contentType: "text/html; charset=utf-8",
        headers: { [mode === "report" ? "Content-Security-Policy-Report-Only" : "Content-Security-Policy"]: header },
        body: `<meta http-equiv="Content-Security-Policy" content="${meta}"><script>window.__edgeProbe = true</script>`
      });
    });
    for (const mode of ["meta", "http", "report"]) {
      await page.goto(`${origin}/__edge_probe__/${mode}`, { waitUntil: "load" });
      const ran = await page.evaluate(() => window.__edgeProbe === true);
      assert.equal(ran, mode === "report", `${browserName}: cumulative CSP ${mode}`);
      if (mode === "report") {
        await page.waitForTimeout(100);
        const violations = await page.evaluate(() => window.__edgeCspViolations);
        assert.ok(violations.some((item) => item.disposition === "report" && item.directive.startsWith("script-src")), `${browserName}: RO must report without blocking: ${JSON.stringify(violations)}`);
      }
    }
    await context.close();
    console.log(`Edge CSP fixture passed: ${browserName}, ${cases.length} routes + redirect, ${cspMode}`);
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
