/* Contextual invitation once per tab session; native installation requires a click. */
const detectInstallEnvironment = ({ userAgent = "", platform = "", maxTouchPoints = 0, userAgentData } = {}) => {
  const reported = userAgentData?.platform || platform;
  let device = "unknown";
  if (/iPhone|iPod/i.test(userAgent)) device = "iphone";
  else if (/iPad/i.test(userAgent) || (platform === "MacIntel" && maxTouchPoints > 1)) device = "ipad";
  else if (/Android/i.test(userAgent) || reported === "Android") device = "android";
  else if (/Windows/i.test(userAgent) || /Win/i.test(reported)) device = "windows";
  else if (/Macintosh|Mac OS X/i.test(userAgent) || /Mac/i.test(reported)) device = "macos";

  let browser = "other";
  if (/EdgA|EdgiOS|Edg\//i.test(userAgent)) browser = "edge";
  else if (/FxiOS|Firefox\//i.test(userAgent)) browser = "firefox";
  else if (/CriOS|Chrome\//i.test(userAgent)) browser = "chrome";
  else if (/Safari\//i.test(userAgent) && !/FBAN|FBAV|Instagram|OPiOS/i.test(userAgent)) browser = "safari";
  return { device, browser };
};

const installGuideFor = ({ device, browser }) => {
  if (device === "iphone" || device === "ipad")
    return browser === "safari" ? "ios-safari" : ["chrome", "edge", "firefox"].includes(browser) ? "ios-other" : "unknown";
  if (device === "android")
    return browser === "chrome" ? "android-chrome" : ["edge", "firefox"].includes(browser) ? "android-other" : "unknown";
  if (device === "windows" || device === "macos") {
    if (browser === "chrome" || browser === "edge") return "desktop-chromium";
    if (device === "macos" && browser === "safari") return "mac-safari";
    if (browser === "firefox") return "desktop-unsupported";
  }
  return "unknown";
};

if (typeof module !== "undefined" && module.exports)
  module.exports = { detectInstallEnvironment, installGuideFor };

if (typeof document !== "undefined" && typeof window !== "undefined") (() => {
  const card = document.getElementById("home-screen-install");
  const trigger = document.getElementById("install-help");
  if (!card || !trigger) return;

  const closeButton = card.querySelector(".home-screen-install-dismiss");
  const nativeButton = card.querySelector(".home-screen-install-native");
  const toggle = card.querySelector(".home-screen-install-toggle");
  const help = card.querySelector("#home-screen-install-help");
  const environment = card.querySelector("#install-environment");
  const environmentFallback = card.querySelector(".home-screen-install-environment");
  const guides = [...card.querySelectorAll("[data-guide]")];
  if (!closeButton || !nativeButton || !toggle || !help || !environment || !environmentFallback) return;

  const media = window.matchMedia?.("(display-mode: standalone)");
  const invitationKey = "pwa-install-invitation-seen-v1";
  const installedKey = "pwa-install-detected-v1";
  const detected = installGuideFor(detectInstallEnvironment(window.navigator));
  let pendingInstall = null;
  let installedOnPage = false;
  let installing = false;
  let invitationSeen = false;
  let cardOpen = false;
  let openedFromHelp = false;
  trigger.setAttribute("aria-controls", card.id);

  const stored = (key) => {
    try { return window.sessionStorage.getItem(key) === "true"; }
    catch { return false; }
  };
  const store = (key) => {
    try { window.sessionStorage.setItem(key, "true"); }
    catch { /* Keep page-local state when session storage is unavailable. */ }
  };
  const isStandalone = () => window.navigator.standalone === true || media?.matches === true;
  const isInstalled = () => installedOnPage || stored(installedKey) || isStandalone();
  const hasSeenInvitation = () => invitationSeen || stored(invitationKey);

  const sync = () => {
    const installed = isInstalled();
    if (installed) {
      cardOpen = false;
      if (card.contains(document.activeElement)) document.activeElement.blur();
    }
    trigger.hidden = installed;
    trigger.setAttribute("aria-expanded", String(cardOpen));
    card.hidden = !cardOpen;
    const selected = environment.value === "auto" ? detected : environment.value;
    guides.forEach((guide) => { guide.hidden = guide.dataset.guide !== selected; });
    nativeButton.hidden = installed || !pendingInstall;
    if (nativeButton.hidden && document.activeElement === nativeButton && cardOpen)
      toggle.focus({ preventScroll: true });
  };

  const closeCard = () => {
    const focusWasInside = card.contains(document.activeElement);
    cardOpen = false;
    help.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
    toggle.textContent = toggle.dataset.openLabel;
    environment.value = "auto";
    environmentFallback.open = false;
    sync();
    if (focusWasInside) {
      const destination = openedFromHelp ? trigger : card.nextElementSibling?.querySelector("h2");
      if (destination && !destination.hidden) {
        if (!openedFromHelp) destination.tabIndex = -1;
        destination.focus();
      }
    }
    openedFromHelp = false;
  };
  const openCard = (manual) => {
    if (isInstalled()) return;
    cardOpen = true;
    sync();
    invitationSeen = true;
    store(invitationKey);
    if (manual) {
      openedFromHelp = true;
      toggle.focus();
    }
  };
  const maybeOfferInstallation = () => {
    if (detected === "unknown" || detected === "desktop-unsupported" || hasSeenInvitation()) return;
    openCard(false);
  };

  trigger.addEventListener("click", () => openCard(true));
  closeButton.addEventListener("click", closeCard);
  card.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      closeCard();
    }
  });
  toggle.addEventListener("click", () => {
    const expanded = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.textContent = expanded ? toggle.dataset.closeLabel : toggle.dataset.openLabel;
    help.hidden = !expanded;
    if (expanded && detected === "unknown") environmentFallback.open = true;
  });
  environment.addEventListener("change", sync);
  window.addEventListener("pageshow", (event) => {
    if (event?.persisted && cardOpen) closeCard();
    else sync();
  });
  media?.addEventListener?.("change", sync);

  window.addEventListener("beforeinstallprompt", (event) => {
    if (isInstalled() || installing || typeof event.prompt !== "function") return;
    event.preventDefault();
    pendingInstall = event;
    sync();
    // A browser-provided event is an additional reliable offer signal.
    if (!hasSeenInvitation()) openCard(false);
  });
  window.addEventListener("appinstalled", () => {
    installedOnPage = true;
    pendingInstall = null;
    store(installedKey);
    sync();
  });
  nativeButton.addEventListener("click", async () => {
    if (!pendingInstall || installing || isInstalled()) return;
    const event = pendingInstall;
    pendingInstall = null; // Browser installation events are single use.
    installing = true;
    nativeButton.setAttribute("aria-disabled", "true");
    try {
      await event.prompt(); // Called within the visitor's click gesture.
      await event.userChoice;
    } catch { /* Manual guidance stays available after a failed prompt. */ }
    finally {
      installing = false;
      nativeButton.removeAttribute("aria-disabled");
      sync();
    }
  });
  sync();
  maybeOfferInstallation();
})();
