import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { PROJECTS, PROFILES, SKILLS, SITE_URL, projectSummary } from "../../assets/js/webmcp-data.mjs";
import { DEFAULT_LANGUAGE, MESSAGES, SUPPORTED_LANGUAGES, pageLanguage, resolveLanguage } from "../../assets/js/webmcp-i18n.mjs";
import { createBrowserPortfolioTools, createPortfolioTools, matchesSchema } from "../../assets/js/webmcp-tools.mjs";
import { ARTICLES } from "../../assets/js/webmcp-articles-data.mjs";
import publicContent from "../../assets/js/webmcp-public-content.mjs";
import { createWebMCPRegistry } from "../../assets/js/webmcp.js";
import { createBookTools } from "../../assets/js/webmcp-book.mjs";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (relative) => readFileSync(path.join(ROOT, relative), "utf8");
const NAMES = ["getProfile", "getSkills", "searchProjects", "getProjectDetails", "getResume", "getContactInfo", "searchArticles", "getArticleDetails"];
const PAGE = { "pt-BR": "index.html", en: "en/index.html", "es-419": "es/index.html" };
const BOOK_ROUTES = { "pt-BR": "/livros/engenharia-dotnet/", en: "/en/books/engenharia-dotnet/",
  "es-419": "/es/libros/engenharia-dotnet/" };
const BOOK_NAMES = ["getBookDetails", "searchBookChapters", "getBookStudyPaths", "getLatestBookRelease", "getBookDownloadLinks"];
const tools = (language) => createPortfolioTools(language, ARTICLES, publicContent);
const call = (language, name, input = {}) => tools(language).find((tool) => tool.name === name).execute(input);

test("book tools match public chapters, study guide, JSON-LD and the selected edition in every locale", () => {
  const snapshot = JSON.parse(read("assets/data/engenharia-dotnet.v2.json"));
  const titles = new Set();
  for (const [language, route] of Object.entries(BOOK_ROUTES)) {
    const html = read(route.slice(1) + "index.html");
    const payload = JSON.parse(html.match(/id="webmcp-book-data"[^>]*>([^<]+)<\/script>/u)[1]);
    const lod = JSON.parse(html.match(/type="application\/ld\+json">([^<]+)<\/script>/u)[1]);
    const book = lod["@graph"].find((node) => node["@type"] === "Book");
    const definitions = createBookTools(language, payload);
    assert.deepEqual(definitions.map((tool) => tool.name), BOOK_NAMES);
    for (const definition of definitions) {
      assert.equal(definition.annotations.readOnlyHint, true);
      assert.equal(matchesSchema(definition.execute(), definition.outputSchema), true);
      assert.equal(definition.execute().language, language);
      assert.equal(definition.execute({ extra: 1 }).error.code, "INVALID_INPUT");
      assert.equal(definition.execute({ language }).error.code, "INVALID_INPUT");
      const signal = AbortSignal.abort();
      assert.throws(() => definition.execute({}, { signal }), { name: "AbortError" });
    }
    const [details, search, paths, edition, download] = definitions;
    titles.add(details.title);
    assert.equal(details.execute().book.title, book.name);
    assert.equal(details.execute().book.author.id, book.author["@id"]);
    assert.equal(details.execute().book.bookLanguage, book.inLanguage);
    assert.equal(details.execute().book.licenses.editorial, book.license);
    assert.equal(details.execute().book.pageUrl, SITE_URL + route);
    assert.deepEqual(details.execute().book.canonicalUrls,
      Object.fromEntries(Object.entries(BOOK_ROUTES).map(([lang, url]) => [lang, SITE_URL + url])));
    assert.equal(search.execute({ limit: 1 }).chapters.length, 1);
    assert.equal(search.execute().total, snapshot.chapters.filter((chapter) => chapter.status === "published").length);
    assert.equal(search.execute({ query: "dominio c11" }).chapters[0].id, "C11");
    assert.equal(search.execute({ query: "inexistente591" }).total, 0);
    assert.equal(search.execute({ limit: 21 }).error.message, MESSAGES[language].invalidInput);
    assert.deepEqual(paths.execute().paths, snapshot.catalog.studyPaths);
    assert.ok(html.includes(paths.execute().guideUrl));
    for (const chapter of payload.chapters) {
      assert.ok(html.includes(`href="${chapter.url}"`));
      const result = search.execute({ query: chapter.id }).chapters[0];
      assert.equal(result.title, chapter.title);
      assert.equal(result.areaId, snapshot.chapters.find(({ id }) => id === chapter.id).areaId);
    }
    assert.equal(edition.execute().edition.id, book.workExample.bookEdition);
    assert.equal(edition.execute().edition.publishedAt.slice(0, 10), book.workExample.datePublished);
    assert.deepEqual(download.execute().links.map(({ url }) => url), book.workExample.encoding.map(({ contentUrl }) => contentUrl));
    assert.ok(download.execute().links.every(({ url }) => html.includes(`href="${url}"`)));
    download.execute().links.pop();
    assert.equal(download.execute().links.length, 2);
    const [, , , unavailable, noLinks] = createBookTools(language, { ...payload, release: null, downloads: [] });
    assert.equal(unavailable.execute().edition, null);
    assert.deepEqual(noLinks.execute().links, []);
    assert.equal(matchesSchema(noLinks.execute(), noLinks.outputSchema), true);
  }
  assert.equal(titles.size, 3);
});

test("book registration is route-scoped, isolated, and restored once with a fresh signal", () => {
  const runner = `
    import { readFileSync } from "node:fs";
    import assert from "node:assert/strict";
    const route = "/en/books/engenharia-dotnet/";
    const html = readFileSync("." + route + "index.html", "utf8");
    const body = html.split('data-route="' + route + '">')[1].split("</script>")[0];
    const handlers = new Map();
    globalThis.window = { isSecureContext: true, addEventListener(name, fn) { handlers.set(name, fn); } };
    const registered = [];
    let ready;
    globalThis.document = {
      documentElement: { lang: "en" }, location: { pathname: process.argv[1] },
      getElementById: () => ({ dataset: { route }, textContent: body }),
      modelContext: {
        registerTool(tool, { signal }) {
          if (tool.name === "searchBookChapters") throw Error("refused");
          registered.push([tool.name, signal]);
        },
        waitForToolsUntil(value) { ready = value; },
      },
    };
    const entry = await import("./assets/js/webmcp.js");
    await ready;
    const outcomes = await entry.webMCPRegistrations;
    const before = registered.map(([name]) => name).sort();
    const oldSignal = registered[0][1];
    handlers.get("pagehide")();
    handlers.get("pageshow")({ persisted: true });
    handlers.get("pageshow")({ persisted: true });
    await ready;
    assert.equal(oldSignal.aborted, true);
    assert.ok(registered.slice(before.length).every(([, signal]) => signal !== oldSignal && !signal.aborted));
    assert.deepEqual(registered.slice(before.length).map(([name]) => name).sort(), before);
    console.log(JSON.stringify({ before, failures: outcomes.filter(({ status }) => status === "rejected").length }));
  `;
  const run = (path) => JSON.parse(execFileSync(process.execPath,
    ["--input-type=module", "--eval", runner, path], { cwd: ROOT, encoding: "utf8" }));
  assert.deepEqual(run(BOOK_ROUTES.en), {
    before: [...NAMES, ...BOOK_NAMES.filter((name) => name !== "searchBookChapters")].sort(), failures: 1,
  });
  assert.deepEqual(run("/en/"), { before: [...NAMES].sort(), failures: 0 });
});

test("authorial search respects language, tags, canonical URLs and publication state", () => {
  const fixture = [
    { id: "pt", language: "pt-BR", status: "published", title: "Arquitetura segura", description: "Sistemas", tags: ["seguranca"], url: "/artigos/arquitetura-segura/" },
    { id: "en", language: "en", status: "published", title: "Secure architecture", description: "Systems", tags: ["security"], url: "/en/articles/secure-architecture/" },
    { id: "es", language: "es-419", status: "published", title: "Arquitectura segura", description: "Sistemas", tags: ["seguridad"], url: "/es/articulos/arquitectura-segura/" },
    { id: "draft", language: "pt-BR", status: "draft", title: "Segredo", description: "Rascunho", tags: ["seguranca"], url: "/artigos/segredo/" },
  ];
  const search = createPortfolioTools("pt-BR", fixture).find((tool) => tool.name === "searchArticles");
  assert.deepEqual(search.execute({ query: "arquitetura" }).articles.map((item) => item.id), ["pt"]);
  assert.deepEqual(search.execute({ language: "en", tag: "security" }).articles.map((item) => item.url), [SITE_URL + fixture[1].url]);
  assert.deepEqual(search.execute({ language: "es-419", query: "segura" }).articles.map((item) => item.id), ["es"]);
  assert.equal(search.execute({ query: "segredo" }).total, 0);
  expectError(search.execute({ language: "fr" }), "UNSUPPORTED_LANGUAGE", "pt-BR");
  expectError(search.execute({ limit: 21 }), "INVALID_INPUT", "pt-BR");
});

test("browser article search finds body text in the matching published locale", async () => {
  const samples = [
    ["pt-BR", "discussao", "domain-events-architectural-perspective-pt"],
    ["en", "aggregates", "domain-events-architectural-perspective-en"],
    ["es-419", "desacoplamiento", "domain-events-architectural-perspective-es"],
  ];
  const browserSearch = createBrowserPortfolioTools("pt-BR").find((tool) => tool.name === "searchArticles");
  for (const [language, query, id] of samples) {
    const metadata = call(language, "searchArticles", { query, tag: "domain-events" });
    assert.ok(!metadata.articles.some((article) => article.id === id));
    const result = await browserSearch.execute({ language, query: `${query} outbox`, tag: "domain-events", limit: 20 });
    assert.equal(result.language, language);
    assert.ok(result.articles.some((article) => article.id === id));
    assert.ok(matchesSchema(result, browserSearch.outputSchema));
    const empty = await browserSearch.execute({ language, query: "inexistente591", tag: "domain-events" });
    assert.deepEqual(empty, { language, total: 0, articles: [] });
  }
});

test("body matches follow legacy metadata matches and omit draft and scheduled fixture records", async () => {
  const entry = (id, title, status = "published") => ({
    id, title, language: "pt-BR", description: "Resumo da publicação",
    tags: ["ddd"], url: `/artigos/${id}/`, status,
  });
  const entries = [entry("body", "Capítulo"), entry("direct", "Revisão"),
    entry("draft", "Revisão", "draft"), entry("future", "Revisão", "scheduled")];
  const records = Object.fromEntries(entries.map(({ url }) =>
    [url, ["test", [["", "Exemplo", "Técnica de revisão"]]]]));
  const search = createPortfolioTools("pt-BR", entries, null, async () => records)
    .find((tool) => tool.name === "searchArticles");
  const result = await search.execute({ query: "REVISAO", tag: "ddd", limit: 1 });
  assert.equal(result.total, 2);
  assert.deepEqual(result.articles.map(({ id }) => id), ["direct"]);
  assert.deepEqual((await search.execute({ query: "tecnica" })).articles.map(({ id }) => id), ["body", "direct"]);
});

test("an unavailable article index falls back to metadata and recovers after multiple failures", () => {
  const runner = `
    import { registerHooks } from "node:module";
    import assert from "node:assert/strict";
    const { ARTICLES } = await import("./assets/js/webmcp-articles-data.mjs");
    const spanish = ARTICLES.find((article) => article.language === "es-419");
    const imports = [];
    let now = 0;
    let online = true;
    Object.defineProperty(globalThis.performance, "now", { value: () => now });
    Object.defineProperty(globalThis.navigator, "onLine", { get: () => online });
    registerHooks({ resolve(specifier, context, next) {
      if (specifier === "./authorial-search-es-419.mjs") {
        const wrong = 'export const version = 1, language = "es-419", revision = "old";'
          + "export const records = " + JSON.stringify({ [spanish.url]: ["test", [["", "", "staletextprobe"]]] });
        return { url: "data:text/javascript," + encodeURIComponent(wrong), shortCircuit: true };
      }
      if (specifier.startsWith("./authorial-search-")) {
        imports.push(specifier);
        if (imports.length <= 2) throw Error("Index unavailable");
      }
      return next(specifier, context);
    } });
    const { createBrowserPortfolioTools } = await import("./assets/js/webmcp-tools.mjs");
    const search = createBrowserPortfolioTools("pt-BR").find((tool) => tool.name === "searchArticles");
    assert.ok(search.execute({ tag: "domain-events" }).total > 0);
    assert.equal(search.execute({ query: "Events", limit: 99 }).error.code, "INVALID_INPUT");
    assert.deepEqual(imports, []);
    const result = await search.execute({ language: "en", query: "Events", tag: "domain-events" });
    assert.ok(result.articles.some(({ id }) => id === "domain-events-architectural-perspective-en"));
    const textQuery = { language: "en", query: "aggregates", tag: "domain-events" };
    assert.equal((await search.execute(textQuery)).total, 0);
    assert.deepEqual(imports, ["./authorial-search-en.mjs"]);
    online = false;
    now += 5000;
    assert.equal((await search.execute(textQuery)).total, 0);
    assert.equal(imports.length, 1);
    online = true;
    assert.equal((await search.execute(textQuery)).total, 0);
    assert.deepEqual(imports, ["./authorial-search-en.mjs", "./authorial-search-en.mjs#retry-1"]);
    now += 5000;
    const [fresh, concurrent] = await Promise.all([search.execute(textQuery), search.execute(textQuery)]);
    assert.ok(fresh.articles.some(({ id }) => id === "domain-events-architectural-perspective-en"));
    assert.deepEqual(concurrent, fresh);
    assert.deepEqual(imports, [
      "./authorial-search-en.mjs", "./authorial-search-en.mjs#retry-1", "./authorial-search-en.mjs#retry-2",
    ]);
    assert.equal((await search.execute({ language: "es-419", query: "staletextprobe" })).total, 0);
  `;
  execFileSync(process.execPath, ["--input-type=module", "--eval", runner], { cwd: ROOT, encoding: "utf8" });
});

test("article search can be cancelled while its optional index is pending", async () => {
  const search = createPortfolioTools("en", ARTICLES, null, () => new Promise(() => {}))
    .find((tool) => tool.name === "searchArticles");
  const controller = new AbortController();
  const pending = search.execute({ query: "aggregates" }, { signal: controller.signal });
  controller.abort();
  await assert.rejects(pending, { name: "AbortError" });
});

/** Assert that a failed tool call returns a localized, serializable error. */
function expectError(output, code, language) {
  assert.equal(output.error?.code, code);
  assert.equal(output.language, language);
  assert.ok(output.error.message.length > 5);
  assert.doesNotThrow(() => JSON.stringify(output));
}

/** Normalize project-card HTML into the same plain text used by WebMCP. */
function cleanHtml(fragment) {
  return fragment.replace(/<wbr\s*\/?>/gi, "").replace(/<[^>]*>/g, "")
    .replace(/&(?:amp|nbsp|lt|gt|quot);/g, (entity) =>
      ({ "&amp;": "&", "&nbsp;": " ", "&lt;": "<", "&gt;": ">", "&quot;": '"' })[entity])
    .replace(/\s+/g, " ").trim();
}

/** Extract published project cards for a locale and detect content drift. */
function htmlCards(relative) {
  const html = read(relative);
  const section = html.match(/<section class="section projects-section" id="projects">([\s\S]*?)<\/section>/);
  assert.ok(section, "Projects section must exist in " + relative);
  return [...section[1].matchAll(/<article class="project-card">([\s\S]*?)<\/article>/g)].map((match) => {
    const content = match[1];
    const title = content.match(/<h3>([\s\S]*?)<\/h3>/)?.[1];
    const description = content.match(/<p>([\s\S]*?)<\/p>/)?.[1];
    const tagsBlock = content.match(/<div class="tags">([\s\S]*?)<\/div>/)?.[1];
    assert.ok(title && description && tagsBlock, relative + " project card structure");
    return {
      name: cleanHtml(title),
      description: cleanHtml(description),
      technologies: [...tagsBlock.matchAll(/<span>([\s\S]*?)<\/span>/g)].map((m) => cleanHtml(m[1])),
      links: [...content.matchAll(/<a\b[^>]*href="([^"]+)"[^>]*>/g)].map((m) => m[1]),
    };
  });
}

/** Read the homepage Person JSON-LD to compare public profile fields. */
function seoPerson(relative) {
  const match = read(relative).match(/<script type="application\/ld\+json">\s*([\s\S]*?)\s*<\/script>/);
  assert.ok(match, relative + " must contain JSON-LD");
  const graph = JSON.parse(match[1])["@graph"];
  assert.ok(Array.isArray(graph));
  const person = graph.find((node) => node["@type"] === "Person");
  assert.ok(person);
  return person;
}

test("tool names, schemas and safety annotations remain stable", () => {
  for (const language of SUPPORTED_LANGUAGES) {
    const registered = tools(language);
    assert.deepEqual(registered.map((tool) => tool.name), NAMES);
    for (const tool of registered) {
      assert.equal(typeof tool.execute, "function");
      assert.ok(tool.description.length > 15, tool.name);
      assert.deepEqual(tool.annotations, {
        readOnlyHint: true, consequentialHint: false, untrustedContentHint: false, debugging: false,
        idempotentHint: true, openWorldHint: false,
      });
      assert.equal(tool.title, MESSAGES[language].titles[tool.name]);
      assert.equal(tool.outputSchema.type, "object");
      assert.ok(tool.outputSchema.oneOf.length >= 2);
      assert.equal(tool.inputSchema.type, "object");
      assert.equal(tool.inputSchema.additionalProperties, false);
      assert.deepEqual(tool.inputSchema.properties.language.enum, [...SUPPORTED_LANGUAGES]);
      assert.ok(tool.inputSchema.properties.language.description.length > 12);
      assert.doesNotThrow(() => JSON.stringify(tool.inputSchema));
    }
    assert.deepEqual(registered.find((tool) => tool.name === "getProjectDetails").inputSchema.required, ["projectId"]);
  }
});

test("localized tool descriptions, schema hints, errors and language resolver", () => {
  assert.equal(DEFAULT_LANGUAGE, "pt-BR");
  assert.equal(pageLanguage("en"), "en");
  assert.equal(pageLanguage("es-419"), "es-419");
  assert.equal(pageLanguage("fr"), DEFAULT_LANGUAGE);
  assert.equal(resolveLanguage(undefined, "en"), "en");
  assert.equal(resolveLanguage("pt-BR", "en"), "pt-BR");
  assert.equal(resolveLanguage("fr", "en"), null);
  assert.equal(resolveLanguage(null, "en"), null);
  for (const name of NAMES) {
    assert.equal(new Set(SUPPORTED_LANGUAGES.map((lang) => MESSAGES[lang].tools[name])).size, 3, name);
    assert.equal(new Set(SUPPORTED_LANGUAGES.map((lang) => MESSAGES[lang].titles[name])).size, 3, name);
  }
  for (const field of ["language", "query", "technology", "limit", "projectId"]) {
    assert.equal(new Set(SUPPORTED_LANGUAGES.map((lang) => MESSAGES[lang].parameters[field])).size, 3, field);
  }
});

test("every tool defaults to page language and accepts an explicit override", () => {
  for (const page of SUPPORTED_LANGUAGES) {
    const other = page === "en" ? "pt-BR" : "en";
    for (const tool of tools(page)) {
      const { name, execute, inputSchema, outputSchema } = tool;
      const argsFor = (language) => {
        if (name === "getProjectDetails") return { projectId: PROJECTS[0].id };
        if (name === "getArticleDetails") {
          return { articleId: ARTICLES.find((article) => article.language === language).id };
        }
        return {};
      };
      const input = argsFor(page);
      const requested = { ...argsFor(other), language: other };
      assert.ok(matchesSchema(input, inputSchema), name);
      assert.ok(matchesSchema(requested, inputSchema), name);
      const own = execute(input);
      const cross = execute(requested);
      assert.ok(matchesSchema(own, outputSchema), name);
      assert.ok(matchesSchema(cross, outputSchema), name);
      assert.equal(own.language, page, name);
      assert.equal(cross.language, other, name);
      assert.doesNotThrow(() => JSON.stringify(own));
      assert.doesNotThrow(() => JSON.stringify(cross));
    }
    assert.equal(call(page, "getProfile").role, PROFILES[page].role);
    assert.deepEqual(call(page, "getProfile").careerHighlights, PROFILES[page].careerHighlights);
    assert.deepEqual(call(page, "getProfile", { language: other }).careerHighlights, PROFILES[other].careerHighlights);
    assert.deepEqual(call(page, "getSkills").skills, SKILLS[page]);
  }
  assert.equal(call("pt-BR", "getProfile", { language: "en" }).role, "Senior Software Architect");
  assert.equal(call("en", "getProfile", { language: "pt-BR" }).role, "Arquiteto de Software Sênior");
  assert.equal(call("en", "getProfile", { language: "es-419" }).role, "Arquitecto de Software Senior");
  assert.equal(call("es-419", "getProfile", { language: "en" }).role, "Senior Software Architect");
  assert.deepEqual(call("en", "getResume").availableLanguages, ["pt-BR", "en", "es-419"]);
  assert.equal(call("pt-BR", "getResume").htmlUrl, SITE_URL + "/curriculo/");
  assert.equal(call("en", "getResume").htmlUrl, SITE_URL + "/en/resume/");
  assert.equal(call("es-419", "getResume").htmlUrl, SITE_URL + "/es/curriculo/");
});

test("search is multilingual, accent-insensitive and applies limits", () => {
  assert.equal(PROJECTS.length, 7);
  assert.equal(call("pt-BR", "searchProjects").total, 7);
  assert.equal(call("pt-BR", "searchProjects").projects.length, 7);
  assert.equal(call("en", "searchProjects", { technology: ".NET" }).total, 5);
  assert.equal(call("en", "searchProjects", { technology: "Resiliência" }).total, 1);
  assert.equal(call("pt-BR", "searchProjects", { technology: "resilience" }).total, 1);
  assert.equal(call("pt-BR", "searchProjects", { technology: "resiliencia" }).total, 1);
  assert.equal(call("es-419", "searchProjects", { technology: "Resiliencia" }).total, 1);
  assert.equal(call("en", "searchProjects", { query: "mensajería" }).total, 1);
  assert.ok(call("en", "searchProjects", { query: "observabilidade" }).total >= 1);
  assert.ok(call("pt-BR", "searchProjects", { query: "observability" }).total >= 1);
  const limited = call("pt-BR", "searchProjects", { limit: 2 });
  assert.equal(limited.total, 7);
  assert.equal(limited.projects.length, 2);
  assert.equal(call("pt-BR", "getProjectDetails", { projectId: " ADR-GUARD " }).project.id, "adr-guard");
  const skills = call("en", "getSkills").skills;
  skills.push("injected");
  assert.ok(!call("en", "getSkills").skills.includes("injected"));
});

test("invalid inputs always return actionable, localized errors", () => {
  for (const language of SUPPORTED_LANGUAGES) {
    for (const { name, execute, inputSchema, outputSchema } of tools(language)) {
      const base = name === "getProjectDetails" ? { projectId: "adr-guard" } : {};
      for (const input of [null, [], { ...base, extra: true }, { ...base, language: "es" }]) {
        assert.ok(!matchesSchema(input, inputSchema), name);
        const output = execute(input);
        expectError(output, input?.language ? "UNSUPPORTED_LANGUAGE" : "INVALID_INPUT", language);
        assert.ok(matchesSchema(output, outputSchema), name);
        assert.ok(!matchesSchema({ ...output, uncontracted: true }, outputSchema), name);
      }
    }
    for (const input of [
      { query: "x".repeat(121) }, { technology: "x".repeat(81) },
      { query: 7 }, { technology: [] }, { limit: 0 }, { limit: 8 },
      { limit: 1.1 }, { limit: "2" },
    ]) {
      expectError(call(language, "searchProjects", input), "INVALID_INPUT", language);
    }
    expectError(call(language, "getProjectDetails", {}), "INVALID_INPUT", language);
    expectError(call(language, "getProjectDetails", { projectId: " " }), "INVALID_INPUT", language);
    expectError(call(language, "getProjectDetails", { projectId: "unknown" }), "PROJECT_NOT_FOUND", language);
  }
});

test("project catalog is synchronized with HTML content in all three languages", () => {
  for (const language of SUPPORTED_LANGUAGES) {
    const relative = PAGE[language];
    const cards = htmlCards(relative);
    assert.equal(cards.length, PROJECTS.length, relative + " project card count");
    const results = call(language, "searchProjects").projects;
    assert.equal(results.length, PROJECTS.length, relative + " search result count");
    for (const [index, project] of PROJECTS.entries()) {
      const expected = projectSummary(project, language);
      const card = cards[index];
      assert.equal(card.name, expected.name, relative + " name: " + project.id);
      assert.equal(card.description, expected.description, relative + " description: " + project.id);
      assert.deepEqual(card.technologies, expected.technologies, relative + " tags: " + project.id);
      assert.ok(card.links.includes(expected.repositoryUrl), relative + " repository: " + project.id);
      assert.ok(card.links.includes(new URL(expected.caseStudyUrl).pathname), relative + " case study: " + project.id);
      assert.ok(existsSync(path.join(ROOT, new URL(expected.caseStudyUrl).pathname.slice(1), "index.html")));
      const { context, challenges, architecturalDecisions, results: projectResults, ...summary } =
        call(language, "getProjectDetails", { projectId: project.id }).project;
      assert.deepEqual(summary, expected, relative + " legacy fields: " + project.id);
      const caseHtml = read(new URL(expected.caseStudyUrl).pathname.slice(1) + "index.html");
      for (const [field, excerpts] of Object.entries({
        context: [context], challenges, architecturalDecisions, results: projectResults,
      })) {
        const marked = [...caseHtml.matchAll(new RegExp(
          `<p\\b[^>]*data-webmcp-excerpt="${field}"[^>]*>([\\s\\S]*?)</p>`, "g",
        ))].map((match) => cleanHtml(match[1]));
        assert.ok(marked.length, project.id + " " + field);
        assert.deepEqual(excerpts, marked);
      }
      assert.deepEqual(results[index], expected,
        relative + " search output: " + project.id);
    }
  }
});

/** Stable facts and locale-specific evidence; translations need not be identical. */
const CAREER_FACTS = [
  {
    id: "architectural-ownership",
    scope: "currentRole",
    evidence: { "pt-BR": "dois times de engenharia", en: "two engineering teams", "es-419": "dos equipos de ingeniería" },
  },
  {
    id: "legacy-modernization",
    scope: "currentRole",
    evidence: { "pt-BR": "regras de negócio de stored procedures para microsserviços", en: "business rules from stored procedures into microservices", "es-419": "reglas de negocio de procedimientos almacenados a microservicios" },
  },
  {
    id: "architecture-governance",
    scope: "currentRole",
    evidence: { "pt-BR": "Centro de Excelência de Arquitetura", en: "Architecture Center of Excellence", "es-419": "Centro de Excelencia de Arquitectura" },
  },
  {
    id: "technical-leadership-and-mentoring",
    scope: "leadership",
    evidence: { "pt-BR": "Career Advisor", en: "Career Advisor", "es-419": "Career Advisor" },
  },
  {
    id: "ai-tool-adoption",
    scope: "currentRole",
    evidence: { "pt-BR": "ferramentas de IA", en: "AI tools", "es-419": "herramientas de IA" },
  },
];

/** Extract only the current employer, current role and leadership note from a homepage. */
function careerSections(html, relative) {
  const between = (source, startMarker, endMarker, label) => {
    const start = source.indexOf(startMarker);
    assert.notEqual(start, -1, relative + ": missing " + label + " start");
    const end = source.indexOf(endMarker, start + startMarker.length);
    assert.notEqual(end, -1, relative + ": missing " + label + " end");
    return source.slice(start + startMarker.length, end);
  };

  const career = between(html, '<section class="section career-section" id="career" data-public-anchor>', "</section>", "career section");
  const company = between(career, '<li class="career-entry career-entry-current">', '<li class="career-entry">', "current employer");
  return {
    currentRole: cleanHtml(between(company, '<li class="career-role career-role-current">', '<li class="career-role">', "current role")),
    leadership: cleanHtml(between(company, '<div class="leadership-note">', "</div>", "leadership note")),
  };
}

/** Check semantic facts in WebMCP and the appropriate published career subsection. */
function assertCareerFacts(language, html) {
  const relative = PAGE[language];
  const profile = call(language, "getProfile");
  const highlights = profile.careerHighlights;
  const sections = careerSections(html, relative);
  const matched = new Set();

  assert.ok(Array.isArray(highlights), "[" + language + "] getProfile.careerHighlights must be an array");
  assert.equal(highlights.length, CAREER_FACTS.length, "[" + language + "] unexpected number of career highlights");
  for (const [index, highlight] of highlights.entries()) {
    assert.ok(typeof highlight === "string" && highlight.length > 30,
      "[" + language + "] invalid career highlight at index " + index);
  }

  for (const fact of CAREER_FACTS) {
    const evidence = fact.evidence[language];
    const prefix = "[" + language + "] " + fact.id + ": ";
    assert.ok(evidence, prefix + "missing localized test evidence");
    const index = highlights.findIndex((highlight) => highlight.includes(evidence));
    assert.notEqual(index, -1, prefix + 'missing "' + evidence + '" in getProfile.careerHighlights');
    assert.ok(!matched.has(index), prefix + "shares a highlight with another fact");
    matched.add(index);
    assert.ok(sections[fact.scope].includes(evidence),
      prefix + 'missing "' + evidence + '" in ' + relative + " (" + fact.scope + ")");
  }
  assert.doesNotMatch(highlights.join(" "), /30\s*%|story points/i,
    "[" + language + "] careerHighlights should not duplicate the internal delivery metric");
}

test("getProfile career highlights match the current career sections in every language", () => {
  assert.equal(new Set(CAREER_FACTS.map((fact) => fact.id)).size, CAREER_FACTS.length, "career fact IDs must be unique");
  for (const language of SUPPORTED_LANGUAGES) {
    assertCareerFacts(language, read(PAGE[language]));
  }

  const mutated = call("en", "getProfile").careerHighlights;
  mutated.push("injected");
  assert.equal(call("en", "getProfile").careerHighlights.length, CAREER_FACTS.length);
});

test("career parity rejects missing evidence even when repeated outside the career section", () => {
  const relative = PAGE.en;
  const html = read(relative);
  const evidence = CAREER_FACTS[0].evidence.en;
  assert.ok(careerSections(html, relative).currentRole.includes(evidence), "test fixture must contain the fact");
  const withoutRoleFact = html.replace(evidence, "[omitted from current role]");
  assert.notEqual(withoutRoleFact, html, "test fixture must change");
  const outsideOnly = withoutRoleFact.replace("</head>", '<meta name="description" content="' + evidence + '"></head>');
  assert.throws(() => assertCareerFacts("en", outsideOnly),
    /\[en\] architectural-ownership: missing "two engineering teams" in en\/index\.html \(currentRole\)/);
});

test("profile, skills, contact and resume match published HTML and JSON-LD", () => {
  for (const language of SUPPORTED_LANGUAGES) {
    const homepage = read(PAGE[language]);
    const person = seoPerson(PAGE[language]);
    const profile = call(language, "getProfile");
    const contact = call(language, "getContactInfo");
    assert.equal(profile.name, person.name);
    assert.equal(profile.summary, person.description);
    assert.deepEqual(SKILLS[language], person.knowsAbout);
    assert.equal("mailto:" + contact.email, person.email);
    assert.ok(homepage.includes('href="mailto:' + contact.email + '"'));
    assert.ok(homepage.includes('href="' + contact.linkedInUrl + '"'));
    assert.ok(homepage.includes('href="' + contact.githubUrl + '"'));
    assert.equal(profile.websiteUrl, SITE_URL + (language === "en" ? "/en/" : language === "es-419" ? "/es/" : "/"));
    assert.equal(contact.websiteUrl, profile.websiteUrl);
  }
  const expected = {
    "pt-BR": ["curriculo/index.html", "/curriculo/"],
    en: ["en/resume/index.html", "/en/resume/"],
    "es-419": ["es/curriculo/index.html", "/es/curriculo/"],
  };
  for (const [language, [file, route]] of Object.entries(expected)) {
    const resume = call(language, "getResume");
    assert.equal(resume.htmlUrl, SITE_URL + route);
    assert.equal(resume.pdfUrl, SITE_URL + route + "rodrigo-de-oliveira.pdf");
    assert.ok(read(file).includes('href="./rodrigo-de-oliveira.pdf"'));
    assert.deepEqual(resume.availableLanguages, ["pt-BR", "en", "es-419"]);
    assert.deepEqual(resume.experience.map(({ company }) => company),
      ["CI&T", "IBM", "Pearson", "weme", "Comtel e Fernandez S/A"]);
    assert.deepEqual(resume.experience[0].period, { start: "2020-03", end: null });
    assert.equal(resume.experience[0].roles[0].title, PROFILES[language].role);
    assert.deepEqual(resume.education.map(({ institution, year }) => [institution, year]),
      [["UNIP", 2008], ["UNINTER", 2025]]);
    const html = cleanHtml(read(file));
    for (const fragment of [
      ...resume.education.map(({ degree }) => degree),
      ...resume.skills.focusAreas,
      ...resume.skills.technologies.flatMap(({ category, description }) => [category, description]),
    ]) assert.ok(html.includes(fragment), fragment);
    assert.doesNotMatch(JSON.stringify(resume), /Bosch|Nestl[eé]|Novo Nordisk|mailto:|whatsapp/i);
    resume.experience[0].roles[0].title = "modified";
    assert.equal(call(language, "getResume").experience[0].roles[0].title, PROFILES[language].role);
  }
  assert.ok(read("index.html").includes('href="/curriculo/"'));
  assert.ok(read("en/index.html").includes('href="/en/resume/"'));
  assert.ok(read("es/index.html").includes('href="/es/curriculo/"'));
});

test("page loading and CSP remain narrowly scoped and safe", () => {
  for (const language of SUPPORTED_LANGUAGES) {
    const html = read(PAGE[language]);
    assert.ok(html.includes('<script type="module" src="/assets/js/webmcp.js"></script>'));
    assert.ok(html.includes("trusted-types pwa-worker portfolio-analytics;"));
    assert.ok(html.includes("script-src 'self'"));
    for (const project of PROJECTS) {
      const relative = (language === "en" ? "en/" : language === "es-419" ? "es/" : "") +
        "case-studies/" + project.id + "/index.html";
      assert.ok(read(relative).includes('src="/assets/js/webmcp.js"'), relative);
    }
  }
  for (const file of ["curriculo/index.html", "en/resume/index.html", "es/curriculo/index.html"]) {
    assert.ok(read(file).includes('src="/assets/js/webmcp.js"'));
  }
  assert.ok(read("es/index.html").includes('src="/assets/js/webmcp.js"'));
  for (const relative of [
    "assets/js/webmcp.js", "assets/js/webmcp-tools.mjs",
    "assets/js/webmcp-data.mjs", "assets/js/webmcp-i18n.mjs",
  ]) {
    assert.doesNotMatch(read(relative), /\b(?:fetch|XMLHttpRequest|sendBeacon|eval)\s*\(/);
  }
});

test("registry handles feature detection, abort and registration failures", async () => {
  const registered = [];
  const listeners = new Map();
  const document = {
    documentElement: { lang: "pt-BR" },
    modelContext: { registerTool(tool, options) {
      registered.push({ tool, options });
      return Promise.resolve();
    } },
  };
  const window = {
    isSecureContext: true,
    addEventListener(name, listener) { listeners.set(name, listener); },
  };
  const registry = createWebMCPRegistry(document, window);
  assert.equal(registry.language, "pt-BR");
  await Promise.all(tools("pt-BR").map((tool) => registry.registerTool(tool)));
  assert.deepEqual(registered.map((r) => r.tool.name), NAMES);
  const signal = registered[0].options.signal;
  assert.ok(registered.every((r) => r.options.signal === signal));
  assert.ok(!signal.aborted);
  listeners.get("pagehide")();
  assert.ok(signal.aborted);
  await assert.rejects(registry.registerTool(tools("pt-BR")[0]), /no longer active/);

  // A normal pageshow must not restore tools after pagehide.
  listeners.get("pageshow")({ persisted: false });
  assert.equal(registered.length, NAMES.length);

  // Returning through the bfcache restores the tools with a new signal.
  listeners.get("pageshow")({ persisted: true });
  await Promise.resolve();
  assert.equal(registered.length, NAMES.length * 2);
  assert.deepEqual(registered.slice(NAMES.length).map((item) => item.tool.name), NAMES);
  const restoredSignal = registered[NAMES.length].options.signal;
  assert.notEqual(restoredSignal, signal);
  assert.ok(!restoredSignal.aborted);
  assert.ok(registered.slice(NAMES.length).every((item) => item.options.signal === restoredSignal));

  // Duplicate pageshow events must not register the same tools twice.
  listeners.get("pageshow")({ persisted: true });
  await Promise.resolve();
  assert.equal(registered.length, NAMES.length * 2);

  // A second trip through the bfcache must work with another fresh signal.
  listeners.get("pagehide")();
  assert.ok(restoredSignal.aborted);
  listeners.get("pageshow")({ persisted: true });
  await Promise.resolve();
  assert.equal(registered.length, NAMES.length * 3);
  assert.notEqual(registered[NAMES.length * 2].options.signal, restoredSignal);
  assert.deepEqual(registered.slice(NAMES.length * 2).map((item) => item.tool.name), NAMES);

  registry.dispose();
  assert.ok(registered[NAMES.length * 2].options.signal.aborted);
  await assert.rejects(registry.registerTool(tools("pt-BR")[0]), /no longer active/);
  assert.equal(createWebMCPRegistry({ documentElement: { lang: "es-419" }, modelContext: document.modelContext }, window).language, "es-419");
  assert.equal(createWebMCPRegistry({ documentElement: { lang: "fr" }, modelContext: document.modelContext }, window), null);
  assert.equal(createWebMCPRegistry(document, { ...window, isSecureContext: false }), null);
  assert.equal(createWebMCPRegistry({ documentElement: { lang: "en" } }, window), null);
  assert.equal(createWebMCPRegistry(undefined, undefined), null);
  const failing = createWebMCPRegistry({
    documentElement: { lang: "en" },
    modelContext: { registerTool() { throw Error("registration denied"); } },
  }, window);
  await assert.rejects(failing.registerTool(tools("en")[0]), /registration denied/);
  failing.dispose();
});

test("browser module automatically registers read-only tools in the presence of WebMCP", () => {
  const runner = [
    "const registrations = []; const handlers = new Map();",
    "globalThis.document = { documentElement: { lang: 'en' }, modelContext: {",
    " registerTool(tool, options) { registrations.push({ name: tool.name, signal: options.signal }); return Promise.resolve(); } } };",
    "globalThis.window = { isSecureContext: true, addEventListener(name, callback) { handlers.set(name, callback); } };",
    "const entry = await import('./assets/js/webmcp.js');",
    "const outcomes = await entry.webMCPRegistrations;",
    "const before = registrations[0].signal.aborted; handlers.get('pagehide')();",
    "const after = registrations[0].signal.aborted;",
    "handlers.get('pageshow')({ persisted: false }); const nonCachedCount = registrations.length;",
    "handlers.get('pageshow')({ persisted: true }); await Promise.resolve();",
    "const restored = registrations.slice(nonCachedCount).map((r) => r.name);",
    "const freshSignal = registrations[nonCachedCount].signal !== registrations[0].signal && !registrations[nonCachedCount].signal.aborted;",
    "process.stdout.write(JSON.stringify({ names: registrations.slice(0, nonCachedCount).map((r) => r.name),",
    " statuses: outcomes.map((r) => r.status), before, after, nonCachedCount, restored, freshSignal }));",
  ].join("\n");
  const result = JSON.parse(execFileSync(process.execPath, ["--input-type=module", "--eval", runner],
    { cwd: ROOT, encoding: "utf8" }));
  assert.deepEqual(result.names, NAMES);
  assert.deepEqual(result.statuses, NAMES.map(() => "fulfilled"));
  assert.equal(result.before, false);
  assert.equal(result.after, true);
  assert.equal(result.nonCachedCount, NAMES.length);
  assert.deepEqual(result.restored, NAMES);
  assert.equal(result.freshSignal, true);
});



test("pending public excerpts do not postpone general tools, services or readiness", () => {
  const runner = `
    import assert from "node:assert/strict";
    import { registerHooks } from "node:module";

    const content = "./assets/js/webmcp-public-content.mjs";
    const contentUrl = import.meta.resolve(content);
    const { promise, resolve } = Promise.withResolvers();
    globalThis.excerptsGate = promise;
    registerHooks({
      load(url, context, nextLoad) {
        const loaded = nextLoad(url, context);
        if (url !== contentUrl) return loaded;
        return { ...loaded, source: "await globalThis.excerptsGate;\\n" + String(loaded.source) };
      },
    });

    const tools = new Map();
    let ready;
    globalThis.document = {
      documentElement: { lang: "en" }, location: { pathname: "/en/services/" },
      modelContext: {
        registerTool(tool) { tools.set(tool.name, tool); },
        waitForToolsUntil(pending) { ready = pending; },
      },
    };
    globalThis.window = { isSecureContext: true, addEventListener() {} };
    const entry = await import("./assets/js/webmcp.js");
    await ready;
    const outcomes = await entry.webMCPRegistrations;
    assert.equal(outcomes.length, 13);
    assert.ok(outcomes.every(({ status }) => status === "fulfilled"));
    assert.equal(tools.size, 13);
    assert.ok(tools.has("getServices"));
    assert.ok(tools.has("getArticleDetails"));
    const draft = tools.get("generateContactDraft");
    assert.deepEqual(draft.annotations, {
      readOnlyHint: true, consequentialHint: false, untrustedContentHint: true, debugging: false,
    });
    const controller = new AbortController();
    controller.abort();
    const input = { serviceId: "architecture-review", summary: "Discuss boundaries." };
    assert.throws(() => draft.execute(input, { signal: controller.signal }), { name: "AbortError" });
    assert.match(draft.execute(input).notice, /send the email manually/);

    const resume = tools.get("getResume");
    const project = tools.get("getProjectDetails");
    const beforeResume = resume.execute({});
    const beforeProject = project.execute({ projectId: "adr-guard" }).project;
    assert.match(beforeResume.htmlUrl, /en\\/resume\\/$/);
    assert.equal(beforeResume.experience, undefined);
    assert.equal(beforeProject.context, undefined);

    resolve();
    await import(content);
    const afterResume = resume.execute({});
    const afterProject = project.execute({ projectId: "adr-guard" }).project;
    assert.equal(afterResume.htmlUrl, beforeResume.htmlUrl);
    assert.equal(afterResume.pdfUrl, beforeResume.pdfUrl);
    assert.ok(afterResume.experience.length);
    assert.equal(afterProject.caseStudyUrl, beforeProject.caseStudyUrl);
    assert.ok(afterProject.context);
    assert.equal(tools.size, 13);
  `;
  execFileSync(process.execPath, ["--input-type=module", "--eval", runner],
    { cwd: ROOT, encoding: "utf8", timeout: 5000 });
});

test("authorial lookup follows the stable edition ID and projects only published public metadata", () => {
  const catalog = JSON.parse(read("assets/data/authorial-articles.json"));
  assert.equal(ARTICLES.length, catalog.length);
  for (const article of ARTICLES) {
    assert.equal(article.status, "published");
    const card = catalog.find(({ id }) => id === article.id);
    const html = read(card.url.slice(1) + "index.html");
    assert.ok(html.includes('<link rel="canonical" href="' + SITE_URL + card.url + '">'));
    assert.ok(html.includes('<time datetime="' + article.publishedAt + '">'));
    assert.equal(article.tagLabels.length, card.tags.length);
    for (const label of article.tagLabels) assert.ok(cleanHtml(html).includes(label));
    const page = article.language === "en" ? "pt-BR" : "en";
    const { execute, outputSchema } = tools(page).find(({ name }) => name === "getArticleDetails");
    const result = execute({ articleId: article.id });
    assert.deepEqual(result, {
      language: card.language,
      article: {
        id: card.id, title: card.title, description: card.description, tags: card.tags,
        url: SITE_URL + card.url, language: card.language, publishedAt: article.publishedAt,
        summary: card.description,
      },
    });
    assert.ok(matchesSchema(result, outputSchema));
    const wrongLocale = execute({ articleId: article.id, language: page });
    expectError(wrongLocale, "ARTICLE_NOT_FOUND", page);
    assert.ok(matchesSchema(wrongLocale, outputSchema));
  }

  const [{ id, ...article }] = ARTICLES;
  const draft = { ...article, id: "unpublished-edition", status: "draft" };
  const lookup = createPortfolioTools(article.language, [draft]).at(-1);
  const missing = lookup.execute({ articleId: draft.id });
  expectError(missing, "ARTICLE_NOT_FOUND", article.language);
  assert.ok(matchesSchema(missing, lookup.outputSchema));
  assert.ok(!("availableIds" in missing));
  expectError(lookup.execute({ articleId: " " }), "INVALID_INPUT", article.language);
  const broken = createPortfolioTools(article.language, [{ ...article, id, publishedAt: "invalid" }]).at(-1);
  const safe = broken.execute({ articleId: id });
  expectError(safe, "INTERNAL_ERROR", article.language);
  assert.ok(matchesSchema(safe, broken.outputSchema));
  assert.ok(!JSON.stringify(safe).includes("invalid"));
});

test("authorial search combines terms across fields and accepts localized tags or stable IDs", () => {
  const cases = [
    ["pt-BR", " C#   OUTBOX domInIo ", "Eventos de dominio", "domain-events-pt"],
    ["en", "writing   Outbox C#", "Domain events", "domain-events-en"],
    ["es-419", "NEGOCIO transaccional C#", "Eventos de Dominio", "domain-events-es"],
  ];
  for (const [language, query, tag, id] of cases) {
    const results = call("pt-BR", "searchArticles", { language, query, tag });
    assert.deepEqual(results.articles.map((item) => item.id), [id]);
    assert.deepEqual(call("pt-BR", "searchArticles", { language, query, tag: "domain-events" }), results);
    const limited = call(language, "searchArticles", { limit: 1 });
    assert.equal(limited.total, ARTICLES.filter((item) => item.language === language).length);
    assert.equal(limited.articles.length, 1);
    assert.equal(call(language, "searchArticles", { query: query + " missing" }).total, 0);
  }
});

test("article lookup documents the edition language and preserves discovery on the legacy catalog", () => {
  for (const locale of SUPPORTED_LANGUAGES) {
    const expected = MESSAGES[locale].parameters;
    for (const tool of tools(locale)) {
      assert.equal(tool.inputSchema.properties.language.description,
        tool.name === "getArticleDetails" ? expected.articleLanguage : expected.language);
    }
    assert.match(expected.articleLanguage, /articleId/);
  }

  const legacy = ARTICLES.map(({ publishedAt, tagLabels, ...row }) => row);
  const available = createPortfolioTools("pt-BR", legacy, null);
  assert.deepEqual(available.map(({ name }) => name), NAMES.filter((name) => name !== "getArticleDetails"));
  const find = (name) => available.find((tool) => tool.name === name);
  const search = find("searchArticles").execute({ tag: "domain-events" });
  assert.ok(search.articles.some(({ id }) => id === "domain-events-pt"));

  const project = find("getProjectDetails");
  const projectResult = project.execute({ projectId: PROJECTS[0].id });
  assert.deepEqual(projectResult.project, projectSummary(PROJECTS[0], "pt-BR"));
  assert.ok(matchesSchema(projectResult, project.outputSchema));
  const resume = find("getResume");
  const resumeResult = resume.execute({});
  assert.equal(resumeResult.htmlUrl, SITE_URL + "/curriculo/");
  assert.equal(resumeResult.pdfUrl, SITE_URL + "/curriculo/rodrigo-de-oliveira.pdf");
  assert.equal(Object.hasOwn(resumeResult, "experience"), false);
  assert.ok(matchesSchema(resumeResult, resume.outputSchema));
});

test("native execution cancellation remains an AbortError and normal calls are still available", () => {
  const controller = new AbortController();
  controller.abort();
  for (const tool of tools("en")) {
    assert.throws(() => tool.execute({}, { signal: controller.signal }), { name: "AbortError" });
  }
  assert.equal(tools("en").find(({ name }) => name === "getResume").execute({}, null).language, "en");
});

test("readiness waits for pending registrations, isolates failures and resets after pagehide", async () => {
  const { promise, resolve } = Promise.withResolvers();
  const ready = [];
  const seen = [];
  const view = new EventTarget();
  view.isSecureContext = true;
  const [first, second, late] = tools("en");
  const registry = createWebMCPRegistry({
    documentElement: { lang: "en" },
    modelContext: {
      waitForToolsUntil(settled) { ready.push(settled); },
      registerTool(tool, { signal }) {
        seen.push({ name: tool.name, signal, annotations: tool.annotations });
        if (tool.name === first.name && seen.length === 1) return promise;
        if (tool.name === second.name) throw Error("registration denied");
      },
    },
  }, view);

  const pending = registry.registerTool(first);
  assert.equal(registry.registerTool({ ...first, title: "Duplicate definition" }), pending);
  const registrations = Promise.allSettled([pending, registry.registerTool(second)]);
  registry.waitForToolsUntil(registrations);
  assert.equal(ready.length, 1);
  const stillPending = Symbol();
  assert.equal(await Promise.race([ready[0], Promise.resolve(stillPending)]), stillPending);
  assert.deepEqual(seen.map(({ name }) => name), [first.name, second.name]);
  assert.deepEqual(seen[0].annotations, {
    readOnlyHint: true, consequentialHint: false, untrustedContentHint: false, debugging: false,
  });

  view.dispatchEvent(new Event("pagehide"));
  await ready[0];
  assert.ok(seen[0].signal.aborted);
  await assert.rejects(registry.registerTool(late), /no longer active/);

  const restore = new Event("pageshow");
  Object.defineProperty(restore, "persisted", { value: true });
  view.dispatchEvent(restore);
  view.dispatchEvent(restore);
  assert.equal(ready.length, 2);
  assert.deepEqual((await registrations).map(({ status }) => status), ["rejected", "rejected"]);
  await ready[1];
  resolve();
  assert.deepEqual(seen.slice(2).map(({ name }) => name), [first.name, second.name, late.name]);
  assert.ok(seen.slice(2).every(({ signal }) => signal === seen[2].signal && !signal.aborted));
  registry.dispose();
  assert.ok(seen[2].signal.aborted);
});

test("a failing native readiness hook does not stop registrations", async () => {
  const hooks = [
    () => { throw Error("readiness unavailable"); },
    () => Promise.reject(Error("readiness denied")),
  ];
  for (const waitForToolsUntil of hooks) {
    const view = new EventTarget();
    view.isSecureContext = true;
    const registry = createWebMCPRegistry({
      documentElement: { lang: "en" },
      modelContext: { waitForToolsUntil, registerTool: (tool) => tool.name },
    }, view);
    const pending = registry.registerTool(tools("en")[0]);
    registry.waitForToolsUntil(pending);
    assert.equal(await pending, "getProfile");
    registry.dispose();
  }
});

test("trilingual WebMCP guides and Pages packaging contract stay discoverable", () => {
  const pt = read("docs/webmcp.pt-BR.md");
  const en = read("docs/webmcp.en.md");
  const es = read("docs/webmcp.es-419.md");
  const readmePt = read("README.md");
  const readmeEn = read("README.en.md");
  const readmeEs = read("README.es.md");
  const automation = read(".github/AUTOMATION.md");
  const assembler = read(".github/scripts/assemble-site.py");

  for (const name of NAMES) {
    assert.ok(pt.includes(name), "PT documentation must cover " + name);
    assert.ok(en.includes(name), "EN documentation must cover " + name);
    assert.ok(es.includes(name), "ES documentation must cover " + name);
  }
  for (const language of SUPPORTED_LANGUAGES) {
    assert.ok(pt.includes(language) && en.includes(language) && es.includes(language));
  }
  assert.ok(readmePt.includes("docs/webmcp.pt-BR.md"));
  assert.ok(readmeEn.includes("docs/webmcp.en.md"));
  assert.ok(readmeEs.includes("docs/webmcp.es-419.md"));
  assert.ok(automation.includes("../docs/webmcp.pt-BR.md"));
  assert.ok(automation.includes("../docs/webmcp.en.md"));
  assert.ok(automation.includes("../docs/webmcp.es-419.md"));
  assert.ok(pt.includes("node --test .github/scripts/test-webmcp.mjs"));
  assert.ok(en.includes("node --test .github/scripts/test-webmcp.mjs"));
  assert.ok(es.includes("node --test .github/scripts/test-webmcp.mjs"));

  assert.ok(assembler.includes('"assets"'), "Pages allowlist must include WebMCP assets");
  for (const doc of ["webmcp.pt-BR.md", "webmcp.en.md", "webmcp.es-419.md"]) {
    assert.ok(assembler.includes('"' + doc + '"'));
  }
  assert.ok(assembler.includes('"en"') && assembler.includes('"es"'));
});
