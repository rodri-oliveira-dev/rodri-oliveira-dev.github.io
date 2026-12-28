const { urls } = require("../../.pa11yci.cjs");

const groups = [
  { home: "/", studies: "/case-studies/", articles: "/artigos/", service: "/servicos/", resume: "/curriculo/", offline: "/biblioteca-offline/" },
  { home: "/en/", studies: "/en/case-studies/", articles: "/en/articles/", service: "/en/services/", resume: "/en/resume/", offline: "/en/offline-library/" },
  { home: "/es/", studies: "/es/case-studies/", articles: "/es/articulos/", service: "/es/servicios/", resume: "/es/curriculo/", offline: "/es/biblioteca-offline/" },
];
const pathname = (url) => new URL(url).pathname;
const bookRoutes = ["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"];

function selectedUrls(raw = process.env.ACCESSIBILITY_URLS) {
  if (!raw) return urls;
  const selected = JSON.parse(raw);
  if (!Array.isArray(selected) || !selected.length || new Set(selected).size !== selected.length
      || selected.some((url) => !urls.includes(url))) {
    throw new Error("Invalid incremental accessibility URLs");
  }
  return selected;
}

function responsiveScope(selected) {
  const routes = new Set(selected.map(pathname));
  const available = urls.map(pathname);
  const layout = groups.flatMap(({ home, studies }) => [home, ...available.filter((route) => route.startsWith(studies)).sort()])
    .concat(groups.map(({ service }) => service), groups.map(({ resume }) => resume),
      "/notificacoes/", groups.map(({ offline }) => offline), bookRoutes);
  return {
    layout: layout.filter((route) => routes.has(route)),
    homes: groups.map(({ home }) => home).filter((route) => routes.has(route)),
    services: groups.map(({ service }) => service).filter((route) => routes.has(route)),
    navigation: groups.filter(({ home, articles, service, resume, offline }) =>
      [home, articles, service, resume, offline].some((route) => routes.has(route))).map(({ home }) => home),
    privacy: routes.has("/privacidade-web-push/"),
    notifications: routes.has("/notificacoes/"),
  };
}

function authorialScope(selected) {
  return selected.map(pathname).some((route) =>
    groups.some(({ home, articles }) => route === home || route.startsWith(articles)));
}

function auditPages(inventory = urls) {
  return inventory.map((url) => {
    const route = pathname(url);
    const document = route.endsWith("/") ? route.slice(1) + "index.html" : route.slice(1);
    const file = route.endsWith("/__test_not_found__/") ? "404.html" : document;
    return { file, url, document };
  });
}

module.exports = { auditPages, authorialScope, responsiveScope, selectedUrls };
