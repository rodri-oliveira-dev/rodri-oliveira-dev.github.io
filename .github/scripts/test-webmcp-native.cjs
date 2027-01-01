"use strict";

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const origin = process.env.SITE_ORIGIN || "http://127.0.0.1:8000";
const pages = [
  ["/", 8, "getProfile", {}, "pt-BR"],
  ["/en/", 8, "getProfile", {}, "en"],
  ["/es/", 8, "getProfile", {}, "es-419"],
  ["/servicos/", 13, "getServiceDetails", { serviceId: "architecture-review" }, "pt-BR"],
  ["/en/services/", 13, "getServiceDetails", { serviceId: "architecture-review" }, "en"],
  ["/es/servicios/", 13, "getServiceDetails", { serviceId: "architecture-review" }, "es-419"],
  ["/livros/engenharia-dotnet/", 13, "getBookDetails", {}, "pt-BR"],
  ["/en/books/engenharia-dotnet/", 13, "getBookDetails", {}, "en"],
  ["/es/libros/engenharia-dotnet/", 13, "getBookDetails", {}, "es-419"],
];
const bodyTerms = { "pt-BR": "discussao", en: "aggregates", "es-419": "desacoplamiento" };

async function inspect(page, count, name, input) {
  return page.evaluate(async ({ count, name, input }) => {
    const context = document.modelContext;
    const deadline = performance.now() + 10000;
    let registered;
    let tool;
    do {
      registered = await context.getTools();
      tool = registered.find((candidate) => candidate.name === name);
      if (registered.length === count && tool) break;
      await new Promise((resolve) => setTimeout(resolve, 100));
    } while (performance.now() < deadline);
    if (registered.length !== count || !tool) {
      throw new Error(`Expected ${name} among ${count} tools, saw ${registered.map((candidate) => candidate.name).join(", ")}`);
    }
    const source = tool.source ?? tool.window;
    const result = await context.executeTool(tool, input);
    const output = typeof result === "string" ? JSON.parse(result) : result;
    return {
      count: registered.length,
      unique: new Set(registered.map((candidate) => candidate.name)).size,
      interfaceName: Object.getPrototypeOf(tool).constructor.name,
      source: source === window,
      sourceProperty: "source" in tool,
      outputSchema: tool.outputSchema != null,
      readiness: typeof context.waitForToolsUntil === "function",
      language: output.language,
      bookLanguage: output.book?.bookLanguage,
      articleIds: output.articles?.map(({ id }) => id),
      error: output.error?.code,
    };
  }, { count, name, input });
}

async function main() {
  const url = new URL(origin);
  assert.ok(["127.0.0.1", "localhost", "[::1]"].includes(url.hostname), "Use an isolated loopback preview");
  const browser = await chromium.launch({
    executablePath: process.env.WEBMCP_CHROME,
    args: ["--enable-features=WebMCP,WebMCPTesting"],
    ignoreDefaultArgs: ["--disable-back-forward-cache"],
  });
  try {
    const version = browser.version();
    console.log(`Chrome ${version}`);
    const page = await browser.newPage();
    await page.addInitScript(() => {
      window.addEventListener("pageshow", (event) => { window.webmcpRestored = event.persisted; });
    });
    for (const [route, count, name, input, language] of pages) {
      await page.goto(new URL(route, origin).href);
      const capability = await page.evaluate(() => ({
        secure: isSecureContext,
        register: typeof document.modelContext?.registerTool,
        discover: typeof document.modelContext?.getTools,
        execute: typeof document.modelContext?.executeTool,
      }));
      assert.deepEqual(capability, { secure: true, register: "function", discover: "function", execute: "function" });
      const rejected = await page.evaluate(async () => {
        const entry = await import("/assets/js/webmcp.js");
        const outcomes = await entry.webMCPRegistrations;
        return outcomes.filter(({ status }) => status === "rejected").map(({ reason }) => String(reason));
      });
      assert.deepEqual(rejected, [], route);
      const seen = await inspect(page, count, name, input);
      assert.equal(seen.count, count, route);
      assert.equal(seen.unique, count, route);
      assert.equal(seen.source, true, route);
      assert.equal(seen.language, language, route);
      assert.equal(seen.error, undefined, route);
      if (name === "getBookDetails") assert.equal(seen.bookLanguage, "pt-BR", route);
      if (name === "getProfile") {
        const textSearch = await inspect(page, count, "searchArticles", {
          query: bodyTerms[language], tag: "domain-events",
        });
        assert.ok(textSearch.articleIds.includes(`domain-events-architectural-perspective-${language.slice(0, 2)}`), route);
      }
      if (version.startsWith("160.")) {
        assert.equal(seen.interfaceName, "Tool", route);
        assert.equal(seen.sourceProperty, true, route);
        assert.equal(seen.outputSchema, true, route);
        assert.equal(seen.readiness, true, route);
      }
      console.log(`${route} ${count} tools · ${seen.interfaceName} · source=${seen.sourceProperty} · outputSchema=${seen.outputSchema} · readiness=${seen.readiness}`);
    }
    await page.goto(new URL("/es/", origin).href);
    await page.goBack({ waitUntil: "commit" });
    const previous = pages.at(-1);
    const restored = await inspect(page, previous[1], previous[2], previous[3]);
    assert.equal(restored.unique, previous[1]);
    console.log(`History returned ${restored.unique} tools · bfcache=${await page.evaluate(() => window.webmcpRestored === true)}`);
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
