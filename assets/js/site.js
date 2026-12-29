const SITE_LANGUAGE_LABELS = Object.freeze({
  "pt-BR": Object.freeze({
    openNavigation: "Abrir navegação",
    closeNavigation: "Fechar navegação",
    primaryNavigation: "Navegação principal",
    pageNavigation: "Nesta página",
    sectionLinksFor: "Seções de {destination}",
    notificationsLabel: "Gerenciar notificações",
    resumeOffline: "Conecte-se à internet para baixar o currículo em PDF.",
    savePdf: "Salvar PDF",
    pdfReady: "PDF pronto. Selecione Salvar PDF novamente para abrir as opções do dispositivo.",
    pdfFailed: "Não foi possível preparar o PDF para salvar.",
    installedNavigation: "Navegação do aplicativo",
    home: "Início", projects: "Projetos", articles: "Artigos", resume: "Currículo", offline: "Offline", more: "Mais", services: "Serviços", contact: "Contato",
    installHelp: "Ajuda de instalação",
  }),
  en: Object.freeze({
    openNavigation: "Open navigation",
    closeNavigation: "Close navigation",
    primaryNavigation: "Main navigation",
    pageNavigation: "On this page",
    sectionLinksFor: "Sections for {destination}",
    notificationsLabel: "Manage notifications",
    resumeOffline: "Connect to the internet to download the resume PDF.",
    savePdf: "Save PDF",
    pdfReady: "PDF ready. Select Save PDF again to open your device’s options.",
    pdfFailed: "Could not prepare the PDF for saving.",
    installedNavigation: "App navigation",
    home: "Home", projects: "Projects", articles: "Articles", resume: "Resume", offline: "Offline", more: "More", services: "Services", contact: "Contact",
    installHelp: "Installation help",
  }),
  "es-419": Object.freeze({
    openNavigation: "Abrir navegación",
    closeNavigation: "Cerrar navegación",
    primaryNavigation: "Navegación principal",
    pageNavigation: "En esta página",
    sectionLinksFor: "Secciones de {destination}",
    notificationsLabel: "Gestionar notificaciones",
    resumeOffline: "Conéctate a internet para descargar el currículum en PDF.",
    savePdf: "Guardar PDF",
    pdfReady: "El PDF está listo. Selecciona Guardar PDF otra vez para abrir las opciones del dispositivo.",
    pdfFailed: "No se pudo preparar el PDF para guardarlo.",
    installedNavigation: "Navegación de la aplicación",
    home: "Inicio", projects: "Proyectos", articles: "Artículos", resume: "Currículum", offline: "Sin conexión", more: "Más", services: "Servicios", contact: "Contacto",
    installHelp: "Ayuda de instalación",
  }),
});

const resolveSiteLanguage = (language = "") => {
  const normalized = language.trim().toLowerCase();
  if (normalized === "es-419" || normalized.startsWith("es-")) return "es-419";
  if (normalized === "en" || normalized.startsWith("en-")) return "en";
  if (normalized === "pt-br" || normalized.startsWith("pt-")) return "pt-BR";
  return "pt-BR";
};

const RESUME_SECTION_HEADINGS = "main h2[id]";
const SITE_LANGUAGE_PATHS = Object.freeze({
  "pt-BR": Object.freeze({ home: "/", articles: "/artigos/", resume: "/curriculo/", services: "/servicos/", offline: "/biblioteca-offline/", notifications: "/notificacoes/" }),
  en: Object.freeze({ home: "/en/", articles: "/en/articles/", resume: "/en/resume/", services: "/en/services/", offline: "/en/offline-library/", notifications: "/notificacoes/?lang=en" }),
  "es-419": Object.freeze({ home: "/es/", articles: "/es/articulos/", resume: "/es/curriculo/", services: "/es/servicios/", offline: "/es/biblioteca-offline/", notifications: "/notificacoes/?lang=es" }),
});

const SITE_DESTINATIONS = [
  ["home", "m3 10 9-7 9 7M5 9v11h5v-6h4v6h5V9"],
  ["resume", "M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"],
  ["projects", "M3 7h7l2 3h9v9H3z"],
  ["articles", "M12 6c-3-2-6-2-9-1v13c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zm0 0v13"],
  ["services", "M3 8h18v12H3zm5 0V4h8v4M3 13h18m-9-1v3"],
  ["contact", "M3 5h18v14H3zm0 1 9 7 9-7"],
];

const destinationHref = (paths, key) => paths[key] || paths.home + "#" + key;

const canonicalPagePath = (path) => path.replace(/\/index\.html$/, "/");

const enableCaseStudyScroll = () => {
  const regions = document.querySelectorAll("main :is(.case-study-code, .case-study-table-wrap)[tabindex]");
  if (!regions.length) return;

  const syncScrollableRegions = () => {
    for (const region of regions) {
      if (region.scrollWidth > region.clientWidth) region.tabIndex = 0;
      else if (document.activeElement === region) region.tabIndex = -1;
      else region.removeAttribute("tabindex");
    }
  };

  syncScrollableRegions();
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(syncScrollableRegions);
    for (const region of regions) observer.observe(region);
  } else {
    window.addEventListener("resize", syncScrollableRegions);
  }
  const contentObserver = new MutationObserver(syncScrollableRegions);
  for (const region of regions) {
    contentObserver.observe(region, { subtree: true, childList: true, characterData: true });
    region.addEventListener("blur", () => {
      if (region.tabIndex === -1) region.removeAttribute("tabindex");
    });
  }
  document.fonts?.addEventListener("loadingdone", syncScrollableRegions);
  window.addEventListener("pageshow", syncScrollableRegions);
};

const currentInstalledDestination = (pathname, hash, paths) => {
  if (pathname === paths.home) {
    if (hash === "#projects") return "projects";
    return "home";
  }
  if (pathname.includes("/case-studies/")) return "projects";
  if (Object.values(SITE_LANGUAGE_PATHS).some((entry) => pathname.startsWith(entry.articles))) return "articles";
  if (Object.values(SITE_LANGUAGE_PATHS).some((entry) => pathname === entry.resume)) return "resume";
  return "";
};

const restoreInstalledLanguage = (languageKey, isInstalledContext) => {
  // The manifest starts at /. Explicit language choices affect only a clean app launch.
  if (window.location.pathname !== "/" || window.location.search || window.location.hash || !isInstalledContext()) return;
  let preferred;
  try { preferred = window.localStorage.getItem(languageKey); } catch { return; }
  const destination = SITE_LANGUAGE_PATHS[preferred]?.home;
  if (!destination || destination === "/") return;
  const openPreferred = async () => {
    try { return Boolean(await window.caches?.match(destination)); } catch { return false; }
  };
  openPreferred().then((available) => {
    if (available && window.location.pathname === "/" && !window.location.hash && !window.location.search)
      window.location.replace(destination);
  }).catch(() => { /* Keep the Portuguese start page if availability cannot be checked. */ });
};

const createInstalledNavigation = (labels, paths) => {
  const installedNav = document.createElement("nav");
  installedNav.className = "installed-nav";
  installedNav.setAttribute("aria-label", labels.installedNavigation);
  for (const key of ["home", "projects", "articles", "resume"]) {
    const link = document.createElement("a");
    link.href = destinationHref(paths, key);
    link.textContent = labels[key];
    link.dataset.destination = key;
    if (key === "articles" && document.querySelector(".authorial-reading")) {
      link.dataset.authorialBack = "";
    }
    installedNav.appendChild(link);
  }
  const moreButton = document.createElement("button");
  moreButton.type = "button";
  moreButton.textContent = labels.more;
  moreButton.setAttribute("aria-controls", "mobile-navigation");
  moreButton.setAttribute("aria-expanded", "false");
  installedNav.appendChild(moreButton);
  document.body.insertBefore(installedNav, document.querySelector(".site-footer"));

  const syncActive = () => {
    const pathname = canonicalPagePath(window.location.pathname);
    const hash = window.location.hash;
    const current = currentInstalledDestination(pathname, hash, paths);
    installedNav.querySelectorAll("a").forEach((link) => {
      if (link.dataset.destination === current)
        link.setAttribute("aria-current", "authorialBack" in link.dataset ? "location" : "page");
      else link.removeAttribute("aria-current");
    });
    moreButton.classList.toggle("has-current-page", !current);
    if (!current) moreButton.setAttribute("aria-current", "page");
    else moreButton.removeAttribute("aria-current");
  };
  syncActive();
  window.addEventListener("hashchange", syncActive);
  window.addEventListener("popstate", syncActive);
  window.addEventListener("pageshow", syncActive);
  return { installedNav, moreButton, syncActive };
};

const populateSiteNavigation = (nav, labels, paths) => {
  const pathname = canonicalPagePath(window.location.pathname);
  const siteLinks = new Map(SITE_DESTINATIONS.map(([key, drawing]) => {
    const link = document.createElement("a");
    const href = destinationHref(paths, key);
    link.setAttribute("href", href);
    const icon = portfolioIcon(drawing);
    icon.classList.add("action-icon");
    link.append(icon, labels[key]);
    if (href === pathname) link.setAttribute("aria-current", "page");
    if (key === "articles" && document.querySelector(".rss-page")) link.setAttribute("aria-current", "location");
    if (key === "projects" && pathname.includes("/case-studies/")) link.setAttribute("aria-current", "location");
    if (key === "articles" && document.querySelector(".authorial-reading")) {
      link.setAttribute("aria-current", "location");
      link.dataset.authorialBack = "";
    }
    return [key, link];
  }));
  const globalUrls = new Set(Array.from(siteLinks.values(), (link) => link.href));
  const globalLabels = new Set(SITE_DESTINATIONS.map(([key]) => labels[key]));
  const localLinks = [...nav.querySelectorAll('a[href^="#"]')].filter((link) =>
    document.getElementById(link.hash.slice(1)) && !globalUrls.has(link.href) && !globalLabels.has(link.textContent.trim()));
  if (pathname === paths.resume) {
    for (const heading of document.querySelectorAll(RESUME_SECTION_HEADINGS)) {
      const link = document.createElement("a");
      link.setAttribute("href", "#" + heading.id);
      link.textContent = heading.textContent.trim();
      localLinks.push(link);
    }
  }
  nav.setAttribute("aria-label", labels.primaryNavigation);
  nav.replaceChildren(...siteLinks.values());
  if (!localLinks.length) return { siteLinks };
  const contextual = document.createElement("nav");
  contextual.setAttribute("aria-label", labels.pageNavigation);
  contextual.className = "contextual-nav";
  contextual.append(...localLinks);
  return { siteLinks, contextual };
};

const setupDesktopNavigation = (nav, siteLinks, contextual, labels) => {
  const list = document.createElement("ul");
  list.className = "desktop-nav-list";
  list.setAttribute("role", "list");
  for (const link of siteLinks.values()) {
    const item = document.createElement("li");
    item.append(link);
    list.append(item);
  }
  nav.append(list);
  if (!contextual) return;

  // Route and ancestor links already carry the current state for this page.
  const parent = [...siteLinks.values()].find((link) => link.hasAttribute("aria-current"));
  if (!parent) return;
  const item = parent.parentElement;
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "desktop-submenu-toggle";
  trigger.setAttribute("aria-label", labels.sectionLinksFor.replace("{destination}", parent.textContent));
  const chevron = portfolioIcon("m6 9 6 6 6-6");
  chevron.classList.add("action-icon");
  trigger.append(chevron);

  const panel = document.createElement("div");
  panel.className = "desktop-submenu";
  panel.id = "desktop-page-sections";
  const heading = document.createElement("p");
  heading.id = "desktop-page-sections-label";
  heading.textContent = labels.pageNavigation;
  const sections = document.createElement("ul");
  sections.setAttribute("role", "list");
  sections.setAttribute("aria-labelledby", heading.id);
  for (const link of contextual.querySelectorAll("a")) {
    const section = document.createElement("li");
    section.append(link.cloneNode(true));
    sections.append(section);
  }
  panel.append(heading, sections);
  item.append(trigger, panel);

  const fitPanel = () => {
    if (panel.hidden) return;
    const available = document.documentElement.clientWidth - item.getBoundingClientRect().left;
    const size = Math.floor(available) + "px";
    if (panel.style.getPropertyValue("--submenu-space") !== size) panel.style.setProperty("--submenu-space", size);
  };
  const setOpen = setupHeaderDisclosure(trigger, panel, { onChange: fitPanel, restoreFocusOnOutsideClick: true });
  return { panel, setOpen, fitPanel };
};

const addInstallHelp = (labels, homePath, isInstalled) => {
  const footer = document.querySelector(".site-footer .footer-inner");
  if (footer && !isInstalled && !footer.querySelector('.install-help-trigger, a[href$="#install-help"]')) {
    const helpLink = document.createElement("a");
    helpLink.href = homePath + "#install-help";
    helpLink.textContent = labels.installHelp;
    footer.appendChild(helpLink);
  }
};

const addNotificationControl = (header, labels, paths) => {
  const link = header.querySelector(".nav-notifications") || document.createElement("a");
  link.classList.add("nav-notifications", "header-control");
  link.href = paths.notifications;
  link.removeAttribute("hreflang");
  link.setAttribute("aria-label", labels.notificationsLabel);
  link.title = labels.notificationsLabel;
  if (canonicalPagePath(window.location.pathname) === "/notificacoes/") link.setAttribute("aria-current", "page");
  if (!link.querySelector("svg")) {
    link.replaceChildren(portfolioIcon("M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"));
  }
  header.append(link);
};

const addLanguageControl = (switcher, language, compact) => {
  const locales = { "pt-BR": ["PT", "Português"], en: ["EN", "English"], "es-419": ["ES", "Español"] };
  const [code, name] = locales[language];
  const wrapper = document.createElement("div");
  wrapper.className = "header-language";
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "header-control";
  trigger.id = "language-toggle";
  trigger.textContent = code;
  trigger.setAttribute("aria-label", switcher.getAttribute("aria-label") + " · " + code + " (" + name + ")");
  const activeLink = switcher.querySelector('[aria-current="page"]');
  for (const link of switcher.querySelectorAll("a[lang]:not([aria-label])")) {
    link.setAttribute("aria-label", locales[resolveSiteLanguage(link.lang)][1]);
  }

  switcher.id = "header-language-options";
  switcher.before(wrapper);
  wrapper.append(trigger, switcher);
  const setOpen = setupHeaderDisclosure(trigger, switcher, { focusOnOpen: () => activeLink || switcher.querySelector("a") });
  const sync = () => {
    const focused = document.activeElement;
    const isCompact = compact();
    setOpen(false);
    trigger.hidden = !isCompact;
    switcher.hidden = isCompact;
    if (isCompact && switcher.contains(focused)) trigger.focus({ preventScroll: true });
    if (!isCompact && focused === trigger) activeLink?.focus({ preventScroll: true });
  };
  sync();
  return sync;
};

const makeNavigationToggle = (labels) => {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "mobile-nav-toggle header-control";
  button.setAttribute("aria-label", labels.openNavigation);
  button.setAttribute("aria-controls", "mobile-navigation");
  button.setAttribute("aria-expanded", "false");
  button.append(portfolioIcon("M3 6h18M3 12h18M3 18h18"));
  return button;
};

function beginPortfolioMetric(name, event) {
  if (!event?.isTrusted) return;
  let complete;
  window.dispatchEvent(new CustomEvent("portfolio-analytics-action", {
    detail: { name, event, ready: (callback) => { complete = callback; } },
  }));
  return complete;
}

const mountRssCopy = (feed) => {
  const button = feed.querySelector("button");
  const fallback = feed.querySelector("[data-rss-fallback]");
  const address = fallback.querySelector("input");
  const status = feed.querySelector("[role=status]");
  fallback.hidden = true;
  button.hidden = false;
  button.addEventListener("click", async (event) => {
    const complete = beginPortfolioMetric("rss_copy", event);
    status.textContent = "";
    try {
      await navigator.clipboard.writeText(address.value);
      fallback.hidden = true;
      status.textContent = status.dataset.copied;
      complete?.();
    } catch {
      fallback.hidden = false;
      fallback.open = true;
      status.textContent = status.dataset.copyFailed;
      address.focus();
      address.select();
    }
  });
};

const mountResumeSave = (download, siteHeader, labels) => {
  const feedback = document.createElement("p");
  feedback.className = "resume-download-feedback";
  feedback.setAttribute("role", "status");
  siteHeader.after(feedback);
  download.addEventListener("click", (event) => {
    if (navigator.onLine !== false) {
      feedback.textContent = "";
      return;
    }
    event.preventDefault();
    feedback.textContent = labels.resumeOffline;
  });
  window.addEventListener("online", () => { feedback.textContent = ""; });

  const save = document.createElement("button");
  save.type = "button";
  save.className = "resume-save-pdf header-control";
  save.textContent = labels.savePdf;
  save.dataset.resumeDownload = download.href;
  save.hidden = true;
  download.after(save);
  let pending = false;
  let file;
  save.addEventListener("click", async (event) => {
    if (pending) {
      event.preventDefault();
      return;
    }
    feedback.textContent = "";
    pending = true;
    try {
      const preparedNow = !file;
      if (preparedNow) {
        const controller = navigator.serviceWorker?.controller;
        if (!controller) throw new Error("PDF service unavailable");
        const channel = new MessageChannel();
        const bytes = await new Promise((resolve, reject) => {
          const timeout = window.setTimeout(() => {
            channel.port1.close();
            reject(new Error("PDF service unavailable"));
          }, 10000);
          channel.port1.onmessage = ({ data }) => {
            window.clearTimeout(timeout);
            channel.port1.close();
            if (data instanceof ArrayBuffer && data.byteLength) resolve(data);
            else reject(new Error("PDF unavailable"));
          };
          try {
            controller.postMessage({ type: "PWA_RESUME_PDF" }, [channel.port2]);
          } catch (error) {
            window.clearTimeout(timeout);
            channel.port1.close();
            reject(error);
          }
        });
        file = new File([bytes], download.download, { type: "application/pdf" });
      }
      const payload = { files: [file] };
      const share = navigator.canShare?.(payload) && typeof navigator.share === "function";
      if (preparedNow && (navigator.userActivation?.isActive === false ||
          (share && !navigator.userActivation))) {
        delete save.dataset.resumeDownload;
        feedback.textContent = labels.pdfReady;
        return;
      }
      if (share) {
        await navigator.share(payload);
      } else {
        const local = document.createElement("a");
        if (!("download" in local)) throw new Error("Download unavailable");
        // A binary blob offers a download without exposing a PDF viewer URL.
        const url = URL.createObjectURL(new Blob([file], { type: "application/octet-stream" }));
        local.href = url;
        local.download = file.name;
        local.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    } catch (error) {
      if (error.name !== "AbortError") {
        feedback.textContent = navigator.onLine === false ? labels.resumeOffline : labels.pdfFailed;
      }
    } finally {
      if (feedback.textContent !== labels.pdfReady) save.dataset.resumeDownload = download.href;
      pending = false;
    }
  });
  return save;
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = { SITE_LANGUAGE_LABELS, resolveSiteLanguage };
}

function hasPublicAnalyticsAnchor(address) {
  const { hash, href, pathname } = location;
  // Check the original spelling before using the ID in a selector.
  if (!/^#[a-z0-9]+(?:-[a-z0-9]+)*$/.test(hash) || hash === "#continue-reading" ||
      href !== address + hash) return false;
  const targets = document.querySelectorAll(`[id="${hash.slice(1)}"]`);
  if (targets.length !== 1) return false;
  const [target] = targets;
  if (target.hasAttribute("data-public-anchor")) return true;
  if (target.matches(RESUME_SECTION_HEADINGS) &&
      Object.values(SITE_LANGUAGE_PATHS).some(({ resume }) => resume === pathname)) return true;
  const publishedNavigation = document.querySelector(
    `a.skip-link[href="${hash}"], .site-header .nav a[href="${hash}"], nav.case-study-toc a[href="${hash}"], ` +
    `.authorial-reading nav[data-authorial-toc] a[href="${hash}"]`
  );
  return publishedNavigation?.href === href;
}

function publicAnalyticsQuery(canonical) {
  const { origin, pathname, search, hash, href } = location;
  if (!search || origin + pathname !== canonical || href !== canonical + search + hash) return "";
  const params = new URLSearchParams(search);
  if (params.size > 2 || search.length > 96) return "";
  for (const [key, value] of params) {
    if (params.getAll(key).length !== 1 || !/^[a-z0-9-]+$/.test(value)) return "";
    if (key === "utm_source" && ["linkedin", "medium", "github", "whatsapp", "google", "bing", "duckduckgo", "yahoo"].includes(value)) {
      continue;
    }
    const topics = document.querySelector("main.authorial-index #article-tag");
    if (key !== "tag" || !topics || !Array.from(topics.options).some((option) => option.value === value)) return "";
  }
  return params.size ? search : "";
}

if (typeof document !== "undefined" && typeof window !== "undefined") (() => {
  enableCaseStudyScroll();
  const metaCsp = document.querySelector('meta[http-equiv="Content-Security-Policy"]');
  if (metaCsp?.content?.includes("pwa-worker portfolio-analytics;")) {
    const canonical = document.querySelector('link[rel="canonical"]')?.href;
    // Record entry eligibility before navigation and reading controls change the URL.
    const publicQuery = publicAnalyticsQuery(canonical);
    const address = canonical + publicQuery;
    document.documentElement.toggleAttribute("data-analytics-canonical-entry", location.href === canonical);
    document.documentElement.toggleAttribute("data-analytics-public-anchor-entry", Boolean(canonical) &&
      hasPublicAnalyticsAnchor(address));
    if (publicQuery && (location.href === address || hasPublicAnalyticsAnchor(address))) {
      document.documentElement.setAttribute("data-analytics-public-query-entry", publicQuery);
    }
    import("/assets/js/analytics.mjs").catch(() => { /* Site content remains available offline. */ });
  }

  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const bottomViewport = window.matchMedia("(max-width: 700px) and (min-height: 480px)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const siteHeader = document.querySelector(".site-header");
  const headerInner = document.querySelector(".header-inner");
  const desktopNav = document.querySelector(".nav");
  let languageSwitcher = document.querySelector(".language-switcher");
  const languageKey = "pwa-explicit-language-v1";
  const language = resolveSiteLanguage(document.documentElement.lang);
  const labels = SITE_LANGUAGE_LABELS[language];
  const paths = SITE_LANGUAGE_PATHS[language];
  const homePath = paths.home;

  const installedMedia = window.matchMedia("(display-mode: standalone)");
  const isInstalledContext = () => installedMedia.matches || window.navigator.standalone === true;
  let compactHeader = false;
  const compact = () => compactHeader;
  const controls = headerInner;
  if (!siteHeader || !controls || !desktopNav) return;
  let syncLanguage;
  let closeNavigation;
  let syncBottomNavigation;
  let compactTrigger;
  let desktopContext;
  let desktopDisclosure;
  const needsCompactHeader = () => {
    if (isInstalledContext() && bottomViewport.matches) return true;
    controls.classList.add("measure-header");
    const boundary = controls.getBoundingClientRect().right;
    const overflows = [...controls.children].some((item) => item !== toggle &&
      item.getBoundingClientRect().right > boundary + 0.5);
    controls.classList.remove("measure-header");
    return overflows;
  };
  let savePdf;
  const syncLayout = () => {
    const focus = document.activeElement;
    const installed = isInstalledContext();
    document.documentElement.classList.toggle("pwa-standalone", installed);
    if (savePdf) savePdf.hidden = !installed;
    if (installed) desktopDisclosure?.setOpen(false);
    else if (desktopDisclosure) desktopContext.open = false;
    const isCompact = needsCompactHeader();
    if (isCompact === compactHeader) {
      syncBottomNavigation?.();
      desktopDisclosure?.fitPanel();
      return;
    }
    compactHeader = isCompact;
    document.documentElement.classList.toggle("compact-header", isCompact);
    syncLanguage?.();
    if (!isCompact) {
      const inMenu = focus?.closest("#mobile-navigation, .installed-nav");
      const href = inMenu ? focus.getAttribute("href") : null;
      closeNavigation?.(false);
      if (focus?.matches(".mobile-nav-toggle") || inMenu) {
        const useSubmenu = !installed && desktopDisclosure;
        const context = useSubmenu ? desktopDisclosure.panel : desktopContext;
        const section = href && [...(context?.querySelectorAll("a") || [])]
          .find((link) => link.getAttribute("href") === href);
        const links = [...siteLinks.values()];
        if (section && useSubmenu) desktopDisclosure.setOpen(true);
        else if (section) desktopContext.open = true;
        (section || links.find((link) => link.getAttribute("href") === href) || links[0])?.focus({ preventScroll: true });
      }
    }
    syncBottomNavigation?.();
    if (isCompact && (desktopNav.contains(focus) || desktopContext?.contains(focus) || (!installed && focus?.closest(".brand")))) {
      compactTrigger?.().focus({ preventScroll: true });
    }
    if (isCompact) {
      if (desktopContext) desktopContext.open = false;
      desktopDisclosure?.setOpen(false);
    }
  };
  if (!languageSwitcher) {
    languageSwitcher = document.createElement("div");
    languageSwitcher.className = "language-switcher";
    languageSwitcher.setAttribute("role", "group");
    languageSwitcher.setAttribute("aria-label", language === "en" ? "Language" : "Idioma");
    for (const [locale, entry] of Object.entries(SITE_LANGUAGE_PATHS)) {
      const link = document.createElement("a");
      link.href = typeof webPushUi !== "undefined"
        ? webPushUi.href(canonicalPagePath(window.location.pathname), locale)
        : locale === language ? window.location.pathname : entry.home;
      link.lang = locale;
      link.className = "lang-link";
      link.textContent = locale.slice(0, 2).toUpperCase();
      if (locale === language) link.setAttribute("aria-current", "page");
      languageSwitcher.append(link);
    }
    controls.append(languageSwitcher);
  }
  languageSwitcher.addEventListener("click", (event) => {
    const link = event.target.closest("a[lang]");
    if (!link) return;
    try { window.localStorage.setItem(languageKey, resolveSiteLanguage(link.lang)); }
    catch { /* Navigation still works. */ }
  });
  addNotificationControl(controls, labels, paths);
  const { siteLinks, contextual: contextualNav } = populateSiteNavigation(desktopNav, labels, paths);
  const backLink = document.querySelector("a[data-site-back]");
  let backDepth = 0;
  if (backLink) {
    backDepth = history.state?.siteBackDepth ?? 0;
    history.replaceState({ ...history.state, siteBackDepth: backDepth }, "");
    window.addEventListener("hashchange", () => {
      backDepth = history.state?.siteBackDepth ?? backDepth + 1;
      history.replaceState({ ...history.state, siteBackDepth: backDepth }, "");
    });
    backLink.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey ||
          event.shiftKey || event.altKey || history.length <= backDepth + 1 || !document.referrer) return;
      const previous = new URL(document.referrer);
      if (previous.origin !== location.origin || previous.pathname === location.pathname) return;
      event.preventDefault();
      history.go(-1 - backDepth);
    });
  }
  document.querySelectorAll("[data-rss-feed]").forEach(mountRssCopy);
  const download = controls.querySelector(".resume-download");
  if (download) savePdf = mountResumeSave(download, siteHeader, labels);
  syncLanguage = addLanguageControl(languageSwitcher, language, compact);
  const toggle = makeNavigationToggle(labels);
  const brand = controls.querySelector(":scope > .brand");
  if (brand) brand.after(toggle);
  else controls.prepend(toggle);

  function watchBottomNavigation(menu, { installedNav, moreButton }, closeMenu) {
    let bottomVisible = false;
    compactTrigger = () => bottomVisible ? moreButton : toggle;
    const visualViewport = window.visualViewport;
    syncBottomNavigation = () => {
      const focus = document.activeElement;
      const editable = focus?.matches?.("input, textarea, select, [contenteditable='true']");
      const keyboardOpen = editable && visualViewport && visualViewport.height < window.innerHeight * 0.75;
      const showBottom = isInstalledContext() && bottomViewport.matches && !keyboardOpen;
      if (showBottom === bottomVisible) return;
      const previous = bottomVisible ? installedNav : toggle;
      const restoreFocus = previous.contains(focus) || menu.contains(focus);
      bottomVisible = showBottom;
      document.documentElement.classList.toggle("pwa-bottom-nav", showBottom);
      closeMenu();
      if (restoreFocus && compact()) compactTrigger().focus({ preventScroll: true });
    };
    if (bottomViewport.addEventListener) bottomViewport.addEventListener("change", syncLayout);
    else bottomViewport.addListener?.(syncLayout);
    visualViewport?.addEventListener("resize", syncBottomNavigation);
    document.addEventListener("focusin", syncBottomNavigation);
    document.addEventListener("focusout", () => window.setTimeout(syncBottomNavigation, 0));
    syncBottomNavigation();
  }

  restoreInstalledLanguage(languageKey, isInstalledContext);

  addInstallHelp(labels, homePath, isInstalledContext());

  const mobileNav = document.createElement("div");
  mobileNav.id = "mobile-navigation";
  mobileNav.className = "mobile-nav-panel";
  mobileNav.hidden = true;
  mobileNav.setAttribute("aria-hidden", "true");
  const mobilePrimary = desktopNav.cloneNode(true);
  mobilePrimary.className = "mobile-primary-nav";
  mobileNav.append(mobilePrimary);
  let mobileContext;
  if (contextualNav) {
    desktopContext = document.createElement("details");
    desktopContext.className = "header-context";
    const summary = document.createElement("summary");
    summary.tabIndex = 0;
    summary.textContent = labels.pageNavigation;
    desktopContext.append(summary, contextualNav);
    desktopNav.after(desktopContext);
    desktopContext.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !desktopContext.open) return;
      event.preventDefault();
      summary.focus({ preventScroll: true });
      desktopContext.open = false;
    });
    desktopContext.addEventListener("focusout", (event) => {
      if (event.relatedTarget && !desktopContext.contains(event.relatedTarget)) desktopContext.open = false;
    });
    mobileContext = contextualNav.cloneNode(true);
    const heading = document.createElement("p");
    heading.textContent = labels.pageNavigation;
    mobileContext.prepend(heading);
    mobileNav.append(mobileContext);
  }
  desktopDisclosure = setupDesktopNavigation(desktopNav, siteLinks, contextualNav, labels);
  if (desktopDisclosure) desktopContext.classList.add("installed-header-context");

  const onHome = canonicalPagePath(window.location.pathname) === homePath;
  const syncHomeNavigationLocation = () => {
    if (!onHome) return;
    const hash = isInstalledContext() ? "" : window.location.hash;
    const links = [...siteLinks.values()];
    const current = links.find((link) => hash && link.hash === hash) || siteLinks.get("home");
    for (const [index, link] of links.entries()) {
      for (const item of [link, mobilePrimary.children[index]]) {
        if (link === current) item.setAttribute("aria-current", link.hash ? "location" : "page");
        else item.removeAttribute("aria-current");
      }
    }
  };
  if (onHome) {
    syncHomeNavigationLocation();
    window.addEventListener("hashchange", syncHomeNavigationLocation);
    window.addEventListener("pageshow", syncHomeNavigationLocation);
    if (installedMedia.addEventListener) installedMedia.addEventListener("change", syncHomeNavigationLocation);
    else installedMedia.addListener?.(syncHomeNavigationLocation);
  }
  const moreOffline = document.createElement("a");
  moreOffline.href = paths.offline;
  moreOffline.textContent = labels.offline;
  moreOffline.className = "installed-more-offline";
  if (canonicalPagePath(window.location.pathname) === paths.offline) moreOffline.setAttribute("aria-current", "page");
  mobileNav.appendChild(moreOffline);

  siteHeader.append(mobileNav);

  const navigation = createInstalledNavigation(labels, paths);
  const { installedNav, moreButton, syncActive } = navigation;

  let menuBlurTimer;
  let menuOpener = toggle;

  const setMenuOpen = (open, { focusFirst = false, restoreToggle = false, opener = toggle } = {}) => {
    window.clearTimeout(menuBlurTimer);
    if (open) menuOpener = opener;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? labels.closeNavigation : labels.openNavigation);
    mobileNav.hidden = !open;
    mobileNav.setAttribute("aria-hidden", String(!open));
    moreButton.setAttribute("aria-expanded", String(open));
    animateHeaderDisclosure(mobileNav, open);

    if (open && focusFirst) {
      [...mobileNav.querySelectorAll("a")].find((link) => link.getClientRects().length)?.focus({ preventScroll: true });
    } else if (!open && restoreToggle) {
      menuOpener.focus({ preventScroll: true });
    }
  };

  closeNavigation = setMenuOpen;

  watchBottomNavigation(mobileNav, navigation, () => setMenuOpen(false));

  const getSectionContent = (target) => {
    const directContainer = Array.from(target.children).find((child) =>
      child.classList.contains("container"),
    );

    return directContainer || target;
  };

  const samePageAnchor = (link) => {
    const url = new URL(link.href);
    return url.origin === window.location.origin && canonicalPagePath(url.pathname) === canonicalPagePath(window.location.pathname) &&
      url.search === window.location.search && url.hash ? document.getElementById(url.hash.slice(1)) : null;
  };

  const navigateToAnchor = (link) => {
    const target = samePageAnchor(link);
    if (!target) return false;
    setMenuOpen(false);
    if (desktopContext) desktopContext.open = false;
    desktopDisclosure?.setOpen(false);

    window.requestAnimationFrame(() => {
      const content = getSectionContent(target);
      const headerHeight = siteHeader.getBoundingClientRect().height;
      const contentTop = content.getBoundingClientRect().top + window.scrollY;
      const top = Math.max(0, contentTop - headerHeight - 12);

      window.scrollTo({
        top,
        behavior: reducedMotion.matches ? "auto" : "smooth",
      });

      if (window.location.hash !== link.hash) {
        window.history.pushState(backLink ? { siteBackDepth: ++backDepth } : null, "", link.hash);
        syncActive();
        syncHomeNavigationLocation();
      }
      updateContext();

      if (!target.hasAttribute("tabindex")) target.tabIndex = -1;
      target.focus({ preventScroll: true });
    });

    return true;
  };

  const desktopSections = desktopDisclosure?.panel.querySelectorAll("a");
  const mobileSections = mobileContext?.querySelectorAll("a");
  const sectionLinks = contextualNav ? [...contextualNav.querySelectorAll("a")].map((link, index) => ({
    links: [link, mobileSections[index], desktopSections?.[index]].filter(Boolean), target: samePageAnchor(link),
  })).filter(({ target }) => target) : [];
  let frame = 0;
  const updateContext = () => {
    frame = 0;
    const offset = siteHeader.getBoundingClientRect().bottom + 24;
    const atEnd = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
    let current;
    let currentTop = -Infinity;
    for (const section of sectionLinks) {
      const { top, bottom } = section.target.getBoundingClientRect();
      const linked = "#" + section.target.id === window.location.hash;
      if (linked && atEnd && top < window.innerHeight && bottom > offset) {
        current = section;
        break;
      }
      if (top <= offset && (top > currentTop + 1 || (linked && Math.abs(top - currentTop) <= 1))) {
        current = section;
        currentTop = top;
      }
    }
    for (const section of sectionLinks) {
      for (const link of section.links) {
        if (section === current) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      }
    }
  };
  if (contextualNav) {
    for (const type of ["scroll", "resize", "pageshow", "hashchange"]) {
      window.addEventListener(type, () => { if (!frame) frame = window.requestAnimationFrame(updateContext); }, { passive: true });
    }
    updateContext();
  }

  for (const opener of [toggle, moreButton]) {
    opener.addEventListener("click", () => {
      const open = mobileNav.hidden;
      setMenuOpen(open, { focusFirst: open, restoreToggle: !open, opener });
    });
  }

  const handleNavigationClick = (event) => {
    const link = event.target.closest("a");
    if (!link) return;

    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (navigateToAnchor(link)) {
      event.preventDefault();
      return;
    }

    if (event.currentTarget === mobileNav) setMenuOpen(false);
  };
  mobileNav.addEventListener("click", handleNavigationClick);
  desktopContext?.addEventListener("click", handleNavigationClick);
  desktopDisclosure?.panel.addEventListener("click", handleNavigationClick);

  const cancelMenuBlur = () => window.clearTimeout(menuBlurTimer);

  const closeMenuAfterFocusLeaves = (event) => {
    if (!event.relatedTarget) return;
    window.clearTimeout(menuBlurTimer);
    menuBlurTimer = window.setTimeout(() => {
      const focusedElement = document.activeElement;
      const focusIsInMenu = focusedElement === toggle || focusedElement === moreButton || mobileNav.contains(focusedElement);

      if (toggle.getAttribute("aria-expanded") === "true" && !focusIsInMenu) {
        setMenuOpen(false);
      }
    }, 0);
  };

  // Safari can report a null relatedTarget before activating a link on a tap.
  // In that case the click handler decides whether to close the panel.
  for (const element of [mobileNav, toggle, moreButton]) {
    element.addEventListener("focusin", cancelMenuBlur);
    element.addEventListener("focusout", closeMenuAfterFocusLeaves);
  }

  document.addEventListener("click", (event) => {
    if (toggle.getAttribute("aria-expanded") === "true" && !toggle.contains(event.target) && !mobileNav.contains(event.target) && !installedNav.contains(event.target)) {
      setMenuOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (!event.defaultPrevented && event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      event.preventDefault();
      setMenuOpen(false, { restoreToggle: true });
    }
  });

  // Keep native anchor and focus scrolling aligned with the rendered header.
  const syncHeader = () => {
    syncLayout();
    const height = Math.ceil(siteHeader.getBoundingClientRect().height);
    const style = document.documentElement.style;
    const padding = (height + 16) + "px";
    if (style.scrollPaddingTop === padding) return;
    style.scrollPaddingTop = padding;
    style.setProperty("--site-header-height", height + "px");
  };
  controls.classList.add("fit-header");
  syncHeader();
  window.addEventListener("resize", syncHeader);
  window.addEventListener("pageshow", syncHeader);
  if (installedMedia.addEventListener) installedMedia.addEventListener("change", syncLayout);
  else installedMedia.addListener?.(syncLayout);
  document.fonts?.addEventListener("loadingdone", syncLayout);
  let layoutFrame = 0;
  const scheduleLayout = () => {
    if (layoutFrame) return;
    layoutFrame = window.requestAnimationFrame(() => {
      layoutFrame = 0;
      syncHeader();
    });
  };
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(scheduleLayout);
    observer.observe(siteHeader);
    observer.observe(controls);
    observer.observe(desktopNav);
  }
  if (typeof MutationObserver === "function") {
    new MutationObserver(scheduleLayout).observe(controls, {
      subtree: true, childList: true, characterData: true, attributeFilter: ["style"],
    });
  }

})();
