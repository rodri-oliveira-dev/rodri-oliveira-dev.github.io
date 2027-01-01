import { MESSAGES } from "./webmcp-i18n.mjs";
import { array, matchesSchema, normalized, object, output, READ_ONLY, string, uri } from "./webmcp-tools.mjs";

const COPY = {
  "pt-BR": {
    getBookDetails: ["Dados do livro", "Consulte a autoria, o idioma, as licenças e as páginas oficiais de Engenharia .NET."],
    searchBookChapters: ["Buscar capítulos", "Encontre capítulos publicados por título, tema ou identificador. Os capítulos estão em português brasileiro."],
    getBookStudyPaths: ["Percursos de estudo", "Consulte a sequência oficial de estudo e os capítulos associados a cada etapa."],
    getLatestBookRelease: ["Edição vigente", "Consulte o identificador, a data e a página oficial da edição vigente."],
    getBookDownloadLinks: ["Links de download", "Consulte os links verificados de PDF e EPUB da edição vigente."],
    query: "Título, tema ou identificador do capítulo",
    limit: "Número de capítulos retornados, de 1 a 20",
  },
  en: {
    getBookDetails: ["Book details", "Look up the author, language, licenses and official pages for Engenharia .NET."],
    searchBookChapters: ["Search chapters", "Find published chapters by title, topic or identifier. Chapters are in Brazilian Portuguese."],
    getBookStudyPaths: ["Study paths", "Read the official study sequence and the chapters associated with each stage."],
    getLatestBookRelease: ["Current book edition", "Look up the identifier, date and official page of the current edition."],
    getBookDownloadLinks: ["Book download links", "Look up verified PDF and EPUB links for the current edition."],
    query: "Chapter title, topic or identifier",
    limit: "Number of chapters returned, from 1 to 20",
  },
  "es-419": {
    getBookDetails: ["Datos del libro", "Consulta la autoría, el idioma, las licencias y las páginas oficiales de Engenharia .NET."],
    searchBookChapters: ["Buscar capítulos", "Encuentra capítulos publicados por título, tema o identificador. Los capítulos están en portugués de Brasil."],
    getBookStudyPaths: ["Rutas de estudio", "Consulta la secuencia oficial de estudio y los capítulos asociados a cada etapa."],
    getLatestBookRelease: ["Edición vigente", "Consulta el identificador, la fecha y la página oficial de la edición vigente."],
    getBookDownloadLinks: ["Enlaces de descarga", "Consulta los enlaces verificados de PDF y EPUB de la edición vigente."],
    query: "Título, tema o identificador del capítulo",
    limit: "Cantidad de capítulos devueltos, de 1 a 20",
  },
};

const nullOr = (schema) => ({ oneOf: [schema, { type: "null" }] });
const chapterId = { ...string, pattern: "^C[0-9]{2,5}$" };
const bookLanguage = { ...string, enum: ["pt-BR"] };
const count = { type: "integer", minimum: 0 };
const limit = { type: "integer", minimum: 1, maximum: 20 };
const editionId = { ...string, pattern: "^livro-[a-f0-9]{40}$" };
const publishedAt = { ...string, pattern: "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$" };
const chapter = object({ id: chapterId, title: string, areaId: string, areaTitle: string, url: uri });
const path = object({ id: string, title: string, chapterIds: array(chapterId) });
const asset = object({
  format: { ...string, enum: ["pdf", "epub"] }, url: uri, sizeBytes: { ...count, minimum: 1 },
  sha256: { ...string, pattern: "^[a-f0-9]{64}$" },
});

export function createBookTools(language, data) {
  const labels = COPY[language];

  function define(name, properties, outputProperties, run) {
    const [title, description] = labels[name];
    const inputSchema = object(properties, []);
    const outputSchema = output(outputProperties);
    return {
      name, title, description, inputSchema, outputSchema, annotations: READ_ONLY,
      execute(input = {}, options) {
        const signal = options?.signal;
        signal?.throwIfAborted();
        try {
          if (!matchesSchema(input, inputSchema)) {
            return { language, error: { code: "INVALID_INPUT", message: MESSAGES[language].invalidInput } };
          }
          const result = { language, ...run(input) };
          if (matchesSchema(result, outputSchema)) return structuredClone(result);
        } catch {
          signal?.throwIfAborted();
        }
        return { language, error: { code: "INTERNAL_ERROR", message: MESSAGES[language].internalError } };
      },
    };
  }

  return [
    define("getBookDetails", {}, {
      book: object({
        id: string, title: string, description: string, author: object({ name: string, id: uri }),
        bookLanguage, licenses: object({ editorial: uri, code: uri }),
        canonicalUrls: object({ "pt-BR": uri, en: uri, "es-419": uri }), pageUrl: uri,
      }),
    }, () => ({ book: data.book })),
    define("searchBookChapters", {
      query: { type: "string", maxLength: 160, description: labels.query },
      limit: { ...limit, description: labels.limit },
    }, { bookLanguage, total: count, chapters: array(chapter) }, ({ query, limit: maximum = 10 }) => {
      const terms = normalized(query).split(/\s+/u).filter(Boolean);
      const chapters = data.chapters
        // The validated catalog stores chapters under docs/<areaId>/<chapter>.md.
        .map((chapter) => ({ ...chapter, areaId: chapter.url.split("/").at(-2) }))
        .filter(({ id, title, areaId, areaTitle }) => {
          const text = normalized([id, title, areaId, areaTitle].join(" "));
          return terms.every((term) => text.includes(term));
        });
      return { bookLanguage: data.book.bookLanguage, total: chapters.length, chapters: chapters.slice(0, maximum) };
    }),
    define("getBookStudyPaths", {}, { bookLanguage, guideUrl: uri, paths: array(path) },
      () => ({ bookLanguage: data.book.bookLanguage, guideUrl: data.guideUrl, paths: data.studyPaths })),
    define("getLatestBookRelease", {}, {
      bookLanguage, edition: nullOr(object({ id: editionId, publishedAt, url: uri })),
    }, () => ({ bookLanguage: data.book.bookLanguage, edition: data.release })),
    define("getBookDownloadLinks", {}, {
      bookLanguage, editionId: nullOr(editionId), links: array(asset),
    }, () => ({ bookLanguage: data.book.bookLanguage, editionId: data.release?.id ?? null, links: data.downloads })),
  ];
}
