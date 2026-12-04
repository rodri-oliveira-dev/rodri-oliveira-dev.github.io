const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "../..");
const locales = [
  { home: "index.html", services: "servicos/index.html", resume: "/curriculo/", serviceRoute: "/servicos/" },
  { home: "en/index.html", services: "en/services/index.html", resume: "/en/resume/", serviceRoute: "/en/services/" },
  { home: "es/index.html", services: "es/servicios/index.html", resume: "/es/curriculo/", serviceRoute: "/es/servicios/" },
];
const read = (file) => fs.readFileSync(path.join(root, file), "utf8");
const hrefs = (html) => [...html.matchAll(/<a\b[^>]*href="([^"]+)"/g)].map((match) => match[1]);

test("homepages prioritize evidence and keep existing deep links", () => {
  for (const { home, resume, serviceRoute } of locales) {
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
    assert.deepEqual(hrefs(nav).slice(0, 6), ["#top", resume, "#projects", "#writing", serviceRoute, "#contact"]);
    assert.ok(hrefs(nav).includes("/notificacoes/"), `${home}: notifications`);
    assert.ok(hrefs(html).includes("#career") && hrefs(html).includes("#contributions"), `${home}: secondary destinations`);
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
