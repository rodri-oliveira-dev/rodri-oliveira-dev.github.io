// Explicit impact contracts for generated editorial inputs.
const { spawnSync } = require("node:child_process");
const { isDeepStrictEqual } = require("node:util");
const ORIGIN = "https://rodrioliveira.com";
const ARTICLE_ROOTS = { "pt-BR": "artigos", en: "en/articles", "es-419": "es/articulos" };
const AUTHORIAL_CATALOG = "assets/data/authorial-articles.json";
const AUTHORIAL_MODULE = "assets/js/webmcp-articles-data.mjs";
const OFFLINE_LIBRARIES = new Set([
  "biblioteca-offline/index.html", "en/offline-library/index.html", "es/biblioteca-offline/index.html",
]);
const LANGUAGE_PAGES = {
  "pt-BR": ["index.html"],
  en: ["en/index.html"],
  "es-419": ["es/index.html"],
};
const CATALOGS = {
  "assets/data/newsletter-articles.json": "pt-BR",
  "assets/data/devto-articles.json": "en",
  "assets/data/hashnode-articles.json": "es-419",
};
const PUBLIC_DOCS = new Set([
  "docs/accessibility-audit.md", "docs/pwa.md", "docs/webmcp-services-contract.md",
  "docs/webmcp.en.md", "docs/webmcp.es-419.md", "docs/webmcp.pt-BR.md",
  "docs/contracts/webmcp-services.v1.json",
]);

function internal(file) {
  return /^(?:README(?:\.en|\.es)?\.md|AGENTS\.md|ACCESSIBILITY\.md|LICENSE)$/.test(file)
    || (file.startsWith("docs/") && !PUBLIC_DOCS.has(file))
    || /^content\/articles\/(?:pt-BR|en|es-419)\/(?:[^/]+\.md|\.gitkeep)$/.test(file)
    || /^\.agents\/skills\/portfolio-[^/]+\/SKILL\.md$/.test(file)
    || /^\.github\/scripts\/test[_-][^/]+\.(?:py|[cm]?js|ps1)$/.test(file)
    || [".github/AUTOMATION.md", ".github/scripts/check-information-disclosure.py",
      ".cspell/site-terms.txt"].includes(file);
}

function catalogPages(file, before, after) {
  if (!Object.hasOwn(CATALOGS, file)) return null;
  function rows(text) {
    const list = JSON.parse(text);
    if (!Array.isArray(list)) throw Error("invalid catalog");
    const result = new Map();
    for (const row of list) {
      if (!row || typeof row.url !== "string" || !row.url || result.has(row.url)
          || typeof row.language !== "string" || !Object.hasOwn({ ...LANGUAGE_PAGES, und: [] }, row.language)) throw Error("invalid catalog row");
      result.set(row.url, row);
    }
    return result;
  }
  if (before === null || after === null) throw Error("catalog snapshot missing");
  const old = rows(before), current = rows(after);
  // Always cover the source's homepage and library; a cross-language change
  // additionally affects its actual language library in both snapshots.
  const affected = new Set(LANGUAGE_PAGES[CATALOGS[file]]);
  for (const key of new Set([...old.keys(), ...current.keys()])) {
    if (JSON.stringify(old.get(key)) === JSON.stringify(current.get(key))) continue;
    for (const item of [old.get(key), current.get(key)]) {
      for (const page of LANGUAGE_PAGES[item?.language] ?? []) affected.add(page);
    }
  }
  return affected;
}

function articlePage(file) {
  return Object.values(ARTICLE_ROOTS).some((root) =>
    file === `${root}/index.html`
      || (file.startsWith(`${root}/`) && /^[a-z0-9-]+\/index\.html$/.test(file.slice(root.length + 1))));
}

function routeFile(route) {
  if (!/^\/(?:[\w-]+\/)*$/.test(route)) throw Error("invalid canonical route");
  return `${route.slice(1)}index.html`;
}

function sitemapSnapshot(text) {
  const match = text?.match(/^(<\?xml version="1\.0" encoding="UTF-8"\?>\s*<urlset\s+[^<>]+>)([\s\S]+)<\/urlset>\s*$/);
  if (!match) throw Error("invalid sitemap");
  const entries = new Map();
  const remainder = match[2].replace(/<url>\s*<loc>([^<>]+)<\/loc>([\s\S]*?)<\/url>/g, (_, url, body) => {
    if (!url.startsWith(ORIGIN + "/")) throw Error("noncanonical sitemap URL");
    const file = routeFile(url.slice(ORIGIN.length));
    const fields = body.trim().match(/^(.*?)<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>$/s);
    const alternate = /<xhtml:link rel="alternate" hreflang="(?:pt-BR|en|es|x-default)" href="https:\/\/rodrioliveira\.com\/(?:[\w-]+\/)*"\/>/g;
    if (entries.has(file) || !fields || fields[1].replace(alternate, "").trim()) {
      throw Error("invalid sitemap entry");
    }
    entries.set(file, (fields[1].match(alternate) ?? []).join("\n"));
    return "";
  });
  if (remainder.trim() || !entries.size) throw Error("invalid sitemap entries");
  return { header: match[1], entries };
}

function sitemapImpact(before, after, changed, inventory) {
  const left = sitemapSnapshot(before);
  const right = sitemapSnapshot(after);
  if (left.header !== right.header) throw Error("sitemap structure changed");
  const affected = new Set();
  for (const file of new Set([...left.entries.keys(), ...right.entries.keys()])) {
    if (left.entries.get(file) === right.entries.get(file)) continue;
    if (!articlePage(file) || !changed.has(file) || inventory.has(file) !== right.entries.has(file)) {
      throw Error("unexplained sitemap inventory or hreflang change");
    }
    if (inventory.has(file)) affected.add(file);
  }
  return affected;
}

const ARTICLE_MODULE_PREFIX = "// Generated from published authorial Markdown. Do not edit.\n"
  + "export const ARTICLES = Object.freeze(";
const SEARCH_REVISION_PREFIX = "export const ARTICLE_SEARCH_REVISIONS = Object.freeze(";

function checkSearchRevisions(tail, list, read) {
  if (!tail.startsWith(SEARCH_REVISION_PREFIX) || !tail.endsWith(");")) throw Error("invalid search revisions");
  const revisions = JSON.parse(tail.slice(SEARCH_REVISION_PREFIX.length, -2));
  if (!revisions || Object.keys(revisions).length !== Object.keys(ARTICLE_ROOTS).length) {
    throw Error("invalid search revision locales");
  }
  for (const [language, root] of Object.entries(ARTICLE_ROOTS)) {
    const html = read(`${root}/index.html`);
    const revision = html?.match(/\bdata-search-revision="([a-f0-9]{64}|)"/)?.[1];
    const expected = list.some((row) => row.language === language) ? revision : "";
    if (!Object.hasOwn(revisions, language) || expected === undefined || revisions[language] !== expected) {
      throw Error("authorial search revision differs from the public catalog");
    }
  }
}

function articleHtmlLabel(value) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;" };
  return value.replace(/[&<>"']/g, (character) => entities[character]);
}

function checkEnrichedArticle(record, row, html) {
  const { publishedAt, tagLabels, ...offlineRecord } = record ?? {};
  const date = html.match(/<meta property="article:published_time" content="(\d{4}-\d{2}-\d{2})">/)?.[1];
  const tags = html.match(/<p class="authorial-tags">([\s\S]*?)<\/p>/)?.[1] ?? "";
  const links = [...tags.matchAll(/<a class="authorial-tag" href="[^"]+" data-topic="([^"]+)">([^<]+)<\/a>/g)];
  if (!isDeepStrictEqual(offlineRecord, row) || !date || publishedAt !== date ||
      !Array.isArray(tagLabels) || tagLabels.length !== links.length ||
      !isDeepStrictEqual(links.map(([, tag]) => tag), row.tags) ||
      !tagLabels.every((label, index) => typeof label === "string" && articleHtmlLabel(label) === links[index][2])) {
    throw Error("authorial module differs from published article metadata");
  }
}

function authorialImpact(readBase, readHead, inventory, changed) {
  const rows = (read) => {
    const catalog = read(AUTHORIAL_CATALOG)?.trim();
    const source = read(AUTHORIAL_MODULE)?.trimEnd();
    if (!catalog || !source?.startsWith(ARTICLE_MODULE_PREFIX) || !source.endsWith(");")) {
      throw Error("invalid authorial module");
    }
    const list = JSON.parse(catalog);
    if (!Array.isArray(list)) throw Error("invalid authorial catalog");
    // Historical snapshots have one export. New snapshots also pin the search index.
    const [body, tail, ...extra] = source.slice(ARTICLE_MODULE_PREFIX.length).split("\n");
    if (!body.endsWith(");") || extra.length) throw Error("invalid authorial module");
    if (tail !== undefined) checkSearchRevisions(tail, list, read);
    const data = body.slice(0, -2);
    const legacy = data === catalog.replaceAll("</", "<\\/");
    const enriched = legacy ? list : JSON.parse(data);
    if (!Array.isArray(enriched) || enriched.length !== list.length) {
      throw Error("authorial module differs from catalog");
    }
    const result = new Map();
    for (const [index, row] of list.entries()) {
      const root = ARTICLE_ROOTS[row?.language];
      const file = routeFile(row?.url);
      const html = read(file);
      if (!Object.hasOwn(ARTICLE_ROOTS, row?.language) || !file.startsWith(`${root}/`)
          || !articlePage(file) || file === `${root}/index.html`
          || row.status !== "published" || result.has(file) || html === null) {
        throw Error("invalid authorial catalog entry");
      }
      if (!legacy) checkEnrichedArticle(enriched[index], row, html);
      result.set(file, row);
    }
    return result;
  };
  const old = rows(readBase), current = rows(readHead);
  const affected = new Set();
  for (const file of new Set([...old.keys(), ...current.keys()])) {
    if (isDeepStrictEqual(old.get(file), current.get(file))) continue;
    if (inventory.has(file)) affected.add(file);
    else if (current.has(file) || !changed.has(file)) throw Error("unmapped authorial catalog entry");
  }
  return affected;
}

function generatedMetadataOnly(file, before, after) {
  if (typeof before !== "string" || typeof after !== "string") return false;
  if (file === "llms.txt") {
    const section = /^## Authorial articles\n\n(?:- \[[^\n]+\]\(https:\/\/rodrioliveira\.com\/(?:artigos|en\/articles|es\/articulos)\/[a-z0-9-]+\/\)\n)+\n/gm;
    return before.replace(section, "") === after.replace(section, "");
  }
  if (!OFFLINE_LIBRARIES.has(file)) return false;
  const strip = (text) => text.includes('<meta name="robots" content="noindex,follow">')
    ? text.replace(/(<ul data-pwa-saved) data-authorial-copies="[^"]*">/g, "$1>") : null;
  const old = strip(before);
  return old !== null && old === strip(after);
}

function generatedWorkerOnly(root, base) {
  if (!/^[0-9a-f]{40}$/.test(base ?? "")) return false;
  // Use the repository's authoritative template and revision verifier,
  // before the workflow mutates any local fixture.
  const code = [
    "import sys, subprocess",
    "from pathlib import Path",
    "sys.path.insert(0, '.github/scripts')",
    "import pwa_revision as p",
    "root = Path.cwd()",
    "old = subprocess.check_output(['git','show',sys.argv[1]+':sw.js'], text=True)",
    "new = subprocess.check_output(['git','show','HEAD:sw.js'], text=True)",
    "if new != (root/'sw.js').read_text(encoding='utf-8'): raise ValueError('worker checkout mismatch')",
    "if p.worker_template(old) != p.worker_template(new): raise ValueError('worker template changed')",
    "p.verify(root)",
  ].join("\n");
  const python = process.platform === "win32" ? "python" : "python3";
  return spawnSync(python, ["-B", "-c", code, base], { cwd: root }).status === 0;
}

module.exports = {
  ARTICLE_ROOTS, AUTHORIAL_CATALOG, AUTHORIAL_MODULE, CATALOGS, ORIGIN,
  articlePage, authorialImpact, catalogPages, generatedMetadataOnly, generatedWorkerOnly, internal, sitemapImpact,
};
