const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "../..");
const POLICY = JSON.parse(fs.readFileSync(path.join(ROOT, ".github/security-edge-policy.json"), "utf8"));
const { expression, rules, inventoryLines } = require("./print-security-edge-rules.cjs");
const HTML_ROOTS = ["index.html", "offline.html", "pt-br/index.html", "biblioteca-offline/index.html", "en/offline-library/index.html", "es/biblioteca-offline/index.html"];
const META = /<meta http-equiv="Content-Security-Policy" content="([^"]+)"/;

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

function validate(policy) {
  assert.equal(policy.schemaVersion, 1);
  assert.equal(policy.status, "proposed");
  assert.equal(policy.targetHost, "rodrioliveira.com");
  assert.equal(policy.enabled, false);
  assert.deepEqual(policy.observedHttp, {
    dateUtc: "2026-12-09", dashboardVerified: false,
    azureClassExtraConnectSource: "absent-in-sampled-routes",
    listedHtmlAcao: "absent-in-reviewed-samples-including-three-offline-libraries; full-47-probe-pending",
    indexHtmlAcao: "publication-variants-absent-in-samples; remaining-variants-unverified",
    cspEnforcement: "present-in-samples-of-five-classes"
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
  assert.equal(policy.corsHtmlAction, "owner-reported-exact-removal-scope");
  assert.deepEqual(policy.corsHtmlRule, {
    order: 6,
    operation: "Remove",
    header: "Access-Control-Allow-Origin",
    match: "targetHost-and-exact-owner-reported-paths",
    paths: ["/", "/notificacoes/", "/case-studies/adr-guard/", "/case-studies/dapper-fluentmap/", "/case-studies/dotnet-observability-lab/", "/case-studies/engenharia-dotnet/", "/case-studies/portfolio/", "/case-studies/reliable-webhooks/", "/case-studies/repo-control-center/", "/en/", "/en/case-studies/adr-guard/", "/en/case-studies/dapper-fluentmap/", "/en/case-studies/dotnet-observability-lab/", "/en/case-studies/engenharia-dotnet/", "/en/case-studies/portfolio/", "/en/case-studies/reliable-webhooks/", "/en/case-studies/repo-control-center/", "/en/services/", "/es/", "/es/case-studies/adr-guard/", "/es/case-studies/dapper-fluentmap/", "/es/case-studies/dotnet-observability-lab/", "/es/case-studies/engenharia-dotnet/", "/es/case-studies/portfolio/", "/es/case-studies/reliable-webhooks/", "/es/case-studies/repo-control-center/", "/es/servicios/", "/privacidade-web-push/", "/servicos/", "/curriculo/", "/en/resume/", "/es/curriculo/", "/offline.html", "/en/offline.html", "/es/offline.html", "/pt-br/", "/publicacoes/", "/publicacoes/index.html", "/en/publications/", "/en/publications/index.html", "/es/publicaciones/", "/es/publicaciones/index.html", "/site.webmanifest", "/sw.js", "/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/"],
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
    header: "Strict-Transport-Security", observed: "max-age=604800", reportedActive: true,
    nativeEnabled: false, includeSubDomains: false,
    preload: false, promotionSeconds: [300, 3600, 86400, 604800, 2592000, 31536000],
    promotionApproved: false
  });
  assert.deepEqual(policy.discoveryRule, {"order":10,"name":"Agent Readiness - Discovery Headers","operation":"Set static","paths":["/","/en/","/es/"],"header":"Link","value":"</llms.txt>; rel=\"describedby\"","reportedActive":true});
  assert.deepEqual(policy.corsPositiveControls, ["/llms.txt","/.well-known/ard.json","/sitemap.xml"]);
  assert.deepEqual(policy.tlsRiskDisposition, {"date":"2026-12-09","acceptedBy":"owner","minimumVersion":"1.2","tls13Enabled":true,"plan":"Free","accepted":["legacy-CBC-in-TLS-1.2","SHA-1-in-TLS-1.2-handshake"],"reassessOn":"material change in threat, provider, compatibility or security requirements"});
  assert.equal(policy.baselineRule.headers[policy.permissionsPolicyRule.header], policy.permissionsPolicyRule.value);
  assert.deepEqual([policy.baselineRule.order, ...Object.values(policy.htmlClasses).map(g => g.order), policy.corsHtmlRule.order, policy.hsts.order, policy.discoveryRule.order].sort((a,b) => a-b), [1,2,3,4,5,6,7,8,9,10]);
  assert.ok(!Object.keys(policy.baselineRule.headers).some((key) =>
    /^(strict-transport-security|access-control-allow-origin|content-security-policy)$/i.test(key)));
  const routes = new Set();
  for (const [className, group] of Object.entries(policy.htmlClasses)) {
    assert.equal(group.order, ({"institutionalWithAzure":2,"notificationGateway":3,"institutional":4,"resume":8,"offline":9,"redirect":5})[className]);
    assert.equal(group.dashboardName, ({"institutionalWithAzure":"csp-institutional-azure","notificationGateway":"csp-notification-gateway","institutional":"csp-institutional","resume":"csp-resume","offline":"csp-offline","redirect":"csp-redirect"})[className]);
    assert.equal(group.operation, "Set static");
    assert.ok(Array.isArray(group.paths) && group.paths.length);
    const candidate = directives(group.reportOnlyCsp);
    assert.equal(candidate.get("frame-ancestors"), "'none'");
    assert.equal(candidate.get("base-uri"), "'none'");
    assert.ok(!/unsafe-inline|unsafe-eval|\*/.test(group.reportOnlyCsp));
    for (const route of group.paths) {
      assert.match(route, /^\/[a-z0-9/.-]*$/);
      assert.ok(!routes.has(route), `Duplicate route: ${route}`);
      routes.add(route);
      const html = fs.readFileSync(routeFile(route), "utf8");
      const meta = META.exec(html)?.[1];
      assert.ok(meta, `Missing meta CSP: ${route}`);
      const metaDirectives = directives(meta);
      assert.ok(!metaDirectives.has("frame-ancestors"), `meta cannot set frame-ancestors: ${route}`);
      const allowedAdditions = { "frame-ancestors": "'none'" };
      for (const [name, value] of metaDirectives) {
        assert.equal(candidate.get(name), value, `candidate must preserve meta ${name}: ${route}`);
      }
      for (const [name, value] of candidate) {
        if (!metaDirectives.has(name)) assert.equal(allowedAdditions[name], value, `unapproved CSP directive ${name}: ${route}`);
      }
      for (const [name, value] of Object.entries(allowedAdditions)) {
        assert.equal(candidate.get(name), value, `missing approved CSP directive ${name}: ${route}`);
      }
      if (className === "resume") {
        assert.equal(metaDirectives.get("script-src"), "'self'");
        assert.equal(metaDirectives.get("style-src"), "'self'");
        assert.equal(metaDirectives.get("connect-src"), "'none'");
        assert.ok(!/\s(?:style|on[a-z]+)\s*=/i.test(html), `inline style or event handler: ${route}`);
        assert.ok(!/<script(?![^>]*type="application\/ld\+json")[^>]*>(?!\s*<\/script>)/i.test(html),
          `executable inline script: ${route}`);
      }
    }
  }
  assert.deepEqual([...policy.corsHtmlRule.paths].sort(), [...routes, "/publicacoes/index.html", "/en/publications/index.html", "/es/publicaciones/index.html", "/site.webmanifest", "/sw.js"].sort());
  return routes;
}

test("proposed policy has exact host, safe operations and no premature activation", () => {
  validate(POLICY);
});

test("existing edge HTML classes preserve their CSP candidates; authorial edge coverage is pending", () => {
  const routes = validate(POLICY);
  const expected = siteHtmlFiles().filter((file) => file !== "google03f812d1021f07e7.html" &&
      file !== "404.html" &&
      !/^(?:artigos\/|en\/articles\/|es\/articulos\/)/.test(file))
    .map((file) => file.endsWith("index.html") ? `/${file.slice(0, -"index.html".length)}` : `/${file}`);
  assert.deepEqual([...routes].sort(), expected.sort());
  assert.equal(routes.size, 42);
  for (const file of HTML_ROOTS) assert.ok(expected.includes(`/${file.replace(/index\.html$/, "")}`));
});

test("the Pages 404 has its own enforcement independently of exact edge routes", () => {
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
  assert.ok(!validate(POLICY).has("/404.html"), "arbitrary 404 responses do not match an exact-path class");
});

test("candidate CORS removal is limited to reviewed HTML routes", () => {
  validate(POLICY);
  const corsRoutes = new Set(POLICY.corsHtmlRule.paths);
  const wouldRemoveAcao = (route, enabled) => enabled && corsRoutes.has(route);
  for (const route of corsRoutes) {
    assert.equal(wouldRemoveAcao(route, false), false, "candidate is disabled");
    assert.equal(wouldRemoveAcao(route, true), true);
  }
  for (const route of [...POLICY.corsPositiveControls, "/assets/js/webmcp.js", "/newsletter/feed.xml", "/curriculo/rodrigo-de-oliveira.pdf", "/en/index.html", "/assets/data/devto-articles.json"]) {
    assert.equal(wouldRemoveAcao(route, true), false, `preserve machine-readable CORS pending consumer review: ${route}`);
  }
  assert.equal(corsRoutes.size, 47);
  assert.equal(expression(POLICY.targetHost, [...corsRoutes]).includes("/sw.js"), true);
});

test("six exact Cloudflare expressions and report/enforcement values derive from policy", () => {
  const generated = rules();
  assert.equal(generated.length, 6);
  for (const rule of generated) {
    const group = POLICY.htmlClasses[rule.name.slice(4)];
    assert.equal(rule.expression, expression(POLICY.targetHost, group.paths));
    assert.equal(rule.enforcementValue, group.reportOnlyCsp);
    assert.ok(!rule.reportOnlyValue.includes("upgrade-insecure-requests"));
    assert.equal(rule.reportOnlyValue, group.reportOnlyCsp.replace(/; upgrade-insecure-requests(?=;|$)/, ""));
    assert.match(rule.enforcementValue, /frame-ancestors 'none'/);
  }
  assert.equal(POLICY.htmlClasses.institutionalWithAzure.reportOnlyCsp.includes("connect-src 'self'"), false,
    "local image probe is governed by img-src; keep connect-src narrow until a fetch violation is reproduced");
  assert.equal(POLICY.htmlClasses.institutionalWithAzure.reportOnlyCsp.includes("connect-src 'none'"), true);
  assert.equal(directives(POLICY.htmlClasses.notificationGateway.reportOnlyCsp).get("connect-src"), "'self'");
  for (const group of Object.values(POLICY.htmlClasses)) {
    assert.ok(!group.reportOnlyCsp.includes("azurewebsites.net"), "published CSP candidate must not allow the Azure origin");
  }
  assert.equal(POLICY.htmlClasses.institutional.reportOnlyCsp.includes("connect-src 'none'"), true);
  const corsPaths = POLICY.corsHtmlRule.paths;
  assert.equal(corsPaths.length, 47);
  assert.equal(corsPaths.filter((route) => route.endsWith("/index.html")).length, 3);
  assert.ok(expression(POLICY.targetHost, corsPaths).includes("/publicacoes/index.html"));
});

test("manual runbook matches generated literals while keeping the cloud resource in the generator", () => {
  const runbook = fs.readFileSync(path.join(ROOT, "docs/security/cloudflare-final-runbook.md"), "utf8");
  const snapshot = runbook.match(/## Literais gerados para copiar no painel[\s\S]*?```text\r?\n([\s\S]*?)\r?\n```/);
  assert.ok(snapshot, "literal output block missing");
  const generated = inventoryLines(true).join("\n");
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
    (copy) => { copy.corsHtmlRule.paths.pop(); },
    (copy) => { copy.hsts.observed = "max-age=2592000"; },
    (copy) => { copy.corsHtmlRule.match = "all-paths"; },
    (copy) => { copy.corsHtmlRule.paths.push("/assets/data/devto-articles.json"); },
    (copy) => { copy.baselineRule.headers["Strict-Transport-Security"] = "max-age=31536000"; },
    (copy) => { copy.hsts.promotionApproved = true; },
    (copy) => { copy.referrerPolicyProposal.approved = true; },
    (copy) => { copy.htmlClasses.resume.reportOnlyCsp += "; script-src 'unsafe-inline'"; },
    (copy) => { copy.htmlClasses.resume.reportOnlyCsp += "; script-src 'self'"; },
    (copy) => { copy.htmlClasses.institutional.reportOnlyCsp += "; SCRIPT-SRC 'self'"; },
    (copy) => { copy.htmlClasses.institutional.reportOnlyCsp += "; script-src-elem 'self' https://example.org"; },
    (copy) => { copy.htmlClasses.offline.reportOnlyCsp += "; img-src https://example.org"; },
    (copy) => { copy.htmlClasses.resume.paths.push("/"); },
    (copy) => { copy.htmlClasses.resume.paths.pop(); },
  ]) {
    const copy = structuredClone(POLICY);
    mutation(copy);
    assert.throws(() => {
      const routes = validate(copy);
      assert.equal(routes.size, 42);
    });
  }
});

test("authorial routes retain the restrictive CSP and document edge header verification", () => {
  const institutional = directives(POLICY.htmlClasses.institutional.reportOnlyCsp);
  for (const route of ["artigos/", "en/articles/", "es/articulos/"]) {
    const html = fs.readFileSync(path.join(ROOT, route, "index.html"), "utf8");
    const csp = directives(html.match(META)?.[1] || "");
    for (const directive of ["default-src", "base-uri", "object-src", "script-src", "style-src",
      "img-src", "font-src", "connect-src", "frame-src", "media-src", "worker-src", "form-action",
      "trusted-types", "require-trusted-types-for"]) {
      assert.equal(csp.get(directive), institutional.get(directive), `${route}: ${directive}`);
    }
    assert.equal(csp.get("connect-src"), "'none'");
    assert.ok(!html.includes("'unsafe-inline'") && !html.includes("'unsafe-eval'"));
  }
  assert.equal(POLICY.baselineRule.expression, 'http.host eq "rodrioliveira.com"');
  assert.equal(POLICY.dashboardInventory.activeRules, POLICY.dashboardInventory.quota);
  const runbook = fs.readFileSync(path.join(ROOT, "docs/specs/authorial-infrastructure.md"), "utf8");
  for (const route of ["/artigos/", "/en/articles/", "/es/articulos/"]) {
    assert.ok(runbook.includes(`starts_with(http.request.uri.path, "${route}")`));
  }
});
