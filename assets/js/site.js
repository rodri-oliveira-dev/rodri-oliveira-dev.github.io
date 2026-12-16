const SITE_LANGUAGE_LABELS = Object.freeze({
  "pt-BR": Object.freeze({
    openNavigation: "Abrir navegação",
    closeNavigation: "Fechar navegação",
    primaryNavigation: "Navegação principal",
    notifications: "Notificações",
    notificationsLabel: "Gerenciar avisos de novos artigos",
    notificationsFooter: "Notificações de artigos",
    installedNavigation: "Navegação do aplicativo",
    home: "Início", projects: "Projetos", articles: "Artigos", publications: "Publicações", resume: "Currículo", offline: "Offline", more: "Mais", services: "Serviços", contact: "Contato",
    installHelp: "Ajuda de instalação",
  }),
  en: Object.freeze({
    openNavigation: "Open navigation",
    closeNavigation: "Close navigation",
    primaryNavigation: "Primary navigation",
    notifications: "Notifications (Brazilian Portuguese)",
    notificationsLabel: "Manage notifications for new articles in Brazilian Portuguese",
    notificationsFooter: "Notifications for articles in Brazilian Portuguese",
    installedNavigation: "App navigation",
    home: "Home", projects: "Projects", articles: "Articles", publications: "Publications", resume: "Resume", offline: "Offline", more: "More", services: "Services", contact: "Contact",
    installHelp: "Installation help",
  }),
  "es-419": Object.freeze({
    openNavigation: "Abrir navegación",
    closeNavigation: "Cerrar navegación",
    primaryNavigation: "Navegación principal",
    notifications: "Notificaciones (portugués brasileño)",
    notificationsLabel: "Gestionar notificaciones de nuevos artículos en portugués brasileño",
    notificationsFooter: "Notificaciones de artículos en portugués brasileño",
    installedNavigation: "Navegación de la aplicación",
    home: "Inicio", projects: "Proyectos", articles: "Artículos", publications: "Publicaciones", resume: "Currículum", offline: "Sin conexión", more: "Más", services: "Servicios", contact: "Contacto",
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

const SITE_LANGUAGE_PATHS = Object.freeze({
  "pt-BR": Object.freeze({ home: "/", articles: "/artigos/", publications: "/publicacoes/", resume: "/curriculo/", services: "/servicos/", offline: "/biblioteca-offline/" }),
  en: Object.freeze({ home: "/en/", articles: "/en/articles/", publications: "/en/publications/", resume: "/en/resume/", services: "/en/services/", offline: "/en/offline-library/" }),
  "es-419": Object.freeze({ home: "/es/", articles: "/es/articulos/", publications: "/es/publicaciones/", resume: "/es/curriculo/", services: "/es/servicios/", offline: "/es/biblioteca-offline/" }),
});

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

const createInstalledNavigation = (labels, paths, mobileNav) => {
  const installedNav = document.createElement("nav");
  installedNav.className = "installed-nav";
  installedNav.setAttribute("aria-label", labels.installedNavigation);
  const installedLinks = [
    [labels.home, paths.home, "home"],
    [labels.projects, paths.home + "#projects", "projects"],
    [labels.articles, paths.articles, "articles"],
    [labels.resume, paths.resume, "resume"],
  ];
  for (const [label, href, key] of installedLinks) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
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
    const pathname = window.location.pathname;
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
    mobileNav.querySelectorAll("a").forEach((link) => {
      if (link.classList.contains("authorial-section-link")) return;
      const target = new URL(link.href, window.location.href);
      if ((!current || current === "resume") && target.pathname === pathname && target.hash === hash)
        link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  };
  syncActive();
  window.addEventListener("hashchange", syncActive);
  window.addEventListener("popstate", syncActive);
  window.addEventListener("pageshow", syncActive);
  return { installedNav, moreButton, syncActive };
};

const addSiteLinks = (desktopNav, labels, language, homePath, isInstalled) => {
  const articlePath = SITE_LANGUAGE_PATHS[language].articles;
  if (!desktopNav.querySelector(`a[href="${articlePath}"]`)) {
    const articleLink = document.createElement("a");
    articleLink.href = articlePath;
    articleLink.textContent = labels.articles;
    desktopNav.appendChild(articleLink);
  }
  if (!desktopNav.querySelector('a[href="/notificacoes/"]')) {
    const notificationLink = document.createElement("a");
    notificationLink.className = "nav-notifications";
    notificationLink.href = "/notificacoes/";
    notificationLink.setAttribute("aria-label", labels.notificationsLabel);
    if (language !== "pt-BR") notificationLink.hreflang = "pt-BR";

    const svgNamespace = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(svgNamespace, "svg");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("aria-hidden", "true");
    icon.setAttribute("focusable", "false");
    const path = document.createElementNS(svgNamespace, "path");
    path.setAttribute("d", "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4");
    icon.appendChild(path);

    const text = document.createElement("span");
    text.textContent = labels.notifications;
    notificationLink.append(icon, text);
    desktopNav.appendChild(notificationLink);
  }

  const footer = document.querySelector(".site-footer .footer-inner");
  if (footer && !footer.querySelector('a[href="/notificacoes/"]') && !document.querySelector("[data-notification-invitation]")) {
    const footerLink = document.createElement("a");
    footerLink.href = "/notificacoes/";
    footerLink.textContent = labels.notificationsFooter;
    if (language !== "pt-BR") footerLink.hreflang = "pt-BR";
    footer.appendChild(footerLink);
  }
  if (footer && !isInstalled && !footer.querySelector('.install-help-trigger, a[href$="#install-help"]')) {
    const helpLink = document.createElement("a");
    helpLink.href = homePath + "#install-help";
    helpLink.textContent = labels.installHelp;
    footer.appendChild(helpLink);
  }
};

const createResumeInstalledMenu = (labels, paths) => {
  const menu = document.createElement("nav");
  menu.id = "mobile-navigation";
  menu.className = "mobile-nav-panel resume-more-panel";
  menu.setAttribute("aria-label", labels.more);
  menu.setAttribute("aria-hidden", "true");
  for (const [label, href] of [
    [labels.offline, paths.offline], [labels.services, paths.services],
    [labels.publications, paths.publications],
    [labels.contact, paths.home + "#contact"], [labels.notifications, "/notificacoes/"],
  ]) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    menu.appendChild(link);
  }
  document.body.appendChild(menu);
  const { moreButton } = createInstalledNavigation(labels, paths, menu);
  const setOpen = (open) => {
    menu.classList.toggle("is-open", open);
    menu.setAttribute("aria-hidden", String(!open));
    moreButton.setAttribute("aria-expanded", String(open));
    if (open) menu.querySelector("a")?.focus();
    else moreButton.focus();
  };
  moreButton.addEventListener("click", () => setOpen(moreButton.getAttribute("aria-expanded") !== "true"));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && moreButton.getAttribute("aria-expanded") === "true") {
      event.preventDefault();
      setOpen(false);
    }
  });
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = { SITE_LANGUAGE_LABELS, resolveSiteLanguage };
}

if (typeof document !== "undefined" && typeof window !== "undefined") (() => {
  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const mobileViewport = window.matchMedia("(max-width: 900px)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const siteHeader = document.querySelector(".site-header");
  const headerInner = document.querySelector(".header-inner");
  const desktopNav = document.querySelector(".nav");
  const languageSwitcher = document.querySelector(".language-switcher");
  const languageKey = "pwa-explicit-language-v1";
  document.querySelectorAll(".language-switcher a[lang], .language-nav a[lang]").forEach((link) =>
    link.addEventListener("click", () => {
      try { window.localStorage.setItem(languageKey, resolveSiteLanguage(link.lang)); }
      catch { /* Navigation still works. */ }
    }));

  const language = resolveSiteLanguage(document.documentElement.lang);
  const labels = SITE_LANGUAGE_LABELS[language];
  const paths = SITE_LANGUAGE_PATHS[language];
  const homePath = paths.home;

  const installedMedia = window.matchMedia("(display-mode: standalone)");
  const isInstalledContext = () => installedMedia.matches || window.navigator.standalone === true;
  const syncInstalledContext = () => {
    document.documentElement.classList.toggle("pwa-standalone", isInstalledContext());
  };
  syncInstalledContext();
  installedMedia.addEventListener?.("change", syncInstalledContext);

  if (!siteHeader || !headerInner || !desktopNav) {
    if (window.location.pathname === paths.resume) createResumeInstalledMenu(labels, paths);
    return;
  }

  // Keep native anchor and focus scrolling aligned with a header that can wrap
  // under text enlargement or user-defined spacing. CSS retains its fallback.
  if (typeof window.ResizeObserver === "function") {
    const syncHeaderOffset = () => {
      const height = Math.ceil(siteHeader.getBoundingClientRect().height);
      document.documentElement.style.scrollPaddingTop = (height + 16) + "px";
      document.documentElement.style.setProperty("--site-header-height", height + "px");
    };
    const headerObserver = new window.ResizeObserver(syncHeaderOffset);
    headerObserver.observe(siteHeader);
    syncHeaderOffset();
  }

  restoreInstalledLanguage(languageKey, isInstalledContext);

  addSiteLinks(desktopNav, labels, language, homePath, isInstalledContext());

  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "mobile-nav-toggle";
  toggle.setAttribute("aria-label", labels.openNavigation);
  toggle.setAttribute("aria-controls", "mobile-navigation");
  toggle.setAttribute("aria-expanded", "false");

  for (let index = 0; index < 3; index += 1) {
    const line = document.createElement("span");
    line.className = "mobile-nav-toggle-line";
    line.setAttribute("aria-hidden", "true");
    toggle.appendChild(line);
  }

  const mobileNav = document.createElement("nav");
  mobileNav.id = "mobile-navigation";
  mobileNav.className = "mobile-nav-panel";
  mobileNav.setAttribute("aria-hidden", "true");
  mobileNav.setAttribute(
    "aria-label",
    desktopNav.getAttribute("aria-label") || labels.primaryNavigation,
  );

  desktopNav.querySelectorAll("a").forEach((link) => {
    const copy = link.cloneNode(true);
    if (new URL(copy.href, window.location.href).pathname === paths.resume)
      copy.classList.add("installed-more-resume");
    mobileNav.appendChild(copy);
  });
  const moreOffline = document.createElement("a");
  moreOffline.href = paths.offline;
  moreOffline.textContent = labels.offline;
  moreOffline.className = "installed-more-offline";
  mobileNav.appendChild(moreOffline);

  headerInner.insertBefore(toggle, headerInner.firstChild);
  headerInner.insertBefore(mobileNav, languageSwitcher || null);
  document.documentElement.classList.add("mobile-nav-ready");

  const { installedNav, moreButton, syncActive } = createInstalledNavigation(labels, paths, mobileNav);

  const visualViewport = window.visualViewport;
  const syncKeyboard = () => {
    const editable = document.activeElement?.matches?.("input, textarea, select, [contenteditable='true']");
    document.documentElement.classList.toggle("pwa-keyboard-open",
      Boolean(editable && visualViewport && visualViewport.height < window.innerHeight * 0.75));
  };
  visualViewport?.addEventListener("resize", syncKeyboard);
  document.addEventListener("focusin", syncKeyboard);
  document.addEventListener("focusout", () => window.setTimeout(syncKeyboard, 0));

  const firstMenuLink = mobileNav.querySelector("a");
  let menuFocusTimer;
  let menuBlurTimer;
  let menuOpener = toggle;

  const setMenuOpen = (open, { focusFirst = false, restoreToggle = false, opener = toggle } = {}) => {
    window.clearTimeout(menuFocusTimer);
    window.clearTimeout(menuBlurTimer);
    if (open) menuOpener = opener;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? labels.closeNavigation : labels.openNavigation);
    mobileNav.setAttribute("aria-hidden", String(!open));
    mobileNav.classList.toggle("is-open", open);
    moreButton.setAttribute("aria-expanded", String(open));

    if (open && focusFirst && firstMenuLink) {
      menuFocusTimer = window.setTimeout(() => {
        if (toggle.getAttribute("aria-expanded") === "true") {
          firstMenuLink.focus({ preventScroll: true });
        }
      }, 180);
    } else if (!open && restoreToggle) {
      menuOpener.focus();
    }
  };

  const getSectionContent = (target) => {
    const directContainer = Array.from(target.children).find((child) =>
      child.classList.contains("container"),
    );

    return directContainer || target;
  };

  const navigateToMobileAnchor = (link, { focusTarget = false } = {}) => {
    const href = link.getAttribute("href");
    if (!href || !href.startsWith("#") || href.length === 1) return false;

    const target = document.getElementById(href.slice(1));
    if (!target) return false;

    setMenuOpen(false);

    window.requestAnimationFrame(() => {
      const content = getSectionContent(target);
      const headerHeight = siteHeader.getBoundingClientRect().height;
      const contentTop = content.getBoundingClientRect().top + window.scrollY;
      const top = Math.max(0, contentTop - headerHeight - 12);

      window.scrollTo({
        top,
        behavior: reducedMotion.matches ? "auto" : "smooth",
      });

      if (window.location.hash !== href) {
        window.history.pushState(null, "", href);
        syncActive();
      }

      if (focusTarget) {
        target.setAttribute("tabindex", "-1");
        target.focus({ preventScroll: true });
      }
    });

    return true;
  };

  toggle.addEventListener("click", () => {
    const shouldOpen = toggle.getAttribute("aria-expanded") !== "true";
    setMenuOpen(shouldOpen, { focusFirst: shouldOpen });
  });
  moreButton.addEventListener("click", () => {
    const shouldOpen = toggle.getAttribute("aria-expanded") !== "true";
    setMenuOpen(shouldOpen, { focusFirst: shouldOpen, restoreToggle: false, opener: moreButton });
    if (!shouldOpen) moreButton.focus();
  });

  mobileNav.addEventListener("click", (event) => {
    const link = event.target.closest("a");
    if (!link) return;

    if (mobileViewport.matches && navigateToMobileAnchor(link, { focusTarget: event.detail === 0 })) {
      event.preventDefault();
      return;
    }

    setMenuOpen(false);
  });

  const cancelMenuBlur = () => window.clearTimeout(menuBlurTimer);

  const closeMenuAfterFocusLeaves = () => {
    window.clearTimeout(menuBlurTimer);
    menuBlurTimer = window.setTimeout(() => {
      const focusedElement = document.activeElement;
      const focusIsInMenu = focusedElement === toggle || mobileNav.contains(focusedElement);

      if (toggle.getAttribute("aria-expanded") === "true" && !focusIsInMenu) {
        setMenuOpen(false);
      }
    }, 0);
  };

  // Safari on iOS can report a null relatedTarget while focus moves during a
  // tap. Waiting for the activation sequence to finish keeps the panel from
  // becoming non-interactive before the link's click event is dispatched.
  mobileNav.addEventListener("focusin", cancelMenuBlur);
  toggle.addEventListener("focusin", cancelMenuBlur);
  mobileNav.addEventListener("focusout", closeMenuAfterFocusLeaves);
  toggle.addEventListener("focusout", closeMenuAfterFocusLeaves);

  document.addEventListener("click", (event) => {
    if (toggle.getAttribute("aria-expanded") === "true" && !siteHeader.contains(event.target) && !installedNav.contains(event.target)) {
      setMenuOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      setMenuOpen(false, { restoreToggle: true });
    }
  });

  const closeMenuOnDesktop = (event) => {
    if (!event.matches) setMenuOpen(false);
  };

  if (typeof mobileViewport.addEventListener === "function") {
    mobileViewport.addEventListener("change", closeMenuOnDesktop);
  } else if (typeof mobileViewport.addListener === "function") {
    mobileViewport.addListener(closeMenuOnDesktop);
  }
})();
