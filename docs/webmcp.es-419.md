# Integración WebMCP del portafolio (es-419)

[Português (Brasil)](webmcp.pt-BR.md) | [English](webmcp.en.md) | **Español (América Latina)**

## Objetivo y alcance

El sitio ofrece ocho herramientas generales de solo lectura, cinco adicionales en las páginas de servicios y cinco en las del libro Engenharia .NET. Se registran en una pestaña compatible mediante `document.modelContext.registerTool`. [API imperativa de WebMCP](https://developer.chrome.com/docs/ai/webmcp/imperative-api)

- Las descripciones siguen el idioma de la página en `pt-BR`, `en` o `es-419`. Las herramientas generales y de servicios permiten solicitar otro idioma mediante `language`.
- La integración cubre inicio, estudios de caso, currículums, servicios, libro y artículos originales en los tres idiomas.
- Los datos públicos se distribuyen con el sitio, incluido el catálogo del libro y el índice de artículos originales.
- Compatibilidad: si la API no existe o el contexto no es seguro, el sitio continúa funcionando normalmente sin registrar herramientas.
- Currículum: existen documentos HTML y PDF propios en `pt-BR`, `en` y `es-419`; `getResume` devuelve la versión correspondiente a `language`.

**WebMCP todavía es experimental.** Complementa el SEO, el HTML semántico, los datos estructurados y el sitemap. Las páginas que registran herramientas incluyen la metaetiqueta pública del programa Chrome Origin Trial para `https://rodrioliveira.com:443`. La disponibilidad depende del navegador, de su versión y del estado de la prueba. [Verificar la prueba de origen en Chrome sin flags](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/specs/webmcp-origin-trial.md#homologação-manual-no-chrome-devtools)

## Arquitectura

| Archivo | Responsabilidad |
| --- | --- |
| [`assets/js/webmcp.js`](../assets/js/webmcp.js) | Detectar WebMCP, registrar herramientas, cancelarlas al salir y restaurarlas tras volver desde bfcache |
| [`assets/js/webmcp-tools.mjs`](../assets/js/webmcp-tools.mjs) | Definiciones, esquemas de entrada y salida, validación y operaciones de lectura |
| [`assets/js/webmcp-data.mjs`](../assets/js/webmcp-data.mjs) | Información pública de proyectos, perfil y competencias |
| [`assets/js/webmcp-i18n.mjs`](../assets/js/webmcp-i18n.mjs) | Descripciones, parámetros, mensajes de error y selección de idioma |
| [`assets/js/webmcp-services.mjs`](../assets/js/webmcp-services.mjs) | Consultas de servicios y generación local del borrador |
| [`assets/js/webmcp-services-data.mjs`](../assets/js/webmcp-services-data.mjs) | Servicios y enfoque de trabajo en los tres idiomas |
| [`docs/contracts/webmcp-services.v1.json`](contracts/webmcp-services.v1.json) | Contrato JSON Schema v1.0.0 |
| [`docs/contracts/webmcp-contact-draft.v1.json`](contracts/webmcp-contact-draft.v1.json) | Esquemas de entrada y salida del borrador de contacto v1.0.0 |
| [`docs/webmcp-services-contract.md`](webmcp-services-contract.md) | Especificación, versionado, seguridad y mantenimiento |
| [`.github/scripts/test-webmcp-services.mjs`](../.github/scripts/test-webmcp-services.mjs) | Pruebas de contratos, coherencia con HTML y simulación del navegador |
| [`.github/scripts/test-webmcp.mjs`](../.github/scripts/test-webmcp.mjs) | Pruebas de contratos, traducciones, seguridad y coherencia con el HTML |
| [`.github/workflows/site-validation.yml`](../.github/workflows/site-validation.yml) | Ejecutar pruebas WebMCP en pull requests y cambios a `main` |
| [`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) | Verificar los módulos y la documentación en el sitio estático generado |

Las páginas compatibles cargan `/assets/js/webmcp.js`. Las rutas de servicios y del libro cargan su propio módulo bajo demanda y registran trece herramientas por ruta. Las demás páginas compatibles ofrecen las ocho herramientas generales. La integración usa módulos ECMAScript nativos bajo la CSP del sitio.

## Herramientas disponibles

| Herramienta | Parámetros | Respuesta |
| --- | --- | --- |
| `getProfile` | `language?` | Nombre, cargo, resumen, cinco hitos de la trayectoria profesional (`careerHighlights`), experiencia y URL del sitio |
| `getSkills` | `language?` | Competencias técnicas publicadas |
| `searchProjects` | `query?`, `technology?`, `limit?`, `language?` | Total y resultados de búsqueda de proyectos |
| `searchArticles` | `query?`, `tag?`, `limit?`, `language?` | Artículos originales publicados en el idioma solicitado, con búsqueda por términos, etiquetas localizadas, IDs estables y URLs canónicas |
| `getArticleDetails` | `articleId`, `language?` | Edición publicada con título, descripción, fecha, etiquetas, idioma, URL canónica y resumen editorial |
| `getProjectDetails` | `projectId`, `language?` | Resumen del proyecto, contexto, desafíos, decisiones arquitectónicas y resultados documentados |
| `getResume` | `language?` | Enlaces HTML y PDF, idiomas disponibles, experiencia, formación y competencias del currículum público |
| `getContactInfo` | `language?` | Correo, LinkedIn, GitHub y sitio público |

### Herramientas adicionales exclusivas de las páginas de servicios

| Herramienta | Parámetros | Respuesta |
| --- | --- | --- |
| `getServices` | `language?` | Cuatro servicios profesionales y una nota sobre el alcance |
| `getServiceDetails` | `serviceId`, `language?` | Descripción de un servicio y posibles resultados sujetos al alcance acordado |
| `getEngagementProcess` | `language?` | Introducción y tres etapas del enfoque de trabajo |
| `getConsultingContact` | `language?` | Correo, LinkedIn e indicaciones para el primer contacto |
| `generateContactDraft` | `serviceId`, `summary`, `language?`, `name?`, `email?` | Destinatario público, asunto, cuerpo en texto plano e instrucciones de envío manual |

Estas herramientas funcionan sin modificar el estado externo. No envían mensajes ni celebran contratos. Los identificadores de servicio son `architecture-review`, `dotnet-modernization`, `apis-distributed-systems` y `technical-decision-support`. Un ID desconocido devuelve `SERVICE_NOT_FOUND` y `availableIds`. Consulta los esquemas y ejemplos en el [contrato de servicios v1](webmcp-services-contract.md).

Los nombres de herramientas y propiedades JSON se conservan en inglés por estabilidad del contrato. Las descripciones, la ayuda y los mensajes están traducidos.

La herramienta prepara un borrador en el navegador con el resumen y los datos opcionales que la persona decida compartir. Los datos quedan en la llamada y en su resultado. La página no los registra, almacena ni transmite, no abre aplicaciones y no modifica el estado externo. Revisa el borrador antes de enviarlo manualmente.

### Herramientas del libro

Estas herramientas están disponibles en `/livros/engenharia-dotnet/`, `/en/books/engenharia-dotnet/` y `/es/libros/engenharia-dotnet/`. Los rótulos, la descripción y los errores siguen el idioma de la página. La obra, los títulos de capítulos y las rutas de estudio oficiales están en portugués de Brasil.

Abre **Integración con WebMCP**, debajo de las opciones de descarga, para ver las cinco capacidades y el enlace a esta guía.

| Herramienta | Entrada | Respuesta |
| --- | --- | --- |
| `getBookDetails` | Vacía | Identidad, autoría, idioma, licencias y URLs canónicas del libro |
| `searchBookChapters` | `query?`, `limit?` | Capítulos publicados con ID, título, tema y URL. El límite predeterminado es 10 y el máximo es 20. `total` cuenta todas las coincidencias |
| `getBookStudyPaths` | Vacía | Guía oficial y rutas con los IDs de capítulos en el orden publicado |
| `getLatestBookRelease` | Vacía | ID, fecha y URL de la edición vigente. `edition` es `null` si no está disponible |
| `getBookDownloadLinks` | Vacía | Enlaces verificados de PDF y EPUB, tamaño y SHA-256 de la edición vigente. La lista queda vacía si la edición no está disponible |

Las herramientas usan el mismo catálogo validado que genera las páginas del libro. El lector puede abrir los enlaces devueltos.

### Idiomas, búsqueda y errores

- Las herramientas generales y de servicios aceptan `language`. Si se omite, se utiliza el atributo `lang` de la página. Los valores `pt-BR`, `en` y `es-419` permiten elegir el idioma de la consulta. Cualquier otro idioma devuelve `UNSUPPORTED_LANGUAGE`.
- Las cinco herramientas del libro siempre usan el idioma de la página. Un campo adicional `language` en una consulta del libro devuelve `INVALID_INPUT`. Los demás argumentos inválidos también devuelven `INVALID_INPUT`.
- Si `projectId` no existe, la herramienta devuelve `PROJECT_NOT_FOUND` y la lista `availableIds`.
- La búsqueda ignora diferencias entre mayúsculas, minúsculas y tildes; consulta nombres, descripciones y tecnologías de los tres idiomas.
- `limit` admite 1 a 7 resultados (valor predeterminado: 7); `query`, hasta 120 caracteres; `technology`, hasta 80.

Ejemplo:

```json
{
  "tool": "searchProjects",
  "arguments": {
    "technology": ".NET",
    "language": "es-419",
    "limit": 3
  }
}
```

### Contratos y registro

- Las herramientas generales muestran títulos localizados, `inputSchema` y `outputSchema` con éxito y errores. Un fallo interno devuelve `INTERNAL_ERROR` con un mensaje localizado.
- `searchArticles` combina términos en títulos, descripciones, etiquetas y texto indexado sin distinguir mayúsculas ni acentos. Una consulta de texto carga el índice del idioma solicitado. Las coincidencias por metadatos aparecen primero y siguen disponibles si no se puede cargar el índice. Si la carga falla, otra consulta puede volver a intentarlo cuando el navegador esté conectado y hayan pasado al menos cinco segundos. El filtro `tag` acepta el ID estable o el nombre localizado. `query` admite hasta 120 caracteres, `tag` hasta 80 y `limit` va de 1 a 20, con 20 por defecto. `total` cuenta las coincidencias antes del límite. Las etiquetas devueltas conservan sus IDs.
- `getArticleDetails` recibe el `articleId` devuelto por la búsqueda. La edición determina el idioma si se omite `language`. Un ID desconocido, de borrador o incompatible con el idioma solicitado devuelve `ARTICLE_NOT_FOUND`. `publishedAt` usa `YYYY-MM-DD`. `summary` reutiliza la descripción editorial publicada en el índice.
- `getProjectDetails` añade `context`, `challenges`, `architecturalDecisions` y `results` al objeto `project`. Las fechas del currículum en `period.start` y `period.end` conservan la precisión publicada en año o mes. `period.end: null` indica un puesto o vínculo laboral vigente.

Cuando está disponible, `document.modelContext.waitForToolsUntil()` indica que terminó el registro asíncrono. La restauración mediante bfcache usa una señal nueva. La cancelación de la ejecución usa el `AbortSignal` del navegador. [Actualizaciones de la API](https://developer.chrome.com/docs/ai/webmcp/updates)

En páginas controladas por el worker actual, los módulos WebMCP usan los hashes de la revisión activa. El registro de herramientas continúa mientras se cargan los extractos. El currículum y los proyectos devuelven sus campos originales durante la espera o si falla el módulo. Las siguientes consultas incluyen los extractos cuando están disponibles. Si el catálogo sigue en la revisión anterior, la búsqueda permanece disponible y la consulta por ID espera los metadatos de publicación.

## Pruebas automatizadas

Desde la raíz del repositorio:

```bash
node --test .github/scripts/test-webmcp.mjs
node --test .github/scripts/test-webmcp-services.mjs
node .github/scripts/test-site-i18n.cjs
```

La primera prueba verifica las ocho herramientas generales. La segunda cubre las cinco herramientas de servicios, los contratos JSON Schema v1.0.0, los tres idiomas, los errores, el registro restringido por ruta, la restauración mediante bfcache y la coherencia entre los datos y el HTML de las tres páginas de servicios.

El workflow de GitHub Actions `Site validation` ejecuta estas pruebas con Node.js 24. El build de GitHub Pages verifica la presencia de los módulos generales y de servicios, además de las guías. Las pruebas simuladas **no demuestran compatibilidad en un navegador real**.

## Prueba manual adicional para las páginas de servicios

Con una versión compatible de Chrome y WebMCP experimental habilitado, inicia el servidor local indicado más abajo. Abre sucesivamente `http://localhost:8000/servicos/`, `http://localhost:8000/en/services/` y `http://localhost:8000/es/servicios/`.

En la consola DevTools:

```javascript
const context = document.modelContext;
const registered = await context.getTools();
console.log(registered.map((tool) => tool.name).sort());
const details = registered.find((tool) => tool.name === "getServiceDetails");
const result = await context.executeTool(details, {
  serviceId: "architecture-review",
  language: "es-419"
});
console.log(result);
const draft = registered.find((tool) => tool.name === "generateContactDraft");
const preview = await context.executeTool(draft, {
  serviceId: "architecture-review",
  summary: "Revisar los límites entre dos servicios."
});
console.log(typeof preview === "string" ? JSON.parse(preview) : preview);
```

Deben aparecer **trece herramientas** en cada página de servicios, con ocho generales y cinco específicas. La consulta devolverá la descripción de revisión arquitectónica en español. En `/`, `/en/` y `/es/`, deben aparecer **ocho herramientas**. Comprueba además `getServices`, `getEngagementProcess`, `getConsultingContact`, `generateContactDraft` y `SERVICE_NOT_FOUND` para un servicio desconocido. Al salir de la página se cancelan los registros; al volver desde bfcache se restauran sin duplicados.

Esta es una **prueba manual en navegador nativo**, no una verificación realizada por las pruebas automatizadas con simulaciones. Las versiones, opciones experimentales e inspectores de Chrome pueden cambiar; consulta la documentación oficial.

## Prueba local opcional con una flag experimental

1. Utiliza una versión de Chrome compatible con la API WebMCP experimental. Si está disponible, habilita la opción de prueba en `chrome://flags/#enable-webmcp-testing` y reinicia el navegador. Comprueba los requisitos actuales en [Chrome Developers: WebMCP](https://developer.chrome.com/docs/ai/webmcp).
2. En la raíz de la branch del PR, ejecuta `python3 -m http.server 8000` y abre `http://localhost:8000/es/`. `localhost` funciona como contexto seguro. No abras el archivo con `file://`.
3. En la consola DevTools, comprueba `"modelContext" in document`. Un valor `false` indica ausencia de soporte en el navegador.
4. Si el navegador expone la API de inspección desde DevTools, ejecuta:

```javascript
const ctx = document.modelContext;
const available = await ctx.getTools();
available.map((tool) => ({
  name: tool.name,
  outputSchema: tool.outputSchema ?? null,
  sameDocument: (tool.source ?? tool.window) === window,
}));
```

Chrome 160 devuelve instancias nativas de `Tool`. Lee los atributos de forma explícita, usa `source` con `window` como alternativa en versiones anteriores y pasa la instancia original a `executeTool()`. Los esquemas y las anotaciones que se omiten pueden aparecer como `null`. Para reproducir la prueba nativa automatizada, usa Playwright con `SITE_ORIGIN` apuntando a la vista previa local y `WEBMCP_CHROME` al ejecutable de Chrome. Ejecuta `node .github/scripts/test-webmcp-native.cjs` y registra la versión, las capacidades y si el retorno usó bfcache.

Deben aparecer `getProfile`, `getSkills`, `searchProjects`, `getProjectDetails`, `getResume`, `getContactInfo`, `searchArticles`, `getArticleDetails`.

5. Prueba una consulta:

```javascript
const search = available.find((tool) => tool.name === "searchProjects");
const result = await ctx.executeTool(search, {
  query: "observabilidad",
  language: "es-419"
});
console.log(result);
```

6. Repite desde `/en/` y `/` con `language: "es-419"`. Comprueba también `INVALID_INPUT`, `UNSUPPORTED_LANGUAGE` y `PROJECT_NOT_FOUND`. Al salir de una página se aborta el `AbortSignal` de su registro. Al regresar mediante el historial, si el navegador restaura el documento desde bfcache (`pageshow.persisted`), las ocho herramientas se registran de nuevo con una señal nueva.

Algunos navegadores no exponen `getTools()` y `executeTool()` directamente en DevTools. En ese caso utiliza el inspector WebMCP disponible para esa versión. Una flag local no activa automáticamente WebMCP para todos los agentes externos.

En `/es/articulos/`, busca la etiqueta `Eventos de dominio` y pasa un ID devuelto a `getArticleDetails`. Compara la fecha, URL y resumen con el artículo. Inspecciona `title` y `outputSchema` con `getTools()`. Registra la versión de Chrome y si `typeof ctx.waitForToolsUntil === "function"`.

## Mantenimiento

Si cambias proyectos en `es/index.html`, actualiza sus descripciones en `assets/js/webmcp-data.mjs` dentro del mismo PR. El gate de CI compara los siete proyectos en los tres idiomas, incluidos los enlaces. Mantén las competencias y el perfil alineados con el JSON-LD correspondiente. Al cambiar las páginas de servicios, actualiza también `assets/js/webmcp-services-data.mjs` y ejecuta `node --test .github/scripts/test-webmcp-services.mjs`. Conserva el contrato versionado y actualiza `lastmod` en el sitemap cuando cambie el contenido del sitio. Las nuevas herramientas deben ser de solo lectura, contar con descripciones en los tres idiomas y tener pruebas de entrada, salida y errores.

Ejecuta `python3 .github/scripts/generate-webmcp-public-content.py` para regenerar los datos del currículum y los párrafos marcados con `data-webmcp-excerpt` en los estudios de caso. Para cambios en el Markdown publicado, usa `python3 .github/scripts/build-authorial-site.py`. Verifica el sitemap y regenera la revisión de la PWA cuando cambien los módulos públicos. [SDD](specs/webmcp-modernization.md)

Referencias: [visión general](https://developer.chrome.com/docs/ai/webmcp), [API imperativa](https://developer.chrome.com/docs/ai/webmcp/imperative-api), [borrador de la especificación](https://webmachinelearning.github.io/webmcp/).
