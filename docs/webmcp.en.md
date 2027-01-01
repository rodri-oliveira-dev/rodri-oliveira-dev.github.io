# Portfolio WebMCP integration (English)

**English** | [Português (Brasil)](webmcp.pt-BR.md) | [Español (América Latina)](webmcp.es-419.md)

## Purpose and scope

The site offers eight general read-only tools, five more on service pages, and five on the Engenharia .NET book pages. Tools register in a compatible browser tab using `document.modelContext.registerTool`. [WebMCP Imperative API](https://developer.chrome.com/docs/ai/webmcp/imperative-api)

- Tool descriptions follow the page locale in `pt-BR`, `en`, or `es-419`. General and service tools accept a different response language through `language`.
- Coverage includes homepages, case studies, resumes, services, the book, and original articles in all three locales.
- Public data ships with the site, including the book catalog and the original article index.
- Compatibility: if the WebMCP API is missing, or the page lacks a secure context, no tools are registered and the regular site still works.
- Resume: dedicated HTML and PDF documents are published in `pt-BR`, `en`, and `es-419`; `getResume` returns the document matching `language`.

**WebMCP is experimental.** It complements SEO, structured data, canonical links, the sitemap, and HTML navigation. Pages that register tools carry the public Chrome Origin Trial meta tag for `https://rodrioliveira.com:443`. Availability depends on the browser, version, and trial status. [Verify the Origin Trial in Chrome without flags](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/specs/webmcp-origin-trial.md#homologação-manual-no-chrome-devtools)

## Architecture

| File | Purpose |
| --- | --- |
| [`assets/js/webmcp.js`](../assets/js/webmcp.js) | Optional feature detection, registration, `pagehide` cleanup and automatic bfcache restoration |
| [`assets/js/webmcp-tools.mjs`](../assets/js/webmcp-tools.mjs) | Tool definitions, input and output schemas, validation and read-only operations |
| [`assets/js/webmcp-data.mjs`](../assets/js/webmcp-data.mjs) | Public projects, profile and skills in Portuguese, English and Spanish |
| [`assets/js/webmcp-i18n.mjs`](../assets/js/webmcp-i18n.mjs) | Tool descriptions, parameter help, localized errors and language negotiation |
| [`assets/js/webmcp-services.mjs`](../assets/js/webmcp-services.mjs) | Service queries and local contact draft generation |
| [`assets/js/webmcp-services-data.mjs`](../assets/js/webmcp-services-data.mjs) | Public service catalog and engagement approach in three locales |
| [`docs/contracts/webmcp-services.v1.json`](contracts/webmcp-services.v1.json) | Versioned JSON Schema contract v1.0.0 |
| [`docs/contracts/webmcp-contact-draft.v1.json`](contracts/webmcp-contact-draft.v1.json) | Contact draft input and output schemas v1.0.0 |
| [`docs/webmcp-services-contract.md`](webmcp-services-contract.md) | Full contract semantics, maintenance and versioning |
| [`.github/scripts/test-webmcp-services.mjs`](../.github/scripts/test-webmcp-services.mjs) | Contract, HTML parity, locale and simulated-browser lifecycle tests |
| [`.github/scripts/test-webmcp.mjs`](../.github/scripts/test-webmcp.mjs) | Contract, localization, lifecycle and HTML content-parity tests |
| [`.github/workflows/site-validation.yml`](../.github/workflows/site-validation.yml) | Runs tests in PR and `main` CI |
| [`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) | Checks WebMCP modules are included in the GitHub Pages artifact |

Each covered page loads `/assets/js/webmcp.js`. The service and book routes lazy-load their own module and register thirteen tools per route. Other covered pages expose the eight general tools. The integration uses native ES modules under the site's CSP.

## Public tools

| Tool | Arguments | Output |
| --- | --- | --- |
| `getProfile` | `language?` | Name, role, summary, five professional career highlights (`careerHighlights`), minimum years of experience, portfolio URL |
| `getSkills` | `language?` | Published technical skills |
| `searchProjects` | `query?`, `technology?`, `limit?`, `language?` | Total matches and project summaries with technologies and links |
| `searchArticles` | `query?`, `tag?`, `limit?`, `language?` | Published original articles in the requested language, with term and localized tag search, stable IDs and canonical URLs |
| `getArticleDetails` | `articleId`, `language?` | Published edition with title, description, publication date, tags, language, canonical URL and editorial summary |
| `getProjectDetails` | `projectId`, `language?` | Project summary, context, challenges, architectural decisions and documented results |
| `getResume` | `language?` | Localized HTML and PDF links, available languages, experience, education and skills from the public resume |
| `getContactInfo` | `language?` | Public email, LinkedIn, GitHub and website URLs |

### Additional tools on the services pages only

| Tool | Arguments | Output |
| --- | --- | --- |
| `getServices` | `language?` | Four professional services and engagement scope note |
| `getServiceDetails` | `serviceId`, `language?` | One service and possible outputs subject to the agreed scope |
| `getEngagementProcess` | `language?` | Introduction and three published work stages |
| `getConsultingContact` | `language?` | Public email, LinkedIn and initial outreach guidance |
| `generateContactDraft` | `serviceId`, `summary`, `language?`, `name?`, `email?` | Public recipient, subject, plain-text body, and instructions for sending it manually |

These tools operate without changing external state. Service IDs are `architecture-review`, `dotnet-modernization`, `apis-distributed-systems` and `technical-decision-support`. An unknown service returns `SERVICE_NOT_FOUND` and `availableIds`. For full JSON schemas and examples, see the [v1 services contract](webmcp-services-contract.md).

Tool names and JSON property names are stable in English. Descriptions and human-facing messages are localized.

The tool assembles a draft in the browser from the summary and any optional details the visitor chooses to provide. The page keeps those details within the call and its result. It does not log, store, or transmit them, launch an app, or change external state. Review the draft before sending it manually.

### Book tools

These tools are available at `/livros/engenharia-dotnet/`, `/en/books/engenharia-dotnet/`, and `/es/libros/engenharia-dotnet/`. Labels, descriptions, and errors follow the page locale. The work, chapter titles, and official study paths are in Brazilian Portuguese.

Open **WebMCP integration** below the download cards for a summary of the five capabilities and a link to this guide.

| Tool | Input | Response |
| --- | --- | --- |
| `getBookDetails` | Empty | Book identity, author, language, licenses, and canonical URLs |
| `searchBookChapters` | `query?`, `limit?` | Published chapters with ID, title, topic, and URL. Default limit 10, maximum 20. `total` counts all matches |
| `getBookStudyPaths` | Empty | Official guide and study paths with chapter IDs in published order |
| `getLatestBookRelease` | Empty | ID, date, and URL of the current edition. `edition` is `null` when unavailable |
| `getBookDownloadLinks` | Empty | Verified PDF and EPUB links, file size, and SHA-256 for the current edition. The list is empty when unavailable |

The tools use the same verified snapshot as the book page generator. Readers can open the links returned by the tools.

### Locale and error contract

- General and service tools accept `language`. Omitting it uses the page's `lang` value. An explicit `pt-BR`, `en`, or `es-419` overrides the page locale for that call. Any other locale returns `UNSUPPORTED_LANGUAGE`.
- The five book tools always use the page locale. An extra `language` field in a book tool call returns `INVALID_INPUT`.
- Invalid types, unexpected arguments and out-of-range inputs return `INVALID_INPUT`.
- An unknown project ID returns `PROJECT_NOT_FOUND` and a list of `availableIds`.
- Project search is case-insensitive, accent-insensitive and searches descriptions and technology tags in all three languages.
- `limit` is 1–7 (default 7); `query` is limited to 120 characters, and `technology` to 80.
- Handlers produce serializable JSON objects. Browser `executeTool()` may expose the serialized result as a string.

Sample tool request:

```json
{
  "tool": "searchProjects",
  "arguments": {
    "technology": ".NET",
    "language": "en",
    "limit": 3
  }
}
```

### Contracts and readiness

- General tools advertise localized titles, `inputSchema` and `outputSchema` covering success and errors. An internal failure returns `INTERNAL_ERROR` with a localized message.
- `searchArticles` matches terms across titles, descriptions, tags, and indexed article text regardless of case or accents. A text query loads the index for the requested language. Metadata matches come first and remain available when the index is missing. After a failure, another query can retry the index when the browser is online and at least five seconds have elapsed. The `tag` filter accepts a stable ID or localized label. `query` allows up to 120 characters, `tag` up to 80, and `limit` runs from 1 to 20 with a default of 20. `total` counts matches before the limit. Returned tags retain their stable IDs.
- `getArticleDetails` takes the `articleId` returned by search. The edition determines the language when `language` is omitted. An unknown ID, a draft or an explicit language mismatch returns `ARTICLE_NOT_FOUND`. `publishedAt` uses `YYYY-MM-DD`. `summary` reuses the published editorial description from the index.
- `getProjectDetails` adds `context`, `challenges`, `architecturalDecisions` and `results` to the `project` object. Resume dates in `period.start` and `period.end` retain the published year or month precision. `period.end: null` marks an ongoing role or employment.

When available, `document.modelContext.waitForToolsUntil()` signals completion of asynchronous registration. A bfcache restore uses a fresh registration signal. Execution cancellation uses the browser's `AbortSignal`. [API updates](https://developer.chrome.com/docs/ai/webmcp/updates)

On pages controlled by the current worker, WebMCP modules use the active revision's hashes. Tool registration proceeds while the excerpts load. Resume and project lookups return their original fields while the module is pending or if it fails. Subsequent calls include the excerpts as soon as they become available. If the catalog is still on the previous revision, search remains available and lookup by ID waits for the publication metadata.

## Automated verification

From the repository root:

```bash
node --test .github/scripts/test-webmcp.mjs
node --test .github/scripts/test-webmcp-services.mjs
node .github/scripts/test-site-i18n.cjs
```

The first suite verifies the general and book tools. The services suite checks five versioned tool definitions, all three locales, output schemas and errors, route-specific registration, browser lifecycle, and HTML parity. Both run with Node.js 24 in `Site validation`.

The GitHub Pages build verifies the general and services WebMCP modules are present in the `_site` static artifact. **Mocked tests do not prove real-browser compatibility.** Use the manual smoke test below in addition to CI.

## Additional manual smoke test for services pages

On a compatible Chrome version with experimental WebMCP enabled, visit `http://localhost:8000/servicos/`, `http://localhost:8000/en/services/` and `http://localhost:8000/es/servicios/` after starting the local server described below.

After each page loads, open DevTools:

```javascript
const context = document.modelContext;
const registered = await context.getTools();
console.log(registered.map((tool) => tool.name).sort());
const details = registered.find((tool) => tool.name === "getServiceDetails");
const result = await context.executeTool(details, {
  serviceId: "architecture-review",
  language: "en"
});
console.log(result);
const draft = registered.find((tool) => tool.name === "generateContactDraft");
const preview = await context.executeTool(draft, {
  serviceId: "architecture-review",
  summary: "Review the boundaries between two services."
});
console.log(typeof preview === "string" ? JSON.parse(preview) : preview);
```

Each services page should expose **thirteen tools** (eight general plus five services tools). The details call should describe the architecture review in English. On `/`, `/en/` and `/es/`, expect **eight general tools** only. Also exercise `getServices`, `getEngagementProcess`, `getConsultingContact`, `generateContactDraft` and a nonexistent service ID (`SERVICE_NOT_FOUND`). Verify that leaving a services page unregisters its tools and a bfcache restore re-registers them without duplicates.

**This is a manual native-browser acceptance test, not evidence supplied by the mock-based CI suite.** Browser flags, APIs and inspectors are experimental and version-dependent; consult the current official Chrome guidance.

## Optional local smoke test with an experimental flag

1. Use a Chrome version supporting experimental WebMCP, visit `chrome://flags/#enable-webmcp-testing`, enable the flag and relaunch. Browser availability and requirements can change; see [Chrome Developers: WebMCP](https://developer.chrome.com/docs/ai/webmcp).
2. Check out the PR branch. From the repository root, run `python3 -m http.server 8000` and visit `http://localhost:8000/`. Localhost is treated as a secure context. For English, visit `http://localhost:8000/en/`. Do not open the HTML directly with `file://`.
3. Open DevTools Console and evaluate `"modelContext" in document`. If `false`, the browser has not enabled WebMCP; that is not a site failure.
4. On a PT/EN/ES page, list the tools:

```javascript
const ctx = document.modelContext;
const available = await ctx.getTools();
available.map((tool) => ({
  name: tool.name,
  outputSchema: tool.outputSchema ?? null,
  sameDocument: (tool.source ?? tool.window) === window,
}));
```

Chrome 160 returns native `Tool` instances. Read attributes explicitly, use `source` with a fallback to `window` on older builds, and pass the original instance to `executeTool()`. Missing schemas and annotations may be `null`. To reproduce the native automated smoke test, use Playwright with `SITE_ORIGIN` pointing to the local preview, `WEBMCP_CHROME` pointing to the Chrome executable, and run `node .github/scripts/test-webmcp-native.cjs`. Record the version, available capabilities, and whether history navigation used bfcache.

Expected tools include `getProfile`, `getSkills`, `searchProjects`, `getProjectDetails`, `getResume`, `getContactInfo`, `searchArticles`, `getArticleDetails`.

5. Call a tool and override the response language:

```javascript
const search = available.find((tool) => tool.name === "searchProjects");
const output = await ctx.executeTool(search, {
  technology: ".NET",
  language: "en",
  limit: 3
});
console.log(output);
```

6. Repeat on `/en/` with `language: "pt-BR"` and on `/es/` with `language: "es-419"`. Verify the localized errors `UNSUPPORTED_LANGUAGE`, `INVALID_INPUT` and `PROJECT_NOT_FOUND` as well.
7. Verify that all eight tools are registered on PT/EN/ES pages. Navigate away to check that the former page's tools are released (`pagehide` aborts its signal), then navigate **Back**: when restored from bfcache (`pageshow.persisted`), all eight tools are registered again with a new signal.

If `getTools()` or `executeTool()` is not available in your browser's DevTools, use the [Model Context Tool Inspector](https://developer.chrome.com/docs/ai/webmcp) or the browser's equivalent inspector instead. Do not publish keys or change production settings just to run the smoke test. Enabling a local flag does not make WebMCP universally available to external agents.

On `/en/articles/`, search for the `Domain events` tag and pass a returned ID to `getArticleDetails`. Compare the date, URL and summary with the article page. Inspect `title` and `outputSchema` via `getTools()`. Record the Chrome version and whether `typeof ctx.waitForToolsUntil === "function"`.

## Maintenance

When changing a featured project in `index.html`, `en/index.html` or `es/index.html`, update `assets/js/webmcp-data.mjs` in the same PR. CI blocks drift in title, description, tags, repository URL or case-study link. Keep profile/skills consistent with the public JSON-LD. When the services HTML changes, update `assets/js/webmcp-services-data.mjs` in the same PR and run `node --test .github/scripts/test-webmcp-services.mjs`. Keep the versioned contract consistent and update sitemap `lastmod` for changes to site content. New tools must remain read-only, with PT-BR/EN/ES-419 descriptions, strict JSON Schemas and result/error tests.

Run `python3 .github/scripts/generate-webmcp-public-content.py` to regenerate resume data and selected case-study paragraphs marked with `data-webmcp-excerpt`. For published Markdown changes, run `python3 .github/scripts/build-authorial-site.py`. Verify the sitemap and regenerate the PWA revision after public module changes. [SDD](specs/webmcp-modernization.md)

References: [WebMCP overview](https://developer.chrome.com/docs/ai/webmcp), [Imperative API](https://developer.chrome.com/docs/ai/webmcp/imperative-api), [community draft specification](https://webmachinelearning.github.io/webmcp/).
