/**
 * User-facing WebMCP discovery text and response messages.
 * Tool names and JSON result keys are intentionally stable across locales.
 */
export const SUPPORTED_LANGUAGES = Object.freeze(["pt-BR", "en", "es-419"]);
export const DEFAULT_LANGUAGE = "pt-BR";

/** Use a supported page locale, falling back to Brazilian Portuguese. */
export function pageLanguage(language) {
  return SUPPORTED_LANGUAGES.includes(language) ? language : DEFAULT_LANGUAGE;
}

/** An absent language follows the page; an unsupported explicit value is rejected. */
export function resolveLanguage(requested, page = DEFAULT_LANGUAGE) {
  if (requested === undefined) return pageLanguage(page);
  return SUPPORTED_LANGUAGES.includes(requested) ? requested : null;
}

export const MESSAGES = Object.freeze({
  "pt-BR": Object.freeze({
    titles: Object.freeze({
      getProfile: "Consultar perfil profissional",
      getSkills: "Consultar competências",
      searchProjects: "Pesquisar projetos",
      getProjectDetails: "Consultar detalhes do projeto",
      getResume: "Consultar currículo",
      getContactInfo: "Consultar contato profissional",
      searchArticles: "Pesquisar artigos",
      getArticleDetails: "Consultar detalhes do artigo",
    }),
    tools: Object.freeze({
      getProfile: "Consulta o perfil profissional público de Rodrigo de Oliveira, arquiteto de software.",
      getSkills: "Lista as competências técnicas e arquiteturais publicadas no portfólio.",
      searchProjects: "Pesquisa os sete projetos open source em destaque por palavra-chave e/ou tecnologia; sem filtros, lista todos.",
      searchArticles: "Pesquisa artigos autorais publicados neste site por título, descrição e tags no idioma solicitado.",
      getProjectDetails: "Consulta descrição, tecnologias, repositório, contexto, desafios, decisões e resultados de um projeto em destaque.",
      getResume: "Obtém experiência, formação, competências e links HTML e PDF do currículo público.",
      getContactInfo: "Consulta os canais públicos de contato profissional publicados no portfólio.",
      getArticleDetails: "Consulta um artigo autoral publicado pelo identificador da edição.",
    }),
    parameters: Object.freeze({
      language: "Idioma da resposta: pt-BR, en ou es-419. Se omitido, utiliza o idioma desta página.",
      query: "Palavra-chave opcional no nome, na descrição ou nas tecnologias do projeto.",
      articleQuery: "Termos opcionais no título, na descrição ou nas tags do artigo.",
      articleTag: "ID ou rótulo localizado da tag para filtrar artigos.",
      articleLimit: "Número máximo de artigos; o padrão é 20.",
      technology: "Tecnologia opcional, por exemplo: .NET, Angular ou RabbitMQ.",
      limit: "Número máximo de resultados; o padrão é 7.",
      projectId: "Identificador retornado pela ferramenta searchProjects.",
      articleId: "Identificador estável da edição retornado por searchArticles.",
    }),
    invalidInput: "Parâmetros inválidos para",
    invalidLanguage: "Idioma não suportado. Use pt-BR, en ou es-419.",
    projectNotFound: "Nenhum projeto em destaque corresponde ao identificador informado.",
    articleNotFound: "Nenhum artigo publicado corresponde ao identificador no escopo solicitado.",
    internalError: "Não foi possível concluir a consulta.",
    resumeNote: "Currículo em português do Brasil.",
  }),
  en: Object.freeze({
    titles: Object.freeze({
      getProfile: "View professional profile",
      getSkills: "View technical skills",
      searchProjects: "Search projects",
      getProjectDetails: "View project details",
      getResume: "View public resume",
      getContactInfo: "Find professional contact information",
      searchArticles: "Search articles",
      getArticleDetails: "View article details",
    }),
    tools: Object.freeze({
      getProfile: "Retrieve software architect Rodrigo de Oliveira's public professional profile.",
      getSkills: "List the software engineering and architecture skills published on the portfolio.",
      searchProjects: "Search the seven featured open-source projects by keyword and/or technology; omit filters to list all.",
      searchArticles: "Search original articles published on this site by title, description and tags in the requested language.",
      getProjectDetails: "Retrieve a featured project's description, technologies, repository, context, challenges, decisions, and results.",
      getResume: "Get experience, education, skills, and links to the public HTML and PDF resume.",
      getContactInfo: "Retrieve the public professional contact channels published on the portfolio.",
      getArticleDetails: "Retrieve a published original article by its edition ID.",
    }),
    parameters: Object.freeze({
      language: "Response language: pt-BR, en or es-419. Defaults to this page's language.",
      query: "Optional keyword in a project name, description, or technologies.",
      articleQuery: "Optional terms in the title, description, or tags.",
      articleTag: "Tag ID or localized label to filter articles.",
      articleLimit: "Maximum number of articles; defaults to 20.",
      technology: "Optional technology, such as .NET, Angular, or RabbitMQ.",
      limit: "Maximum number of matches; defaults to 7.",
      projectId: "Project identifier returned by searchProjects.",
      articleId: "Stable edition identifier returned by searchArticles.",
    }),
    invalidInput: "Invalid arguments for",
    invalidLanguage: "Unsupported language. Use pt-BR, en or es-419.",
    projectNotFound: "No featured project matches the supplied identifier.",
    articleNotFound: "No published article matches that identifier in the requested scope.",
    internalError: "The lookup could not be completed.",
    resumeNote: "English-language resume.",
  }),
  "es-419": Object.freeze({
    titles: Object.freeze({
      getProfile: "Ver perfil profesional",
      getSkills: "Ver competencias técnicas",
      searchProjects: "Buscar proyectos",
      getProjectDetails: "Ver detalles del proyecto",
      getResume: "Ver currículum",
      getContactInfo: "Consultar contacto profesional",
      searchArticles: "Buscar artículos",
      getArticleDetails: "Ver detalles del artículo",
    }),
    tools: Object.freeze({
      getProfile: "Consulta el perfil profesional público de Rodrigo de Oliveira, arquitecto de software.",
      getSkills: "Enumera las competencias técnicas y de arquitectura publicadas en el portafolio.",
      searchProjects: "Busca los siete proyectos de código abierto destacados por palabra clave o tecnología; sin filtros, muestra todos.",
      searchArticles: "Busca artículos originales publicados en este sitio por título, descripción y etiquetas en el idioma solicitado.",
      getProjectDetails: "Consulta la descripción, tecnologías, repositorio, contexto, desafíos, decisiones y resultados de un proyecto destacado.",
      getResume: "Obtiene la experiencia, formación, competencias y enlaces HTML y PDF del currículum público.",
      getContactInfo: "Consulta los canales públicos de contacto profesional del portafolio.",
      getArticleDetails: "Consulta un artículo original publicado por el identificador de la edición.",
    }),
    parameters: Object.freeze({
      language: "Idioma de la respuesta: pt-BR, en o es-419. Si se omite, se usa el idioma de esta página.",
      query: "Palabra clave opcional en el nombre, la descripción o las tecnologías del proyecto.",
      articleQuery: "Términos opcionales en el título, la descripción o las etiquetas.",
      articleTag: "ID o nombre localizado de la etiqueta para filtrar artículos.",
      articleLimit: "Número máximo de artículos; el valor predeterminado es 20.",
      technology: "Tecnología opcional, por ejemplo: .NET, Angular o RabbitMQ.",
      limit: "Número máximo de resultados; el valor predeterminado es 7.",
      projectId: "Identificador devuelto por la herramienta searchProjects.",
      articleId: "Identificador estable de la edición devuelto por searchArticles.",
    }),
    invalidInput: "Parámetros no válidos para",
    invalidLanguage: "Idioma no admitido. Usa pt-BR, en o es-419.",
    projectNotFound: "Ningún proyecto destacado corresponde al identificador indicado.",
    articleNotFound: "Ningún artículo publicado coincide con el identificador en el ámbito solicitado.",
    internalError: "No se pudo completar la consulta.",
    resumeNote: "Currículum en español latinoamericano.",
  }),
});
