import { PROJECTS, PROFILES, SITE_URL, SKILLS, projectSummary } from "./webmcp-data.mjs";
import { MESSAGES, SUPPORTED_LANGUAGES, pageLanguage, resolveLanguage } from "./webmcp-i18n.mjs";
import { ARTICLES, ARTICLE_SEARCH_REVISIONS } from "./webmcp-articles-data.mjs";

// Discovery and legacy responses can proceed while the optional excerpts load.
let publicContent = null;
import("./webmcp-public-content.mjs").then(({ default: content }) => {
  publicContent = content;
}, () => {});

const RESUME_ROUTES = { "pt-BR": "/curriculo/", en: "/en/resume/", "es-419": "/es/curriculo/" };

const string = { type: "string", minLength: 1 };
const uri = { ...string, format: "uri" };
const language = { type: "string", enum: [...SUPPORTED_LANGUAGES] };
const total = { type: "integer", minimum: 0 };
const array = (items) => ({ type: "array", items });
const object = (properties, required = Object.keys(properties)) => ({
  type: "object", properties, required, additionalProperties: false,
});

const project = {
  id: string,
  name: string,
  description: string,
  technologies: array(string),
  repositoryUrl: uri,
  caseStudyUrl: uri,
};
const article = {
  id: string,
  title: string,
  description: string,
  tags: array(string),
  url: uri,
};
const yearMonth = { type: "string", pattern: "^\\d{4}(?:-(?:0[1-9]|1[0-2]))?$" };
const period = object({ start: yearMonth, end: { oneOf: [yearMonth, { type: "null" }] } });
const role = object({ title: string, period, summary: string });

function errorSchema(codes, extra = {}) {
  return object({
    language,
    error: object({ code: { type: "string", enum: codes }, message: string }),
    ...extra,
  });
}

function output(properties, { required = Object.keys(properties), errors = [] } = {}) {
  return {
    type: "object",
    oneOf: [
      object({ language, ...properties }, ["language", ...required]),
      errorSchema(["INVALID_INPUT", "UNSUPPORTED_LANGUAGE", "INTERNAL_ERROR"]),
      ...errors,
    ],
  };
}

const OUTPUT_SCHEMAS = {
  getProfile: output({
    name: string, role: string, summary: string, careerHighlights: array(string),
    experienceYearsMinimum: total, websiteUrl: uri,
  }),
  getSkills: output({ skills: array(string), sourceUrl: uri }),
  searchProjects: output({ total, projects: array(object(project)) }),
  getProjectDetails: output({
    project: object({
      ...project,
      context: string,
      challenges: array(string),
      architecturalDecisions: array(string),
      results: array(string),
    }, Object.keys(project)),
  }, { errors: [errorSchema(["PROJECT_NOT_FOUND"], { availableIds: array(string) })] }),
  getResume: output({
    availableLanguages: array(language),
    htmlUrl: uri,
    pdfUrl: uri,
    note: string,
    experience: array(object({
      company: string, period, roles: array(role), summary: string,
    }, ["company", "period", "roles"])),
    education: array(object({ degree: string, institution: string, year: total })),
    skills: object({
      focusAreas: array(string),
      technologies: array(object({ category: string, description: string })),
    }),
  }, { required: ["availableLanguages", "htmlUrl", "pdfUrl", "note"] }),
  getContactInfo: output({
    email: { ...string, format: "email" }, linkedInUrl: uri, githubUrl: uri, websiteUrl: uri,
  }),
  searchArticles: output({ total, articles: array(object(article)) }),
  getArticleDetails: output({
    article: object({
      ...article, language, publishedAt: { ...string, format: "date" }, summary: string,
    }),
  }, { errors: [errorSchema(["ARTICLE_NOT_FOUND"])] }),
};

/** Validate the JSON Schema vocabulary used by the portfolio tool contracts. */
export function matchesSchema(value, schema) {
  if (schema.oneOf) {
    return schema.oneOf.filter((branch) => matchesSchema(value, branch)).length === 1;
  }
  if (schema.enum && !schema.enum.includes(value)) return false;
  switch (schema.type) {
    case "object":
      return value !== null && typeof value === "object" && !Array.isArray(value) &&
        (schema.required ?? []).every((key) => Object.hasOwn(value, key)) &&
        Object.entries(value).every(([key, item]) => Object.hasOwn(schema.properties, key) &&
          matchesSchema(item, schema.properties[key]));
    case "array":
      return Array.isArray(value) && value.every((item) => matchesSchema(item, schema.items));
    case "string": {
      if (typeof value !== "string") return false;
      const length = [...value].length;
      if (length < (schema.minLength ?? 0) || length > (schema.maxLength ?? Infinity) ||
          (schema.pattern && !new RegExp(schema.pattern, "u").test(value))) return false;
      if (schema.format === "uri") return URL.canParse(value);
      if (schema.format === "email") return /^[^@\s]+@[^@\s]+\.[^@\s]+$/u.test(value);
      if (schema.format === "date") {
        const date = new Date(value);
        return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
      }
      return true;
    }
    case "integer":
      return Number.isInteger(value) && value >= (schema.minimum ?? -Infinity) && value <= (schema.maximum ?? Infinity);
    case "null":
      return value === null;
    default:
      return false;
  }
}


const READ_ONLY = Object.freeze({
  readOnlyHint: true,
  consequentialHint: false,
  untrustedContentHint: false,
  debugging: false,
  // Preserve the existing definition metadata for consumers of the JS module.
  idempotentHint: true,
  openWorldHint: false,
});

export function normalized(value = "") {
  return value.normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();
}

export { array, object, output, READ_ONLY, string, uri };

function failure(language, code, message) {
  return { language, error: { code, message } };
}

function urlFor(language) {
  return SITE_URL + (language === "en" ? "/en/" : language === "es-419" ? "/es/" : "/");
}

function articleSummary({ id, title, description, tags, url }) {
  return { id, title, description, tags: [...tags], url: SITE_URL + url };
}

const articleSearchImports = {
  "pt-BR": (retry) => retry ? import("./authorial-search-pt-br.mjs#retry-" + retry) : import("./authorial-search-pt-br.mjs"),
  en: (retry) => retry ? import("./authorial-search-en.mjs#retry-" + retry) : import("./authorial-search-en.mjs"),
  "es-419": (retry) => retry ? import("./authorial-search-es-419.mjs#retry-" + retry) : import("./authorial-search-es-419.mjs"),
};
const articleSearchAttempts = new Map();
const ARTICLE_SEARCH_RETRY_DELAY_MS = 5000;

function loadArticleSearchIndex(language) {
  const revision = ARTICLE_SEARCH_REVISIONS[language];
  if (!revision) return Promise.resolve(null);
  const previous = articleSearchAttempts.get(language);
  if (previous && (previous.failedAt === undefined || globalThis.navigator?.onLine === false ||
      performance.now() - previous.failedAt < ARTICLE_SEARCH_RETRY_DELAY_MS)) {
    return previous.result;
  }

  // A distinct fragment retries the module without changing its HTTP cache key.
  const attempt = { retry: previous ? previous.retry + 1 : 0 };
  const fallback = () => {
    attempt.failedAt = performance.now();
    return null;
  };
  attempt.result = articleSearchImports[language](attempt.retry).then((index) => {
    if (index.version !== 1 || index.language !== language || index.revision !== revision) return fallback();
    return index.records;
  }, fallback);
  articleSearchAttempts.set(language, attempt);
  return attempt.result;
}

function articleSearch(articles, input, language, terms, records) {
  const tag = normalized(input.tag);
  const metadataMatches = [];
  const contentMatches = [];
  for (const article of articles) {
    if (article.status !== "published" || article.language !== language) continue;
    const tags = [...article.tags, ...(article.tagLabels ?? [])].map(normalized);
    if (tag && !tags.includes(tag)) continue;
    const metadata = [normalized(article.title), normalized(article.description), ...tags];
    const matchesMetadata = (term) => metadata.some((field) => field.includes(term));
    const unmatched = terms.filter((term) => !matchesMetadata(term));
    if (!unmatched.length) {
      metadataMatches.push(article);
      continue;
    }
    const passages = records?.[article.url]?.[1];
    if (!Array.isArray(passages)) continue;
    const body = passages.flatMap((passage) => Array.isArray(passage) &&
      typeof passage[1] === "string" && typeof passage[2] === "string"
      ? [normalized(passage[1]), normalized(passage[2])] : []);
    if (unmatched.every((term) => body.some((field) => field.includes(term)))) contentMatches.push(article);
  }
  const matches = [...metadataMatches, ...contentMatches];
  return { language, total: matches.length, articles: matches.slice(0, input.limit ?? 20).map(articleSummary) };
}

function searchIndexWithSignal(pending, signal) {
  if (!signal) return pending;
  signal.throwIfAborted();
  let cancel;
  const aborted = new Promise((_, reject) => {
    cancel = () => reject(signal.reason);
    signal.addEventListener("abort", cancel, { once: true });
  });
  return Promise.race([pending, aborted]).finally(() => signal.removeEventListener("abort", cancel));
}

export function createBrowserPortfolioTools(language) {
  return createPortfolioTools(language, ARTICLES, undefined, loadArticleSearchIndex);
}

/** Build tool definitions in the page locale. Calls can select a response locale. */
export function createPortfolioTools(pageLocale = "pt-BR", articles = ARTICLES, content, loadSearchIndex) {
  const page = pageLanguage(pageLocale);
  const text = MESSAGES[page];
  const getContent = () => content === undefined ? publicContent : content;

  function definition(name, properties, required, run) {
    const inputSchema = {
      type: "object",
      properties: {
        language: {
          type: "string",
          enum: [...SUPPORTED_LANGUAGES],
          description: name === "getArticleDetails" ? text.parameters.articleLanguage : text.parameters.language,
        },
        ...properties,
      },
      ...(required.length ? { required } : {}),
      additionalProperties: false,
    };
    const outputSchema = OUTPUT_SCHEMAS[name];
    const invalidInput = (language) =>
      failure(language, "INVALID_INPUT", MESSAGES[language].invalidInput + " " + name + ".");

    return {
      name, title: text.titles?.[name], description: text.tools[name],
      inputSchema, outputSchema, annotations: READ_ONLY,
      execute(input = {}, options) {
        const signal = options?.signal;
        signal?.throwIfAborted();
        let language = page;
        const internalError = () =>
          failure(language, "INTERNAL_ERROR", MESSAGES[language].internalError);
        const validateOutput = (result) => matchesSchema(result, outputSchema) ? result : internalError();
        try {
          if (!input || typeof input !== "object" || Array.isArray(input) ||
              Object.keys(input).some((key) => !Object.hasOwn(inputSchema.properties, key))) {
            return invalidInput(page);
          }

          language = resolveLanguage(input.language, page);
          if (!language) return failure(page, "UNSUPPORTED_LANGUAGE", text.invalidLanguage);
          // Direct JavaScript calls can explicitly pass undefined for optional fields.
          const args = Object.fromEntries(Object.entries(input).filter(([, value]) => value !== undefined));
          if (!matchesSchema(args, inputSchema)) return invalidInput(language);
          const result = run(args, language, signal);
          if (result instanceof Promise) return result.then(validateOutput, () => {
            signal?.throwIfAborted();
            return internalError();
          });
          return validateOutput(result);
        } catch {
          if (signal?.aborted) signal.throwIfAborted();
        }
        return internalError();
      },
    };
  }

  const tools = [
    definition("getProfile", {}, [], (_, language) => ({
      language,
      ...PROFILES[language],
      careerHighlights: [...PROFILES[language].careerHighlights],
      experienceYearsMinimum: 20,
      websiteUrl: urlFor(language),
    })),
    definition("getSkills", {}, [], (_, language) => ({
      language, skills: [...SKILLS[language]], sourceUrl: urlFor(language),
    })),
    definition("searchProjects", {
      query: { type: "string", maxLength: 120, description: text.parameters.query },
      technology: { type: "string", maxLength: 80, description: text.parameters.technology },
      limit: { type: "integer", minimum: 1, maximum: 7, description: text.parameters.limit },
    }, [], (input, language) => {
      const query = normalized(input.query);
      const technology = normalized(input.technology);
      // Project search has always matched across all locales.
      const matches = PROJECTS.filter((project) => {
        const localized = SUPPORTED_LANGUAGES.map((code) => projectSummary(project, code));
        const tags = localized.flatMap((item) => item.technologies).map(normalized);
        const searchable = normalized([
          project.name, ...localized.map((item) => item.description), ...tags,
        ].join(" "));
        return (!query || searchable.includes(query)) &&
          (!technology || tags.some((tag) => tag.includes(technology)));
      });

      return {
        language,
        total: matches.length,
        projects: matches.slice(0, input.limit ?? 7).map((project) => projectSummary(project, language)),
      };
    }),
    definition("getProjectDetails", {
      projectId: { type: "string", maxLength: 80, pattern: "\\S", description: text.parameters.projectId },
    }, ["projectId"], (input, language) => {
      const project = PROJECTS.find((item) => item.id === normalized(input.projectId));
      return project
        ? { language, project: { ...projectSummary(project, language), ...structuredClone(getContent()?.caseStudies?.[language]?.[project.id]) } }
        : {
            ...failure(language, "PROJECT_NOT_FOUND", MESSAGES[language].projectNotFound),
            availableIds: PROJECTS.map((item) => item.id),
          };
    }),
    definition("getResume", {}, [], (_, language) => {
      const { route = RESUME_ROUTES[language], ...resume } = getContent()?.resumes?.[language] ?? {};
      return {
        language,
        availableLanguages: [...SUPPORTED_LANGUAGES],
        htmlUrl: SITE_URL + route,
        pdfUrl: SITE_URL + route + "rodrigo-de-oliveira.pdf",
        note: MESSAGES[language].resumeNote,
        ...structuredClone(resume),
      };
    }),
    definition("getContactInfo", {}, [], (_, language) => ({
      language,
      email: "rodrigodotnet@outlook.com",
      linkedInUrl: "https://www.linkedin.com/in/rodri-oliveira-dev",
      githubUrl: "https://github.com/rodri-oliveira-dev",
      websiteUrl: urlFor(language),
    })),
    definition("searchArticles", {
      query: { type: "string", maxLength: 120, description: text.parameters.articleQuery },
      tag: { type: "string", maxLength: 80, description: text.parameters.articleTag },
      limit: { type: "integer", minimum: 1, maximum: 20, description: text.parameters.articleLimit },
    }, [], (input, language, signal) => {
      const terms = normalized(input.query).split(/\s+/u).filter(Boolean);
      if (!terms.length || !loadSearchIndex) return articleSearch(articles, input, language, terms);
      return searchIndexWithSignal(loadSearchIndex(language), signal).then((records) => {
        signal?.throwIfAborted();
        return articleSearch(articles, input, language, terms, records);
      });
    }),
  ];
  // A legacy catalog remains usable for search while its published dates are unavailable.
  if (!text.tools.getArticleDetails ||
      articles.some((article) => article.status === "published" && article.publishedAt === undefined)) {
    return tools;
  }

  tools.push(definition("getArticleDetails", {
    articleId: { type: "string", pattern: "\\S", description: text.parameters.articleId },
  }, ["articleId"], (input, language) => {
    const articleId = input.articleId.trim();
    const article = articles.find((item) =>
      item.status === "published" && item.id === articleId &&
      (input.language === undefined || item.language === language));
    if (!article) return failure(language, "ARTICLE_NOT_FOUND", MESSAGES[language].articleNotFound);
    return {
      language: article.language,
      article: {
        ...articleSummary(article),
        language: article.language,
        publishedAt: article.publishedAt,
        summary: article.description,
      },
    };
  }));
  return tools;
}
