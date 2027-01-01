import { SUPPORTED_LANGUAGES } from "./webmcp-i18n.mjs";

/**
 * Service-specific tools are exposed only on the three canonical service pages.
 * They are lazy-loaded to avoid adding weight to the rest of the portfolio.
 * The optional index.html suffix also supports local preview URLs.
 */
const SERVICE_PAGE_PATHS = Object.freeze({
  "pt-BR": "/servicos/",
  en: "/en/services/",
  "es-419": "/es/servicios/",
});

export function isServicesPage(doc = globalThis.document, view = globalThis.window) {
  const canonicalPath = SERVICE_PAGE_PATHS[doc?.documentElement?.lang];
  const pathname = doc?.location?.pathname ?? view?.location?.pathname;
  return Boolean(canonicalPath) && (
    pathname === canonicalPath ||
    pathname === canonicalPath + "index.html" ||
    pathname === canonicalPath.slice(0, -1)
  );
}

function bookDataAtRoute(doc, view) {
  const data = doc.getElementById?.("webmcp-book-data");
  const canonicalPath = data?.dataset?.route;
  const pathname = doc.location?.pathname ?? view.location?.pathname;
  return canonicalPath && (pathname === canonicalPath || pathname === canonicalPath + "index.html" ||
    pathname === canonicalPath.slice(0, -1)) ? data : null;
}

/**
 * Create an optional browser-local WebMCP registry for a supported page.
 * A pagehide aborts its registered tools; restoring the document from the
 * back/forward cache re-registers the same tools with a fresh AbortSignal.
 * An explicit dispose is permanent and removes the event listeners.
 */
export function createWebMCPRegistry(doc = globalThis.document, view = globalThis.window) {
  const language = doc?.documentElement?.lang;
  const modelContext = doc?.modelContext;

  if (
    !SUPPORTED_LANGUAGES.includes(language) ||
    view?.isSecureContext !== true ||
    typeof modelContext?.registerTool !== "function"
  ) {
    return null;
  }

  const definitions = new Map();
  let attempts = new Map();
  let controller = new AbortController();
  let initialRegistrations;
  let disposed = false;

  /** Register each owned definition once per lifecycle, even while pending. */
  const registerTool = (tool) => {
    if (disposed) return Promise.reject(new Error("WebMCP registry is no longer active."));
    if (!definitions.has(tool.name)) definitions.set(tool.name, tool);
    const { signal } = controller;
    if (signal.aborted) return Promise.reject(new Error("WebMCP registry is no longer active."));
    if (attempts.has(tool.name)) return attempts.get(tool.name);

    const definition = definitions.get(tool.name);
    const { readOnlyHint, consequentialHint = false, untrustedContentHint = false, debugging = false } =
      definition.annotations ?? {};
    // Project only the fields supported by the browser's WebMCP annotation dictionary.
    const nativeTool = {
      ...definition,
      annotations: { readOnlyHint, consequentialHint, untrustedContentHint, debugging },
      execute(input, options) {
        options?.signal?.throwIfAborted();
        return definition.execute(input, options);
      },
    };
    let onAbort;
    const aborted = new Promise((_, reject) => {
      onAbort = () => reject(signal.reason);
      signal.addEventListener("abort", onAbort, { once: true });
    });
    const registered = Promise.resolve().then(() => {
      signal.throwIfAborted();
      return modelContext.registerTool(nativeTool, { signal });
    });
    const registration = Promise.race([registered, aborted])
      .finally(() => signal.removeEventListener("abort", onAbort));
    attempts.set(tool.name, registration);
    return registration;
  };

  /** Announce asynchronous discovery for the current lifecycle when supported. */
  function signalReadiness(registrations) {
    if (typeof modelContext.waitForToolsUntil !== "function") return;
    const { signal } = controller;
    let onAbort;
    const pageHidden = new Promise((resolve) => {
      onAbort = resolve;
      signal.addEventListener("abort", onAbort, { once: true });
    });
    const ready = Promise.race([registrations.catch(() => {}), pageHidden])
      .finally(() => signal.removeEventListener("abort", onAbort));
    try {
      Promise.resolve(modelContext.waitForToolsUntil(ready)).catch(() => {});
    } catch {
      // Registration continues if the experimental readiness API rejects the notification.
    }
  }

  function waitForToolsUntil(registrations) {
    initialRegistrations = registrations;
    registrations.then(clearInitial, clearInitial);
    signalReadiness(registrations);

    function clearInitial() {
      if (initialRegistrations === registrations) initialRegistrations = undefined;
    }
  }

  const onPageHide = () => controller.abort();

  const onPageShow = (event) => {
    if (event?.persisted !== true || disposed || !controller.signal.aborted) return;
    controller = new AbortController();
    attempts = new Map();
    const restored = [...definitions.values()].map(registerTool);
    if (initialRegistrations) restored.push(initialRegistrations);
    signalReadiness(Promise.allSettled(restored));
  };

  /** Permanently stop this registry and release all lifecycle listeners. */
  const dispose = () => {
    if (disposed) return;
    disposed = true;
    controller.abort();
    definitions.clear();
    attempts.clear();
    if (typeof view.removeEventListener === "function") {
      view.removeEventListener("pagehide", onPageHide);
      view.removeEventListener("pageshow", onPageShow);
    }
  };

  view.addEventListener("pagehide", onPageHide);
  view.addEventListener("pageshow", onPageShow);

  return Object.freeze({
    language, servicesPage: isServicesPage(doc, view), bookData: bookDataAtRoute(doc, view),
    registerTool, waitForToolsUntil, dispose,
  });
}

/**
 * Route-specific modules register independently of the general portfolio tools.
 */
async function registerPageTools(registry) {
  const generalDefinitions = import("./webmcp-tools.mjs");
  const general = generalDefinitions
    .then(({ createBrowserPortfolioTools }) =>
      Promise.allSettled(createBrowserPortfolioTools(registry.language).map(registry.registerTool)))
    .catch((reason) => [{ status: "rejected", reason }]);
  if (registry.bookData) {
    const book = import("./webmcp-book.mjs")
      .then(({ createBookTools }) => {
        const definitions = createBookTools(registry.language, JSON.parse(registry.bookData.textContent));
        return Promise.allSettled(definitions.map(registry.registerTool));
      })
      .catch((reason) => [{ status: "rejected", reason }]);
    const [generalResults, bookResults] = await Promise.all([general, book]);
    return [...generalResults, ...bookResults];
  }
  if (!registry.servicesPage) return general;

  const services = generalDefinitions
    .catch(() => {})
    .then(() => import("./webmcp-services.mjs"))
    .then(({ createServiceTools, createContactDraftTool }) => {
      const language = registry.language;
      const definitions = [...createServiceTools(language), createContactDraftTool(language)];
      return Promise.allSettled(definitions.map((tool) => registry.registerTool(tool)));
    })
    .catch((reason) => [{ status: "rejected", reason }]);
  const [generalResults, serviceResults] = await Promise.all([general, services]);
  return [...generalResults, ...serviceResults];
}

// Register only on supported browsers. A failed tool must not affect the page.
export const webMCPRegistry = createWebMCPRegistry();
export const webMCPRegistrations = webMCPRegistry
  ? registerPageTools(webMCPRegistry)
  : Promise.resolve([]);
webMCPRegistry?.waitForToolsUntil(webMCPRegistrations);
