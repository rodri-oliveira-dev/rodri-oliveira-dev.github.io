const SITE_LANGUAGE_LABELS = Object.freeze({
  "pt-BR": Object.freeze({
    openNavigation: "Abrir navegação",
    closeNavigation: "Fechar navegação",
    primaryNavigation: "Navegação principal",
    notifications: "Notificações",
    notificationsLabel: "Gerenciar notificações de novos artigos em português",
    notificationsFooter: "Gerenciar notificações",
  }),
  en: Object.freeze({
    openNavigation: "Open navigation",
    closeNavigation: "Close navigation",
    primaryNavigation: "Primary navigation",
    notifications: "Notifications (Portuguese)",
    notificationsLabel: "Manage notifications for new articles in Portuguese",
    notificationsFooter: "Notifications for articles in Portuguese",
  }),
  "es-419": Object.freeze({
    openNavigation: "Abrir navegación",
    closeNavigation: "Cerrar navegación",
    primaryNavigation: "Navegación principal",
    notifications: "Notificaciones (portugués)",
    notificationsLabel: "Gestionar notificaciones de nuevos artículos en portugués",
    notificationsFooter: "Notificaciones de artículos en portugués",
  }),
});

const resolveSiteLanguage = (language = "") => {
  const normalized = language.trim().toLowerCase();
  if (normalized === "es-419" || normalized.startsWith("es-")) return "es-419";
  if (normalized === "en" || normalized.startsWith("en-")) return "en";
  if (normalized === "pt-br" || normalized.startsWith("pt-")) return "pt-BR";
  return "pt-BR";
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

  if (!siteHeader || !headerInner || !desktopNav) return;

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

  const language = resolveSiteLanguage(document.documentElement.lang);
  const labels = SITE_LANGUAGE_LABELS[language];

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
  if (footer && !footer.querySelector('a[href="/notificacoes/"]')) {
    const footerLink = document.createElement("a");
    footerLink.href = "/notificacoes/";
    footerLink.textContent = labels.notificationsFooter;
    if (language !== "pt-BR") footerLink.hreflang = "pt-BR";
    footer.appendChild(footerLink);
  }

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
    mobileNav.appendChild(link.cloneNode(true));
  });

  headerInner.insertBefore(toggle, headerInner.firstChild);
  headerInner.insertBefore(mobileNav, languageSwitcher || null);
  document.documentElement.classList.add("mobile-nav-ready");

  const firstMenuLink = mobileNav.querySelector("a");
  let menuFocusTimer;
  let menuBlurTimer;

  const setMenuOpen = (open, { focusFirst = false, restoreToggle = false } = {}) => {
    window.clearTimeout(menuFocusTimer);
    window.clearTimeout(menuBlurTimer);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? labels.closeNavigation : labels.openNavigation);
    mobileNav.setAttribute("aria-hidden", String(!open));
    mobileNav.classList.toggle("is-open", open);

    if (open && focusFirst && firstMenuLink) {
      menuFocusTimer = window.setTimeout(() => {
        if (toggle.getAttribute("aria-expanded") === "true") {
          firstMenuLink.focus({ preventScroll: true });
        }
      }, 180);
    } else if (!open && restoreToggle) {
      toggle.focus();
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
    if (toggle.getAttribute("aria-expanded") === "true" && !siteHeader.contains(event.target)) {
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
