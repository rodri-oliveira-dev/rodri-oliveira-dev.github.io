import { PROJECTS, PROFILES, SITE_URL, SKILLS, projectSummary } from "./webmcp-data.mjs";
import { MESSAGES, SUPPORTED_LANGUAGES, pageLanguage, resolveLanguage } from "./webmcp-i18n.mjs";
import { ARTICLES } from "./webmcp-articles-data.mjs";
import publicContent from "./webmcp-public-content.mjs";
import { matchesSchema, OUTPUT_SCHEMAS } from "./webmcp-schemas.mjs";

const READ_ONLY = Object.freeze({
  readOnlyHint: true,
  consequentialHint: false,
  untrustedContentHint: false,
  debugging: false,
  // Preserve the existing definition metadata for consumers of the JS module.
  idempotentHint: true,
  openWorldHint: false,
});

function normalized(value = "") {
  return value.normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();
}

function failure(language, code, message) {
  return { language, error: { code, message } };
}

function urlFor(language) {
  return SITE_URL + (language === "en" ? "/en/" : language === "es-419" ? "/es/" : "/");
}

function articleSummary({ id, title, description, tags, url }) {
  return { id, title, description, tags: [...tags], url: SITE_URL + url };
}

/** Build tool definitions in the page locale. Calls can select a response locale. */
export function createPortfolioTools(pageLocale = "pt-BR", articles = ARTICLES) {
  const page = pageLanguage(pageLocale);
  const text = MESSAGES[page];

  function definition(name, properties, required, run) {
    const inputSchema = {
      type: "object",
      properties: {
        language: {
          type: "string",
          enum: [...SUPPORTED_LANGUAGES],
          description: text.parameters.language,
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
      name, title: text.titles[name], description: text.tools[name],
      inputSchema, outputSchema, annotations: READ_ONLY,
      execute(input = {}, options) {
        const signal = options?.signal;
        signal?.throwIfAborted();
        let language = page;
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
          const result = run(args, language);
          if (matchesSchema(result, outputSchema)) return result;
        } catch {
          if (signal?.aborted) signal.throwIfAborted();
        }
        return failure(language ?? page, "INTERNAL_ERROR", MESSAGES[language ?? page].internalError);
      },
    };
  }

  return [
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
        ? { language, project: { ...projectSummary(project, language), ...structuredClone(publicContent.caseStudies[language][project.id]) } }
        : {
            ...failure(language, "PROJECT_NOT_FOUND", MESSAGES[language].projectNotFound),
            availableIds: PROJECTS.map((item) => item.id),
          };
    }),
    definition("getResume", {}, [], (_, language) => {
      const { route, ...content } = publicContent.resumes[language];
      return {
        language,
        availableLanguages: [...SUPPORTED_LANGUAGES],
        htmlUrl: SITE_URL + route,
        pdfUrl: SITE_URL + route + "rodrigo-de-oliveira.pdf",
        note: MESSAGES[language].resumeNote,
        ...structuredClone(content),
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
    }, [], (input, language) => {
      const terms = normalized(input.query).split(/\s+/u).filter(Boolean);
      const tag = normalized(input.tag);
      const matches = articles.filter((article) => {
        if (article.status !== "published" || article.language !== language) return false;
        const tags = [...article.tags, ...(article.tagLabels ?? [])].map(normalized);
        const searchable = [normalized(article.title), normalized(article.description), ...tags];
        return (!tag || tags.includes(tag)) &&
          terms.every((term) => searchable.some((field) => field.includes(term)));
      });
      return { language, total: matches.length, articles: matches.slice(0, input.limit ?? 20).map(articleSummary) };
    }),
    definition("getArticleDetails", {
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
    }),
  ];
}
