const fs = require("node:fs");
const path = require("node:path");

const ORIGIN = "http://127.0.0.1:8080";

function toUrl(file) {
  const normalized = file.split(path.sep).join("/");
  const route = normalized === "index.html"
    ? "/"
    : `/${normalized.replace(/index\.html$/, "")}`;
  return `${ORIGIN}${route}`;
}

function discoverLighthousePages(root = process.cwd()) {
  const fixed = [
    "index.html",
    "en/index.html",
    "es/index.html",
    "curriculo/index.html",
    "en/resume/index.html",
    "es/curriculo/index.html",
    "servicos/index.html",
    "en/services/index.html",
    "es/servicios/index.html",
    "artigos/index.html",
    "en/articles/index.html",
    "es/articulos/index.html",
    "livros/engenharia-dotnet/index.html",
    "en/books/engenharia-dotnet/index.html",
    "es/libros/engenharia-dotnet/index.html",
    "notificacoes/index.html",
    "privacidade-web-push/index.html",
  ];
  const pages = fixed.filter((file) => fs.existsSync(path.join(root, file)));

  for (const languageRoot of ["case-studies", "en/case-studies", "es/case-studies", "artigos", "en/articles", "es/articulos"]) {
    const absoluteRoot = path.join(root, languageRoot);
    if (!fs.existsSync(absoluteRoot)) continue;
    for (const entry of fs.readdirSync(absoluteRoot, { withFileTypes: true })) {
      const file = path.posix.join(languageRoot, entry.name, "index.html");
      if (entry.isDirectory() && fs.existsSync(path.join(root, file))) pages.push(file);
    }
  }

  const authorialIndices = new Set(["artigos/index.html", "en/articles/index.html", "es/articulos/index.html"]);
  const feedPages = new Set([...authorialIndices].map((file) => file.replace(/index\.html$/, "rss/index.html")));
  return [...new Set(pages)].filter((file) => {
    // RSS utilities are noindex and covered by the dedicated accessibility inventory.
    if (feedPages.has(file)) return false;
    if (!authorialIndices.has(file)) return true;
    // An empty index intentionally carries noindex. Lighthouse penalizes that
    // directive as uncrawlable; the editorial SEO gate checks it explicitly.
    return !fs.readFileSync(path.join(root, file), "utf8")
      .includes('<meta name="robots" content="noindex,follow">');
  }).sort().map((file) => ({ file, url: toUrl(file) }));
}

module.exports = { ORIGIN, discoverLighthousePages, toUrl };
