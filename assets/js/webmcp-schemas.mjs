import { SUPPORTED_LANGUAGES } from "./webmcp-i18n.mjs";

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

function output(properties, ...errors) {
  return {
    type: "object",
    oneOf: [
      object({ language, ...properties }),
      errorSchema(["INVALID_INPUT", "UNSUPPORTED_LANGUAGE", "INTERNAL_ERROR"]),
      ...errors,
    ],
  };
}

export const OUTPUT_SCHEMAS = {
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
    }),
  }, errorSchema(["PROJECT_NOT_FOUND"], { availableIds: array(string) })),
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
  }),
  getContactInfo: output({
    email: { ...string, format: "email" }, linkedInUrl: uri, githubUrl: uri, websiteUrl: uri,
  }),
  searchArticles: output({ total, articles: array(object(article)) }),
  getArticleDetails: output({
    article: object({
      ...article, language, publishedAt: { ...string, format: "date" }, summary: string,
    }),
  }, errorSchema(["ARTICLE_NOT_FOUND"])),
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
