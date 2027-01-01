import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { createRequire } from "node:module";
import { execFileSync, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { parseNameStatus, planForEvent, selectAffectedPages } = require("./select-lighthouse-pages.cjs");
const { discoverLighthousePages, toUrl } = require("./lighthouse-pages.cjs");
const { reviewCandidates } = require("./report-lastmod-impact.cjs");
const { partitionPages, planEvidence, validatePlan, readBatchResults } = require("./lighthouse-batches.cjs");

const pages = [
  { file: "index.html", url: "http://127.0.0.1:8080/" },
  { file: "en/index.html", url: "http://127.0.0.1:8080/en/" },
];
const head = new Map([
  ["index.html", '<link rel="stylesheet" href="assets/global.css"><script src="assets/app.js"></script>'],
  ["en/index.html", '<link rel="stylesheet" href="../assets/global.css"><script src="../assets/app.js"></script>'],
  ["assets/global.css", 'body{background:url("images/background.webp")}'],
  ["assets/app.js", 'fetch("data/content.json")'],
  ["assets/images/background.webp", "binary"],
  ["assets/data/content.json", "{}"],
]);
const reader = (snapshot) => (file) => snapshot.get(file) ?? null;
const select = (changes, base = head) => selectAffectedPages({
  changes,
  pages,
  headReader: reader(head),
  baseReader: reader(base),
});

test("one changed HTML page selects only that page and two runs", () => {
  const result = select([{ status: "M", paths: ["en/index.html"] }]);
  assert.equal(result.mode, "incremental");
  assert.equal(result.runs, 2);
  assert.deepEqual(result.pages.map((page) => page.file), ["en/index.html"]);
});

test("shared CSS and JavaScript select every dependent page", () => {
  for (const file of ["assets/global.css", "assets/app.js"]) {
    const result = select([{ status: "M", paths: [file] }]);
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.pages, pages);
  }
});

test("lastmod review reuses dependencies for shared styles, scripts and images", () => {
  for (const file of ["assets/global.css", "assets/app.js", "assets/images/background.webp"]) {
    const result = reviewCandidates({
      changes: [{ status: "M", paths: [file] }], pages, headReader: reader(head), baseReader: reader(head),
    });
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.pages, pages);
  }
});

test("lastmod review skips internal or date-only changes and flags generator changes", () => {
  const options = { pages, headReader: reader(head), baseReader: reader(head) };
  const metadata = [{ status: "M", paths: ["docs/specs/example.md", "sitemap.xml"] }];
  assert.deepEqual(reviewCandidates({ ...options, changes: metadata }).pages, []);
  const renderer = [{ status: "M", paths: [".github/scripts/render-authorial-articles.py"] }];
  assert.equal(reviewCandidates({ ...options, changes: renderer }).mode, "full");
});

test("lastmod review includes global root resources recognized by Lighthouse", () => {
  for (const file of ["favicon.svg", "site.webmanifest"]) {
    const result = reviewCandidates({ changes: [{ status: "M", paths: [file] }], pages });
    assert.equal(result.mode, "full");
    assert.deepEqual(result.pages, pages);
  }
});

test("PR #461 equivalent selects zero pages for documentation and disclosure checks", () => {
  const result = select([{ status: "M", paths: [
    "README.md", "docs/adr/0040-propor-gateway-edge-para-web-push.md", "docs/release-workflows.md",
    ".github/scripts/check-information-disclosure.py", ".github/scripts/test_information_disclosure.py",
  ] }]);
  assert.equal(result.mode, "none");
  assert.equal(result.runs, 0);
  assert.deepEqual(result.pages, []);
  assert.equal(select([{ status: "M", paths: [".github/site-domain.json"] }]).mode, "full");
  assert.equal(select([{ status: "A", paths: [".github/scripts/unknown.py"] }]).mode, "full");
});

test("reviewed standalone CI inputs do not widen a PR audit", () => {
  const changes = [
    { status: "M", paths: ["scripts/security/zap_dast.py"] },
    { status: "M", paths: [".github/workflows/owasp-zap.yml"] },
    { status: "A", paths: [".github/scripts/measure-workflows.py"] },
  ];
  const internal = select(changes);
  assert.equal(internal.mode, "none");
  assert.equal(internal.runs, 0);
  assert.deepEqual(
    select([...changes, { status: "M", paths: ["en/index.html"] }]).pages, [pages[1]],
  );
  for (const path of ["scripts/security/unknown.py", ".github/scripts/assemble-site.py", "assets/css/site.css"]) {
    assert.equal(select([...changes, { status: "M", paths: [path] }]).mode, "full");
  }
  assert.equal(select([{ status: "T", paths: ["scripts/security/zap_dast.py"] }]).mode, "full");
  assert.equal(select([{ status: "R100", paths: ["scripts/security/zap_dast.py", "assets/zap_dast.py"] }]).mode, "full");
  assert.equal(selectAffectedPages({
    eventName: "workflow_dispatch", changes, pages,
    headReader: reader(head), baseReader: reader(head),
  }).mode, "full");
});

test("an unmapped published resource falls back to a full audit", () => {
  const result = select([{ status: "A", paths: ["assets/new-runtime-input"] }]);
  assert.equal(result.mode, "full");
  assert.deepEqual(result.pages, pages);
});

test("portfolio skills are internal and public discovery skills still require an audit", () => {
  const internal = select([{ status: "M", paths: [".agents/skills/portfolio-seo-sitemap/SKILL.md"] }]);
  assert.equal(internal.mode, "none");
  assert.equal(internal.runs, 0);

  const published = select([{ status: "M", paths: [".well-known/agent-skills/discover-portfolio/SKILL.md"] }]);
  assert.equal(published.mode, "full");
  assert.deepEqual(published.pages, pages);
});

test("Lighthouse configuration changes force a full audit", () => {
  const result = select([{ status: "M", paths: ["lighthouserc.cjs"] }]);
  assert.equal(result.mode, "full");
  assert.deepEqual(result.pages, pages);
});

test("renamed and deleted dependencies use both old and new paths", () => {
  const renamedHead = new Map(head);
  renamedHead.set("index.html", head.get("index.html").replace("global.css", "site.css"));
  renamedHead.set("en/index.html", head.get("en/index.html").replace("global.css", "site.css"));
  renamedHead.set("assets/site.css", renamedHead.get("assets/global.css"));
  renamedHead.delete("assets/global.css");
  const renamed = selectAffectedPages({
    changes: [{ status: "R100", paths: ["assets/global.css", "assets/site.css"] }],
    pages,
    headReader: reader(renamedHead),
    baseReader: reader(head),
  });
  assert.equal(renamed.mode, "incremental");
  assert.deepEqual(renamed.pages, pages);

  const deleted = select([{ status: "D", paths: ["assets/images/background.webp"] }]);
  assert.equal(deleted.mode, "incremental");
  assert.deepEqual(deleted.pages, pages);
});

test("name-status parser preserves rename and deletion records", () => {
  const parsed = parseNameStatus(Buffer.from("R100\0old.css\0new.css\0D\0gone.js\0"));
  assert.deepEqual(parsed, [
    { status: "R100", paths: ["old.css", "new.css"] },
    { status: "D", paths: ["gone.js"] },
  ]);
});

test("scheduled and manual events run all pages three times", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-pages-"));
  try {
    fs.writeFileSync(path.join(root, "index.html"), "<!doctype html>");
    for (const eventName of ["schedule", "workflow_dispatch"]) {
      const result = planForEvent({ eventName, root });
      assert.equal(result.mode, "full");
      assert.equal(result.runs, 3);
      assert.equal(result.pages.length, 1);
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("empty noindex authorial indices leave the SEO audit and return on publication", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-editorial-"));
  try {
    for (const file of ["artigos/index.html", "en/articles/index.html", "es/articulos/index.html"]) {
      const target = path.join(root, file);
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, '<meta name="robots" content="noindex,follow">');
    }
    assert.deepEqual(discoverLighthousePages(root), []);
    fs.writeFileSync(path.join(root, "en/articles/index.html"),
      '<meta name="robots" content="index,follow,max-image-preview:large">');
    assert.deepEqual(discoverLighthousePages(root).map((page) => page.file), ["en/articles/index.html"]);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("a failed Git comparison falls back to a full PR audit", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-diff-"));
  try {
    fs.writeFileSync(path.join(root, "index.html"), "<!doctype html>");
    const result = planForEvent({ eventName: "pull_request", root, base: "missing-base", head: "missing-head" });
    assert.equal(result.mode, "full");
    assert.equal(result.runs, 2);
    assert.equal(result.pages.length, 1);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("workflow preserves required behavior and post-failure artifacts", () => {
  const workflow = fs.readFileSync(new URL("../workflows/lighthouse.yml", import.meta.url), "utf8");
  assert.doesNotMatch(workflow, /^\s*push:/m);
  assert.match(workflow, /name: Lighthouse quality/);
  assert.match(workflow, /cron: '0 0 \* \* \*'/);
  assert.match(workflow, /actions\/upload-artifact@[0-9a-f]{40}/);
  assert.match(workflow, /retention-days: 1/);
  assert.match(workflow, /include-hidden-files: true/);
  assert.match(workflow, /if-no-files-found: error/);
  assert.match(workflow, /continue-on-error: true[\s\S]+Assert Lighthouse budgets/);
  assert.match(workflow, /Enforce Lighthouse result/);
  assert.match(workflow, /Publish Lighthouse report on PR[\s\S]+shell: bash[\s\S]+if ! comment_id=[\s\S]+::warning::Could not look up/);
  assert.match(workflow, /if ! gh api --method "\$method"[\s\S]+::warning::Could not publish[\s\S]+Enforce Lighthouse result/);
  assert.match(workflow, /if: needs\.plan\.outputs\.run == 'true'/);
  assert.match(workflow, /fail-fast: false\s+max-parallel: 4\s+matrix: \$\{\{ fromJSON\(needs\.plan\.outputs\.matrix\) \}\}/);
  assert.match(workflow, /name: Lighthouse quality\s+needs: \[plan, measure\]\s+if: always\(\) && !cancelled\(\)/);
  assert.match(workflow, /name: Record trusted main audit coverage\s+if: .*success\(\).*github\.ref_protected/);
});

const allEditorialPages = [
  "index.html", "en/index.html", "es/index.html",
].map((file) => ({ file, url: "http://127.0.0.1:8080/" + file }));

test("catalog source and actual changed language select editorial consumers", () => {
  for (const [source, language, expected] of [
    ["newsletter", "pt-BR", ["index.html"]],
    ["devto", "en", ["en/index.html"]],
    ["hashnode", "es-419", ["es/index.html"]],
  ]) {
    const file = "assets/data/" + source + "-articles.json";
    const before = new Map([[file, JSON.stringify([{ url: "old", language }])]]);
    const after = new Map([[file, JSON.stringify([{ url: "old", language }, { url: "new", language }])]]);
    const result = selectAffectedPages({ changes: [{ status: "M", paths: [file] }],
      pages: allEditorialPages, baseReader: reader(before), headReader: reader(after) });
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.pages.map((page) => page.file), expected);
  }
  const file = "assets/data/devto-articles.json";
  const before = new Map([[file, JSON.stringify([{ url: "old", language: "es-419" }])]]);
  const after = new Map([[file, JSON.stringify([{ url: "old", language: "pt-BR" }])]]);
  const result = selectAffectedPages({ changes: [{ status: "M", paths: [file] }],
    pages: allEditorialPages, baseReader: reader(before), headReader: reader(after) });
  assert.deepEqual(result.pages, allEditorialPages);
});

test("sitemap metadata only does not expand the selected pages; inventory changes force full", () => {
  const xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://rodrioliveira.com/</loc><lastmod>2026-12-01</lastmod></url></urlset>\n';
  const before = new Map([...head, ["sitemap.xml", xml]]);
  const after = new Map([...head, ["sitemap.xml", xml.replace("12-01", "12-02")]]);
  const choose = (changes) => selectAffectedPages({ changes, pages, baseReader: reader(before), headReader: reader(after) });
  assert.equal(choose([{ status: "M", paths: ["sitemap.xml"] }]).mode, "none");
  assert.deepEqual(choose([{ status: "M", paths: ["sitemap.xml"] }, { status: "M", paths: ["en/index.html"] }]).pages, [pages[1]]);
  after.set("sitemap.xml", xml.replace("rodrioliveira.com/", "rodrioliveira.com/en/"));
  assert.equal(choose([{ status: "M", paths: ["sitemap.xml"] }]).mode, "full");
});

test("only verified generated worker revisions avoid widening impact", () => {
  const changes = [{ status: "M", paths: ["sw.js"] }, { status: "M", paths: ["en/index.html"] }];
  for (const verified of [true, false]) {
    const result = selectAffectedPages({ changes, pages, headReader: reader(head),
      baseReader: reader(head), verifyWorker: () => verified });
    assert.equal(result.mode, verified ? "incremental" : "full");
    assert.deepEqual(result.pages, verified ? [pages[1]] : pages);
  }
});

test("unknown and global runtime inputs force full", () => {
  for (const file of ["offline.html", "site.webmanifest", "robots.txt", ".well-known/ard.json", "unknown.txt", ".github/scripts/lighthouse-impact.cjs"]) {
    assert.equal(select([{ status: "M", paths: [file] }]).mode, "full", file);
  }
});

test("real Git comparison binds post-merge audit to exact checkout and verified base", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-main-"));
  const git = (...args) => execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
  try {
    git("init", "-b", "main"); git("config", "user.name", "Test"); git("config", "user.email", "test@example.invalid");
    git("config", "commit.gpgsign", "false");
    fs.writeFileSync(path.join(root, "index.html"), "home");
    fs.mkdirSync(path.join(root, "en")); fs.writeFileSync(path.join(root, "en/index.html"), "before");
    git("add", "."); git("commit", "-m", "base"); const base = git("rev-parse", "HEAD");
    fs.writeFileSync(path.join(root, "en/index.html"), "after");
    git("add", "."); git("commit", "-m", "editorial"); const head = git("rev-parse", "HEAD");
    const input = { eventName: "workflow_dispatch", mode: "incremental", root, base, head,
      verifiedBase: base, eventSha: head, ref: "refs/heads/main" };
    const result = planForEvent(input);
    assert.equal(result.mode, "incremental"); assert.equal(result.runs, 2);
    assert.deepEqual(result.pages.map((page) => page.file), ["en/index.html"]);
    assert.equal(result.baseSha, base); assert.equal(result.headSha, head);
    assert.equal(planForEvent({ ...input, verifiedBase: "" }).runs, 3);
    assert.equal(planForEvent({ ...input, base: head, verifiedBase: head }).mode, "full");
    assert.equal(planForEvent({ ...input, base: "f".repeat(40), verifiedBase: "f".repeat(40) }).mode, "full");
    assert.throws(() => planForEvent({ ...input, eventSha: base }), /exact dispatched main SHA/);
    assert.throws(() => planForEvent({ ...input, ref: "refs/heads/feature" }), /exact dispatched main SHA/);
    fs.writeFileSync(path.join(root, "en/index.html"), "dirty");
    assert.throws(() => planForEvent(input), /checkout is not clean/);
    assert.throws(() => planForEvent({ ...input, verifiedBase: "" }), /checkout is not clean/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});

test("workflow binds dispatch and keeps independent main audits out of PR cancellation group", () => {
  const workflow = fs.readFileSync(new URL("../workflows/lighthouse.yml", import.meta.url), "utf8");
  assert.match(workflow, /options: \[full, incremental\]/);
  assert.match(workflow, /default: full/);
  assert.match(workflow, /base_sha:/);
  assert.match(workflow, /head_sha:/);
  assert.match(workflow, /lighthouse-baseline\.py/);
  assert.match(workflow, /github\.event_name == 'pull_request' && github\.ref \|\| github\.run_id/);
  assert.match(workflow, /cancel-in-progress: \$\{\{ github\.event_name == 'pull_request' \}\}/);
  assert.match(workflow, /lighthouse-plan\.json/);
});

test("dynamic shared asset consumers force full even when a literal consumer is known", () => {
  const dynamic = new Map(head);
  dynamic.set("en/index.html", '<script src="../assets/dynamic.js"></script>');
  dynamic.set("assets/dynamic.js", 'const asset = getPath(); fetch(asset);');
  const result = selectAffectedPages({ changes: [{ status: "M", paths: ["assets/global.css"] }],
    pages, headReader: reader(dynamic), baseReader: reader(dynamic) });
  assert.equal(result.mode, "full");
  assert.match(result.reason, /runtime loader/);
});

test("PR #462 equivalent selects the three diagram consumers and six measurements", () => {
  const snapshots = new Map([["index.html", '<script src="/assets/js/pwa-register.js"></script>']]);
  snapshots.set("assets/js/pwa-register.js", fs.readFileSync(new URL("../../assets/js/pwa-register.js", import.meta.url), "utf8"));
  const files = ["case-studies/portfolio/index.html", "en/case-studies/portfolio/index.html", "es/case-studies/portfolio/index.html"];
  const changed = [];
  for (const [index, lang] of ["pt-BR", "en", "es-419"].entries()) {
    const asset = "assets/case-studies/portfolio/context-" + lang + ".svg";
    const nested = "assets/case-studies/portfolio/detail-" + lang + ".webp";
    snapshots.set(files[index], '<picture><source srcset="/' + asset + ' 1x"><img src="/fallback.webp"></picture>');
    snapshots.set(asset, '<svg><image href="detail-' + lang + '.webp"/></svg>');
    changed.push(files[index], asset, nested);
  }
  const inventory = ["index.html", ...files].map((file) => ({ file, url: toUrl(file) }));
  // Test resource-only changes as well as the combined HTML and diagram diff.
  for (const paths of [changed, changed.filter((file) => !file.endsWith(".html"))]) {
    const result = selectAffectedPages({ changes: paths.map((file) => ({ status: "M", paths: [file] })),
      pages: inventory, headReader: reader(snapshots), baseReader: reader(snapshots) });
    assert.equal(result.mode, "incremental");
    assert.deepEqual(result.pages.map(({ file }) => file), files);
    assert.equal(result.pages.length * result.runs, 6);
  }
});

test("maps CSS imports and document-relative fetches without following navigation links", () => {
  const snapshot = new Map([
    ["index.html", '<a href="/en/">English</a>'],
    ["en/index.html", '<link rel="stylesheet" href="/assets/local.css"><script src="/assets/app.js"></script>'],
    ["assets/local.css", '@import "fonts.css";'],
    ["assets/fonts.css", '@font-face { src: url("site.woff2"); }'],
    ["assets/app.js", 'fetch("data.json"); const current = new URL(location.href);'],
  ]);
  for (const file of ["assets/site.woff2", "en/data.json"]) {
    const result = selectAffectedPages({ changes: [{ status: "M", paths: [file] }],
      pages, headReader: reader(snapshot), baseReader: reader(snapshot) });
    assert.deepEqual(result.pages, [pages[1]]);
  }
});

test("trilingual article publication selects changed pages and unchanged WebMCP consumers", () => {
  const roots = { "pt-BR": "artigos", en: "en/articles", "es-419": "es/articulos" };
  const xml = (files, date) => '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + files.map((file) => '<url><loc>' + toUrl(file).replace("http://127.0.0.1:8080", "https://rodrioliveira.com")
      + '</loc><lastmod>' + date + '</lastmod></url>').join("\n") + '\n</urlset>\n';
  const files = ["index.html", "en/index.html", "es/index.html", ...Object.values(roots).map((route) => route + "/index.html")];
  const added = Object.values(roots).map((route) => route + "/new/index.html");
  const old = new Map(files.map((file) => [file, "old page"]));
  const current = new Map(old);
  const leaves = ["assets/data/authorial-articles.json", "assets/js/webmcp-articles-data.mjs"];
  old.set(leaves[0], "[]\n");
  const rows = Object.entries(roots).map(([language, route]) => ({
    language, status: "published", url: "/" + route + "/new/", tags: ["topic"],
  }));
  const publishedAt = "2026-12-17";
  const labels = ["Título", "Tools & Architecture", "Arquitectura"];
  const enriched = rows.map((row, index) => ({ ...row, publishedAt, tagLabels: [labels[index]] }));
  current.set(leaves[0], JSON.stringify(rows) + "\n");
  for (const snapshot of [old, current]) {
    snapshot.set(leaves[1], "// Generated from published authorial Markdown. Do not edit.\nexport const ARTICLES = Object.freeze("
      + snapshot.get(leaves[0]).trim() + ");\n");
    for (const file of ["index.html", "servicos/index.html"]) {
      snapshot.set(file, '<script type="module" src="/assets/js/webmcp.js"></script>');
    }
    snapshot.set("notificacoes/index.html", "<main>Notifications</main>");
    snapshot.set("assets/js/webmcp.js", 'import { ARTICLES } from "./webmcp-articles-data.mjs";');
  }
  old.set("sitemap.xml", xml(files, "2026-12-16"));
  current.set("sitemap.xml", xml([...files, ...added], "2026-12-17"));
  old.set("llms.txt", "# Portfolio\n\n## Optional\n");
  current.set("llms.txt", "# Portfolio\n\n## Authorial articles\n\n- [Article](https://rodrioliveira.com/en/articles/new/)\n\n## Optional\n");
  old.set("biblioteca-offline/index.html", '<meta name="robots" content="noindex,follow"><ul data-pwa-saved>');
  current.set("biblioteca-offline/index.html", '<meta name="robots" content="noindex,follow"><ul data-pwa-saved data-authorial-copies="{}">');
  const affected = [...files.slice(1), ...added];
  for (const file of affected) current.set(file, '<main>Article or highlight</main>');
  const changed = [...affected, ...leaves, "sitemap.xml", "sw.js", "llms.txt", "biblioteca-offline/index.html",
    "content/articles/en/new.md", ...Object.values(roots).map((route) => route + "/feed.xml")];
  const inventory = [...files, ...added, "servicos/index.html", "notificacoes/index.html"]
    .map((file) => ({ file, url: toUrl(file) }));
  const choose = (paths = changed) => selectAffectedPages({
    changes: paths.map((file) => ({ status: added.includes(file) ? "A" : "M", paths: [file] })),
    pages: inventory, headReader: reader(current), baseReader: reader(old), verifyWorker: () => true,
  });
  assert.equal(choose().mode, "incremental");
  assert.deepEqual(choose().pages.map(({ file }) => file), ["index.html", ...affected, "servicos/index.html"]);
  assert.deepEqual(choose(leaves).pages.map(({ file }) => file), ["index.html", ...added, "servicos/index.html"]);
  assert.equal(choose(changed.filter((file) => file !== added[0])).mode, "full");
  current.set("notificacoes/index.html", "<script>fetch(resolveDataset())</script>");
  assert.match(choose(leaves).reason, /runtime loader/);
  current.set("notificacoes/index.html", "<main>Notifications</main>");
  const articleModule = current.get(leaves[1]);
  for (const [index, file] of added.entries()) {
    current.set(file, `<meta property="article:published_time" content="${publishedAt}">`
      + `<p class="authorial-tags"><a class="authorial-tag" href="?tag=topic" data-topic="topic">${labels[index].replace("&", "&amp;")}</a></p>`);
  }
  const writeModule = (records) => current.set(leaves[1], articleModule.replace(JSON.stringify(rows), JSON.stringify(records)));
  writeModule(enriched);
  assert.equal(choose().mode, "incremental");
  assert.deepEqual(choose(leaves).pages.map(({ file }) => file), ["index.html", ...added, "servicos/index.html"]);
  for (const mismatch of [{ publishedAt: "2026-12-16" }, { tagLabels: ["Wrong locale"] }, { tagLabels: [] }, { extra: true }]) {
    writeModule([{ ...enriched[0], ...mismatch }, ...enriched.slice(1)]);
    assert.equal(choose().mode, "full");
  }
  writeModule(enriched);
  const revisions = Object.fromEntries(Object.keys(roots).map((language) => [language, "a".repeat(64)]));
  for (const root of Object.values(roots)) {
    current.set(`${root}/index.html`, `<main data-search-revision="${"a".repeat(64)}">Article catalog</main>`);
  }
  const addRevisions = (values) => current.set(leaves[1], current.get(leaves[1])
    + "export const ARTICLE_SEARCH_REVISIONS = Object.freeze(" + JSON.stringify(values) + ");\n");
  addRevisions(revisions);
  assert.equal(choose().mode, "incremental");
  writeModule(enriched);
  addRevisions({ ...revisions, en: "b".repeat(64) });
  assert.equal(choose().mode, "full");
  writeModule(enriched);
  addRevisions(revisions);
  current.set(leaves[1], current.get(leaves[1]) + "runExtraCode();");
  assert.equal(choose().mode, "full");
});

const auditEnv = {
  GITHUB_SHA: "b".repeat(40), GITHUB_EVENT_NAME: "schedule", GITHUB_RUN_ID: "42", GITHUB_RUN_ATTEMPT: "2",
};
const inventoryOf = (count) => Array.from({ length: count }, (_, index) => {
  const file = "artigos/article-" + index + "/index.html";
  return { file, url: toUrl(file) };
});

test("daily and PR full plans shard complete, unique inventories without splitting a URL's runs", () => {
  for (const [event, runs, sizes] of [["schedule", 3, [8, 8, 8, 8, 8, 5]], ["pull_request", 2, [12, 12, 12, 9]]]) {
    const inventory = inventoryOf(45);
    const env = { ...auditEnv, GITHUB_EVENT_NAME: event };
    const plan = planEvidence({ mode: "full", reason: "Full", runs, pages: inventory }, env);
    assert.deepEqual(plan.batches.map(({ urls }) => urls.length), sizes);
    assert.deepEqual(plan.batches.flatMap(({ urls }) => urls), inventory.map(({ url }) => url));
    validatePlan(plan, env, inventory);
    assert.throws(() => validatePlan(plan, env, inventoryOf(46)), /checkout inventory/);
    assert.throws(() => validatePlan({ ...plan, batches: plan.batches.slice(1) }, env, inventory), /checkout inventory/);
    assert.throws(() => validatePlan(plan, { ...env, GITHUB_RUN_ATTEMPT: "3" }, inventory), /identity/);
  }
  assert.deepEqual(partitionPages([], 0), []);
  assert.throws(() => partitionPages([pages[0], pages[0]], 2), /inventory/);
  assert.equal(partitionPages(inventoryOf(1000), 3).length, 125);
});

test("consolidation verifies all URL counts, asserts and exact attempt evidence", (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-batches-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const plan = planEvidence({ mode: "full", reason: "Daily coverage", runs: 3, pages: inventoryOf(10) }, auditEnv);
  const receipts = [];
  for (const { batch, urls } of plan.batches) {
    const directory = path.join(root, "lighthouse-schedule-42-2-batch-" + batch);
    fs.mkdirSync(directory);
    const { head, event, run_id, run_attempt, runs } = plan;
    const receipt = { head, event, run_id, run_attempt, runs, batch, urls, collect: "success", assert: "success" };
    const receiptFile = path.join(directory, "batch.json");
    fs.writeFileSync(receiptFile, JSON.stringify(receipt));
    receipts.push({ directory, receipt, receiptFile });
    for (const [index, url] of urls.entries()) {
      for (let run = 0; run < runs; run++) {
        const report = { requestedUrl: url, finalDisplayedUrl: url,
          fetchTime: new Date(run).toISOString(), categories: { seo: { score: 1 } } };
        fs.writeFileSync(path.join(directory, "lhr-" + (index * runs + run) + ".json"), JSON.stringify(report));
      }
    }
  }
  const check = () => readBatchResults(plan, root, auditEnv, ["seo"]);
  assert.deepEqual(check().failures, []);
  assert.equal([...check().reports.values()].flat().length, 30);
  const { directory, receipt, receiptFile } = receipts[1];
  const first = path.join(directory, "lhr-0.json");
  const duplicate = path.join(directory, "lhr-9.json");
  const validReport = fs.readFileSync(first, "utf8");
  for (const invalid of [[null], ["seo-audit"], { id: "seo-audit", weight: 1 }, [{ id: "seo-audit", weight: null }]]) {
    const report = JSON.parse(validReport);
    report.categories.seo.auditRefs = invalid;
    fs.writeFileSync(first, JSON.stringify(report));
    const checked = check();
    assert.match(checked.failures.join(" "), /invalid, unexpected or duplicate Lighthouse report/);
    assert.equal(checked.reports.get(report.requestedUrl).length, 2);
  }
  fs.writeFileSync(first, validReport);
  fs.copyFileSync(first, duplicate);
  assert.match(check().failures.join(" "), /duplicate/);
  fs.unlinkSync(duplicate);
  fs.unlinkSync(first);
  assert.match(check().failures.join(" "), /incorrect number/);
  fs.writeFileSync(receiptFile, JSON.stringify({ ...receipt, assert: "failure" }));
  assert.match(check().failures.join(" "), /failed assertions/);
  fs.writeFileSync(receiptFile, JSON.stringify({ ...receipt, run_attempt: "1" }));
  assert.match(check().failures.join(" "), /invalid attempt/);
  fs.unlinkSync(receiptFile);
  assert.match(check().failures.join(" "), /missing/);
  const single = planEvidence({ mode: "full", reason: "Daily coverage", runs: 3, pages: inventoryOf(8) }, auditEnv);
  assert.deepEqual(readBatchResults(single, receipts[0].directory, auditEnv, ["seo"]).failures, []);
});

test("no-impact report succeeds without any Lighthouse artifact", (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-no-impact-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const directory = path.join(root, "lighthouse-plan");
  fs.mkdirSync(directory);
  const env = { ...process.env, ...auditEnv, GITHUB_EVENT_NAME: "pull_request", RUNNER_TEMP: root,
    GITHUB_STEP_SUMMARY: path.join(root, "summary.md"), PLAN_RESULT: "success", MEASURE_RESULT: "skipped",
    GITHUB_SERVER_URL: "https://github.com", GITHUB_REPOSITORY: "example/site" };
  const plan = planEvidence({ mode: "none", reason: "Only classified internal files changed", runs: 0, pages: [] }, env);
  fs.writeFileSync(path.join(directory, "lighthouse-plan.json"), JSON.stringify(plan));
  const script = fileURLToPath(new URL("./summarize-lighthouse.mjs", import.meta.url));
  const result = spawnSync(process.execPath, [script], { env, encoding: "utf8" });
  assert.equal(result.status, 0, result.stderr);
  const comment = fs.readFileSync(path.join(root, "lighthouse-pr-comment.md"), "utf8");
  assert.match(comment, /^<!-- lighthouse-ci-report -->/);
  assert.match(comment, /Mode:\*\* none/);
  assert.match(comment, /Only classified internal files changed/);
  assert.match(comment, /Selected pages:\*\* 0/);
  assert.match(comment, /0 verified \/ 0 planned/);
  assert.match(comment, /PASS — no audit required/);
});
