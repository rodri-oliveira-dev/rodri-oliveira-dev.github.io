const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { SITE_LANGUAGE_LABELS, resolveSiteLanguage } = require("../../assets/js/site.js");
const { loadSiteDomain } = require("./site-domain.cjs");

const ROOT = path.resolve(__dirname, "../..");
const SITE_URL = loadSiteDomain().canonicalOrigin;
const variants = [
  {
    key: "pt-BR",
    root: "",
    htmlLang: "pt-BR",
    hreflang: "pt-BR",
    label: "Idioma",
    notificationLabel: "Notificações",
    seoRole: "Arquiteto de Software Sênior",
  },
  {
    key: "en",
    root: "en",
    htmlLang: "en",
    hreflang: "en",
    label: "Language",
    notificationLabel: "Notifications (Brazilian Portuguese)",
    seoRole: "Senior Software Architect",
  },
  {
    key: "es-419",
    root: "es",
    htmlLang: "es-419",
    hreflang: "es",
    label: "Idioma",
    notificationLabel: "Notificaciones (portugués brasileño)",
    seoRole: "Arquitecto de Software Senior",
  },
];

const read = (relative) => fs.readFileSync(path.join(ROOT, relative), "utf8");
const homePath = (variant) => path.join(variant.root, "index.html");
const casePath = (variant, slug) => path.join(variant.root, "case-studies", slug, "index.html");
const pageUrl = (variant, slug = "") => {
  const languagePrefix = variant.root ? `/${variant.root}` : "";
  return `${SITE_URL}${languagePrefix}${slug ? `/case-studies/${slug}` : ""}/`;
};
const localHref = (variant, slug = "") => new URL(pageUrl(variant, slug)).pathname;

const extractAttribute = (html, selectorPattern, attribute) => {
  const attributePattern = attribute ? `[^>]*\\b${attribute}="([^"]+)"` : "";
  const match = html.match(new RegExp(`<${selectorPattern}${attributePattern}[^>]*>`, "i"));
  return match?.[1];
};

const meta = (html, attribute, name) => {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = html.match(new RegExp(`<meta[^>]+${attribute}="${escaped}"[^>]+content="([^"]+)"[^>]*>`, "i"));
  return match?.[1];
};

const jsonLd = (html) => [...html.matchAll(/<script type="application\/ld\+json">\s*({[\s\S]*?})\s*<\/script>/g)]
  .map((match) => JSON.parse(match[1]));

const slugsFor = (variant) => {
  const root = path.join(ROOT, variant.root, "case-studies");
  return fs.readdirSync(root, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && entry.name !== "rss" && fs.existsSync(path.join(root, entry.name, "index.html")))
    .map((entry) => entry.name)
    .sort();
};

const validateLocalReferences = (relative, html) => {
  const documentDirectory = path.dirname(path.join(ROOT, relative));
  for (const match of html.matchAll(/\b(?:href|src|data)="([^"]+)"/g)) {
    const value = match[1];
    if (/^(?:https?:|mailto:|#|data:)/.test(value)) continue;
    const clean = value.split(/[?#]/, 1)[0];
    if (!clean) continue;
    let target = clean.startsWith("/")
      ? path.join(ROOT, clean.slice(1))
      : path.resolve(documentDirectory, clean);
    if (clean.endsWith("/")) target = path.join(target, "index.html");
    assert.ok(fs.existsSync(target), `${relative} references missing local resource ${value}`);
  }
};

const validatePage = (variant, relative, slug = "") => {
  assert.ok(fs.existsSync(path.join(ROOT, relative)), `Missing ${relative}`);
  const html = read(relative);
  const expectedUrl = pageUrl(variant, slug);
  assert.equal(extractAttribute(html, "html", "lang"), variant.htmlLang, `${relative} lang`);
  assert.equal(
    extractAttribute(html, 'link[^>]+rel="canonical"', "href"),
    expectedUrl,
    `${relative} canonical`,
  );

  const alternates = Object.fromEntries([...html.matchAll(/<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">/g)]
    .map((match) => [match[1], match[2]]));
  const expectedAlternates = Object.fromEntries(variants.map((candidate) => [candidate.hreflang, pageUrl(candidate, slug)]));
  expectedAlternates["x-default"] = pageUrl(variants[0], slug);
  assert.deepEqual(alternates, expectedAlternates, `${relative} reciprocal hreflang`);
  for (const link of html.matchAll(/<link\b[^>]+hreflang="es-419"[^>]*>/g)) {
    assert.match(link[0], /type="application\/rss\+xml"/, `${relative} page SEO uses hreflang=es`);
    assert.equal(extractAttribute(link[0], "link", "href"), `${SITE_URL}/es/articulos/feed.xml`,
      `${relative} RSS discovery identifies the Latin American Spanish feed`);
  }

  assert.match(html, /<title>[^<]+<\/title>/i, `${relative} title`);
  assert.ok(meta(html, "name", "description"), `${relative} description`);
  for (const property of ["og:title", "og:description", "og:url", "og:image"]) {
    assert.ok(meta(html, "property", property), `${relative} ${property}`);
  }
  assert.equal(meta(html, "property", "og:url"), expectedUrl, `${relative} og:url`);
  for (const name of ["twitter:card", "twitter:title", "twitter:description"]) {
    assert.ok(meta(html, "name", name), `${relative} ${name}`);
  }
  const twitterImage = meta(html, "name", "twitter:image");
  if (slug) assert.equal(twitterImage, undefined, `${relative} uses Open Graph image fallback`);
  else assert.ok(twitterImage, `${relative} twitter:image`);
  const socialImage = twitterImage || meta(html, "property", "og:image");
  assert.equal(socialImage, meta(html, "property", "og:image"), `${relative} shared social image`);
  assert.ok(fs.existsSync(path.join(ROOT, new URL(socialImage).pathname.slice(1))),
    `${relative} social image exists in the Pages artifact`);

  const switcher = html.match(/<div class="language-switcher"[^>]*aria-label="([^"]+)"[^>]*>([\s\S]*?)<\/div>/);
  assert.ok(switcher, `${relative} language switcher`);
  assert.equal(switcher[1], variant.label, `${relative} localized language label`);
  assert.deepEqual([...switcher[2].matchAll(/<a\b[^>]*\blang="([^"]+)"/g)].map((link) => link[1]),
    JSON.parse(read(".github/site-language-order.json")), `${relative} fixed language order`);
  for (const candidate of variants) {
    assert.ok(switcher[2].includes(`href="${localHref(candidate, slug)}"`), `${relative} link to ${candidate.key}`);
  }
  const currentLinks = [...switcher[2].matchAll(/<a[^>]*aria-current="page"[^>]*>/g)];
  assert.equal(currentLinks.length, 1, `${relative} active language count`);
  assert.ok(currentLinks[0][0].includes(`href="${localHref(variant, slug)}"`), `${relative} active language`);

  const payloads = jsonLd(html);
  assert.ok(payloads.length > 0, `${relative} valid JSON-LD`);
  if (slug) {
    const article = payloads.find((payload) => {
      const types = Array.isArray(payload["@type"]) ? payload["@type"] : [payload["@type"]];
      return types.includes("Article") && types.includes("TechArticle");
    });
    assert.ok(article, `${relative} TechArticle JSON-LD`);
    assert.equal(article.url, expectedUrl, `${relative} JSON-LD URL`);
    assert.equal(article.inLanguage, variant.htmlLang, `${relative} JSON-LD language`);
    for (const field of ["headline", "author", "datePublished", "dateModified", "image"]) {
      assert.ok(article[field], `${relative} JSON-LD ${field}`);
    }
  } else {
    assert.ok(html.match(/<title>([^<]+)<\/title>/i)?.[1].includes(variant.seoRole), `${relative} senior title`);
    assert.ok(meta(html, "property", "og:title").includes(variant.seoRole), `${relative} senior og:title`);
    assert.ok(meta(html, "name", "twitter:title").includes(variant.seoRole), `${relative} senior twitter:title`);
    const graph = payloads[0]["@graph"];
    assert.ok(Array.isArray(graph), `${relative} JSON-LD graph`);
    for (const type of ["WebSite", "ProfilePage", "Person"]) {
      assert.ok(graph.some((node) => node["@type"] === type), `${relative} JSON-LD ${type}`);
    }
    const profile = graph.find((node) => node["@type"] === "ProfilePage");
    const person = graph.find((node) => node["@type"] === "Person");
    assert.equal(profile.url, expectedUrl, `${relative} JSON-LD profile URL`);
    assert.equal(profile.inLanguage, variant.htmlLang, `${relative} JSON-LD profile language`);
    assert.equal(person.jobTitle, "Senior Software Architect", `${relative} official JSON-LD job title`);
  }

  assert.ok(!/href="javascript:/i.test(html), `${relative} unsafe javascript URL`);
  for (const anchor of html.matchAll(/<a[^>]+target="_blank"[^>]*>/g)) {
    assert.match(anchor[0], /rel="[^"]*noreferrer[^"]*"/, `${relative} external link rel`);
  }
  validateLocalReferences(relative, html);
};

assert.equal(resolveSiteLanguage("pt-BR"), "pt-BR");
assert.equal(resolveSiteLanguage("en"), "en");
assert.equal(resolveSiteLanguage("es-419"), "es-419");
assert.equal(resolveSiteLanguage("es-MX"), "es-419");
assert.equal(resolveSiteLanguage(""), "pt-BR");
assert.deepEqual(SITE_LANGUAGE_LABELS["es-419"], {
  openNavigation: "Abrir navegación",
  closeNavigation: "Cerrar navegación",
  primaryNavigation: "Navegación principal",
  pageNavigation: "En esta página",
  sectionLinksFor: "Secciones de {destination}",
  notificationsLabel: "Gestionar notificaciones",
  resumeOffline: "Conéctate a internet para descargar el currículum en PDF.",
  savePdf: "Guardar PDF",
  pdfReady: "El PDF está listo. Selecciona Guardar PDF otra vez para abrir las opciones del dispositivo.",
  pdfFailed: "No se pudo preparar el PDF para guardarlo.",
  installedNavigation: "Navegación de la aplicación",
  home: "Inicio",
  projects: "Proyectos",
  articles: "Artículos",
  resume: "Currículum",
  offline: "Sin conexión",
  more: "Más",
  services: "Servicios",
  contact: "Contacto",
  installHelp: "Ayuda de instalación",
});
for (const language of variants.map((variant) => variant.key)) {
  for (const label of Object.values(SITE_LANGUAGE_LABELS[language])) {
    assert.ok(label.length > 0, `${language} must have complete navigation labels`);
  }
}

const slugSets = variants.map(slugsFor);
assert.equal(slugSets[0].length, 7, "Exactly seven PT-BR case studies are expected");
for (const [index, slugs] of slugSets.entries()) {
  assert.deepEqual(slugs, slugSets[0], `${variants[index].key} case-study coverage`);
}

for (const variant of variants) {
  validatePage(variant, homePath(variant));
  for (const slug of slugSets[0]) validatePage(variant, casePath(variant, slug), slug);
  const home = read(homePath(variant));
  const featuredSlugs = [...home.matchAll(/href="\/(?:en\/|es\/)?case-studies\/([a-z0-9-]+)\/"/g)]
    .map((match) => match[1]);
  assert.equal(featuredSlugs.length, 7, `${variant.key} features seven project cards`);
  assert.deepEqual([...featuredSlugs].sort(), [...slugSets[0]].sort(), `${variant.key} features each published case study once`);
  assert.ok(featuredSlugs.includes("engenharia-dotnet"), `${variant.key} features Engenharia .NET`);
  assert.ok(featuredSlugs.includes("portfolio"), `${variant.key} features the portfolio architecture`);
  for (const slug of featuredSlugs) {
    assert.ok(slugSets[0].includes(slug), `${variant.key} links to a published case study: ${slug}`);
    assert.ok(home.includes(`href="${localHref(variant, slug)}"`), `${variant.key} homepage link to ${slug}`);
  }
}

for (const variant of variants) {
  const page = read(path.join(variant.root, "case-studies", "portfolio", "index.html"));
  assert.equal((page.match(/<section class="section (?:case-study-section|architecture-section)" id="section-[1-7]">/g) || []).length, 7,
    `${variant.key} architecture story has seven sections`);
  assert.equal((page.match(/<figure class="case-study-figure"><img src="\/assets\/case-studies\/portfolio\/(?:context|containers)-[^"]+\.svg"/g) || []).length, 2,
    `${variant.key} provides both local C4 diagrams for offline saving`);
  assert.match(page, /href="mailto:\?subject=[^\"]+&amp;body=[^\"]+"/, `${variant.key} share action`);
  assert.ok(!page.split("<main")[1].split("</main>")[0].includes(" — "), `${variant.key} editorial narrative does not use em dashes`);
}
const shell = read("sw.js");
assert.ok(!shell.includes("/assets/case-studies/portfolio/"), "Portfolio diagrams stay outside the app shell");

const serviceRoutes = [
  { route: "/servicos/", label: "Serviços", file: "servicos/index.html" },
  { route: "/en/services/", label: "Services", file: "en/services/index.html" },
  { route: "/es/servicios/", label: "Servicios", file: "es/servicios/index.html" },
];
for (const [index, variant] of variants.entries()) {
  const { route, label, file } = serviceRoutes[index];
  const articleRoute = ["/artigos/", "/en/articles/", "/es/articulos/"][index];
  const articleLabel = ["Artigos", "Articles", "Artículos"][index];
  const home = read(homePath(variant));
  const serviceHtml = read(file);
  const rssLabel = [
    "Acompanhar Café com código via RSS",
    "Follow Café com código via RSS (in Portuguese)",
    "Seguir Café com código por RSS (en portugués)",
  ][index];
  assert.ok(home.includes(`</svg>${rssLabel}</a>`), `${variant.key} identifies the newsletter RSS link`);
  const nav = home.match(/<nav class="nav"[^>]*>([\s\S]*?)<\/nav>/)?.[1] ?? "";
  const freelancer = home.match(/<section class="freelance-projects"[\s\S]*?<\/section>/)?.[0] ?? "";
  assert.ok(nav.includes(`href="${route}">${label}</a>`),
    `${variant.key} services link missing from desktop/mobile source nav`);
  assert.ok(nav.includes(`href="${articleRoute}">${articleLabel}</a>`),
    `${variant.key} authorial link missing from desktop/mobile source nav`);
  assert.equal((nav.match(/<a /g) ?? []).length, 6,
    `${variant.key} expected six navigation links`);
  assert.doesNotMatch(nav, /Publicações|Publications|Publicaciones/);
  const collaboration = home.match(/<section[^>]+id="collaboration"[\s\S]*?<\/section>/)?.[0] ?? "";
  assert.ok(collaboration.includes('href="' + route + '"'));
  assert.doesNotMatch(collaboration, /href="#contact"/);
  assert.ok(home.includes('href="' + articleRoute + 'rss/#newsletter"'));
  assert.ok(home.includes('https://www.linkedin.com/newsletters/caf%C3%A9-com-c%C3%B3digo-6880618748047314945/'));
  assert.ok(!nav.includes('/notificacoes/'), `${variant.key} notifications outside navigation`);
  assert.ok(home.includes(`class="nav-notifications header-control" href="/notificacoes/${["", "?lang=en", "?lang=es"][index]}"`));
  assert.equal((home.match(/href="\/notificacoes\/[^"]*"/g) || []).length, 1);
  assert.ok(freelancer.includes(`class="freelance-services-link"><a href="${route}"`),
    `${variant.key} freelancer section must link to services`);
  assert.equal((freelancer.match(/<li>/g) ?? []).length, 3,
    `${variant.key} three historical freelance projects remain`);
  assert.equal(serviceHtml.match(/<html lang="([^"]+)"/)?.[1], variant.htmlLang,
    `${variant.key} linked service page language`);
  assert.ok(serviceHtml.includes(`href="${localHref(variant)}"`),
    `${variant.key} service page must link back to localized homepage`);
}
assert.match(read("assets/js/site.js"), /desktopNav\.cloneNode\(true\)/,
  "Mobile navigation must use the shared desktop destinations");

const localizedHomes = variants.map((variant) => read(homePath(variant)));
const careerSections = localizedHomes.map((home) =>
  home.match(/<section class="section career-section"[\s\S]*?<\/section>/)?.[0] ?? "");
const careerDates = careerSections.map((section) =>
  [...section.matchAll(/<time datetime="([^"]+)"/g)].map((match) => match[1]));
for (const [index, dates] of careerDates.entries()) {
  assert.deepEqual(dates, careerDates[0], `${variants[index].key} career dates`);
}
for (const [index, section] of careerSections.entries()) {
  if (index === 1) {
    assert.ok(section.includes('<h4>Mid-level Software Engineer</h4>'),
      "en uses the localized CI&T role title");
  } else if (index === 2) {
    assert.ok(section.includes('<h4>Ingeniero de Software Intermedio</h4>'),
      "es-419 preserves the original CI&T role title");
  }
  assert.ok(section.includes("<h3>Comtel e Fernandez S/A</h3>"),
    `${variants[index].key} preserves company names`);
  assert.ok(!section.includes('class="selected-results"'),
    `${variants[index].key} removes selected results blocks`);
  for (const indicator of ["30%", "40%", "90%"]) {
    assert.ok(!section.includes(indicator), `${variants[index].key} removes career indicator ${indicator}`);
  }
  for (const project of ["Bosch América Latina", "Nestlé Brasil", "Novo Nordisk"]) {
    assert.ok(section.includes(project), `${variants[index].key} freelance project ${project}`);
  }
  assert.ok(section.includes('class="freelance-projects"'),
    `${variants[index].key} identifies freelance projects independently`);
  const freelance = section.match(/<section class="freelance-projects"[\s\S]*?<\/section>/)?.[0] ?? "";
  assert.ok(freelance, `${variants[index].key} freelance section`);
  assert.ok(!freelance.includes("<time"), `${variants[index].key} removes freelance dates`);
  assert.ok(!freelance.includes('class="eyebrow"'), `${variants[index].key} removes freelance label`);
  assert.equal((freelance.match(/<li>/g) ?? []).length, 3,
    `${variants[index].key} keeps three freelance companies`);
  assert.equal((freelance.match(/<li><strong>[^<]+<\/strong><p>[^<]+<\/p><\/li>/g) ?? []).length, 3,
    `${variants[index].key} describes each freelance project`);
}
assert.ok(careerSections[0].includes("<h4>Engenheiro de Software Pleno</h4>"),
  "pt-BR official CI&T role title");
for (const [index, pattern] of [
  [/\b(?:Resultados selecionados|Trajetória profissional|Desenvolvimento e modernização|Experiências que)\b/i, "en"],
  [/\b(?:Resultados selecionados|Trajetória profissional|Desenvolvimento e modernização|Experiências que)\b/i, "es-419"],
].entries()) {
  assert.doesNotMatch(careerSections[index + 1], pattern[0], `${pattern[1]} career Portuguese leakage`);
}

const redirect = read("pt-br/index.html");
assert.match(redirect, /<meta name="robots" content="noindex,\s*follow">/);
assert.match(redirect, new RegExp(`<link rel="canonical" href="${SITE_URL}/">`));

const portugueseWriting = read("index.html").match(/<section class="section writing-section"[\s\S]*?<\/section>/)?.[0] ?? "";
assert.ok(portugueseWriting.includes("https://www.linkedin.com/pulse/"), "PT-BR writing source must remain LinkedIn");
assert.doesNotMatch(portugueseWriting, /hashnode\.dev|https:\/\/dev\.to/);

for (const [folder, lang, index, profile] of [
  ["en", "en", "/en/articles/", "https://dev.to/rodri-oliveira-dev"],
  ["es", "es-419", "/es/articulos/", "https://hashnode.com/@rodri-oliveira-dev"],
]) {
  const home = read(folder + "/index.html");
  const writing = home.match(/<section class="section writing-section"[\s\S]*?<\/section>/)[0];
  const highlights = writing.split("<!-- AUTHORIAL_HIGHLIGHTS:START -->")[1].split("<!-- AUTHORIAL_HIGHLIGHTS:END -->")[0];
  const articleIndex = read(index.slice(1) + "index.html");
  const expected = [...articleIndex.matchAll(/<h2><a href="([^"]+)" data-article-open="title">/g)]
    .map((match) => match[1]).slice(0, 4);
  const links = [...highlights.matchAll(/<a\b[^>]*>/g)].map(([tag]) => tag);
  const visible = links.map((tag) => tag.match(/\shref="([^"]+)"/)?.[1]);
  const nodes = jsonLd(home)[0]["@graph"].filter((node) => node["@type"] === "Article");
  assert.deepEqual(visible, expected, lang + " homepage highlights follow the first four published articles");
  assert.deepEqual(nodes.map((node) => node.url), visible.map((url) => SITE_URL + url));
  assert.ok(nodes.every((node) => node.inLanguage === lang));
  assert.ok(links.every((tag) => !/\starget\s*=/.test(tag)), lang + " highlights open in the same tab");
  assert.ok(writing.includes(`class="section-action newsletter-actions"><a class="text-link" href="${index}"`), lang + " uses the authorial index");
  assert.deepEqual([...home.matchAll(/type="application\/rss\+xml"[^>]* href="([^"]+)"/g)].map((match) => match[1]),
    [SITE_URL + index + "feed.xml", SITE_URL + "/newsletter/feed.xml"]);
  assert.ok(home.includes(`href="${profile}"`), lang + " retains the external profile");
}

const sitemapEntries = [...read("sitemap.xml").matchAll(/<url>\s*([\s\S]*?)\s*<\/url>/g)].map((match) => {
  const block = match[1];
  return {
    loc: block.match(/<loc>([^<]+)<\/loc>/)?.[1],
    lastmod: block.match(/<lastmod>([^<]+)<\/lastmod>/)?.[1],
    alternates: Object.fromEntries([...block.matchAll(/<xhtml:link rel="alternate" hreflang="([^"]+)" href="([^"]+)"\/>/g)]
      .map((alternate) => [alternate[1], alternate[2]])),
  };
});
const expectedPages = variants.flatMap((variant) => [
  pageUrl(variant),
  ...slugSets[0].map((slug) => pageUrl(variant, slug)),
]);
const serviceUrls = [
  `${SITE_URL}/servicos/`,
  `${SITE_URL}/en/services/`,
  `${SITE_URL}/es/servicios/`,
];
const resumeUrls = [`${SITE_URL}/curriculo/`, `${SITE_URL}/en/resume/`, `${SITE_URL}/es/curriculo/`];
const bookUrls = ["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"]
  .map((route) => SITE_URL + route);
const authorialUrls = [`${SITE_URL}/artigos/`, `${SITE_URL}/en/articles/`, `${SITE_URL}/es/articulos/`];
const authorialArticlePages = ["artigos", "en/articles", "es/articulos"].flatMap((directory) => {
  const folder = path.join(ROOT, directory);
  return fs.readdirSync(folder, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && entry.name !== "rss" && fs.existsSync(path.join(folder, entry.name, "index.html")))
    .map((entry) => `${directory}/${entry.name}/index.html`);
});
const authorialArticleUrls = authorialArticlePages.map((file) =>
  `${SITE_URL}/${file.replace(/index\.html$/, "")}`);
const indexableAuthorialUrls = authorialUrls.filter((url) => authorialArticleUrls.some((article) => article.startsWith(url)));
for (const url of authorialUrls) {
  const relative = new URL(url).pathname.slice(1) + "index.html";
  assert.ok(read(relative).includes(`<meta name="robots" content="${indexableAuthorialUrls.includes(url) ? "index,follow,max-image-preview:large" : "noindex,follow"}">`),
    `${relative} indexing state`);
}
assert.equal(fs.existsSync(path.join(ROOT, "publicacoes/index.html")), false);
assert.equal(fs.existsSync(path.join(ROOT, "assets/js/editorial-search.js")), false);
for (const url of authorialUrls) {
  const relative = new URL(url).pathname.slice(1);
  const rss = read(relative + "rss/index.html");
  assert.ok(rss.includes('content="noindex,follow"'));
  assert.ok(rss.includes('data-site-back'));
  assert.equal((rss.match(/data-rss-feed/g) || []).length, 2);
  assert.ok(rss.includes(url + "feed.xml"));
}
for (const [oldRoute, newRoute] of [["en/publications", "/en/articles/"], ["es/publicaciones", "/es/articulos/"]]) {
  const redirect = read(oldRoute + "/index.html");
  assert.ok(redirect.includes('name="robots" content="noindex,follow"'));
  assert.ok(redirect.includes(`rel="canonical" href="${SITE_URL}${newRoute}"`));
  assert.ok(redirect.includes(`http-equiv="refresh" content="0; url=${newRoute}"`));
  assert.ok(redirect.includes(`href="${newRoute}"`));
  assert.ok(!redirect.includes('hreflang='));
  assert.ok(!read(newRoute.slice(1) + "index.html").includes(`/${oldRoute}/`));
}
const privacyUrl = `${SITE_URL}/privacidade-web-push/`;
const notificationsUrl = `${SITE_URL}/notificacoes/`;
expectedPages.push(...serviceUrls, ...resumeUrls, ...bookUrls, ...indexableAuthorialUrls,
  ...authorialArticleUrls, notificationsUrl, privacyUrl);
for (const [file, language, route] of [
  ["curriculo/index.html", "pt-BR", "/curriculo/"],
  ["en/resume/index.html", "en", "/en/resume/"],
  ["es/curriculo/index.html", "es-419", "/es/curriculo/"],
]) {
  assert.ok(read(file).includes(`<html lang="${language}">`), `${file} language`);
  assert.ok(read(file).includes('aria-current="page"'), `${file} active language`);
  assert.ok(read(file).includes('href="./rodrigo-de-oliveira.pdf"'), `${file} PDF link`);
  assert.ok(read(file).includes('href="/curriculo/"') && read(file).includes('href="/en/resume/"') && read(file).includes('href="/es/curriculo/"'), `${file} reciprocal resume navigation`);
  const primary = read(file).match(/<nav class="nav"[^>]*>([\s\S]*?)<\/nav>/)?.[1];
  assert.doesNotMatch(primary, /Publicações|Publications|Publicaciones/);
  assert.ok(read(file).includes("data-site-back"));
  for (const [anchor] of primary.matchAll(/<a\b[^>]*>/g)) {
    assert.match(anchor, /\bhref="[^"]+"/, `${file} crawlable primary navigation link`);
  }
  const homepage = language === "pt-BR" ? "index.html" : language === "en" ? "en/index.html" : "es/index.html";
  assert.ok(read(homepage).includes(`href="${route}"`), `${homepage} localized resume link`);
}
assert.equal(sitemapEntries.length, expectedPages.length, "Sitemap URL count");
assert.deepEqual(new Set(sitemapEntries.map((entry) => entry.loc)), new Set(expectedPages), "Sitemap URL correspondence and uniqueness");
const shellPolicy = JSON.parse(read(".github/pwa-shell-policy.json"));
const discoveryUrls = {
  "sitemap.xml": sitemapEntries.flatMap(({ loc, alternates }) => [loc, ...Object.values(alternates)]),
  "llms.txt": [...read("llms.txt").matchAll(/\]\(([^\s)]+)\)/g)].map((match) => match[1]),
  "robots.txt": [...read("robots.txt").matchAll(/^Sitemap:\s*(\S+)/gm)].map((match) => match[1]),
  ".well-known/ai-catalog.json": JSON.parse(read(".well-known/ai-catalog.json")).entries.map((entry) => entry.url),
  "assets/data/authorial-articles.json": JSON.parse(read("assets/data/authorial-articles.json")).map((article) => article.url),
  "assets/js/webmcp-articles-data.mjs": require("../../assets/js/webmcp-articles-data.mjs").ARTICLES.map((article) => article.url),
  ".github/pwa-shell-policy.json": [
    ...Object.values(shellPolicy.institutional).flat(), ...shellPolicy.fallbacks,
    ...shellPolicy.excluded_redirects, ...shellPolicy.assets,
  ],
};
for (const file of ["artigos/feed.xml", "en/articles/feed.xml", "es/articulos/feed.xml", "newsletter/feed.xml", "livros/engenharia-dotnet/feed.xml"]) {
  discoveryUrls[file] = [...read(file).matchAll(/<link>([^<]+)<\/link>|<(?:atom:)?link\b[^>]*\shref="([^"]+)"/g)]
    .map(([, link, href]) => link ?? href);
}
for (const [file, urls] of Object.entries(discoveryUrls)) {
  for (const url of urls) {
    const destination = new URL(url, SITE_URL);
    if (destination.origin === SITE_URL) {
      assert.doesNotMatch(destination.pathname, /^\/404\.html$|(?:^|\/)__test_not_found__(?:\/|$)/, file);
    }
  }
}
for (const entry of sitemapEntries) {
  assert.match(entry.lastmod ?? "", /^\d{4}-\d{2}-\d{2}$/, `${entry.loc} sitemap lastmod`);
  const authorialArticleIndex = authorialArticleUrls.indexOf(entry.loc);
  const head = read(new URL(entry.loc).pathname.slice(1) + "index.html").split("</head>")[0];
  const feeds = [...head.matchAll(/type="application\/rss\+xml"[^>]* href="([^"]+)"/g)].map((match) => match[1]);
  const newsletter = SITE_URL + "/newsletter/feed.xml";
  if (authorialArticleIndex === -1) {
    assert.ok(feeds.includes(newsletter), entry.loc);
  } else {
    const catalogUrl = authorialUrls.find((url) => entry.loc.startsWith(url));
    assert.ok(catalogUrl && feeds.includes(catalogUrl + "feed.xml"), entry.loc);
    assert.ok(feeds.every((feed) => feed === catalogUrl + "feed.xml" || feed === newsletter), entry.loc);
  }
  assert.equal(new Set(feeds).size, feeds.length, `${entry.loc} RSS feeds must be unique`);
  assert.ok(feeds.every((feed) => feed.startsWith(SITE_URL + "/")), `${entry.loc} RSS URLs must be canonical`);
  if ([privacyUrl, notificationsUrl].includes(entry.loc)) {
    assert.deepEqual(entry.alternates, {}, "Notification UI languages share the canonical route");
    const file = entry.loc === privacyUrl ? "privacidade-web-push/index.html" : "notificacoes/index.html";
    assert.ok(read(file).includes(`rel="canonical" href="${entry.loc}"`));
    continue;
  }
  const slug = entry.loc.includes("/case-studies/") ? entry.loc.split("/case-studies/")[1].replace(/\/$/, "") : "";
  const isResume = resumeUrls.includes(entry.loc);
  const isServices = serviceUrls.includes(entry.loc);
  const isAuthorial = authorialUrls.includes(entry.loc);
  if (bookUrls.includes(entry.loc)) {
    assert.ok(head.includes(`rel="canonical" href="${entry.loc}"`));
    assert.ok(feeds.includes(bookUrls[0] + "feed.xml"), `${entry.loc} book RSS discovery`);
    assert.deepEqual(entry.alternates, { "pt-BR": bookUrls[0], en: bookUrls[1], es: bookUrls[2], "x-default": bookUrls[0] });
    continue;
  }
  if (authorialArticleIndex !== -1) {
    const markup = read(authorialArticlePages[authorialArticleIndex]);
    assert.ok(markup.includes(`rel="canonical" href="${entry.loc}"`), `${entry.loc} canonical`);
    const publishedAlternates = Object.fromEntries([...markup.matchAll(/<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">/g)]
      .map((match) => [match[1], match[2]]));
    assert.deepEqual(entry.alternates, publishedAlternates, `${entry.loc} sitemap alternates`);
    continue;
  }
  const expectedAlternates = isResume
    ? { "pt-BR": resumeUrls[0], en: resumeUrls[1], es: resumeUrls[2] }
    : isServices
      ? { "pt-BR": serviceUrls[0], en: serviceUrls[1], es: serviceUrls[2] }
      : isAuthorial
        ? Object.fromEntries(indexableAuthorialUrls.map((url) =>
          [url === authorialUrls[0] ? "pt-BR" : url === authorialUrls[1] ? "en" : "es", url]))
      : Object.fromEntries(variants.map((variant) => [variant.hreflang, pageUrl(variant, slug)]));
  if (!isAuthorial || indexableAuthorialUrls.includes(authorialUrls[0]))
    expectedAlternates["x-default"] = isResume ? resumeUrls[0] : isServices ? serviceUrls[0] : isAuthorial ? authorialUrls[0] : pageUrl(variants[0], slug);
  assert.deepEqual(entry.alternates, expectedAlternates, `${entry.loc} sitemap alternates`);
}


const { detectInstallEnvironment, installGuideFor } = require("../../assets/js/home-screen-install.js");
const languageOrder = JSON.parse(read(".github/site-language-order.json"));
const visitHtml = (directory = ROOT) => {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.name === ".git" || entry.name === "node_modules") continue;
    const full = path.join(directory, entry.name);
    if (entry.isDirectory()) visitHtml(full);
    else if (entry.name.endsWith(".html")) {
      const html = fs.readFileSync(full, "utf8");
      const switcher = html.match(/<(?:div class="language-switcher"|nav class="language-nav")[^>]*>([\s\S]*?)<\/(?:div|nav)>/);
      if (!switcher) continue;
      const actual = [...switcher[1].matchAll(/<a\b[^>]*\blang="([^"]+)"/g)].map((match) => match[1]);
      assert.deepEqual(actual, languageOrder, `${path.relative(ROOT, full)} fixed DOM and keyboard order`);
    }
  }
};
visitHtml();
const homeScreenManifest = JSON.parse(read("site.webmanifest"));
assert.equal(homeScreenManifest.display, "standalone");
assert.ok(homeScreenManifest.icons.some((icon) => icon.sizes === "192x192"));
assert.equal(homeScreenManifest.id, "/");
assert.equal(homeScreenManifest.scope, "/");
assert.equal(homeScreenManifest.start_url, "/");
assert.equal(new Set(homeScreenManifest.shortcuts.map((shortcut) => shortcut.icons[0].src)).size, 4);
for (const shortcut of homeScreenManifest.shortcuts) {
  assert.ok(shortcut.url.startsWith("/"));
  const [route, anchor] = shortcut.url.split("#");
  const target = read((route === "/" ? "" : route.slice(1)) + "index.html");
  if (anchor) assert.ok(target.includes(`id="${anchor}"`));
  assert.equal(shortcut.icons[0].type, "image/png");
  assert.equal(shortcut.icons[0].sizes, "192x192");
  const bytes = fs.readFileSync(path.join(ROOT, shortcut.icons[0].src.slice(1)));
  assert.equal(bytes.subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
  assert.equal(bytes.readUInt32BE(16), 192);
  assert.equal(bytes.readUInt32BE(20), 192);
}
const expectedGuides = ["unknown", "ios-safari", "ios-other", "android-chrome",
  "android-other", "desktop-chromium", "mac-safari", "desktop-unsupported"];
for (const variant of variants) {
  const page = read(homePath(variant));
  assert.equal((page.match(/<meta name="mobile-web-app-capable" content="yes">/g) || []).length, 1);
  assert.equal((page.match(/<meta name="apple-mobile-web-app-capable" content="yes">/g) || []).length, 1);
  assert.ok(page.includes('name="apple-mobile-web-app-title" content="Rodrigo"'));
  assert.ok(page.includes('sizes="192x192" href="/assets/brand/android-icon-192x192.png"'));
  assert.match(page, /<aside class="home-screen-install"[^>]*aria-labelledby="home-screen-install-title" hidden>/);
  assert.ok(page.includes('class="home-screen-install-icon" src="/assets/brand/android-icon-192x192.png" width="48" height="48" alt=""'));
  assert.ok(page.includes('class="home-screen-install-toggle" type="button" aria-controls="home-screen-install-help" aria-expanded="false"'));
  assert.ok(page.includes('class="home-screen-install-help" id="home-screen-install-help" hidden'));
  assert.ok(page.includes('class="home-screen-install-environment"'));
  assert.ok(!page.includes('<dialog class="home-screen-install"'));
  assert.match(page, /<button id="install-help" class="install-help-trigger" type="button" hidden data-public-anchor>/);
  assert.match(page, /<noscript><details class="install-help-fallback"><summary>/);
  assert.ok(!page.includes('<section class="section install-help"'));
  assert.ok(!page.includes('href="#contributions"'));
  for (const guide of expectedGuides)
    assert.ok(page.includes(`data-guide="${guide}" hidden`), `${variant.key}: ${guide}`);
  assert.ok(page.includes('class="home-screen-install-native" type="button" hidden'));
  assert.ok(page.includes('src="/assets/js/home-screen-install.js" defer'));
  assert.ok(page.includes('href="/assets/css/home-screen-install.css"'));
}
const installationCases = [
  [{ userAgent: "Mozilla/5.0 (iPhone) AppleWebKit/605.1 Safari/604.1" }, "iphone", "safari", "ios-safari"],
  [{ platform: "MacIntel", maxTouchPoints: 5, userAgent: "Mozilla/5.0 (Macintosh) AppleWebKit/605.1 Safari/604.1" }, "ipad", "safari", "ios-safari"],
  [{ userAgent: "Mozilla/5.0 (iPhone) AppleWebKit/605.1 CriOS/120 Safari/604.1" }, "iphone", "chrome", "ios-other"],
  [{ userAgent: "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537 Chrome/120 Safari/537" }, "android", "chrome", "android-chrome"],
  [{ userAgent: "Mozilla/5.0 (Linux; Android 14) Gecko/120 Firefox/120" }, "android", "firefox", "android-other"],
  [{ userAgent: "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537 Chrome/120 Safari/537 Edg/120" }, "windows", "edge", "desktop-chromium"],
  [{ userAgent: "Mozilla/5.0 (Macintosh) AppleWebKit/605.1 Safari/605.1" }, "macos", "safari", "mac-safari"],
  [{ userAgent: "Mozilla/5.0 (Windows NT 10.0) Gecko/20100101 Firefox/120" }, "windows", "firefox", "desktop-unsupported"],
  [{ userAgent: "" }, "unknown", "other", "unknown"],
];
for (const [navigator, device, browser, guide] of installationCases) {
  const detected = detectInstallEnvironment(navigator);
  assert.deepEqual(detected, { device, browser });
  assert.equal(installGuideFor(detected), guide);
}

/* Localized mobile contact cards: generation, routing and vCard wire format. */
const expectedContactCards = require("./generate-vcards.cjs").expectedCards();
const contactLocales = [
  ["index.html", "pt-br", "Arquiteto de Software", "/", "experiência", "Brasil"],
  ["en/index.html", "en-us", "Software Architect", "/en/", "experience", "Brazil"],
  ["es/index.html", "es", "Arquitecto de Software", "/es/", "ingeniería", "Brasil"],
];
const contactIdentities = new Set();
const contactRevisions = new Set();
const contactNotes = new Set();
const contactPortrait = fs.readFileSync(path.join(ROOT, "assets/profile/rodrigo-contact.jpg"));

function jpegDimensions(bytes) {
  if (bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes.at(-2) !== 0xff || bytes.at(-1) !== 0xd9) throw new Error("Invalid JPEG markers");
  for (let offset = 2; offset + 4 <= bytes.length;) {
    if (bytes[offset++] !== 0xff) throw new Error("Invalid JPEG segment");
    while (bytes[offset] === 0xff) offset++;
    const marker = bytes[offset++];
    if (marker === 0xda || marker === 0xd9) break;
    const length = (bytes[offset] << 8) | bytes[offset + 1];
    if (length < 2 || offset + length > bytes.length) throw new Error("Invalid JPEG segment length");
    if (marker === 0xc0 || marker === 0xc2) {
      if (length < 8) throw new Error("Invalid JPEG frame");
      return { width: (bytes[offset + 5] << 8) | bytes[offset + 6], height: (bytes[offset + 3] << 8) | bytes[offset + 4], baseline: marker === 0xc0 };
    }
    offset += length;
  }
  throw new Error("Missing JPEG frame");
}
assert.deepEqual(jpegDimensions(contactPortrait), { width: 400, height: 400, baseline: true }, "Contact portrait must be a 400x400 baseline JPEG");
for (const [home, suffix, title, route, noteWord, country] of contactLocales) {
  const name = "rodrigo-de-oliveira-" + suffix + ".vcf";
  const relative = "assets/contact/" + name;
  const contact = read(home).match(/<div class="contact-block"[\s\S]*?<\/div>/)?.[0] ?? "";
  assert.ok(contact.includes('href="/' + relative + '" download>'), home + " localized contact vCard");
  const raw = fs.readFileSync(path.join(ROOT, relative));
  const card = new TextDecoder("utf-8", { fatal: true }).decode(raw);
  assert.ok(!raw.subarray(0, 3).equals(Buffer.from([0xef, 0xbb, 0xbf])), name + " no UTF-8 BOM");
  assert.ok(!card.includes("\ufffd"), name + " no replacement characters");
  assert.equal(card, expectedContactCards[name], name + " generated content");
  assert.ok(raw.length <= 100 * 1024, name + " size limit");
  assert.ok(card.endsWith("\r\n") && !card.replace(/\r\n/g, "").includes("\n") && !card.replace(/\r\n/g, "").includes("\r"), name + " CRLF");
  for (const line of card.split("\r\n")) {
    assert.ok(Buffer.byteLength(line, "utf8") <= 75, name + " 75-octet folding");
  }
  const unfolded = card.replace(/\r\n[ \t]/g, "");
  const lines = unfolded.split("\r\n");
  assert.equal(lines[0], "BEGIN:VCARD");
  assert.equal(lines[1], "VERSION:3.0");
  assert.equal(lines.at(-2), "END:VCARD");
  assert.ok(lines.includes("FN:Rodrigo de Oliveira"));
  assert.ok(lines.includes("TITLE:" + title));
  assert.ok(lines.includes("TEL;TYPE=CELL:+5519998861786"));
  assert.ok(lines.includes("EMAIL;TYPE=INTERNET,WORK,PREF:rodrigodotnet@outlook.com"));
  assert.ok(lines.includes("URL:" + SITE_URL + route));
  assert.ok(lines.includes("item1.URL:https://www.linkedin.com/in/rodri-oliveira-dev"));
  assert.ok(lines.includes("item1.X-ABLabel:LinkedIn"));
  assert.ok(lines.includes("item2.URL:https://github.com/rodri-oliveira-dev"));
  assert.ok(lines.includes("item2.X-ABLabel:GitHub"));
  assert.ok(lines.includes("item3.URL:https://wa.me/5519998861786"));
  assert.ok(lines.includes("item3.X-ABLabel:WhatsApp"));
  const note = lines.find(line => line.startsWith("NOTE:"));
  assert.ok(note && note.length > 100 && note.includes(noteWord), name + " localized biography");
  contactNotes.add(note.split(":").slice(1).join(":"));
  assert.ok(lines.some(line => line.startsWith("ROLE:")));
  assert.ok(lines.includes("ADR;TYPE=WORK:;;;Limeira;São Paulo;;" + country));
  assert.ok(lines.some(line => line.startsWith("CATEGORIES:")));
  assert.ok(lines.includes("TZ:-03:00"));
  const portrait = lines.find(line => line.startsWith("PHOTO;ENCODING=b;TYPE=JPEG:"));
  assert.ok(portrait, name + " embedded photo");
  assert.equal(portrait.slice("PHOTO;ENCODING=b;TYPE=JPEG:".length), contactPortrait.toString("base64"), name + " exact embedded portrait");
  assert.ok(!lines.some(line => /;LANGUAGE=|;VALUE=uri|MEDIATYPE=|:tel:|^KIND:/.test(line)), name + " no incompatible vCard 4.0 properties");
  const uid = lines.find(line => line.startsWith("UID:"));
  assert.match(uid ?? "", /^UID:urn:uuid:[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/);
  contactIdentities.add(uid);
  const revision = lines.find(line => line.startsWith("REV:"));
  assert.match(revision ?? "", /^REV:\d{8}T\d{6}Z$/);
  contactRevisions.add(revision);
  assert.ok(!lines.some(line => /^(?:ORG|BDAY|LANG)[:;]/.test(line)), name + " public professional data only");
}
assert.equal(contactIdentities.size, 1, "All locales share one stable identity");
assert.equal(contactRevisions.size, 1, "All locales share one content revision");
assert.equal(contactNotes.size, 3, "Three localized biographies");
assert.deepEqual(fs.readFileSync(path.join(ROOT, "assets/contact/rodrigo-de-oliveira.vcf")), fs.readFileSync(path.join(ROOT, "assets/contact/rodrigo-de-oliveira-pt-br.vcf")), "Legacy vCard URL remains a PT-BR fallback");
