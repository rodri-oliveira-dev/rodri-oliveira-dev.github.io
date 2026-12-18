const SITE_LANGUAGE_LABELS = Object.freeze({
  "pt-BR": Object.freeze({
    openNavigation: "Abrir navegação",
    closeNavigation: "Fechar navegação",
    primaryNavigation: "Navegação principal",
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
    notificationsLabel: "Manage notifications for new articles in Brazilian Portuguese",
    notificationsFooter: "Notifications for articles in Brazilian Portuguese",
    installedNavigation: "App navigation",
    home: "Home", projects: "Projects", articles: "Articles", resume: "Resume", offline: "Offline", more: "More", services: "Services", contact: "Contact",
    installHelp: "Installation help",
  }),
  "es-419": Object.freeze({
    openNavigation: "Abrir navegación",
    closeNavigation: "Cerrar navegación",
    primaryNavigation: "Navegación principal",
    notificationsLabel: "Gestionar notificaciones de nuevos artículos en portugués brasileño",
    notificationsFooter: "Notificaciones de artículos en portugués brasileño",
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

const SITE_LANGUAGE_PATHS = Object.freeze({
  "pt-BR": Object.freeze({ home: "/", articles: "/artigos/", publications: "/publicacoes/", resume: "/curriculo/", services: "/servicos/", offline: "/biblioteca-offline/" }),
  en: Object.freeze({ home: "/en/", articles: "/en/articles/", resume: "/en/resume/", services: "/en/services/", offline: "/en/offline-library/" }),
  "es-419": Object.freeze({ home: "/es/", articles: "/es/articulos/", resume: "/es/curriculo/", services: "/es/servicios/", offline: "/es/biblioteca-offline/" }),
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

const addNotificationControl = (header, labels, language) => {
  const link = header.querySelector('a[href="/notificacoes/"]') || document.createElement("a");
  link.classList.add("nav-notifications", "header-control");
  link.href = "/notificacoes/";
  link.setAttribute("aria-label", labels.notificationsLabel);
  link.title = labels.notificationsLabel;
  if (language !== "pt-BR") link.hreflang = "pt-BR";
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
    setOpen(false);
    trigger.hidden = !compact();
    switcher.hidden = compact();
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

const createResumeInstalledMenu = (labels, paths, header, toggle, watchBottomNavigation) => {
  const menu = document.createElement("nav");
  menu.id = "mobile-navigation";
  menu.className = "resume-more-panel";
  menu.setAttribute("aria-label", labels.primaryNavigation);
  menu.hidden = true;
  for (const [label, href] of [
    [labels.home, paths.home], [labels.articles, paths.articles],
    [labels.offline, paths.offline], [labels.services, paths.services],
    [labels.publications, paths.publications], [labels.contact, paths.home + "#contact"],
  ]) {
    if (!href) continue;
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    if (href === paths.home || href === paths.articles) link.dataset.installedDuplicate = "";
    menu.append(link);
  }
  header.querySelectorAll(".download-link, .back-link").forEach((link) => {
    const copy = link.cloneNode(true);
    copy.classList.remove("download-link", "back-link");
    menu.append(copy);
  });
  header.append(menu);
  const navigation = createInstalledNavigation(labels, paths, menu);
  const { moreButton } = navigation;
  let opener = toggle;
  const setOpen = (open, restore = false) => {
    menu.hidden = !open;
    menu.classList.toggle("is-open", open);
    menu.classList.toggle("is-open-from-bottom", open && opener === moreButton);
    toggle.setAttribute("aria-label", open ? labels.closeNavigation : labels.openNavigation);
    for (const button of [toggle, moreButton]) button.setAttribute("aria-expanded", String(open));
    if (open) [...menu.querySelectorAll("a")].find((link) => link.getClientRects().length)?.focus({ preventScroll: true });
    else if (restore) opener.focus({ preventScroll: true });
  };
  for (const button of [toggle, moreButton]) button.addEventListener("click", () => {
    if (!menu.hidden) setOpen(false, true);
    else {
      opener = button;
      setOpen(true);
    }
  });
  const contains = (target) => menu.contains(target) || toggle.contains(target) || moreButton.contains(target);
  document.addEventListener("focusin", (event) => { if (!contains(event.target)) setOpen(false); });
  document.addEventListener("click", (event) => { if (!contains(event.target)) setOpen(false); });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !menu.hidden) {
      event.preventDefault();
      setOpen(false, true);
    }
  });
  watchBottomNavigation(menu, navigation, () => setOpen(false));
  return setOpen;
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = { SITE_LANGUAGE_LABELS, resolveSiteLanguage };
}

if (typeof document !== "undefined" && typeof window !== "undefined") (() => {
  const metaCsp = document.querySelector('meta[http-equiv="Content-Security-Policy"]');
  if (metaCsp?.content?.includes("pwa-worker portfolio-analytics;")) {
    import("/assets/js/analytics.mjs").catch(() => { /* Site content remains available offline. */ });
  }

  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const mobileViewport = window.matchMedia("(max-width: 900px)");
  const bottomViewport = window.matchMedia("(max-width: 700px) and (min-height: 480px)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const siteHeader = document.querySelector(".site-header");
  const headerInner = document.querySelector(".header-inner");
  const desktopNav = document.querySelector(".nav");
  let languageSwitcher = document.querySelector(".language-switcher, .language-nav");
  const languageKey = "pwa-explicit-language-v1";
  const language = resolveSiteLanguage(document.documentElement.lang);
  const labels = SITE_LANGUAGE_LABELS[language];
  const paths = SITE_LANGUAGE_PATHS[language];
  const homePath = paths.home;

  const installedMedia = window.matchMedia("(display-mode: standalone)");
  const isInstalledContext = () => installedMedia.matches || window.navigator.standalone === true;
  const compact = () => mobileViewport.matches || (!desktopNav && isInstalledContext());
  const controls = headerInner || document.querySelector(".topbar-actions");
  let syncLanguage;
  let closeNavigation;
  let syncBottomNavigation;
  let compactTrigger;
  const syncLayout = () => {
    const focus = document.activeElement;
    const isCompact = compact();
    document.documentElement.classList.toggle("pwa-standalone", isInstalledContext());
    document.documentElement.classList.toggle("compact-header", isCompact);
    syncLanguage?.();
    if (!isCompact) {
      const inMenu = focus?.closest("#mobile-navigation, .installed-nav");
      const href = inMenu ? focus.getAttribute("href") : null;
      closeNavigation?.(false);
      if (focus?.matches(".mobile-nav-toggle") || inMenu) {
        const links = [...desktopNav?.querySelectorAll("a") || []];
        (links.find((link) => link.getAttribute("href") === href) || links[0] || controls?.querySelector(".back-link"))?.focus();
      }
    }
    syncBottomNavigation?.();
    if (isCompact && desktopNav?.contains(focus)) compactTrigger?.().focus({ preventScroll: true });
  };
  syncLayout();
  for (const media of [installedMedia, mobileViewport]) {
    if (media.addEventListener) media.addEventListener("change", syncLayout);
    else media.addListener?.(syncLayout);
  }
  if (!controls) return;
  if (!languageSwitcher) {
    languageSwitcher = document.createElement("div");
    languageSwitcher.className = "language-switcher";
    languageSwitcher.setAttribute("role", "group");
    languageSwitcher.setAttribute("aria-label", language === "en" ? "Language" : "Idioma");
    for (const [locale, entry] of Object.entries(SITE_LANGUAGE_PATHS)) {
      const link = document.createElement("a");
      link.href = locale === language ? window.location.pathname : entry.home;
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
  addNotificationControl(controls, labels, language);
  syncLanguage = addLanguageControl(languageSwitcher, language, compact);
  const toggle = makeNavigationToggle(labels);
  controls.prepend(toggle);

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
    const syncBottomBreakpoint = () => {
      if (compact()) syncBottomNavigation();
      else syncLayout();
    };
    if (bottomViewport.addEventListener) bottomViewport.addEventListener("change", syncBottomBreakpoint);
    else bottomViewport.addListener?.(syncBottomBreakpoint);
    visualViewport?.addEventListener("resize", syncBottomNavigation);
    document.addEventListener("focusin", syncBottomNavigation);
    document.addEventListener("focusout", () => window.setTimeout(syncBottomNavigation, 0));
    syncBottomNavigation();
  }

  if (!siteHeader || !desktopNav) {
    closeNavigation = createResumeInstalledMenu(labels, paths, controls, toggle, watchBottomNavigation);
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

  const mobileNav = document.createElement("nav");
  mobileNav.id = "mobile-navigation";
  mobileNav.className = "mobile-nav-panel";
  mobileNav.inert = true;
  mobileNav.setAttribute("aria-hidden", "true");
  mobileNav.setAttribute(
    "aria-label",
    desktopNav.getAttribute("aria-label") || labels.primaryNavigation,
  );

  desktopNav.querySelectorAll("a").forEach((link) => {
    const copy = link.cloneNode(true);
    const { pathname, hash } = new URL(copy.href, window.location.href);
    if (pathname === paths.resume)
      copy.classList.add("installed-more-resume");
    if (pathname === paths.resume || pathname === paths.articles ||
        (pathname === paths.home && (!hash || hash === "#projects"))) copy.dataset.installedDuplicate = "";
    mobileNav.appendChild(copy);
  });
  const moreOffline = document.createElement("a");
  moreOffline.href = paths.offline;
  moreOffline.textContent = labels.offline;
  moreOffline.className = "installed-more-offline";
  mobileNav.appendChild(moreOffline);

  toggle.after(mobileNav);
  document.documentElement.classList.add("mobile-nav-ready");

  const navigation = createInstalledNavigation(labels, paths, mobileNav);
  const { installedNav, moreButton, syncActive } = navigation;

  let menuFocusTimer;
  let menuBlurTimer;
  let menuOpener = toggle;

  const setMenuOpen = (open, { focusFirst = false, restoreToggle = false, opener = toggle } = {}) => {
    window.clearTimeout(menuFocusTimer);
    window.clearTimeout(menuBlurTimer);
    if (open) menuOpener = opener;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? labels.closeNavigation : labels.openNavigation);
    mobileNav.inert = !open;
    mobileNav.setAttribute("aria-hidden", String(!open));
    mobileNav.classList.toggle("is-open", open);
    moreButton.setAttribute("aria-expanded", String(open));

    if (open && focusFirst) {
      menuFocusTimer = window.setTimeout(() => {
        if (toggle.getAttribute("aria-expanded") === "true") {
          [...mobileNav.querySelectorAll("a")].find((link) => link.getClientRects().length)?.focus({ preventScroll: true });
        }
      }, 180);
    } else if (!open && restoreToggle) {
      menuOpener.focus();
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

    if (compact() && navigateToMobileAnchor(link, { focusTarget: event.detail === 0 })) {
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
      const focusIsInMenu = focusedElement === toggle || focusedElement === moreButton || mobileNav.contains(focusedElement);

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
    if (toggle.getAttribute("aria-expanded") === "true" && !toggle.contains(event.target) && !mobileNav.contains(event.target) && !installedNav.contains(event.target)) {
      setMenuOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      event.preventDefault();
      setMenuOpen(false, { restoreToggle: true });
    }
  });

})();
