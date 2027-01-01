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

// Each set of translations follows SUPPORTED_LANGUAGES.
const TOOL_COPY = {
  getProfile: [
    ["Consultar perfil profissional", "Consulta o perfil profissional público de Rodrigo de Oliveira, arquiteto de software."],
    ["View professional profile", "Retrieve software architect Rodrigo de Oliveira's public professional profile."],
    ["Ver perfil profesional", "Consulta el perfil profesional público de Rodrigo de Oliveira, arquitecto de software."],
  ],
  getSkills: [
    ["Consultar competências", "Lista as competências técnicas e arquiteturais publicadas no portfólio."],
    ["View technical skills", "List the software engineering and architecture skills published on the portfolio."],
    ["Ver competencias técnicas", "Enumera las competencias técnicas y de arquitectura publicadas en el portafolio."],
  ],
  searchProjects: [
    ["Pesquisar projetos", "Pesquisa os sete projetos open source em destaque por palavra-chave e/ou tecnologia; sem filtros, lista todos."],
    ["Search projects", "Search the seven featured open-source projects by keyword and/or technology; omit filters to list all."],
    ["Buscar proyectos", "Busca los siete proyectos de código abierto destacados por palabra clave o tecnología; sin filtros, muestra todos."],
  ],
  searchArticles: [
    ["Pesquisar artigos", "Pesquisa artigos autorais publicados neste site por título, descrição e tags no idioma solicitado."],
    ["Search articles", "Search original articles published on this site by title, description and tags in the requested language."],
    ["Buscar artículos", "Busca artículos originales publicados en este sitio por título, descripción y etiquetas en el idioma solicitado."],
  ],
  getProjectDetails: [
    ["Consultar detalhes do projeto", "Consulta descrição, tecnologias, repositório, contexto, desafios, decisões e resultados de um projeto em destaque."],
    ["View project details", "Retrieve a featured project's description, technologies, repository, context, challenges, decisions, and results."],
    ["Ver detalles del proyecto", "Consulta la descripción, tecnologías, repositorio, contexto, desafíos, decisiones y resultados de un proyecto destacado."],
  ],
  getResume: [
    ["Consultar currículo", "Obtém experiência, formação, competências e links HTML e PDF do currículo público."],
    ["View public resume", "Get experience, education, skills, and links to the public HTML and PDF resume."],
    ["Ver currículum", "Obtiene la experiencia, formación, competencias y enlaces HTML y PDF del currículum público."],
  ],
  getContactInfo: [
    ["Consultar contato profissional", "Consulta os canais públicos de contato profissional publicados no portfólio."],
    ["Find professional contact information", "Retrieve the public professional contact channels published on the portfolio."],
    ["Consultar contacto profesional", "Consulta los canales públicos de contacto profesional del portafolio."],
  ],
  getArticleDetails: [
    ["Consultar detalhes do artigo", "Consulta um artigo autoral publicado pelo identificador da edição."],
    ["View article details", "Retrieve a published original article by its edition ID."],
    ["Ver detalles del artículo", "Consulta un artículo original publicado por el identificador de la edición."],
  ],
};

const PARAMETER_COPY = {
  language: [
    "Idioma da resposta: pt-BR, en ou es-419. Se omitido, utiliza o idioma desta página.",
    "Response language: pt-BR, en or es-419. Defaults to this page's language.",
    "Idioma de la respuesta: pt-BR, en o es-419. Si se omite, se usa el idioma de esta página.",
  ],
  query: [
    "Palavra-chave opcional no nome, na descrição ou nas tecnologias do projeto.",
    "Optional keyword in a project name, description, or technologies.",
    "Palabra clave opcional en el nombre, la descripción o las tecnologías del proyecto.",
  ],
  articleQuery: [
    "Termos no título, na descrição, nas tags ou no texto indexado, quando disponível.",
    "Terms in the title, description, tags, or indexed article text when available.",
    "Términos en el título, la descripción, las etiquetas o el texto indexado, cuando esté disponible.",
  ],
  articleTag: [
    "ID ou rótulo localizado da tag para filtrar artigos.",
    "Tag ID or localized label to filter articles.",
    "ID o nombre localizado de la etiqueta para filtrar artículos.",
  ],
  articleLimit: [
    "Número máximo de artigos; o padrão é 20.",
    "Maximum number of articles; defaults to 20.",
    "Número máximo de artículos; el valor predeterminado es 20.",
  ],
  technology: [
    "Tecnologia opcional, por exemplo: .NET, Angular ou RabbitMQ.",
    "Optional technology, such as .NET, Angular, or RabbitMQ.",
    "Tecnología opcional, por ejemplo: .NET, Angular o RabbitMQ.",
  ],
  limit: [
    "Número máximo de resultados; o padrão é 7.",
    "Maximum number of matches; defaults to 7.",
    "Número máximo de resultados; el valor predeterminado es 7.",
  ],
  projectId: [
    "Identificador retornado pela ferramenta searchProjects.",
    "Project identifier returned by searchProjects.",
    "Identificador devuelto por la herramienta searchProjects.",
  ],
  articleLanguage: [
    "Idioma da edição: pt-BR, en ou es-419. Se omitido, o articleId determina o idioma.",
    "Edition language: pt-BR, en, or es-419. If omitted, articleId determines the language.",
    "Idioma de la edición: pt-BR, en o es-419. Si se omite, articleId determina el idioma.",
  ],
  articleId: [
    "Identificador estável da edição retornado por searchArticles.",
    "Stable edition identifier returned by searchArticles.",
    "Identificador estable de la edición devuelto por searchArticles.",
  ],
};

const RESPONSE_COPY = {
  invalidInput: [
    "Parâmetros inválidos para",
    "Invalid arguments for",
    "Parámetros no válidos para",
  ],
  invalidLanguage: [
    "Idioma não suportado. Use pt-BR, en ou es-419.",
    "Unsupported language. Use pt-BR, en or es-419.",
    "Idioma no admitido. Usa pt-BR, en o es-419.",
  ],
  projectNotFound: [
    "Nenhum projeto em destaque corresponde ao identificador informado.",
    "No featured project matches the supplied identifier.",
    "Ningún proyecto destacado corresponde al identificador indicado.",
  ],
  articleNotFound: [
    "Nenhum artigo publicado corresponde ao identificador no escopo solicitado.",
    "No published article matches that identifier in the requested scope.",
    "Ningún artículo publicado coincide con el identificador en el ámbito solicitado.",
  ],
  internalError: [
    "Não foi possível concluir a consulta.",
    "The lookup could not be completed.",
    "No se pudo completar la consulta.",
  ],
  resumeNote: [
    "Currículo em português do Brasil.",
    "English-language resume.",
    "Currículum en español latinoamericano.",
  ],
};

function translations(copy, index) {
  return Object.fromEntries(Object.entries(copy).map(([key, values]) => [key, values[index]]));
}

export const MESSAGES = Object.freeze(Object.fromEntries(SUPPORTED_LANGUAGES.map((language, index) => {
  const titles = {};
  const tools = {};
  for (const [name, copy] of Object.entries(TOOL_COPY)) {
    [titles[name], tools[name]] = copy[index];
  }
  return [language, Object.freeze({
    titles: Object.freeze(titles),
    tools: Object.freeze(tools),
    parameters: Object.freeze(translations(PARAMETER_COPY, index)),
    ...translations(RESPONSE_COPY, index),
  })];
})));
