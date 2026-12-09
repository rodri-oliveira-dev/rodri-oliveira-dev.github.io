// Explicit impact contracts for generated editorial inputs.
const { spawnSync } = require("node:child_process");
const LANGUAGE_PAGES = {
  "pt-BR": ["index.html", "publicacoes/index.html"],
  en: ["en/index.html", "en/publications/index.html"],
  "es-419": ["es/index.html", "es/publicaciones/index.html"],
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
    || (/^docs\/.+\.(?:md|json)$/.test(file) && !PUBLIC_DOCS.has(file))
    || /^\.github\/skills\/portfolio-[^/]+\/SKILL\.md$/.test(file)
    || file === ".github/AUTOMATION.md";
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

function sitemapMetadataOnly(before, after) {
  // Generated canonical format: only a valid YYYY-MM-DD lastmod may differ.
  // All other bytes (including URL inventory and hreflang) must be identical.
  if (typeof before !== "string" || typeof after !== "string") return false;
  const strip = (source) => {
    if (!source.startsWith('<?xml version="1.0" encoding="UTF-8"?>\n<urlset ')
        || !source.trimEnd().endsWith("</urlset>") || /<!DOCTYPE|<!ENTITY/i.test(source)) return null;
    const entries = [...source.matchAll(/<url>[\s\S]*?<\/url>/g)];
    if (!entries.length || entries.some(([entry]) =>
      (entry.match(/<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>/g) ?? []).length !== 1
      || (entry.match(/<loc>https:\/\/rodrioliveira\.com\/[^<]*<\/loc>/g) ?? []).length !== 1)) return null;
    return source.replace(/<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>/g, "<lastmod>DATE</lastmod>");
  };
  const left = strip(before), right = strip(after);
  return left !== null && left === right;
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
  return spawnSync("python3", ["-c", code, base], { cwd: root }).status === 0;
}

module.exports = { CATALOGS, catalogPages, sitemapMetadataOnly, generatedWorkerOnly, internal };
