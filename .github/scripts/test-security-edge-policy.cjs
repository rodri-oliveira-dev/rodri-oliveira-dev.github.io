const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "../..");
const POLICY = JSON.parse(fs.readFileSync(path.join(ROOT, ".github/security-edge-policy.json"), "utf8"));
const { expression, rules, inventoryLines, htmlPaths, matchesHtmlGroup, matchesCspGroup, corsExpression } = require("./print-security-edge-rules.cjs");
const bookEdge = require("./book-edge-proof.cjs");
const HTML_ROOTS = ["index.html", "offline.html", "pt-br/index.html", "biblioteca-offline/index.html", "en/offline-library/index.html", "es/biblioteca-offline/index.html"];
const ARTICLE_PREFIXES = ["/artigos/", "/en/articles/", "/es/articulos/"];
const META = /<meta http-equiv="Content-Security-Policy" content="([^"]+)"/;

test("book release blocks absent or stale edge evidence and mismatched production CSP", async () => {
  const { hash, expected } = bookEdge.policy();
  const approval = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/554#issuecomment-1";
  const evidence = hash + " " + approval;
  assert.equal(bookEdge.approvedPolicy(evidence).reference, approval);
  for (const value of ["", hash, "0".repeat(64) + " " + approval]) {
    await assert.rejects(bookEdge.verify(value, () => assert.fail("no HTTP requests without evidence")), /missing or stale/);
  }
  const requests = [];
  const reply = (status, headers) => new Response(null, { status, headers });
  const headers = { "Content-Security-Policy": expected, "Content-Type": "text/html; charset=utf-8" };
  assert.equal(await bookEdge.verify(evidence, async (url, options) => {
    assert.equal(options.method, "HEAD");
    assert.equal(options.redirect, "manual");
    requests.push(new URL(url).pathname);
    return reply(200, headers);
  }), approval);
  assert.equal(requests.length, 7);
  assert.equal(await bookEdge.verify(evidence, async (url) => {
    const route = new URL(url).pathname;
    return route === "/" ? reply(200, headers) : reply(404);
  }), approval);
  await assert.rejects(bookEdge.verify(evidence, async () => reply(200, {
    "Content-Security-Policy-Report-Only": expected,
    "Content-Type": "text/html",
  })), /probe failed/);
  assert.equal(await bookEdge.verify(evidence, async (url) => url.includes("/en/books/")
    ? reply(404) : reply(200, headers)), approval);
  await assert.rejects(bookEdge.verify(evidence, async (url) => url.endsWith("/")
    ? reply(404) : reply(200, headers)), /probe failed for \//);
  await assert.rejects(bookEdge.verify(evidence, async () => reply(503)), /probe failed/);
});

function directives(value) {
  const parsed = new Map();
  for (const part of value.split(";").map((item) => item.trim()).filter(Boolean)) {
    const [name, ...tokens] = part.split(/\s+/);
    const normalized = name.toLowerCase();
    assert.match(normalized, /^[a-z][a-z0-9-]*$/);
    assert.ok(!parsed.has(normalized), `Duplicate CSP directive: ${normalized}`);
    parsed.set(normalized, tokens.join(" "));
  }
  return parsed;
}

function routeFile(route) {
  return path.join(ROOT, route.endsWith("/") ? `${route}index.html` : route);
}

function siteHtmlFiles(directory = ROOT) {
  const files = [];
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.name === ".git" || entry.name === ".github" || entry.name === "node_modules") continue;
    const file = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...siteHtmlFiles(file));
    else if (entry.name.endsWith(".html")) files.push(path.relative(ROOT, file).replaceAll("\\", "/"));
  }
  return files;
}

function assertMetaCsp(route, expected, className) {
  const html = fs.readFileSync(routeFile(route), "utf8");
  const meta = META.exec(html)?.[1];
  assert.ok(meta, `Missing meta CSP: ${route}`);
  const metaDirectives = directives(meta);
  assert.ok(!metaDirectives.has("frame-ancestors"), `meta cannot set frame-ancestors: ${route}`);
  metaDirectives.set("frame-ancestors", "'none'");
  if (className === "resume") metaDirectives.set("upgrade-insecure-requests", "");
  assert.deepEqual(expected, metaDirectives, `HTTP CSP must preserve the full meta policy: ${route}`);
  if (className === "institutional" || className === "resume") {
    assert.equal(metaDirectives.get("script-src-elem"), "'self' https://www.googletagmanager.com");
    assert.equal(metaDirectives.get("connect-src"),
      "https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com https://rodrioliveira.com/api/analytics/probe");
    assert.equal(metaDirectives.get("trusted-types"), "pwa-worker portfolio-analytics");
    assert.equal(metaDirectives.get("frame-src"), "'none'");
    assert.doesNotMatch(html, /<link[^>]+rel="(?:preconnect|dns-prefetch)"[^>]+google/i);
    assert.doesNotMatch(html, /<(?:script|iframe)[^>]+src="https:\/\/www\.googletagmanager\.com/i);
  }
  if (className === "resume") {
    assert.equal(metaDirectives.get("script-src"), "'self'");
    assert.equal(metaDirectives.get("style-src"), "'self'");
    assert.ok(!/\s(?:style|on[a-z]+)\s*=/i.test(html), `inline style or event handler: ${route}`);
    assert.ok(!/<script(?![^>]*type="application\/ld\+json")[^>]*>(?!\s*<\/script>)/i.test(html),
      `executable inline script: ${route}`);
  }
}

function validate(policy) {
  assert.equal(policy.schemaVersion, 1);
  assert.equal(policy.status, "proposed");
  assert.equal(policy.targetHost, "rodrioliveira.com");
  assert.equal(policy.enabled, false);
  assert.deepEqual(policy.observedHttp, {
    dateUtc: "2026-12-09", dashboardVerified: false,
    listedHtmlAcao: "absent-in-reviewed-samples-including-three-offline-libraries; full-47-probe-pending",
    indexHtmlAcao: "publication-variants-absent-in-samples; remaining-variants-unverified"
  });
  assert.deepEqual(policy.cspHomologation, {
    date: "2026-12-14", source: "maintainer-reported",
    httpAndCsp: { pass: 16, fail: 0 }, fullCspComparison: { pass: 7, fail: 0 }, quotaPreserved: 10
  });
  assert.deepEqual(policy.dashboardInventory, {"dateUtc":"2026-12-09","source":"owner-dashboard-list-and-reported-changes","activeRules":10,"quota":10,"corsFilterEvidence":"44-path-filter-provided-plus-three-library-paths-revalidated; final full expression not independently reread","allRuleFiltersVerified":false});
  assert.equal(policy.baselineRule.expression, 'http.host eq "rodrioliveira.com"');
  assert.equal(policy.baselineRule.order, 1);
  assert.equal(policy.baselineRule.operation, "Set static");
  assert.deepEqual(policy.baselineRule.headers, {
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()"
  });
  assert.equal(policy.corsHtmlAction, "reviewed-html-classes-with-legacy-exceptions");
  assert.deepEqual(policy.corsHtmlRule, {
    order: 6,
    operation: "Remove",
    header: "Access-Control-Allow-Origin",
    match: "targetHost-and-successful-html-classes-or-exact-legacy-paths",
    legacyRestrictedPaths: ["/publicacoes/", "/publicacoes/index.html", "/site.webmanifest", "/sw.js"],
    enabled: false
  });
  assert.equal(policy.cacheMode, "standard-respect-existing");
  assert.deepEqual(policy.permissionsPolicyRule, {
    order: 1, observedOrder: 6, consolidatedInto: "security-baseline-headers",
    expression: 'http.host eq "rodrioliveira.com"', operation: "Set static",
    header: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()",
    reportedActive: true
  });
  assert.deepEqual(policy.referrerPolicyProposal, { value: "same-origin", approved: false });
  assert.deepEqual(policy.hsts, {
    order: 7, expression: '(http.host eq "rodrioliveira.com" and ssl)', operation: "Set static",
    header: "Strict-Transport-Security", observed: "max-age=2592000", reportedActive: true,
    nativeEnabled: false, includeSubDomains: false,
    preload: false, promotionSeconds: [300, 3600, 86400, 604800, 2592000, 31536000],
    promotionApproved: false,
    observedHttpHead: {
      observedAtUtc: "2026-12-23T20:56:32Z", source: "public-http-head",
      canonicalHttpsPaths: ["/", "/en/", "/es/", "/servicos/", "/en/services/", "/artigos/", "/en/articles/", "/es/articulos/", "/curriculo/", "/notificacoes/", "/sw.js", "/site.webmanifest", "/llms.txt", "/.well-known/ard.json"],
      canonicalHttpsStatus: 200, wwwHttpsStatus: 301, wwwHttpsHstsMatches: true,
      canonicalHttpStatus: 301, canonicalHttpHstsAbsent: true
    },
    nextPromotion: { maxAgeSeconds: 31536000, notBeforeUtc: "2027-01-22T20:56:32Z", stabilityWindowDays: 30 }
  });
  assert.equal(Date.parse(policy.hsts.nextPromotion.notBeforeUtc) - Date.parse(policy.hsts.observedHttpHead.observedAtUtc),
    policy.hsts.nextPromotion.stabilityWindowDays * 86400 * 1000);
  assert.deepEqual(policy.discoveryRule, {"order":10,"name":"Agent Readiness - Discovery Headers","operation":"Set static","paths":["/","/en/","/es/"],"header":"Link","value":"</llms.txt>; rel=\"describedby\"","reportedActive":true});
  for (const control of ["/llms.txt", "/.well-known/ard.json", "/sitemap.xml",
    "/artigos/feed.xml", "/en/articles/feed.xml", "/es/articulos/feed.xml",
    "/newsletter/feed.xml", "/.well-known/ai-catalog.json", "/.well-known/agent-skills/discover-portfolio/SKILL.md",
    "/assets/js/webmcp.js", "/assets/js/webmcp-tools.mjs", "/curriculo/rodrigo-de-oliveira.pdf",
    "/assets/contact/rodrigo-de-oliveira-pt-br.vcf"]) {
    assert.ok(policy.corsPositiveControls.includes(control), `missing CORS control: ${control}`);
  }
  assert.deepEqual(policy.tlsRiskDisposition, {"date":"2026-12-09","acceptedBy":"owner","minimumVersion":"1.2","tls13Enabled":true,"plan":"Free","accepted":["legacy-CBC-in-TLS-1.2","SHA-1-in-TLS-1.2-handshake"],"reassessOn":"material change in threat, provider, compatibility or security requirements"});
  assert.equal(policy.baselineRule.headers[policy.permissionsPolicyRule.header], policy.permissionsPolicyRule.value);
  assert.deepEqual([policy.baselineRule.order, ...Object.values(policy.htmlClasses).map(g => g.order), policy.corsHtmlRule.order, policy.hsts.order, policy.discoveryRule.order].sort((a,b) => a-b), [1,2,3,4,5,6,7,8,9,10]);
  assert.ok(!Object.keys(policy.baselineRule.headers).some((key) =>
    /^(strict-transport-security|access-control-allow-origin|content-security-policy)$/i.test(key)));
  const routes = new Set();
  assert.deepEqual(policy.htmlClasses.institutional.pathPrefixes, ARTICLE_PREFIXES);
  assert.deepEqual(policy.htmlClasses.notificationGateway.paths, ["/notificacoes/"]);
  assert.ok(policy.htmlClasses.institutional.paths.includes("/"));
  for (const [className, group] of Object.entries(policy.htmlClasses)) {
    assert.equal(group.order, ({"notFound":2,"notificationGateway":3,"institutional":4,"resume":8,"offline":9,"redirect":5})[className]);
    assert.equal(group.dashboardName, ({"notFound":"csp-404","notificationGateway":"csp-notification-gateway","institutional":"csp-institutional","resume":"csp-resume","offline":"csp-offline","redirect":"csp-redirect"})[className]);
    assert.equal(group.operation, className === "notFound" ? "Add static" : "Set static");
    assert.ok(Array.isArray(group.paths) && group.paths.length);
    if (className !== "institutional") assert.equal(group.pathPrefixes, undefined);
    if (className === "notFound") {
      assert.deepEqual(group.paths, ["/404.html"]);
      assert.equal(group.responseStatus, 404);
      assert.equal(group.mediaType, "text/html");
    } else {
      assert.equal(group.responseStatus, undefined);
      assert.equal(group.mediaType, undefined);
    }
    const candidate = directives(group.enforcementCsp);
    assert.equal(candidate.get("frame-ancestors"), "'none'");
    assert.equal(candidate.get("base-uri"), "'none'");
    assert.ok(!/unsafe-inline|unsafe-eval|\*/.test(group.enforcementCsp));
    if (["institutional", "resume"].includes(className)) {
      const evidence = group.observedCspHttpHead;
      assert.equal(evidence.dateUtc, "2026-12-18");
      assert.deepEqual(evidence.paths, className === "resume" ? group.paths : ["/", "/en/", "/es/", "/artigos/", "/en/articles/", "/es/articulos/"]);
      assert.equal(evidence.source, "maintainer-reported");
      assert.equal(evidence.pass, evidence.paths.length);
      assert.equal(evidence.fail, 0);
      assert.equal(group.observedCsp,
        group.enforcementCsp.replace(" https://rodrioliveira.com/api/analytics/probe;", ";")
          .replace(className === "resume" ? /; upgrade-insecure-requests$/ : /$^/, ""));
    } else {
      assert.doesNotMatch(group.enforcementCsp, /portfolio-analytics|google/);
    }
    for (const route of group.paths) {
      assert.match(route, /^\/[a-z0-9/.-]*$/);
      assert.ok(!ARTICLE_PREFIXES.some((prefix) => route.startsWith(prefix)), `Route overlaps article prefix: ${route}`);
      assertMetaCsp(route, candidate, className);
      if (className !== "notFound") {
        assert.ok(!routes.has(route), `Duplicate route: ${route}`);
        routes.add(route);
      }
    }
  }
  return routes;
}

test("proposed policy has exact host, safe operations and no premature activation", () => {
  validate(POLICY);
});

test("the CSP keeps all existing exact routes and covers every published article HTML", () => {
  const routes = validate(POLICY);
  const htmlRoutes = siteHtmlFiles().filter((file) => !["google03f812d1021f07e7.html", "404.html"].includes(file))
    .map((file) => file.endsWith("index.html") ? `/${file.slice(0, -"index.html".length)}` : `/${file}`);
  const institutional = directives(POLICY.htmlClasses.institutional.enforcementCsp);
  for (const prefix of ARTICLE_PREFIXES) {
    assert.ok(htmlRoutes.includes(prefix));
    for (const route of htmlRoutes.filter((item) => item.startsWith(prefix))) {
      assertMetaCsp(route, institutional, "institutional");
    }
  }
  const exactRoutes = htmlRoutes.filter((route) => !ARTICLE_PREFIXES.some((prefix) => route.startsWith(prefix)));
  assert.ok(!routes.has("/publicacoes/"), "retired catalog belongs to the 404 class");
  assert.deepEqual([...routes].sort(), exactRoutes.sort());
  assert.equal(routes.size, 44);
  for (const route of ["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"]) {
    assert.ok(routes.has(route), `exact institutional policy for ${route}`);
  }
  for (const file of HTML_ROOTS) assert.ok(exactRoutes.includes(`/${file.replace(/index\.html$/, "")}`));
  const groups = Object.entries(POLICY.htmlClasses).filter(([name]) => name !== "notFound");
  for (const route of htmlRoutes.flatMap((route) => route.endsWith("/") ? [route, `${route}index.html`] : [route])) {
    const matches = groups.filter(([, group]) => matchesHtmlGroup(group, route, 200, "text/html"));
    assert.equal(matches.length, 1, `exactly one HTML class: ${route}`);
    assertMetaCsp(route, directives(matches[0][1].enforcementCsp), matches[0][0]);
  }
});

test("the 404 CSP preserves the Pages fallback meta and only adds frame-ancestors", () => {
  const html = fs.readFileSync(path.join(ROOT, "404.html"), "utf8");
  assert.deepEqual(Object.fromEntries(directives(META.exec(html)[1])), {
    "default-src": "'none'",
    "base-uri": "'none'",
    "object-src": "'none'",
    "script-src": "'self'",
    "style-src": "'self'",
    "img-src": "'self'",
    "form-action": "'none'",
    "trusted-types": "'none'",
    "require-trusted-types-for": "'script'",
  });
  assert.ok(!/\s(?:style|on[a-z]+)\s*=/i.test(html));
  assert.ok(!/<script\b[^>]*>(?!\s*<\/script>)/i.test(html));
  assertMetaCsp("/404.html", directives(POLICY.htmlClasses.notFound.enforcementCsp), "notFound");
});

test("candidate CORS removal is limited to reviewed HTML routes", () => {
  validate(POLICY);
  const groups = Object.entries(POLICY.htmlClasses).filter(([name]) => name !== "notFound").map(([, group]) => group);
  const removes = (route, status = 200, mime = "text/html") =>
    POLICY.corsHtmlRule.legacyRestrictedPaths.includes(route) ||
    groups.some((group) => matchesHtmlGroup(group, route, status, mime));
  for (const route of [...ARTICLE_PREFIXES, "/en/articles/dev-containers-for-dotnet/",
    "/en/articles/domain-events-architectural-perspective/", "/en/index.html", "/es/biblioteca-offline/index.html"]) {
    assert.ok(removes(route));
    assert.ok(!removes(route, 301));
    assert.ok(!removes(route, 404));
  }
  for (const [route, mime] of [
    ["/artigos/feed.xml", "application/xml"], ["/en/articles/asset.js", "application/javascript"],
    ["/es/articulos/article.json", "application/json"], ["/artigos/article.md", "text/markdown"],
    ["/en/articles/article.pdf", "application/pdf"], ["/es/articulos/contact.vcf", "text/vcard"],
    ...POLICY.corsPositiveControls.map((route) => [route, "application/octet-stream"]),
    ...["/llms.txt", "/404.html", "/api/web-push/config", "/assets/js/webmcp.js"].map((route) => [route, "text/html"]),
  ]) {
    assert.ok(!removes(route, 200, mime), `preserve CORS outside the reviewed HTML classes: ${route}`);
  }
  assert.ok(removes("/sw.js", 200, "application/javascript"));
  assert.ok(removes("/site.webmanifest", 200, "application/manifest+json"));
  assert.ok(removes("/publicacoes/", 404));
  const filter = corsExpression();
  assert.match(filter, /^\(http\.host eq "rodrioliveira\.com" and \(\(http\.response\.code eq 200 and http\.response\.content_type\.media_type eq "text\/html" and /);
  assert.ok(filter.endsWith(' or http.request.uri.path in {"/publicacoes/" "/publicacoes/index.html" "/site.webmanifest" "/sw.js"}))'));
  for (const [name, group] of Object.entries(POLICY.htmlClasses)) {
    if (name === "notFound") continue;
    for (const item of htmlPaths(group)) assert.ok(filter.includes(`"${item}"`));
  }
  assert.ok(filter.length <= 4096);
});

test("six Cloudflare filters preserve exact paths, article prefixes and an HTML 404 scope", () => {
  const generated = rules();
  assert.equal(generated.length, 6);
  for (const rule of generated) {
    const group = POLICY.htmlClasses[rule.name.slice(4)];
    if (rule.name === "csp-notFound") {
      assert.equal(rule.expression, '(http.host eq "rodrioliveira.com" and ssl and not starts_with(http.request.uri.path, "/api/")' +
        ' and not cf.response.error_type in {"managed_challenge" "iuam" "legacy_challenge" "country_challenge" "precursor_interstitial"}' +
        ' and http.response.content_type.media_type eq "text/html" and (http.response.code eq 404 or http.request.uri.path eq "/404.html"))');
    } else {
      const existing = expression(POLICY.targetHost, group.paths, group.pathPrefixes);
      const aliases = htmlPaths(group).filter((route) => !group.paths.includes(route));
      if (!aliases.length) {
        assert.equal(rule.expression, existing);
      } else {
        const base = existing.slice(existing.indexOf(" and ") + 5, -1);
        const variant = `http.request.uri.path in {${aliases.map((route) => `"${route}"`).join(" ")}}`;
        assert.equal(rule.expression, `(http.host eq "${POLICY.targetHost}" and (${base} or (http.response.code eq 200 and http.response.content_type.media_type eq "text/html" and ${variant})))`);
      }
    }
    assert.equal(rule.enforcementValue, group.enforcementCsp);
    assert.ok(!rule.reportOnlyValue.includes("upgrade-insecure-requests"));
    assert.equal(rule.reportOnlyValue, group.enforcementCsp.replace(/; upgrade-insecure-requests(?=;|$)/, ""));
    assert.match(rule.enforcementValue, /frame-ancestors 'none'/);
  }
  const institutional = generated.find((rule) => rule.name === "csp-institutional");
  assert.throws(() => expression(POLICY.targetHost, ["/"], ["/artigos"]), /path prefix/);
  assert.ok(generated.findIndex((rule) => rule.name === "csp-notFound") < generated.indexOf(institutional));
  assert.equal(directives(POLICY.htmlClasses.notificationGateway.enforcementCsp).get("connect-src"), "'self'");
  for (const group of Object.values(POLICY.htmlClasses)) {
    assert.ok(!group.enforcementCsp.includes("azurewebsites.net"), "published CSP candidate must not allow the Azure origin");
  }
  assert.ok(generated.every((rule) => rule.expression.length <= 4096));
  const group = POLICY.htmlClasses.institutional;
  assert.ok(matchesCspGroup(group, "/artigos/feed.xml", 200, "application/xml"));
  assert.ok(matchesCspGroup(group, "/en/articles/missing/", 404, "text/html"));
  assert.ok(matchesCspGroup(group, "/index.html", 200, "text/html"));
  assert.ok(!matchesCspGroup(group, "/index.html", 301, "text/html"));
  assert.ok(!matchesCspGroup(group, "/index.html", 200, "application/json"));
});

test("manual runbook matches the generated reference rules", () => {
  const runbook = fs.readFileSync(path.join(ROOT, "docs/security/cloudflare-final-runbook.md"), "utf8");
  const snapshot = runbook.match(/## Literais gerados para conferência[\s\S]*?```text\r?\n([\s\S]*?)\r?\n```/);
  assert.ok(snapshot, "literal output block missing");
  const generated = inventoryLines().join("\n");
  assert.equal(snapshot[1].replaceAll("\r\n", "\n").trimEnd(), generated.replaceAll("\r\n", "\n").trimEnd());
});

test("invalid origins, widened CSP and stale coverage fail closed", () => {
  for (const mutation of [
    (copy) => { copy.targetHost = "www.rodrioliveira.com"; },
    (copy) => { copy.enabled = true; },
    (copy) => { copy.baselineRule.expression = 'http.host contains "rodrioliveira.com"'; },
    (copy) => { copy.permissionsPolicyRule.value = "camera=()"; },
    (copy) => { copy.htmlClasses.offline.order = 2; },
    (copy) => { copy.corsHtmlRule.enabled = true; },
    (copy) => { copy.discoveryRule.paths.push("/notificacoes/"); },
    (copy) => { copy.discoveryRule.order = 7; },
    (copy) => { copy.corsHtmlRule.legacyRestrictedPaths.pop(); },
    (copy) => { copy.hsts.observed = "max-age=604800"; },
    (copy) => { copy.hsts.observed = "max-age=31536000"; },
    (copy) => { copy.hsts.nextPromotion.notBeforeUtc = "2027-01-21T20:56:32Z"; },
    (copy) => { copy.hsts.observedHttpHead.canonicalHttpHstsAbsent = false; },
    (copy) => { copy.corsHtmlRule.match = "all-paths"; },
    (copy) => { copy.corsHtmlRule.legacyRestrictedPaths.push("/assets/data/devto-articles.json"); },
    (copy) => { copy.baselineRule.headers["Strict-Transport-Security"] = "max-age=31536000"; },
    (copy) => { copy.hsts.promotionApproved = true; },
    (copy) => { copy.referrerPolicyProposal.approved = true; },
    (copy) => { copy.htmlClasses.resume.enforcementCsp += "; script-src 'unsafe-inline'"; },
    (copy) => { copy.htmlClasses.resume.enforcementCsp += "; script-src 'self'"; },
    (copy) => { copy.htmlClasses.institutional.enforcementCsp += "; SCRIPT-SRC 'self'"; },
    (copy) => { copy.htmlClasses.institutional.enforcementCsp += "; script-src-elem 'self' https://example.org"; },
    (copy) => { copy.htmlClasses.institutional.pathPrefixes.pop(); },
    (copy) => { copy.htmlClasses.institutional.pathPrefixes.push("/api/"); },
    (copy) => { copy.htmlClasses.notificationGateway.pathPrefixes = ["/notificacoes/"]; },
    (copy) => { copy.htmlClasses.notFound.responseStatus = 403; },
    (copy) => { copy.htmlClasses.notFound.mediaType = "application/json"; },
    (copy) => { copy.htmlClasses.notFound.enforcementCsp = copy.htmlClasses.institutional.enforcementCsp; },
    (copy) => { copy.htmlClasses.offline.enforcementCsp += "; img-src https://example.org"; },
    (copy) => { copy.htmlClasses.resume.paths.push("/"); },
    (copy) => { copy.htmlClasses.resume.paths.pop(); },
  ]) {
    const copy = structuredClone(POLICY);
    mutation(copy);
    assert.throws(() => validate(copy));
  }
});
