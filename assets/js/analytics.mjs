const CONFIG = Object.freeze({
  measurementId: "G-2FV9XXP4RE",
  enabled: true,
  approvedBrowser: "159",
  approvedInstalled: false,
});

const ORIGIN = "https://rodrioliveira.com";
const TAG = "https://www.googletagmanager.com/gtag/js";
const PROBE = "/api/analytics/probe";
const CONTAINMENT = "portfolio-analytics-v1";
const PREFERENCE = "portfolio-analytics-v1";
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
    prompt: "Permitir a medição de uso do portfólio com o Google Analytics?",
    granted: "Você aceitou as estatísticas neste navegador.",
    denied: "As estatísticas estão desativadas neste navegador.",
    unavailable: "Não foi possível salvar sua escolha. As estatísticas estão desativadas nesta página.",
  },
  en: {
    home: "/en/",
    preferences: "Analytics preferences",
    privacy: "Analytics privacy",
    disabled: "Analytics is currently off.",
    accept: "Allow analytics",
    decline: "Decline analytics",
    revoke: "Withdraw consent",
    prompt: "Allow Google Analytics to measure how this portfolio is used?",
    granted: "You allowed analytics in this browser.",
    denied: "Analytics is off in this browser.",
    unavailable: "Your choice could not be saved. Analytics is off on this page.",
  },
  "es-419": {
    home: "/es/",
    preferences: "Preferencias de estadísticas",
    privacy: "Privacidad de las estadísticas",
    disabled: "La recopilación de estadísticas está desactivada.",
    accept: "Aceptar estadísticas",
    decline: "Rechazar estadísticas",
    revoke: "Revocar el consentimiento",
    prompt: "¿Permites que Google Analytics mida el uso de este portafolio?",
    granted: "Aceptaste las estadísticas en este navegador.",
    denied: "Las estadísticas están desactivadas en este navegador.",
    unavailable: "No se pudo guardar tu elección. Las estadísticas están desactivadas en esta página.",
  },
};

function parsePreference(value) {
  try {
    const record = JSON.parse(value);
    const remaining = record?.expires - Date.now();
    if (Number.isSafeInteger(record?.expires) && ["granted", "denied"].includes(record.decision) &&
        remaining > 0 && remaining <= WINDOW_MS) return record;
  } catch { /* Invalid preferences cannot enable analytics. */ }
  return null;
}

function readPreference() {
  try { return parsePreference(localStorage.getItem(PREFERENCE)); } catch { return null; }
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
  const link = event.target.closest?.("a[href]");
  if (!link) return null;
  const url = new URL(link.href);
  if (url.username || url.password) return null;
  const resumeLanguage = url.origin === ORIGIN && RESUMES.get(url.pathname);
  if (resumeLanguage && link.hasAttribute("download")) {
    return ["file_download", { file_extension: "pdf", resume_language: resumeLanguage }];
  }
  const profile = PROFILES.find(([, origin, path]) => url.origin === origin && path.test(url.pathname));
  return profile ? ["professional_link_click", { destination: profile[0] }] : null;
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
  const notice = document.createElement("a");
  notice.href = copy.home + "#analytics-privacy";
  notice.textContent = copy.privacy;
  controls.append(...buttons);
  panel.append(summary, state, controls, notice);
  footer.append(panel);
  return { state, controls, buttons };
}

function pageKind(footer) {
  if (document.querySelector("main.authorial-index, main.editorial-library, main[data-pwa-library]") ||
      location.pathname === "/privacidade-web-push/") return "";
  if (document.querySelector("main.authorial-reading")) return "article";
  return footer.classList.contains("resume-footer") ? "resume" : "page";
}

function approvedBrowser(userAgent, version) {
  return /^\d+$/.test(version) && /\(Windows NT 10\.0; Win64; x64\)/.test(userAgent) &&
    userAgent.endsWith(` Chrome/${version}.0.0.0 Safari/537.36`);
}

async function approvedArchitecture() {
  try {
    const hints = await navigator.userAgentData?.getHighEntropyValues?.(["architecture", "bitness"]);
    return hints?.architecture === "x86" && hints.bitness === "64";
  } catch {
    return false;
  }
}

async function verifiedController(worker) {
  const controller = worker?.controller;
  if (controller?.scriptURL !== ORIGIN + "/sw.js") return null;
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), 2500);
  try {
    const response = await fetch(PROBE, {
      method: "POST", mode: "no-cors", keepalive: true, credentials: "omit",
      cache: "no-store", redirect: "error", referrerPolicy: "no-referrer", signal: timeout.signal,
    });
    return response.status === 204 && response.headers.get("X-Portfolio-Analytics") === CONTAINMENT &&
      worker.controller === controller ? controller : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function initialize(footer, copy, language, config) {
  const { state, controls, buttons } = mountPreferences(footer, copy);
  if (location.origin !== ORIGIN) return;
  const { enabled, measurementId } = config;
  const installed = navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  const supported = enabled && /^G-[A-Z0-9]+$/.test(measurementId) &&
    approvedBrowser(navigator.userAgent, config.approvedBrowser) && (!installed || config.approvedInstalled === true);
  const [accept, decline, revoke] = buttons;
  const canonical = document.querySelector('link[rel="canonical"]')?.href;
  const collectPage = pageKind(footer);
  const flag = `ga-disable-${measurementId}`;
  const worker = navigator.serviceWorker;
  const eventContext = {
    page_language: language,
    visit_context: installed ? "pwa" : "browser",
    content_type: collectPage,
  };
  const safePage = collectPage && document.documentElement.hasAttribute("data-analytics-canonical-entry") &&
    canonical === ORIGIN + location.pathname && /^\/(?:[a-z0-9-]+\/)*$/.test(location.pathname);

  let script;
  let commands;
  let controller;
  let architectureCheck;
  let starting = false;
  let ready = false;
  let stopped = !supported || !navigator.onLine;
  let expiryTimer;

  function canCollect(preference = readPreference()) {
    return safePage && !stopped && navigator.onLine && canonical === ORIGIN + location.pathname && !location.search &&
      preference?.decision === "granted";
  }

  function stopCollection() {
    stopped = true;
    if (!script) return;
    window[flag] = true;
    ready = false;
    script.remove();
    // Discard bootstrap commands if the library had not loaded when consent ended.
    if (commands) commands.length = 0;
  }

  function gtag() {
    window.dataLayer.push(arguments);
  }

  async function startCollection() {
    if (starting || script || window.dataLayer !== undefined || !canCollect() || location.href !== canonical) return;
    starting = true;
    if (!(await (architectureCheck ??= approvedArchitecture()))) {
      starting = false;
      if (canCollect()) state.textContent = copy.disabled;
      stopCollection();
      return;
    }
    controller = canCollect() && location.href === canonical ? await verifiedController(worker) : null;
    starting = false;
    if (!controller || controller !== worker?.controller) {
      if (canCollect()) state.textContent = copy.disabled;
      return;
    }
    if (script || window.dataLayer !== undefined || !canCollect() || location.href !== canonical) return;
    const url = `${TAG}?id=${measurementId}`;
    const tag = document.createElement("script");
    try {
      const policy = window.trustedTypes?.createPolicy("portfolio-analytics", {
        createScriptURL(value) {
          if (value !== url) throw new TypeError("Unexpected Analytics script URL");
          return value;
        },
      });
      tag.src = policy ? policy.createScriptURL(url) : url;
    } catch {
      // The HTTP policy must also permit the specific Trusted Types policy.
      return;
    }
    tag.async = true;
    tag.referrerPolicy = "no-referrer";
    tag.addEventListener("load", () => {
      const preference = readPreference();
      if (!canCollect(preference) || location.href !== canonical || controller !== worker.controller) {
        stopCollection();
        return;
      }
      commands = null;
      const settings = { ...TAG_SETTINGS, cookie_flags: "Expires=" + new Date(preference.expires).toUTCString() };
      // Set the tag-wide defaults while the destination is still disabled.
      // Config-only settings did not suppress automatic views in the real tag.
      gtag("set", {
        ...settings,
        page_location: canonical,
        page_referrer: "",
        ignore_referrer: true,
        page_title: collectPage,
        ...eventContext,
      });
      window[flag] = false;
      gtag("consent", "update", { ...BLOCKED, analytics_storage: "granted" });
      gtag("js", new Date());
      gtag("config", measurementId, {
        ...settings,
        allow_google_signals: false,
        allow_ad_personalization_signals: false,
      });
      ready = true;
      state.textContent = copy.granted;
      gtag("event", "page_view", { ...eventContext, send_to: measurementId });
    }, { once: true });
    tag.addEventListener("error", stopCollection, { once: true });
    window[flag] = true;
    window.dataLayer = commands = [];
    gtag("consent", "default", BLOCKED);
    script = tag;
    document.head.append(tag);
  }

  function syncPreference(start = false) {
    clearTimeout(expiryTimer);
    const preference = readPreference();
    if (!supported) {
      controls.hidden = preference?.decision !== "granted";
      clearAnalyticsCookies();
      state.textContent = copy.disabled;
      return;
    }
    if (preference?.decision === "granted") {
      expiryTimer = setTimeout(syncPreference, Math.min(preference.expires - Date.now() + 1, 2147483647));
      state.textContent = stopped ? copy.disabled : copy.granted;
      if (start) void startCollection();
      return;
    }
    if (script) stopCollection();
    clearAnalyticsCookies();
    state.textContent = preference ? copy.denied : copy.prompt;
  }

  function choose(decision) {
    if (decision === "granted" && readPreference()?.decision === "granted") {
      syncPreference(true);
      return;
    }
    if (decision === "denied" && (script || starting)) stopCollection();
    try {
      localStorage.setItem(PREFERENCE, JSON.stringify({ decision, expires: Date.now() + WINDOW_MS }));
    } catch {
      // Block locally even if a prior opt-in could not be overwritten.
      stopCollection();
      clearAnalyticsCookies();
      state.textContent = copy.unavailable;
      return;
    }
    syncPreference(decision === "granted");
  }

  controls.hidden = false;
  accept.hidden = decline.hidden = !supported;
  accept.addEventListener("click", (event) => {
    if (event.isTrusted) choose("granted");
  });
  decline.addEventListener("click", () => choose("denied"));
  revoke.addEventListener("click", () => choose("denied"));
  window.addEventListener("storage", (event) => {
    if (event.key !== PREFERENCE && event.key !== null) return;
    if ((script || starting) && parsePreference(event.newValue)?.decision !== "granted") stopCollection();
    syncPreference();
  });
  if (!supported) {
    syncPreference();
    return;
  }
  worker?.addEventListener("message", (event) => {
    if (!controller || event.source !== controller || controller !== worker.controller) return;
    if (event.data === CONTAINMENT && event.ports.length === 1) {
      const [port] = event.ports;
      port.postMessage(Boolean(script && canCollect()));
      port.close();
    } else if (event.data === CONTAINMENT + "-stop") {
      stopCollection();
      state.textContent = copy.disabled;
    }
  });
  worker?.addEventListener("controllerchange", () => {
    if (script || starting) stopCollection();
    if (script) state.textContent = copy.disabled;
    else void startCollection();
  });
  window.addEventListener("offline", stopCollection);
  window.addEventListener("pageshow", (event) => { if (event.persisted) syncPreference(); });
  window.addEventListener("pagehide", (event) => { if (event.persisted) stopCollection(); });
  document.addEventListener("visibilitychange", () => {
    if (!canCollect() && script) stopCollection();
    if (document.visibilityState === "visible") syncPreference();
  });
  const recordInteraction = (event) => {
    if (!ready || !canCollect()) return;
    const interaction = analyticsEvent(event);
    if (interaction) gtag("event", interaction[0], { ...eventContext, ...interaction[1], send_to: measurementId });
  };
  document.addEventListener("click", recordInteraction);
  document.addEventListener("auxclick", recordInteraction);
  syncPreference(true);
}

function bootstrap(config = CONFIG) {
  const footer = document.querySelector("footer.site-footer, footer.resume-footer");
  const language = document.documentElement.lang;
  if (footer && Object.hasOwn(COPY, language)) initialize(footer, COPY[language], language, config);
}

bootstrap();
