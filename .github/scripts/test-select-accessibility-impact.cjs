const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { isInternal, planForEvent, selectAffectedPages } = require("./select-accessibility-impact.cjs");
const { auditPages, responsiveScope, selectedUrls } = require("./accessibility-urls.cjs");
const origin = "http://127.0.0.1:8080";
const modify = (...files) => files.map((file) => ({ status: "M", paths: [file] }));

test("only known internal paths are eligible for skip", () => {
  for (const file of [
    "infra/terraform/backend.hcl.example", "infra/terraform/scripts/validate-blob-lease.sh",
    ".github/workflows/azure-oidc-validation.yml", ".github/workflows/terraform-validation.yml",
    ".github/AUTOMATION.md", "docs/adr/0009-example.md", "docs/example.html", "README.md", ".agents/skills/example/SKILL.md",
  ]) assert.equal(isInternal(file), true, file);
});

test("public and unknown inputs cannot be skipped as internal", () => {
  for (const file of [
    "index.html", "offline.html", "en/resume/index.html", "es/case-studies/new/index.html",
    "assets/css/site.css", "assets/js/contrast.js", "assets/data/articles.json",
    "assets/fonts/font.woff2", "sw.js", "site.webmanifest", "newsletter/feed.xml",
    ".pa11yci.cjs", ".github/workflows/accessibility.yml", ".github/workflows/deploy-pages.yml",
    ".github/scripts/test-responsive.cjs", ".github/scripts/check-contrast.mjs",
    ".github/scripts/select-accessibility-impact.cjs", ".github/scripts/test-select-accessibility-impact.cjs",
    "package-lock.json", "new-directory/new-page.html", "docs/accessibility-audit.md",
  ]) assert.equal(isInternal(file), false, file);
});

test("push and manual runs always audit; missing or invalid comparison audits", () => {
  for (const eventName of ["push", "workflow_dispatch", "merge_group", undefined]) {
    assert.equal(planForEvent({ eventName }).run, true);
  }
  assert.equal(planForEvent({ eventName: "pull_request" }).run, true);
  assert.equal(planForEvent({ eventName: "pull_request", base: "--help", head: "a".repeat(40) }).run, true);
});

test("real Git comparison handles internal changes, mixed changes, deletion, rename and failure", (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "accessibility-impact-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const git = (...args) => execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
  const write = (file, content) => {
    const target = path.join(root, file);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, content);
  };
  const commit = (message) => { git("add", "-A"); git("commit", "-m", message); return git("rev-parse", "HEAD"); };
  git("init");
  git("config", "user.name", "Fixture");
  git("config", "user.email", "fixture@example.invalid");
  git("config", "commit.gpgsign", "false");
  write("index.html", "<main>Portfolio</main>");
  write("infra/terraform/main.tf", "# fixture");
  const base = commit("base");
  const run = (from, to, eventSha) => planForEvent({ eventName: "pull_request", base: from, head: to, eventSha,
    pages: auditPages([origin + "/"]), root }).run;
  assert.equal(run(base, base), true);

  write("infra/terraform/main.tf", "# internal change");
  write(".github/AUTOMATION.md", "Internal documentation");
  const internal = commit("internal");
  assert.equal(run(base, internal), false);
  assert.equal(run(base, internal, base), true, "event SHA must match the audited checkout");

  write("assets/css/site.css", "body { color: black; }");
  const mixed = commit("mixed");
  assert.equal(run(base, mixed), true);

  fs.rmSync(path.join(root, "assets/css/site.css"));
  const deletion = commit("deletion");
  assert.equal(run(mixed, deletion), true);

  git("mv", "index.html", "infra/terraform/archived.html");
  const rename = commit("rename to internal");
  assert.equal(run(deletion, rename), true);

  git("mv", "infra/terraform/archived.html", "index.html");
  const reverseRename = commit("rename to site");
  assert.equal(run(rename, reverseRename), true);

  assert.equal(run("a".repeat(40), reverseRename), true);
});

test("PR #461 equivalent skips the audit and every browser suite", () => {
  const changes = modify(
    ".github/scripts/check-information-disclosure.py", ".github/scripts/test_information_disclosure.py",
    "docs/adr/0040-propor-gateway-edge-para-web-push.md", "docs/adr/0041-preparar-custodia-do-plano-da-route-cloudflare.md",
    "docs/information-disclosure-review-2026-12-17.md", "docs/release-workflows.md",
    "docs/specs/issue-359-cloudflare-edge-infrastructure.md",
  );
  const result = selectAffectedPages({ changes });
  assert.equal(result.mode, "none");
  assert.equal(result.run, false);
  assert.deepEqual(result.urls, []);
  assert.equal(result.responsive, false);
  assert.equal(result.authorial, false);
});

test("PR #462 equivalent selects the three studies for Pa11y and their behavioral checks", () => {
  const studyRoutes = ["/case-studies/portfolio/", "/en/case-studies/portfolio/", "/es/case-studies/portfolio/"];
  const pages = auditPages([origin + "/", ...studyRoutes.map((route) => origin + route)]);
  const snapshot = new Map();
  const resources = [];
  for (const [index, language] of ["pt-BR", "en", "es-419"].entries()) {
    const diagram = "assets/case-studies/portfolio/context-" + language + ".svg";
    const containers = "assets/case-studies/portfolio/containers-" + language + ".svg";
    snapshot.set(pages[index + 1].file, '<img src="/' + diagram + '"><img src="/' + containers + '">');
    resources.push(diagram, containers);
  }
  snapshot.set("index.html", '<script>const current = new URL(location.href);</script>');
  const reader = (file) => snapshot.get(file) ?? null;
  for (const changes of [modify(...resources), modify(...resources, ...pages.slice(1).map((page) => page.file))]) {
    const result = selectAffectedPages({ changes, pages, headReader: reader, baseReader: reader });
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.urls.map((url) => new URL(url).pathname), studyRoutes);
    assert.equal(result.responsive, true);
    assert.equal(result.authorial, false);
    const responsive = responsiveScope(result.urls);
    assert.deepEqual(responsive.layout, studyRoutes);
    assert.deepEqual(responsive.navigation, []);
  }
});

test("Pa11y keeps virtual 404 routes, offline libraries, fallbacks and the noindex authorial indices", () => {
  const pages = auditPages();
  const routes = pages.map(({ url }) => new URL(url).pathname);
  for (const route of ["/offline.html", "/en/offline.html", "/es/offline.html",
    "/biblioteca-offline/", "/en/offline-library/", "/es/biblioteca-offline/",
    "/artigos/", "/en/articles/", "/es/articulos/"]) {
    assert.ok(routes.includes(route), route);
  }
  const virtual = pages.filter(({ file }) => file === "404.html");
  assert.equal(virtual.length, 3);
  const reader = (file) => file === "404.html" ? '<link rel="stylesheet" href="/assets/not-found.css">' : null;
  const result = selectAffectedPages({ changes: modify("assets/not-found.css"), pages, headReader: reader, baseReader: reader });
  assert.deepEqual(result.urls, virtual.map(({ url }) => url));
  assert.equal(result.responsive, false);

  const en = pages.find(({ file }) => file === "en/articles/index.html");
  const before = '<meta name="robots" content="noindex,follow">';
  const xml = (withArticleIndex) => '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    + '<url><loc>https://rodrioliveira.com/</loc><lastmod>2026-12-17</lastmod></url>'
    + (withArticleIndex ? '<url><loc>https://rodrioliveira.com/en/articles/</loc><lastmod>2026-12-17</lastmod></url>' : "")
    + "</urlset>";
  const change = modify(en.file, "sitemap.xml");
  const after = '<meta name="robots" content="index,follow">';
  const oldReader = (file) => file === en.file ? before : file === "sitemap.xml" ? xml(false) : null;
  const newReader = (file) => file === en.file ? after : file === "sitemap.xml" ? xml(true) : null;
  for (const [headReader, baseReader] of [[newReader, oldReader], [oldReader, newReader]]) {
    const result = selectAffectedPages({ changes: change, pages, headReader, baseReader });
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.urls, [en.url]);
  }
});

test("global, unknown, functional worker and accessibility tooling changes retain the full inventory", () => {
  const pages = auditPages();
  for (const file of ["assets/css/site.css", "assets/js/site.js", "assets/unknown.bin", "sw.js",
    ".github/scripts/site-audit-impact.cjs", ".github/scripts/test-contrast-preference.cjs",
    ".github/scripts/accessibility-browser-context.cjs", ".github/scripts/test-accessibility-browser-context.cjs"]) {
    const result = selectAffectedPages({ changes: modify(file), pages, headReader: () => null,
      baseReader: () => null, verifyWorker: () => false });
    assert.equal(result.mode, "full", file);
    assert.deepEqual(result.urls, pages.map(({ url }) => url));
    assert.ok(result.responsive && result.authorial);
  }
});

test("scoped configs allow only unique inventory URLs and keep the existing runners and standard", () => {
  const url = origin + "/en/services/";
  assert.deepEqual(responsiveScope([url]).navigation, ["/en/"]);
  for (const input of [[], [url, url], ["https://example.com/"], [origin + "/typo/"]]) {
    assert.throws(() => selectedUrls(JSON.stringify(input)), /Invalid incremental accessibility URLs/);
  }
  const previous = process.env.ACCESSIBILITY_URLS;
  try {
    process.env.ACCESSIBILITY_URLS = JSON.stringify([url]);
    const scoped = require("./pa11y-impact.cjs");
    assert.deepEqual(scoped.urls, [url]);
    assert.deepEqual(scoped.defaults, require("../../.pa11yci.cjs").defaults);
  } finally {
    if (previous === undefined) delete process.env.ACCESSIBILITY_URLS;
    else process.env.ACCESSIBILITY_URLS = previous;
  }
});
