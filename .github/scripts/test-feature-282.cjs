const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "../..");
const locales = [
  { home: "index.html", services: "servicos/index.html", resume: "/curriculo/", serviceRoute: "/servicos/", articles: "/artigos/" },
  { home: "en/index.html", services: "en/services/index.html", resume: "/en/resume/", serviceRoute: "/en/services/", articles: "/en/articles/" },
  { home: "es/index.html", services: "es/servicios/index.html", resume: "/es/curriculo/", serviceRoute: "/es/servicios/", articles: "/es/articulos/" },
];
const read = (file) => fs.readFileSync(path.join(root, file), "utf8");
const hrefs = (html) => [...html.matchAll(/<a\b[^>]*href="([^"]+)"/g)].map((match) => match[1]);

test("homepages prioritize evidence and keep existing deep links", () => {
  for (const { home, resume, serviceRoute, articles } of locales) {
    const html = read(home);
    const hero = html.match(/<section class="hero"[\s\S]*?<\/section>/)?.[0];
    assert.ok(hero, `${home}: hero`);
    assert.ok(hero.includes("Rodrigo de Oliveira"), `${home}: professional name`);
    assert.ok(hero.includes(resume), `${home}: localized resume in hero`);
    assert.ok(hero.includes('href="#projects"'), `${home}: projects in hero`);
    assert.ok(html.indexOf('id="projects"') < html.indexOf('id="career"'), `${home}: projects precede career`);
    for (const id of ["top", "career", "projects", "contributions", "writing", "about", "contact"]) {
      assert.ok(html.includes(`id="${id}"`), `${home}: preserved #${id}`);
    }
    const nav = html.match(/<nav class="nav"[\s\S]*?<\/nav>/)?.[0];
    assert.ok(nav, `${home}: navigation`);
    assert.deepEqual(hrefs(nav), ["#top", resume, "#projects", articles, serviceRoute, "#contact"]);
    assert.match(html, /class="nav-notifications header-control" href="\/notificacoes\//);
    assert.match(html, /id="projects"[\s\S]*?<h2 id="contributions" data-public-anchor>/,
      `${home}: historical fragment resolves in the projects section`);
  }
});

test("services retain local anchors and expose the localized resume", () => {
  for (const { services, resume } of locales) {
    const html = read(services);
    const nav = html.match(/<nav class="nav"[\s\S]*?<\/nav>/)?.[0];
    assert.ok(nav, `${services}: navigation`);
    for (const route of ["#atuacao", "#abordagem", "#experiencia", "#evidencias", "#contato", resume]) {
      assert.ok(hrefs(nav).includes(route), `${services}: ${route}`);
    }
  }
});

test("collaboration and contact give each audience a clear next step", () => {
  for (const { home, services, resume, serviceRoute } of locales) {
    const html = read(home);
    const preview = html.match(/<section class="section services-preview"[\s\S]*?<\/section>/)?.[0];
    const contact = html.match(/<div class="contact-block"[\s\S]*?<\/div>/)?.[0];
    assert.ok(preview && contact, `${home}: collaboration and contact`);
    assert.ok(hrefs(preview).includes(serviceRoute), `${home}: services discovery`);
    const actions = html.match(/<div class="hero-actions">[\s\S]*?<\/div>/)?.[0] ?? "";
    assert.ok(hrefs(actions).includes("#contact"), `${home}: direct contact in hero`);
    assert.ok(contact.includes('class="contact-primary" href="mailto:'), `${home}: primary contact`);
    assert.ok(hrefs(contact).includes(resume), `${home}: recruiter path`);
    assert.ok(hrefs(contact).some((link) => link.endsWith(".vcf")), `${home}: vCard preserved`);
    const servicesHtml = read(services);
    assert.ok(servicesHtml.includes('class="button primary" href="mailto:'), `${services}: email action`);
    assert.ok(servicesHtml.includes('class="text-link" href="/'), `${services}: portfolio return`);
    for (const page of [html, servicesHtml]) {
      assert.ok(!/<form\b/i.test(page), `${home}: no data collection`);
    }
  }
});
