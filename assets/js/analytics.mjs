const CONFIG = Object.freeze({
  measurementId: "G-2FV9XXP4RE",
  enabled: true,
});

const ORIGIN = "https://rodrioliveira.com";
const TAG = "https://www.googletagmanager.com/gtag/js";
const PROBE = "/api/analytics/probe";
const PWA_PROBE_TYPE = "application/vnd.portfolio.analytics-pwa-v1";
const CONTAINMENT = "portfolio-analytics-v1";
const PREFERENCE = "portfolio-analytics-v1";
const DEBUG = "portfolio-analytics-debug";
const LANGUAGE_CHANGE = "portfolio-analytics-language-v1";
const TRAFFIC_HOSTS = new Map([
  ["linkedin", ["linkedin.com", "www.linkedin.com", "lnkd.in"]],
  ["medium", ["medium.com", "www.medium.com"]],
  ["github", ["github.com", "www.github.com"]],
  ["whatsapp", ["whatsapp.com", "www.whatsapp.com", "web.whatsapp.com", "api.whatsapp.com", "wa.me"]],
  ["google", ["google.com", "www.google.com", "google.com.br", "www.google.com.br"]],
  ["bing", ["bing.com", "www.bing.com"]],
  ["duckduckgo", ["duckduckgo.com", "www.duckduckgo.com"]],
  ["yahoo", ["search.yahoo.com", "br.search.yahoo.com"]],
]);
const ACTIONS = new Map([
  ["rss_copy", ["rss", "rss_copy"]],
  ["article_read_complete", ["article", "article_read_complete"]],
  ["article_search", ["article_index", "article_search"]],
  ["native_share", ["article", "article_share", "native_requested"]],
  ["copy_article_link", ["article", "article_share", "link_copied"]],
]);
const ONCE_PER_DOCUMENT = new Set(["page_view", "pwa_install", "article_search", "article_read_complete", "language_change"]);
const NEWSLETTER = "https://www.linkedin.com/newsletters/caf%C3%A9-com-c%C3%B3digo-6880618748047314945/";
const RETRY_DELAYS = [1000, 3000, 10000];
const WORKER_FAILURES = new Set([
  "edge-denied", "edge-pwa-denied", "edge-response", "edge-timeout", "edge-unreachable", "document-communication",
  "document-denied", "document-paused", "consent-timeout", "transport-unreachable", "transport-timeout", "transport-http",
]);
const LIFETIME_SECONDS = 90 * 24 * 60 * 60;
const WINDOW_MS = LIFETIME_SECONDS * 1000;
const TAG_SETTINGS = Object.freeze({
  send_page_view: false,
  cookie_domain: "rodrioliveira.com",
  cookie_path: "/",
  // Suppress the tag's relative expiry. Expires below is tied to the opt-in.
  cookie_expires: 0,
  cookie_update: false,
});
const BLOCKED = Object.freeze({
  analytics_storage: "denied",
  ad_storage: "denied",
  ad_user_data: "denied",
  ad_personalization: "denied",
});
const RESUMES = new Map([
  ["/curriculo/rodrigo-de-oliveira.pdf", "pt-BR"],
  ["/en/resume/rodrigo-de-oliveira.pdf", "en"],
  ["/es/curriculo/rodrigo-de-oliveira.pdf", "es-419"],
]);
const BOOK_PAGES = new Set(["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"]);
const BOOK_ASSET = /^\/rodri-oliveira-dev\/engenharia-dotnet\/releases\/download\/livro-[a-f0-9]{40}\/engenharia-dotnet\.(pdf|epub)$/;
const PROFILES = [
  ["github", "https://github.com", /^\/rodri-oliveira-dev(?:\/|$)/i],
  ["linkedin", "https://www.linkedin.com", /^\/in\/rodri-oliveira-dev\/?$/i],
  ["nuget", "https://www.nuget.org", /^\/profiles\/rodri-oliveira-dev\/?$/i],
  ["hashnode", "https://hashnode.com", /^\/@rodri-oliveira-dev\/?$/i],
  ["medium", "https://medium.com", /^\/@rodrigodotnet\/?$/i],
];
const COPY = {
  "pt-BR": {
    home: "/",
    preferences: "Preferências de estatísticas",
    privacy: "Privacidade das estatísticas",
    disabled: "A coleta de estatísticas está desativada.",
    accept: "Aceitar estatísticas",
    decline: "Recusar estatísticas",
    revoke: "Revogar consentimento",
    prompt: "Escolha se deseja permitir a coleta de estatísticas.",
    granted: "Sua autorização para a coleta de estatísticas foi salva.",
    available: "A coleta está disponível.",
    checking: "Verificando a disponibilidade da coleta.",
    unavailable: "A coleta está temporariamente indisponível.",
    blocked: "A coleta está bloqueada por segurança.",
    incompatible: "A coleta está indisponível neste ambiente.",
    offline: "A coleta está indisponível sem conexão.",
    denied: "Você recusou a coleta de estatísticas.",
    expired: "Sua autorização expirou. Escolha se deseja permitir a coleta de estatísticas.",
    revoked: "Sua autorização foi retirada. A coleta de estatísticas está desativada.",
    saveFailed: "Não foi possível salvar sua escolha. As estatísticas estão desativadas nesta página.",
  },
  en: {
    home: "/en/",
    preferences: "Analytics preferences",
    privacy: "Analytics privacy",
    disabled: "Analytics is currently off.",
    accept: "Allow analytics",
    decline: "Decline analytics",
    revoke: "Withdraw consent",
    prompt: "Choose whether to allow analytics.",
    granted: "Your consent for analytics is saved.",
    available: "Analytics is available.",
    checking: "Checking analytics availability.",
    unavailable: "Analytics is temporarily unavailable.",
    blocked: "Analytics is blocked for security.",
    incompatible: "Analytics is unavailable in this environment.",
    offline: "Analytics is unavailable offline.",
    denied: "You declined analytics.",
    expired: "Your consent expired. Choose whether to allow analytics.",
    revoked: "You withdrew your consent. Analytics is currently off.",
    saveFailed: "Your choice could not be saved. Analytics is off on this page.",
  },
  "es-419": {
    home: "/es/",
    preferences: "Preferencias de estadísticas",
    privacy: "Privacidad de las estadísticas",
    disabled: "La recopilación de estadísticas está desactivada.",
    accept: "Aceptar estadísticas",
    decline: "Rechazar estadísticas",
    revoke: "Revocar el consentimiento",
    prompt: "Elige si deseas permitir la recopilación de estadísticas.",
    granted: "Se guardó tu autorización para la recopilación de estadísticas.",
    available: "La recopilación está disponible.",
    checking: "Verificando si la recopilación está disponible.",
    unavailable: "La recopilación está temporalmente indisponible.",
    blocked: "La recopilación está bloqueada por seguridad.",
    incompatible: "La recopilación no está disponible en este entorno.",
    offline: "La recopilación no está disponible sin conexión.",
    denied: "Rechazaste la recopilación de estadísticas.",
    expired: "Tu autorización venció. Elige si deseas permitir la recopilación de estadísticas.",
    revoked: "Retiraste tu autorización. La recopilación de estadísticas está desactivada.",
    saveFailed: "No se pudo guardar tu elección. Las estadísticas están desactivadas en esta página.",
  },
};

function parsePreference(value) {
  if (value === null) return { decision: "absent" };
  try {
    const record = JSON.parse(value);
    if (Number.isSafeInteger(record?.expires) && ["granted", "denied", "revoked"].includes(record.decision)) {
      const remaining = record.expires - Date.now();
      if (remaining <= 0) return { decision: "expired" };
      if (remaining <= WINDOW_MS) return record;
    }
  } catch { /* Invalid preferences cannot enable analytics. */ }
  return { decision: "invalid" };
}

function readPreference() {
  try { return parsePreference(localStorage.getItem(PREFERENCE)); }
  catch { return { decision: "unavailable" }; }
}

function clearAnalyticsCookies() {
  // The deployment uses Path=/ and the canonical domain. Also expire host-only cookies.
  try {
    for (const field of document.cookie.split(";")) {
      const name = field.split("=", 1)[0].trim();
      if (!/^_ga(?:_[A-Za-z0-9_]+)?$/.test(name)) continue;
      const expired = `${name}=; Max-Age=0; Path=/; SameSite=Lax; Secure`;
      document.cookie = expired;
      document.cookie = expired + "; Domain=rodrioliveira.com";
    }
  } catch { /* Cookie access may be blocked by the browser. */ }
}

function analyticsEvent(event) {
  if (event.defaultPrevented || !event.isTrusted || event.button !== (event.type === "auxclick" ? 1 : 0)) return null;
  const link = event.target.closest?.("a[href], button[data-resume-download]");
  const address = link?.href ?? link?.dataset?.resumeDownload;
  if (!address) return null;
  const url = new URL(address);
  if (url.username || url.password) return null;
  if (link.hasAttribute("data-book-download")) {
    if (!BOOK_PAGES.has(location.pathname) || url.origin !== "https://github.com" ||
        url.href !== url.origin + url.pathname) return null;
    const format = BOOK_ASSET.exec(url.pathname)?.[1];
    return format ? ["book_download_intent", { file_extension: format }] : null;
  }
  const resumeLanguage = url.origin === ORIGIN && RESUMES.get(url.pathname);
  if (resumeLanguage && (link.hasAttribute("download") || link.dataset?.resumeDownload)) {
    return ["file_download", { file_extension: "pdf", resume_language: resumeLanguage }];
  }
  if (url.origin + url.pathname === NEWSLETTER) return ["newsletter_click", { destination: "linkedin" }];
  if (url.protocol === "mailto:" && url.pathname === "rodrigodotnet@outlook.com" &&
      !link.closest?.(".analytics-notice")) return ["contact_click", { destination: "email" }];
  if (url.origin === "https://wa.me" && link.closest?.(".contact-email-whatsapp, .contact-links, .services-cta")) {
    return ["contact_click", { destination: "whatsapp" }];
  }
  const profile = PROFILES.find(([, origin, path]) => url.origin === origin && path.test(url.pathname));
  if (profile?.[0] === "linkedin" && link.closest?.(".contact-links, .services-cta")) {
    return ["contact_click", { destination: "linkedin" }];
  }
  return profile ? ["professional_link_click", { destination: profile[0] }] : null;
}

function sanitizedTrafficSource() {
  try {
    const referrer = new URL(document.referrer);
    if (referrer.protocol === "https:" && !referrer.username && !referrer.password && !referrer.port) {
      for (const [source, hosts] of TRAFFIC_HOSTS) {
        if (hosts.includes(referrer.hostname)) return source;
      }
    }
  } catch { /* The browser may suppress the referrer. */ }
  return "direct_or_unknown";
}

function clearLanguageChange() {
  try { sessionStorage.removeItem(LANGUAGE_CHANGE); } catch { /* Optional navigation receipt. */ }
}

function receiveLanguageChange(canonical, language, preference) {
  try {
    const change = JSON.parse(sessionStorage.getItem(LANGUAGE_CHANGE));
    clearLanguageChange();
    if (change && performance.getEntriesByType("navigation")[0]?.type === "navigate" &&
        change.to === canonical && change.language === language && change.until > Date.now() &&
        change.until <= Date.now() + 15000 && preference.decision === "granted" &&
        change.expiry === preference.expires) {
      const source = new URL(document.referrer);
      if (source.origin === ORIGIN && source.pathname === change.from) return change.until;
    }
  } catch { /* A missing or invalid receipt never produces a metric. */ }
}

function mountPreferences(footer, copy) {
  const panel = document.createElement("details");
  panel.className = "analytics-preferences";
  panel.dataset.analytics = "";
  const summary = document.createElement("summary");
  summary.textContent = copy.preferences;
  const state = document.createElement("p");
  state.dataset.analyticsStatus = "";
  state.setAttribute("role", "status");
  state.textContent = copy.disabled;
  const controls = document.createElement("div");
  controls.dataset.analyticsControls = "";
  controls.hidden = true;
  const buttons = ["accept", "decline", "revoke"].map((action) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("data-analytics-" + action, "");
    button.textContent = copy[action];
    return button;
  });
  controls.append(...buttons);
  panel.append(summary, state, controls);
  const privacy = footer.querySelector("#analytics-privacy");
  if (!privacy) {
    const notice = document.createElement("a");
    notice.href = copy.home + "#analytics-privacy";
    notice.textContent = copy.privacy;
    panel.append(notice);
  }
  (privacy ?? footer).append(panel);
  return { state, controls, buttons };
}

function pageKind(footer) {
  if (document.querySelector("main.editorial-library, main[data-pwa-library], main[data-pwa-offline]") ||
      location.pathname === "/privacidade-web-push/") return "";
  if (document.querySelector("main.authorial-reading")) return "article";
  if (document.querySelector("main.authorial-index")) return "article_index";
  if (document.querySelector("main.rss-page")) return "rss";
  return footer.classList.contains("resume-footer") ? "resume" : "page";
}

async function verifiedController(attempt, installed) {
  const timer = setTimeout(() => attempt.abort(), 2500);
  try {
    const response = await fetch(PROBE, {
      method: "POST", mode: "no-cors", keepalive: true, credentials: "omit",
      cache: "no-store", redirect: "error", referrerPolicy: "no-referrer", signal: attempt.signal,
      ...(installed && { headers: { Accept: PWA_PROBE_TYPE } }),
    });
    const token = response.headers.get("X-Portfolio-Analytics-Cycle");
    const cycle = response.status === 204 && response.headers.get("X-Portfolio-Analytics") === CONTAINMENT &&
      /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(token) ? token : undefined;
    // Protocol 3 Workers cannot enforce the installed-context policy.
    if (response.headers.get("X-Portfolio-Analytics-Protocol") !== (installed ? "4" : "3")) {
      return { reason: "worker-incompatible", cycle };
    }
    if (cycle) return { cycle };
    const reason = response.headers.get("X-Portfolio-Analytics-Diagnostic");
    return { reason: WORKER_FAILURES.has(reason) ? reason : "edge-response" };
  } catch {
    return { reason: attempt.signal.aborted ? "probe-timeout" : "probe-unreachable" };
  } finally {
    clearTimeout(timer);
  }
}

function cancelAnalyticsCycle(controller, cycle) {
  if (!cycle) return;
  try { controller.postMessage({ type: CONTAINMENT, action: "cancel", cycle }); }
  catch { /* The previous Worker may already have been replaced. */ }
}

function initialize(footer, copy, language, config) {
  const { state, controls, buttons } = mountPreferences(footer, copy);
  if (location.origin !== ORIGIN) return;
  controls.hidden = false;
  const { enabled, measurementId } = config;
  const installed = navigator.standalone === true || window.matchMedia?.("(display-mode: standalone)").matches;
  const configured = enabled && /^G-[A-Z0-9]+$/.test(measurementId);
  const capable = typeof window.matchMedia === "function" && typeof fetch === "function" &&
    typeof AbortController === "function" && typeof MessageChannel === "function" &&
    typeof Request === "function" && "keepalive" in Request.prototype;
  const worker = navigator.serviceWorker;
  const [accept, decline, revoke] = buttons;
  const canonical = document.querySelector('link[rel="canonical"]')?.href;
  const collectPage = pageKind(footer);
  const flag = `ga-disable-${measurementId}`;
  const eventContext = {
    page_location: canonical, page_referrer: "", ignore_referrer: true, page_title: collectPage,
    page_language: language, visit_context: installed ? "pwa" : "browser", content_type: collectPage,
  };
  const entry = document.documentElement;
  const publicQuery = entry.getAttribute("data-analytics-public-query-entry") ?? "";
  const eligibleEntry = entry.hasAttribute("data-analytics-canonical-entry") ||
    entry.hasAttribute("data-analytics-public-anchor-entry") || publicQuery;
  const safePage = collectPage && eligibleEntry &&
    canonical === ORIGIN + location.pathname && /^\/(?:[a-z0-9-]+\/)*$/.test(location.pathname);
  const enteredOnline = navigator.onLine;
  const languageChange = receiveLanguageChange(canonical, language, readPreference());
  const emitted = new Set();
  let catalogSearchActive = false;
  let visibilityEpoch = 0;
  let debug = false;
  try { debug = sessionStorage.getItem(DEBUG) === "1"; } catch { /* Optional local diagnostic. */ }

  let phase = "idle";
  let persistenceFailed = false;
  let reloadRequired = false;
  let pendingReload;
  let reloading = false;
  let diagnostic;
  let script;
  let policy;
  let commands;
  let loaded = false;
  let configuredExpiry;
  let controller;
  let activatingController;
  let cycle;
  let probe;
  let suspended = false;
  let expiryTimer;
  let retryTimer;
  let retries = 0;

  function hasCollectionAddress() {
    if (canonical !== ORIGIN + location.pathname) return false;
    if (!location.search || location.search === publicQuery) return true;
    if (collectPage !== "article_index") return false;
    const params = new URLSearchParams(location.search);
    const topic = document.querySelector("#article-tag");
    return [...params].every(([key, value]) => params.getAll(key).length === 1 &&
      ((key === "tag" && Array.from(topic?.options ?? []).some((option) => option.value === value)) ||
       (key === "q" && catalogSearchActive && value.length > 0 && value.length <= 160 &&
        !/[\u0000-\u001f\u007f\ufffd]/.test(value))));
  }

  function eligible(preference = readPreference()) {
    return configured && capable && safePage && enteredOnline && !persistenceFailed && !suspended && navigator.onLine &&
      (!installed || document.visibilityState === "visible") &&
      hasCollectionAddress() && preference.decision === "granted" &&
      (configuredExpiry === undefined || configuredExpiry === preference.expires);
  }

  function collectionAvailability(preference) {
    if (!enabled) return "blocked";
    if (!configured || !capable || diagnostic === "worker-incompatible") return "incompatible";
    if (!navigator.onLine || (!enteredOnline && !pendingReload)) return "offline";
    if ((phase === "blocked" && !pendingReload) || !safePage || !hasCollectionAddress()) return "blocked";
    if (pendingReload || phase === "checking" || phase === "loading") return "checking";
    if (phase === "available" && eligible(preference) && controller === worker?.controller) return "available";
    return "unavailable";
  }

  function renderStatus(preference = readPreference()) {
    const decision = persistenceFailed ? "unavailable" : preference.decision;
    const availability = collectionAvailability(preference);
    const messages = {
      granted: copy.granted + " " + copy[availability],
      revoked: copy.revoked,
      denied: copy.denied,
      expired: copy.expired,
      unavailable: copy.saveFailed,
    };
    const message = messages[decision] ?? copy.prompt;
    if (state.textContent !== message) state.textContent = message;
    state.dataset.analyticsPreference = decision;
    state.dataset.analyticsAvailability = availability;
    if (debug) state.dataset.analyticsDiagnostic = decision === "granted"
      ? diagnostic ?? phase : "consent-" + decision;
  }

  function stopCollection(reason, terminal = false) {
    if (reason === "offline" || reason.startsWith("consent-")) clearLanguageChange();
    if (terminal && reason.startsWith("consent-")) reloadRequired = true;
    if (phase === "blocked") return;
    const pending = probe;
    probe = undefined;
    pending?.abort();
    clearTimeout(retryTimer);
    retryTimer = undefined;
    phase = terminal ? "blocked" : "paused";
    diagnostic = reason;
    if (commands) window[flag] = true;
    const retiredCycle = cycle;
    cycle = undefined;
    cancelAnalyticsCycle(controller, retiredCycle);
    if (terminal) {
      script?.remove();
      script = undefined;
      // An in-flight library may still evaluate. Leave its destination disabled.
      if (configuredExpiry === undefined && commands) commands.length = 0;
    }
    renderStatus();
  }

  function recover(reason) {
    stopCollection(reason, reason === "edge-denied" || reason === "edge-pwa-denied");
    if (phase === "blocked" || !eligible() || document.visibilityState !== "visible" ||
        retries === RETRY_DELAYS.length) return;
    retryTimer = setTimeout(() => {
      retryTimer = undefined;
      void startCollection();
    }, RETRY_DELAYS[retries++]);
  }

  function gtag() {
    window.dataLayer.push(arguments);
  }

  function canEmit() {
    return phase === "available" && Boolean(cycle) && controller === worker?.controller && eligible();
  }

  function emit(name, parameters = {}) {
    if (!canEmit() || (ONCE_PER_DOCUMENT.has(name) && emitted.has(name))) return;
    gtag("event", name, { ...eventContext, ...parameters, send_to: measurementId });
    if (ONCE_PER_DOCUMENT.has(name)) emitted.add(name);
  }

  function enableTag() {
    const preference = readPreference();
    if (phase !== "loading" || !eligible(preference) || controller !== worker.controller) return;
    if (configuredExpiry === undefined) {
      configuredExpiry = preference.expires;
      const settings = { ...TAG_SETTINGS, cookie_flags: "Expires=" + new Date(preference.expires).toUTCString() };
      // Set the tag-wide defaults before allowing the destination to send.
      gtag("set", { ...settings, ...eventContext });
      phase = "available";
      window[flag] = false;
      gtag("consent", "update", { ...BLOCKED, analytics_storage: "granted" });
      gtag("js", new Date());
      gtag("config", measurementId, {
        ...settings, allow_google_signals: false, allow_ad_personalization_signals: false,
      });
      emit("page_view", { traffic_source: sanitizedTrafficSource() });
      if (languageChange > Date.now()) emit("language_change");
    } else {
      phase = "available";
      window[flag] = false;
    }
    diagnostic = undefined;
    renderStatus(preference);
  }

  function loadTag() {
    const url = `${TAG}?id=${measurementId}`;
    const tag = document.createElement("script");
    try {
      policy ??= window.trustedTypes?.createPolicy("portfolio-analytics", {
        createScriptURL(value) {
          if (value !== url) throw new TypeError("Unexpected Analytics script URL");
          return value;
        },
      });
      tag.src = policy ? policy.createScriptURL(url) : url;
    } catch {
      stopCollection("tag-policy", true);
      return;
    }
    tag.async = true;
    tag.referrerPolicy = "no-referrer";
    tag.addEventListener("load", () => {
      if (script !== tag) return;
      loaded = true;
      if (eligible()) enableTag();
      else syncPreference();
    }, { once: true });
    tag.addEventListener("error", () => {
      if (script !== tag) return;
      tag.remove();
      script = undefined;
      if (phase === "loading") recover("tag-unreachable");
    }, { once: true });
    window[flag] = true;
    if (!commands) {
      window.dataLayer = commands = [];
      gtag("consent", "default", BLOCKED);
    }
    script = tag;
    document.head.append(tag);
  }

  async function startCollection() {
    if (phase === "checking" || phase === "loading" || phase === "available" || phase === "blocked" ||
        retryTimer !== undefined || document.visibilityState !== "visible") return;
    if (!eligible()) return;
    const candidate = worker?.controller;
    if (candidate?.scriptURL !== ORIGIN + "/sw.js") {
      diagnostic = "worker-unavailable";
      renderStatus();
      return;
    }
    if (candidate.state !== "activated") {
      diagnostic = "worker-unavailable";
      if (candidate.state === "activating" && activatingController !== candidate) {
        activatingController = candidate;
        candidate.addEventListener("statechange", () => {
          if (activatingController === candidate) activatingController = undefined;
          if (candidate === worker.controller) syncPreference(true);
        }, { once: true });
      }
      renderStatus();
      return;
    }
    const attempt = new AbortController();
    probe = attempt;
    phase = "checking";
    diagnostic = undefined;
    renderStatus();
    const result = await verifiedController(attempt, installed);
    if (probe !== attempt) {
      cancelAnalyticsCycle(candidate, result.cycle);
      return;
    }
    probe = undefined;
    if (candidate !== worker.controller) {
      cancelAnalyticsCycle(candidate, result.cycle);
      stopCollection("worker-changed");
      void startCollection();
      return;
    }
    if (result.reason === "worker-incompatible") {
      cancelAnalyticsCycle(candidate, result.cycle);
      stopCollection(result.reason);
      return;
    }
    if (result.reason) {
      recover(result.reason);
      return;
    }
    controller = candidate;
    cycle = result.cycle;
    if (!eligible()) {
      syncPreference();
      if (phase === "checking") stopCollection("document-paused");
      return;
    }
    if (window.dataLayer !== commands) {
      stopCollection("tag-conflict", true);
      return;
    }
    phase = "loading";
    if (loaded) enableTag();
    else if (!script) loadTag();
  }

  function syncPreference(start = false) {
    clearTimeout(expiryTimer);
    const preference = readPreference();
    if (preference.expires) {
      expiryTimer = setTimeout(syncPreference, Math.min(preference.expires - Date.now() + 1, 2147483647));
    }
    if (pendingReload && (preference.decision !== "granted" || preference.expires !== pendingReload)) {
      pendingReload = undefined;
    }
    if (pendingReload && navigator.onLine && !reloading && (!installed || document.visibilityState === "visible")) {
      reloading = true;
      // A new document must earn its own Worker cycle and configure a fresh tag.
      clearAnalyticsCookies();
      if (location.hash) location.replace(canonical);
      else location.reload();
      return;
    }
    if (preference.decision !== "granted") {
      if (commands || probe) stopCollection("consent-" + preference.decision, Boolean(commands));
      clearAnalyticsCookies();
    } else if (configuredExpiry !== undefined && configuredExpiry !== preference.expires) {
      stopCollection("consent-changed", true);
      clearAnalyticsCookies();
    } else if (start) {
      void startCollection();
    }
    if (preference.decision === "granted" && phase === "idle") {
      if (!configured) diagnostic = "collection-disabled";
      else if (!capable) diagnostic = "capability-unavailable";
      else if (!enteredOnline || !navigator.onLine) diagnostic = "offline";
      else if (!safePage) diagnostic = "page-ineligible";
    }
    renderStatus(preference);
  }

  function choose(decision) {
    const previous = readPreference().decision;
    if (decision === "granted" && previous === "granted" && !persistenceFailed) {
      clearTimeout(retryTimer);
      retryTimer = undefined;
      retries = 0;
      syncPreference(true);
      return;
    }
    if (decision !== "granted") {
      decision = previous === "granted" || previous === "revoked" ? "revoked" : "denied";
      stopCollection("consent-" + decision, decision === "revoked" || Boolean(commands));
    }
    const expires = Date.now() + WINDOW_MS;
    try {
      localStorage.setItem(PREFERENCE, JSON.stringify({ decision, expires }));
      const saved = readPreference();
      if (saved.decision !== decision || saved.expires !== expires) {
        throw new Error("Preference could not be verified");
      }
    } catch {
      persistenceFailed = true;
      pendingReload = undefined;
      stopCollection("consent-unavailable", true);
      clearAnalyticsCookies();
      renderStatus();
      return;
    }
    persistenceFailed = false;
    if (decision === "granted" && reloadRequired && enteredOnline && configured && capable && safePage &&
        (!location.search || location.search === publicQuery)) {
      pendingReload = expires;
    }
    syncPreference(decision === "granted");
  }

  accept.addEventListener("click", (event) => { if (event.isTrusted) choose("granted"); });
  decline.addEventListener("click", () => choose("denied"));
  revoke.addEventListener("click", () => choose("denied"));
  window.addEventListener("storage", (event) => {
    if (event.key !== PREFERENCE && event.key !== null) return;
    const { decision } = parsePreference(event.newValue);
    if (decision !== "granted") pendingReload = undefined;
    if (decision !== "granted" && (commands || probe)) {
      stopCollection("consent-changed", decision === "revoked" || Boolean(commands));
    }
    syncPreference(decision === "granted");
  });
  if (!configured || !capable) {
    syncPreference();
    return;
  }
  worker?.addEventListener("message", (event) => {
    if (!controller || event.source !== controller || controller !== worker.controller || event.data?.type !== CONTAINMENT) return;
    if (event.data.action === "consent" && event.ports.length === 1) {
      const [port] = event.ports;
      const preference = readPreference();
      const active = cycle && event.data.cycle === cycle && (phase === "loading" || phase === "available");
      const receipt = !navigator.onLine ? "offline" :
        ["absent", "expired", "revoked", "denied"].includes(preference.decision) ? "consent-" + preference.decision :
          (active && eligible(preference)) || "document-paused";
      port.postMessage(receipt);
      port.close();
      if (preference.decision !== "granted") syncPreference();
    } else if (cycle && event.data.cycle === cycle && WORKER_FAILURES.has(event.data.reason)) {
      recover(event.data.reason);
    } else if (cycle && event.data.cycle === undefined && event.data.reason === "cycle-unavailable") {
      recover(event.data.reason);
    }
  });
  worker?.addEventListener("controllerchange", () => {
    stopCollection("worker-changed");
    controller = undefined;
    activatingController = undefined;
    retries = 0;
    syncPreference(true);
  });
  worker?.startMessages?.();
  window.addEventListener("offline", () => { if (readPreference().decision === "granted") stopCollection("offline"); });
  window.addEventListener("online", () => syncPreference(true));
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    suspended = false;
    syncPreference(true);
  });
  window.addEventListener("pagehide", (event) => {
    if (!event.persisted && !installed) return;
    suspended = true;
    stopCollection("document-paused");
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) visibilityEpoch += 1;
    if (installed && document.visibilityState === "hidden") stopCollection("document-paused");
    else if (!navigator.onLine && commands) stopCollection("offline");
    syncPreference(document.visibilityState === "visible");
  });
  const recordInteraction = (event) => {
    if (!canEmit()) return;
    const languageLink = event.type === "click" && event.isTrusted && !event.defaultPrevented && event.button === 0 &&
      !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey &&
      event.target.closest?.(".language-switcher a[lang]");
    if (languageLink && (!languageLink.target || languageLink.target === "_self")) {
      const to = new URL(languageLink.href);
      const targetLanguage = languageLink.lang === "es" ? "es-419" : languageLink.lang;
      if (to.origin === ORIGIN && to.href === to.origin + to.pathname && to.pathname !== location.pathname &&
          targetLanguage !== language && Object.hasOwn(COPY, targetLanguage)) {
        try {
          sessionStorage.setItem(LANGUAGE_CHANGE, JSON.stringify({
            from: location.pathname, to: to.href, language: targetLanguage,
            expiry: readPreference().expires, until: Date.now() + 15000,
          }));
        } catch { /* A language switch remains a plain link. */ }
      }
    }
    const interaction = analyticsEvent(event);
    if (interaction) emit(...interaction);
  };
  document.addEventListener("click", recordInteraction);
  document.addEventListener("auxclick", recordInteraction);
  window.addEventListener("appinstalled", (event) => {
    if (event.isTrusted) emit("pwa_install");
  });
  window.addEventListener("portfolio-analytics-action", ({ detail }) => {
    const action = ACTIONS.get(detail?.name);
    if (!action || action[0] !== collectPage || !(detail.event instanceof Event) ||
        !detail.event.isTrusted || typeof detail.ready !== "function" || !canEmit()) return;
    if (detail.name === "article_search") catalogSearchActive = true;
    const [, name, destination] = action;
    const actionCycle = cycle;
    const actionVisibility = visibilityEpoch;
    let completed = false;
    detail.ready(() => {
      if (completed) return;
      completed = true;
      if (actionCycle === cycle && actionVisibility === visibilityEpoch) {
        emit(name, destination ? { destination } : undefined);
      }
    });
  });
  syncPreference(true);
}

function bootstrap(config = CONFIG) {
  const footer = document.querySelector("footer.site-footer, footer.resume-footer");
  const language = document.documentElement.lang;
  if (footer && Object.hasOwn(COPY, language)) initialize(footer, COPY[language], language, config);
}

bootstrap();
