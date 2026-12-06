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
    .filter((entry) => entry.isDirectory() && fs.existsSync(path.join(root, entry.name, "index.html")))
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
  assert.ok(!html.includes('hreflang="es-419"'), `${relative} must use hreflang=es`);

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

  const switcher = html.match(/<div class="language-switcher"[^>]*aria-label="([^"]+)"[^>]*>([\s\S]*?)<\/div>/);
  assert.ok(switcher, `${relative} language switcher`);
  assert.equal(switcher[1], variant.label, `${relative} localized language label`);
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
  notifications: "Notificaciones (portugués brasileño)",
  notificationsLabel: "Gestionar notificaciones de nuevos artículos en portugués brasileño",
  notificationsFooter: "Notificaciones de artículos en portugués brasileño",
  installedNavigation: "Navegación de la aplicación",
  home: "Inicio",
  projects: "Proyectos",
  articles: "Artículos",
  offline: "Sin conexión",
  more: "Más",
  installHelp: "Ayuda de instalación",
});
for (const language of variants.map((variant) => variant.key)) {
  for (const label of Object.values(SITE_LANGUAGE_LABELS[language])) {
    assert.ok(label.length > 0, `${language} must have complete navigation labels`);
  }
}

const slugSets = variants.map(slugsFor);
assert.equal(slugSets[0].length, 5, "Exactly five PT-BR case studies are expected");
for (const [index, slugs] of slugSets.entries()) {
  assert.deepEqual(slugs, slugSets[0], `${variants[index].key} case-study coverage`);
}

for (const variant of variants) {
  validatePage(variant, homePath(variant));
  for (const slug of slugSets[0]) validatePage(variant, casePath(variant, slug), slug);
  const home = read(homePath(variant));
  for (const slug of slugSets[0]) {
    assert.ok(home.includes(`href="${localHref(variant, slug)}"`), `${variant.key} homepage link to ${slug}`);
  }
}

const serviceRoutes = [
  { route: "/servicos/", label: "Serviços", file: "servicos/index.html" },
  { route: "/en/services/", label: "Services", file: "en/services/index.html" },
  { route: "/es/servicios/", label: "Servicios", file: "es/servicios/index.html" },
];
for (const [index, variant] of variants.entries()) {
  const { route, label, file } = serviceRoutes[index];
  const home = read(homePath(variant));
  const serviceHtml = read(file);
  const nav = home.match(/<nav class="nav"[^>]*>([\s\S]*?)<\/nav>/)?.[1] ?? "";
  const freelancer = home.match(/<section class="freelance-projects"[\s\S]*?<\/section>/)?.[0] ?? "";
  assert.ok(nav.includes(`href="${route}">${label}</a>`),
    `${variant.key} services link missing from desktop/mobile source nav`);
  assert.equal((nav.match(/<a /g) ?? []).length, 7,
    `${variant.key} expected six priority links and one notification action`);
  assert.match(nav, /class="nav-notifications" href="\/notificacoes\/"/,
    `${variant.key} notification action missing from desktop/mobile source nav`);
  assert.ok(nav.includes(`<span>${variant.notificationLabel}</span>`),
    `${variant.key} notification label must remain a single reflowable text node`);
  assert.ok(freelancer.includes(`class="freelance-services-link"><a href="${route}"`),
    `${variant.key} freelancer section must link to services`);
  assert.equal((freelancer.match(/<li>/g) ?? []).length, 3,
    `${variant.key} three historical freelance projects remain`);
  assert.equal(serviceHtml.match(/<html lang="([^"]+)"/)?.[1], variant.htmlLang,
    `${variant.key} linked service page language`);
  assert.ok(serviceHtml.includes(`href="${localHref(variant)}"`),
    `${variant.key} service page must link back to localized homepage`);
}
assert.match(read("assets/js/site.js"), /desktopNav\.querySelectorAll\("a"\)/,
  "Mobile navigation must clone every desktop link");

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
    assert.ok(section.includes('<h4 lang="pt-BR">Engenheiro de Software Pleno</h4>'),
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

const spanishHome = read("es/index.html");
const portugueseWriting = read("index.html").match(/<section class="section writing-section"[\s\S]*?<\/section>/)?.[0] ?? "";
const englishWriting = read("en/index.html").match(/<section class="section writing-section"[\s\S]*?<\/section>/)?.[0] ?? "";
const hashnodeCatalog = JSON.parse(read("assets/data/hashnode-articles.json"));
const renderedHashnodeUrls = [...spanishHome.matchAll(/<a class="text-link" href="(https:\/\/rodri-oliveira-dev\.hashnode\.dev\/[^"]+)"/g)]
  .map((match) => match[1]);
assert.deepEqual(renderedHashnodeUrls, hashnodeCatalog.slice(0, 4).map((article) => article.url),
  "Spanish homepage must render only the latest Hashnode articles");
assert.ok(spanishHome.includes('href="https://rodri-oliveira-dev.hashnode.dev/rss.xml"'),
  "Spanish RSS autodiscovery must point to Hashnode");
assert.ok(!spanishHome.includes("https://www.linkedin.com/pulse/"),
  "Spanish homepage must not render Portuguese newsletter articles");
assert.ok(!spanishHome.includes("https://dev.to/rodri-oliveira-dev/"),
  "Spanish homepage must not render English DEV Community articles");
assert.equal(jsonLd(spanishHome)[0]["@graph"].filter((node) => node["@type"] === "Article").length,
  Math.min(4, hashnodeCatalog.length), "Spanish JSON-LD must describe rendered Hashnode articles");
assert.ok(portugueseWriting.includes("https://www.linkedin.com/pulse/"), "PT-BR writing source must remain LinkedIn");
assert.ok(!portugueseWriting.includes("hashnode.dev/") && !portugueseWriting.includes("https://dev.to/"),
  "PT-BR writing section must remain isolated from EN and ES sources");
assert.ok(englishWriting.includes("https://dev.to/rodri-oliveira-dev/"), "English writing source must remain DEV Community");
assert.ok(!englishWriting.includes("hashnode.dev/") && !englishWriting.includes("linkedin.com/pulse/"),
  "English writing section must remain isolated from PT-BR and ES sources");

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
const editorialUrls = [`${SITE_URL}/publicacoes/`, `${SITE_URL}/en/publications/`, `${SITE_URL}/es/publicaciones/`];
const editorialPages = ["publicacoes/index.html", "en/publications/index.html", "es/publicaciones/index.html"];
const editorialUrlsFromCatalog = ["newsletter", "devto", "hashnode"].flatMap((source) => {
  const catalog = source === "newsletter" ? "newsletter-articles" : source === "devto" ? "devto-articles" : "hashnode-articles";
  return JSON.parse(read(`assets/data/${catalog}.json`)).map((item) => item.finalUrl || item.url);
});
const editorialCount = new Set(editorialUrlsFromCatalog).size;
for (const [index, page] of editorialPages.entries()) {
  const markup = read(page);
  assert.ok(markup.includes(`rel="canonical" href="${editorialUrls[index]}"`), `${page} canonical`);
  assert.equal((markup.match(/class="editorial-entry"/g) || []).length, editorialCount, `${page} publication count`);
  assert.ok(markup.includes('src="/assets/js/editorial-search.js"'), `${page} progressive search`);
  assert.ok(!markup.includes('data-tag=') && !markup.includes('class="tag-filter"'), `${page} has no thematic UI`);
  assert.ok(read(["index.html", "en/index.html", "es/index.html"][index]).includes(`href="${new URL(editorialUrls[index]).pathname}"`));
}
const privacyUrl = `${SITE_URL}/privacidade-web-push/`;
const notificationsUrl = `${SITE_URL}/notificacoes/`;
expectedPages.push(...serviceUrls, ...resumeUrls, ...editorialUrls, notificationsUrl, privacyUrl);
for (const [file, language, route] of [
  ["curriculo/index.html", "pt-BR", "/curriculo/"],
  ["en/resume/index.html", "en", "/en/resume/"],
  ["es/curriculo/index.html", "es-419", "/es/curriculo/"],
]) {
  assert.ok(read(file).includes(`<html lang="${language}">`), `${file} language`);
  assert.ok(read(file).includes('aria-current="page"'), `${file} active language`);
  assert.ok(read(file).includes('href="./rodrigo-de-oliveira.pdf"'), `${file} PDF link`);
  assert.ok(read(file).includes('href="/curriculo/"') && read(file).includes('href="/en/resume/"') && read(file).includes('href="/es/curriculo/"'), `${file} reciprocal resume navigation`);
  const homepage = language === "pt-BR" ? "index.html" : language === "en" ? "en/index.html" : "es/index.html";
  assert.ok(read(homepage).includes(`href="${route}"`), `${homepage} localized resume link`);
}
assert.equal(sitemapEntries.length, expectedPages.length, "Sitemap URL count");
assert.deepEqual(new Set(sitemapEntries.map((entry) => entry.loc)), new Set(expectedPages), "Sitemap URL correspondence and uniqueness");
for (const entry of sitemapEntries) {
  assert.match(entry.lastmod ?? "", /^\d{4}-\d{2}-\d{2}$/, `${entry.loc} sitemap lastmod`);
  if ([privacyUrl, notificationsUrl].includes(entry.loc)) {
    assert.deepEqual(entry.alternates, {}, "PT-BR-only Web Push pages have no fabricated translations");
    const file = entry.loc === privacyUrl ? "privacidade-web-push/index.html" : "notificacoes/index.html";
    assert.ok(read(file).includes(`rel="canonical" href="${entry.loc}"`));
    continue;
  }
  const slug = entry.loc.includes("/case-studies/") ? entry.loc.split("/case-studies/")[1].replace(/\/$/, "") : "";
  const isResume = resumeUrls.includes(entry.loc);
  const isServices = serviceUrls.includes(entry.loc);
  const isEditorial = editorialUrls.includes(entry.loc);
  const expectedAlternates = isResume
    ? { "pt-BR": resumeUrls[0], en: resumeUrls[1], es: resumeUrls[2] }
    : isServices
      ? { "pt-BR": serviceUrls[0], en: serviceUrls[1], es: serviceUrls[2] }
      : isEditorial
        ? { "pt-BR": editorialUrls[0], en: editorialUrls[1], es: editorialUrls[2] }
      : Object.fromEntries(variants.map((variant) => [variant.hreflang, pageUrl(variant, slug)]));
  expectedAlternates["x-default"] = isResume ? resumeUrls[0] : isServices ? serviceUrls[0] : isEditorial ? editorialUrls[0] : pageUrl(variants[0], slug);
  assert.deepEqual(entry.alternates, expectedAlternates, `${entry.loc} sitemap alternates`);
}


const { isAppleMobileDevice, isAndroidDevice, shouldOfferHomeScreenInstall } = require("../../assets/js/home-screen-install.js");
const homeScreenManifest = JSON.parse(read("site.webmanifest"));
assert.equal(homeScreenManifest.display, "standalone", "Home Screen manifest uses standalone display mode");
assert.ok(homeScreenManifest.icons.some((icon) => icon.sizes === "192x192"), "Home Screen manifest has a high-resolution icon");
assert.equal(homeScreenManifest.id, "/");
assert.equal(homeScreenManifest.scope, "/");
assert.equal(homeScreenManifest.start_url, "/");
assert.equal(new Set(homeScreenManifest.shortcuts.map((shortcut) => shortcut.icons[0].src)).size, 4,
  "Shortcut destinations use distinct local icons");
for (const shortcut of homeScreenManifest.shortcuts) {
  assert.ok(shortcut.url.startsWith("/"), "Shortcut remains within app scope");
  const [route, anchor] = shortcut.url.split("#");
  const target = read((route === "/" ? "" : route.slice(1)) + "index.html");
  if (anchor) assert.ok(target.includes(`id="${anchor}"`), `Shortcut anchor ${anchor} exists`);
  assert.equal(shortcut.icons[0].type, "image/png");
  assert.equal(shortcut.icons[0].sizes, "192x192");
  const bytes = fs.readFileSync(path.join(ROOT, shortcut.icons[0].src.slice(1)));
  assert.equal(bytes.subarray(0, 8).toString("hex"), "89504e470d0a1a0a", "Shortcut icon PNG signature");
  assert.equal(bytes.readUInt32BE(16), 192, "Shortcut icon width");
  assert.equal(bytes.readUInt32BE(20), 192, "Shortcut icon height");
}

for (const variant of variants) {
  const page = read(homePath(variant));
  assert.ok(page.includes('name="apple-mobile-web-app-capable" content="yes"'), "iOS standalone meta " + variant.key);
  assert.equal((page.match(/<meta name="mobile-web-app-capable" content="yes">/g) || []).length, 1, "generic standalone meta once " + variant.key);
  assert.equal((page.match(/<meta name="apple-mobile-web-app-capable" content="yes">/g) || []).length, 1, "iOS standalone meta once " + variant.key);
  assert.ok(page.includes('name="apple-mobile-web-app-title" content="Rodrigo"'), "iOS Home Screen title " + variant.key);
  assert.ok(page.includes('sizes="192x192" href="/assets/brand/android-icon-192x192.png"'), "iOS high-resolution icon " + variant.key);
  assert.ok(page.includes('id="home-screen-install"') && page.includes('id="home-screen-install-steps" hidden'), "Localized iOS guide " + variant.key);
  assert.ok(page.includes('id="home-screen-install-android-steps" hidden') && page.includes('class="home-screen-install-native" type="button" hidden'), "Localized Android installation controls " + variant.key);
  assert.ok(page.includes('id="install-help"') && page.includes('id="home-screen-install-desktop-steps" hidden'),
    "Permanent installation help and desktop guidance " + variant.key);
  assert.ok(page.includes('src="/assets/js/home-screen-install.js" defer'), "iOS guide JavaScript " + variant.key);
  assert.ok(page.includes('href="/assets/css/home-screen-install.css"'), "iOS guide CSS " + variant.key);
}
assert.ok(isAppleMobileDevice({ userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)" }), "iPhone detected");
assert.ok(isAppleMobileDevice({ platform: "MacIntel", maxTouchPoints: 5 }), "iPad desktop user agent detected");
assert.ok(!isAppleMobileDevice({ userAgent: "Mozilla/5.0 (Linux; Android 16)" }), "Android not detected");
assert.ok(isAndroidDevice({ userAgent: "Mozilla/5.0 (Linux; Android 13)" }), "Android detected");
assert.ok(isAndroidDevice({ userAgentData: { platform: "Android" } }), "Android client hint detected");
assert.ok(shouldOfferHomeScreenInstall({ device: { userAgent: "Android" } }), "Android manual guide eligible");
assert.ok(!shouldOfferHomeScreenInstall({ device: { userAgent: "Android" }, displayModeStandalone: true }), "Installed Android hides guide");
assert.ok(!shouldOfferHomeScreenInstall({ device: { userAgent: "Windows" } }), "Desktop unchanged");
assert.ok(shouldOfferHomeScreenInstall({ device: { userAgent: "iPhone" } }), "Safari/iOS browser eligible");
assert.ok(!shouldOfferHomeScreenInstall({ device: { userAgent: "iPhone" }, standalone: true }), "Installed iOS site hides the guide");
assert.ok(!shouldOfferHomeScreenInstall({ device: { userAgent: "iPhone" }, displayModeStandalone: true }), "Standalone display mode hides the guide");


const fallbackInstructions = {
  "pt-BR": "abra o site no <strong>Safari</strong>",
  en: "open the site in <strong>Safari</strong>",
  "es-419": "abre el sitio en <strong>Safari</strong>",
};
for (const variant of variants) {
  assert.ok(read(homePath(variant)).includes(fallbackInstructions[variant.key]),
    "In-app browser Safari fallback for " + variant.key);
}

// Simulate pages restored from the back/forward cache across localized routes.
// The second page dismisses the notice; the first must remain hidden on pageshow.
const makeHomeScreenPage = (storage, userAgent = "iPhone") => {
  const windowListeners = new Map();
  const buttonListeners = new Map();
  const closeButton = {
    addEventListener(type, handler) { buttonListeners.set("close-" + type, handler); },
  };
  const toggleButton = {
    dataset: { openLabel: "Show", closeLabel: "Hide" },
    attributes: { "aria-expanded": "false" },
    getAttribute(name) { return this.attributes[name]; },
    setAttribute(name, value) { this.attributes[name] = value; },
    addEventListener(type, handler) { buttonListeners.set("toggle-" + type, handler); },
    textContent: "",
    focus() { doc.activeElement = this; },
  };
  const steps = { id: "home-screen-install-steps", hidden: true };
  const androidSteps = { id: "home-screen-install-android-steps", hidden: true };
  const desktopSteps = { id: "home-screen-install-desktop-steps", hidden: true };
  const nativeButton = {
    hidden: true, attributes: {},
    addEventListener(type, handler) { buttonListeners.set("native-" + type, handler); },
    setAttribute(name, value) { this.attributes[name] = value; },
    removeAttribute(name) { delete this.attributes[name]; },
  };
  const footer = {
    attributes: {},
    setAttribute(name, value) { this.attributes[name] = value; },
    focus() { doc.activeElement = this; },
  };
  const prompt = {
    hidden: true,
    contains(element) { return [closeButton, toggleButton, steps, androidSteps, desktopSteps, nativeButton].includes(element); },
    querySelector(selector) {
      return {
        ".home-screen-install-dismiss": closeButton,
        ".home-screen-install-toggle": toggleButton,
        ".home-screen-install-steps": steps,
        "#home-screen-install-steps": steps,
        "#home-screen-install-android-steps": androidSteps,
        "#home-screen-install-desktop-steps": desktopSteps,
        ".home-screen-install-native": nativeButton,
      }[selector];
    },
  };
  const win = {
    navigator: { userAgent },
    matchMedia() { return { matches: false }; },
    sessionStorage: storage,
    localStorage: storage,
    addEventListener(type, handler) { windowListeners.set(type, handler); },
  };
  const doc = { activeElement: null, getElementById() { return prompt; }, querySelector(selector) { return selector === "footer.site-footer" ? footer : null; } };
  vm.runInNewContext(read("assets/js/home-screen-install.js"), {
    document: doc,
    window: win,
  }, { filename: path.join(ROOT, "assets/js/home-screen-install.js") });
  return { prompt, windowListeners, buttonListeners, toggleButton, steps, androidSteps, desktopSteps, nativeButton, closeButton, footer, doc };
};
const savedDismissal = new Map();
const sharedSession = {
  getItem(key) { return savedDismissal.get(key) ?? null; },
  setItem(key, value) { savedDismissal.set(key, value); },
};
const initialPage = makeHomeScreenPage(sharedSession);
assert.equal(initialPage.prompt.hidden, false, "Guide initially appears for eligible iPhone");
assert.ok(initialPage.windowListeners.has("pageshow"), "BFCache pageshow listener registered");
const translatedPage = makeHomeScreenPage(sharedSession);
translatedPage.doc.activeElement = translatedPage.closeButton;
translatedPage.buttonListeners.get("close-click")();
assert.equal(translatedPage.doc.activeElement, translatedPage.footer, "Dismissal transfers focus to footer");
assert.equal(translatedPage.footer.attributes.tabindex, "-1", "Footer accepts programmatic focus");
assert.equal(translatedPage.prompt.hidden, true, "Dismissing guide hides it immediately");
initialPage.windowListeners.get("pageshow")();
assert.equal(initialPage.doc.activeElement, null, "BFCache dismissal does not steal unrelated focus");
assert.equal(initialPage.prompt.hidden, true, "BFCache restoration respects dismissal on another page");
const reopenedPage = makeHomeScreenPage(sharedSession);
assert.equal(reopenedPage.prompt.hidden, true, "Dismissal is shared across localized pages");
const blockedSession = {
  getItem() { throw new Error("storage blocked"); },
  setItem() { throw new Error("storage blocked"); },
};
const blockedPage = makeHomeScreenPage(blockedSession);
assert.equal(blockedPage.prompt.hidden, false, "Guide works when session storage is blocked");
blockedPage.buttonListeners.get("close-click")();
blockedPage.windowListeners.get("pageshow")();
assert.equal(blockedPage.prompt.hidden, true, "Dismissal persists on current page when storage is blocked");

// Browser events are simulated here; actual OS installation requires a device.
(async () => {
  const android = makeHomeScreenPage(blockedSession, "Android");
  assert.equal(android.prompt.hidden, false);
  assert.equal(android.nativeButton.hidden, true, "No native action without capability");
  android.buttonListeners.get("toggle-click")();
  assert.equal(android.androidSteps.hidden, false);
  assert.equal(android.steps.hidden, true);
  assert.equal(android.toggleButton.attributes["aria-controls"], "home-screen-install-android-steps");
  let calls = 0;
  let prevented = false;
  const deferred = (outcome) => ({
    preventDefault() { prevented = true; },
    prompt() { calls++; return Promise.resolve(); },
    userChoice: Promise.resolve({ outcome }),
  });
  android.windowListeners.get("beforeinstallprompt")(deferred("dismissed"));
  assert.equal(prevented, true);
  assert.equal(android.nativeButton.hidden, false);
  android.doc.activeElement = android.nativeButton;
  const first = android.buttonListeners.get("native-click")();
  await android.buttonListeners.get("native-click")();
  await first;
  assert.equal(calls, 1, "Native event is consumed only once");
  assert.equal(android.nativeButton.hidden, true);
  assert.equal(android.prompt.hidden, false, "Manual help remains after cancellation");
  assert.equal(android.doc.activeElement, android.toggleButton);
  android.windowListeners.get("beforeinstallprompt")(deferred("accepted"));
  await android.buttonListeners.get("native-click")();
  assert.equal(android.prompt.hidden, true);
  const installed = makeHomeScreenPage(blockedSession, "Android");
  installed.windowListeners.get("beforeinstallprompt")(deferred("dismissed"));
  installed.doc.activeElement = installed.nativeButton;
  installed.windowListeners.get("appinstalled")();
  assert.equal(installed.prompt.hidden, true);
  assert.equal(installed.doc.activeElement, installed.footer);
  prevented = false;
  installed.windowListeners.get("beforeinstallprompt")(deferred("dismissed"));
  assert.equal(prevented, false, "Do not intercept after installation");
  const failed = makeHomeScreenPage(blockedSession, "Android");
  failed.windowListeners.get("beforeinstallprompt")({ ...deferred("dismissed"), prompt() { throw new Error("Unavailable"); } });
  await failed.buttonListeners.get("native-click")();
  assert.equal(failed.prompt.hidden, false);
  assert.equal(failed.nativeButton.hidden, true);
  const desktop = makeHomeScreenPage(blockedSession, "Windows");
  assert.equal(desktop.prompt.hidden, true, "Desktop has no contextual offer without an eligible event");
  desktop.windowListeners.get("beforeinstallprompt")(deferred("dismissed"));
  assert.equal(desktop.prompt.hidden, false, "Eligible desktop event reveals the offer");
  assert.equal(desktop.nativeButton.hidden, false);
  assert.equal(desktop.toggleButton.attributes["aria-controls"], "home-screen-install-desktop-steps");
  await desktop.buttonListeners.get("native-click")();
  assert.equal(desktop.prompt.hidden, true, "Consumed desktop event falls back to permanent help");
  const dismissed = makeHomeScreenPage(blockedSession, "Android");
  dismissed.buttonListeners.get("close-click")();
  prevented = false;
  dismissed.windowListeners.get("beforeinstallprompt")(deferred("dismissed"));
  assert.equal(prevented, false, "Dismissal must not suppress browser UI");
  console.log(`Validated 3 homepages, 3 resumes, 3 service pages in sitemap, ${slugSets[0].length * 3} localized case studies, legacy redirect, metadata, navigation, local resources, and sitemap.`);
})().catch(error => { console.error(error); process.exitCode = 1; });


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
