import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { parseNameStatus, planForEvent, selectAffectedPages } = require("./select-lighthouse-pages.cjs");
const { discoverLighthousePages } = require("./lighthouse-pages.cjs");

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

test("documentation-only changes pass without measurements", () => {
  const result = select([{ status: "M", paths: ["README.md"] }]);
  assert.equal(result.mode, "none");
  assert.equal(result.runs, 0);
});

test("an unmapped published resource falls back to a full audit", () => {
  const result = select([{ status: "A", paths: ["assets/new-runtime-input"] }]);
  assert.equal(result.mode, "full");
  assert.deepEqual(result.pages, pages);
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
  assert.match(workflow, /if-no-files-found: ignore/);
  assert.match(workflow, /continue-on-error: true[\s\S]+Assert Lighthouse budgets/);
  assert.match(workflow, /Enforce Lighthouse result/);
});

const allEditorialPages = [
  "index.html", "publicacoes/index.html", "en/index.html", "en/publications/index.html",
  "es/index.html", "es/publicaciones/index.html",
].map((file) => ({ file, url: "http://127.0.0.1:8080/" + file }));

test("catalog source and actual changed language select editorial consumers", () => {
  for (const [source, language, expected] of [
    ["newsletter", "pt-BR", ["index.html", "publicacoes/index.html"]],
    ["devto", "en", ["en/index.html", "en/publications/index.html"]],
    ["hashnode", "es-419", ["es/index.html", "es/publicaciones/index.html"]],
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

test("real Git comparison binds post-merge audit to exact checkout and verified base", async () => {
  const { execFileSync } = await import("node:child_process");
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "lighthouse-main-"));
  const git = (...args) => execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
  try {
    git("init", "-b", "main"); git("config", "user.name", "Test"); git("config", "user.email", "test@example.invalid");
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
  assert.match(result.reason, /Dynamic resource consumers/);
});
