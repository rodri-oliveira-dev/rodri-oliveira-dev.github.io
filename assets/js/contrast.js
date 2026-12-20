// A missing animation module leaves menus and focus fully functional.
const animateHeaderDisclosure = (() => {
  let module;
  const pending = new WeakMap();
  return (panel, open) => {
    if (open) {
      if (typeof panel.animate !== "function"
          || !window.matchMedia?.("(prefers-reduced-motion: no-preference)").matches) return;
      module ||= import("/assets/js/navigation-motion.mjs");
    }
    if (!module) return;
    const request = {};
    pending.set(panel, request);
    module.then(({ updateNavigationMotion }) => {
      if (pending.get(panel) === request) updateNavigationMotion(panel, open);
    }).catch(() => { /* The control state is already applied. */ });
  };
})();

const setupHeaderDisclosure = (trigger, panel, { focusOnOpen, onChange, restoreFocusOnOutsideClick = false } = {}) => {
  const isOpen = () => trigger.getAttribute("aria-expanded") === "true";
  const setOpen = (open, restoreFocus = false) => {
    if (open === isOpen()) return;
    trigger.setAttribute("aria-expanded", String(open));
    panel.hidden = !open;
    onChange?.(open);
    animateHeaderDisclosure(panel, open);
    if (open) focusOnOpen?.()?.focus({ preventScroll: true });
    else if (restoreFocus) trigger.focus({ preventScroll: true });
  };
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("aria-expanded", "false");
  panel.hidden = true;
  trigger.addEventListener("click", () => setOpen(!isOpen(), true));
  const contains = (target) => trigger.contains(target) || panel.contains(target);
  document.addEventListener("click", (event) => {
    if (!contains(event.target)) setOpen(false, restoreFocusOnOutsideClick && panel.contains(document.activeElement));
  });
  document.addEventListener("focusin", (event) => {
    if (!contains(event.target)) setOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !isOpen()) return;
    event.preventDefault();
    setOpen(false, true);
  });
  return setOpen;
};

const portfolioIcon = (drawing) => {
  const ns = "http://www.w3.org/2000/svg";
  const icon = document.createElementNS(ns, "svg");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden", "true");
  icon.setAttribute("focusable", "false");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", drawing);
  icon.append(path);
  return icon;
};

(() => {
  const root = document.documentElement;
  const themeKey = "portfolio-theme";
  const contrastKey = "portfolio-contrast";
  const systemDark = window.matchMedia?.("(prefers-color-scheme: dark)");
  const systemHigh = window.matchMedia?.("(prefers-contrast: more)");
  const THEMES = ["light", "dark", "system"];
  const CONTRAST = ["system", "normal", "high"];
  let theme = "dark";
  let contrast = "system";
  let syncControls = () => {};

  const apply = () => {
    const dark = theme === "dark" || (theme === "system" && systemDark?.matches);
    const high = contrast === "high" || (contrast === "system" && systemHigh?.matches);
    root.dataset.theme = dark ? "dark" : "light";
    root.dataset.contrast = high ? "high" : "normal";
    document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", root.dataset.theme);
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content",
      dark ? (high ? "#000000" : "#070b14") : (high ? "#ffffff" : "#f8fafc"));
    syncControls();
  };

  const restore = () => {
    try {
      const savedTheme = localStorage.getItem(themeKey);
      const savedContrast = localStorage.getItem(contrastKey);
      theme = THEMES.includes(savedTheme) ? savedTheme : "dark";
      contrast = CONTRAST.includes(savedContrast) ? savedContrast : "system";
    } catch { /* Keep preferences for the current page when storage is blocked. */ }
    apply();
  };
  restore();
  for (const media of [systemDark, systemHigh]) {
    if (media?.addEventListener) media.addEventListener("change", apply);
    else media?.addListener?.(apply);
  }
  window.addEventListener("storage", (event) => {
    if (event.key !== themeKey && event.key !== contrastKey && event.key !== null) return;
    try { if (event.storageArea === localStorage) restore(); }
    catch { /* Preserve this page's choice when storage is blocked. */ }
  });
  window.addEventListener("pageshow", (event) => { if (event.persisted) restore(); });

  const addControls = () => {
    const labels = {
      pt: ["Aparência", "Tema", "Claro", "Escuro", "Automático", "Alto contraste"],
      en: ["Appearance", "Theme", "Light", "Dark", "Automatic", "High contrast"],
      es: ["Apariencia", "Tema", "Claro", "Oscuro", "Automático", "Alto contraste"],
    };
    const [appearance, themeLabel, ...options] = labels[root.lang.split("-")[0]] || labels.pt;
    const picker = document.createElement("div");
    picker.className = "appearance-picker";
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.id = "appearance-toggle";
    trigger.className = "header-control";
    trigger.setAttribute("aria-label", appearance);
    trigger.title = appearance;
    trigger.append(portfolioIcon("M12 3a9 9 0 1 0 0 18h1a2 2 0 0 0 1.5-3.3 1 1 0 0 1 .8-1.7H17a4 4 0 0 0 4-4c0-5-4-9-9-9ZM7 12h.01M9 7.5h.01M14 7h.01M17.5 10.5h.01"));
    const panel = document.createElement("div");
    panel.id = "appearance-options";
    panel.className = "header-options";
    const group = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = themeLabel;
    group.append(legend);
    const addOption = (type, text, parent) => {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.type = type;
      label.append(input, text);
      parent.append(label);
      return input;
    };
    const themeOptions = THEMES.map((value, index) => {
      const radio = addOption("radio", options[index], group);
      radio.name = themeKey;
      radio.value = value;
      radio.addEventListener("change", () => {
        theme = value;
        apply();
        try { localStorage.setItem(themeKey, theme); } catch { /* Current page still updates. */ }
      });
      return radio;
    });
    panel.append(group);
    const highContrast = addOption("checkbox", options[3], panel);
    highContrast.id = "contrast-preference";
    highContrast.addEventListener("change", () => {
      contrast = highContrast.checked ? "high" : "normal";
      apply();
      try { localStorage.setItem(contrastKey, contrast); } catch { /* Current page still updates. */ }
    });
    syncControls = () => {
      for (const radio of themeOptions) radio.checked = radio.value === theme;
      highContrast.checked = root.dataset.contrast === "high";
    };
    apply();
    picker.append(trigger, panel);
    const header = document.querySelector(".header-inner");
    const bell = header?.querySelector(".nav-notifications");
    if (bell) bell.before(picker);
    else (header || document.querySelector("main[data-pwa-offline], .footer-inner, .resume-footer") || document.body).append(picker);
    setupHeaderDisclosure(trigger, panel, { focusOnOpen: () => themeOptions.find((radio) => radio.checked) });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addControls, { once: true });
  else addControls();
})();
