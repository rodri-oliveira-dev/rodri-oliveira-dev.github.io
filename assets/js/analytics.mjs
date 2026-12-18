const CONFIG = Object.freeze({
  measurementId: "",
  enabled: false,
});

const ORIGIN = "https://rodrioliveira.com";
const TAG = "https://www.googletagmanager.com/gtag/js";
const PREFERENCE = "portfolio-analytics-v1";
const LIFETIME_SECONDS = 90 * 24 * 60 * 60;
const WINDOW_MS = LIFETIME_SECONDS * 1000;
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
    prompt: "Permitir a medição de uso do portfólio com o Google Analytics?",
    granted: "Você aceitou as estatísticas neste navegador.",
    denied: "As estatísticas estão desativadas neste navegador.",
    unavailable: "Não foi possível salvar sua escolha. As estatísticas estão desativadas nesta página.",
  },
  en: {
    prompt: "Allow Google Analytics to measure how this portfolio is used?",
    granted: "You allowed analytics in this browser.",
    denied: "Analytics is off in this browser.",
    unavailable: "Your choice could not be saved. Analytics is off on this page.",
  },
  "es-419": {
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

function initialize(panel) {
  if (location.origin !== ORIGIN) return;
  if (!CONFIG.enabled || !/^G-[A-Z0-9]+$/.test(CONFIG.measurementId)) {
    clearAnalyticsCookies();
    return;
  }
  const language = document.documentElement.lang;
  const copy = COPY[language];
  if (!copy) return;
  const state = panel.querySelector("[data-analytics-status]");
  const controls = panel.querySelector("[data-analytics-controls]");
  const accept = controls.querySelector("[data-analytics-accept]");
  const decline = controls.querySelector("[data-analytics-decline]");
  const revoke = controls.querySelector("[data-analytics-revoke]");
  const canonical = document.querySelector('link[rel="canonical"]')?.href;
  const collectPage = panel.dataset.analyticsPage;
  const flag = `ga-disable-${CONFIG.measurementId}`;
  const installed = navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  const safePage = collectPage && canonical === ORIGIN + location.pathname &&
    /^\/(?:[a-z0-9-]+\/)*$/.test(location.pathname) && !location.search && !location.hash;

  let script;
  let commands;
  let ready = false;
  let stopped = !navigator.onLine;
  let expiryTimer;

  function canCollect() {
    return safePage && !stopped && navigator.onLine && !location.search &&
      readPreference()?.decision === "granted";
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

  function startCollection() {
    if (script || !canCollect()) return;
    const url = `${TAG}?id=${CONFIG.measurementId}`;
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
      if (!canCollect()) {
        stopCollection();
        return;
      }
      commands = null;
      ready = true;
      gtag("event", "page_view", { send_to: CONFIG.measurementId });
    }, { once: true });
    tag.addEventListener("error", stopCollection, { once: true });
    if (window.dataLayer !== undefined) return;
    window[flag] = false;
    window.dataLayer = commands = [];
    gtag("consent", "default", BLOCKED);
    gtag("consent", "update", { ...BLOCKED, analytics_storage: "granted" });
    gtag("set", {
      page_location: canonical,
      page_referrer: "",
      ignore_referrer: true,
      page_title: collectPage,
      page_language: language,
      visit_context: installed ? "pwa" : "browser",
      content_type: collectPage,
    });
    gtag("js", new Date());
    gtag("config", CONFIG.measurementId, {
      send_page_view: false,
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_domain: "rodrioliveira.com",
      cookie_path: "/",
      cookie_expires: LIFETIME_SECONDS,
      cookie_update: false,
    });
    script = tag;
    document.head.append(tag);
  }

  function syncPreference(start = false) {
    clearTimeout(expiryTimer);
    const preference = readPreference();
    if (preference?.decision === "granted") {
      expiryTimer = setTimeout(syncPreference, Math.min(preference.expires - Date.now() + 1, 2147483647));
      state.textContent = copy.granted;
      if (start) startCollection();
      return;
    }
    if (script) stopCollection();
    clearAnalyticsCookies();
    state.textContent = preference ? copy.denied : copy.prompt;
  }

  function choose(decision) {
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
  accept.addEventListener("click", () => choose("granted"));
  decline.addEventListener("click", () => choose("denied"));
  revoke.addEventListener("click", () => choose("denied"));
  window.addEventListener("storage", (event) => {
    if (event.key !== PREFERENCE && event.key !== null) return;
    if (script && parsePreference(event.newValue)?.decision !== "granted") stopCollection();
    syncPreference();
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
    if (interaction) gtag("event", interaction[0], { ...interaction[1], send_to: CONFIG.measurementId });
  };
  document.addEventListener("click", recordInteraction);
  document.addEventListener("auxclick", recordInteraction);
  syncPreference(true);
}

const panel = document.querySelector("[data-analytics]");
if (panel) initialize(panel);
