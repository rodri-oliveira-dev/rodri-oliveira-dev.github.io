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
  const dialog = document.getElementById("home-screen-install");
  const trigger = document.getElementById("install-help");
  if (!dialog || !trigger) return;

  const closeButton = dialog.querySelector(".home-screen-install-dismiss");
  const nativeButton = dialog.querySelector(".home-screen-install-native");
  const environment = dialog.querySelector("#install-environment");
  const guides = [...dialog.querySelectorAll("[data-guide]")];
  const media = window.matchMedia?.("(display-mode: standalone)");
  const isStandalone = () => window.navigator.standalone === true || media?.matches === true;
  const detected = installGuideFor(detectInstallEnvironment(window.navigator));
  let pendingInstall = null;
  let installedOnPage = false;
  let installing = false;
  const invitationKey = "pwa-install-invitation-seen-v1";
  let invitationSeen = false;
  let openedManually = false;
  const hasSeenInvitation = () => {
    if (invitationSeen) return true;
    try { return window.sessionStorage.getItem(invitationKey) === "true"; }
    catch { return false; }
  };
  const markInvitationSeen = () => {
    invitationSeen = true;
    try { window.sessionStorage.setItem(invitationKey, "true"); }
    catch { /* Keep the page-local guard if storage is unavailable. */ }
  };

  const sync = () => {
    const installed = installedOnPage || isStandalone();
    trigger.hidden = installed;
    if (installed && dialog.open) dialog.close();
    const selected = environment.value === "auto" ? detected : environment.value;
    guides.forEach((guide) => { guide.hidden = guide.dataset.guide !== selected; });
    if (!installed && !pendingInstall && document.activeElement === nativeButton) environment.focus();
    nativeButton.hidden = installed || !pendingInstall;
  };

  const openDialog = (manual) => {
    if (isStandalone() || installedOnPage || dialog.open || typeof dialog.showModal !== "function") return;
    sync();
    openedManually = manual;
    dialog.showModal();
    markInvitationSeen();
    closeButton.focus();
  };
  const maybeOfferInstallation = () => {
    if (detected === "unknown" || detected === "desktop-unsupported" || hasSeenInvitation()) return;
    openDialog(false);
  };

  trigger.addEventListener("click", () => openDialog(true));
  closeButton.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    if (openedManually && !trigger.hidden) trigger.focus({ preventScroll: true });
    openedManually = false;
  });
  environment.addEventListener("change", sync);
  window.addEventListener("pageshow", sync);
  media?.addEventListener?.("change", sync);

  window.addEventListener("beforeinstallprompt", (event) => {
    if (isStandalone() || installedOnPage || typeof event.prompt !== "function") return;
    event.preventDefault();
    pendingInstall = event;
    sync();
  });
  window.addEventListener("appinstalled", () => {
    installedOnPage = true;
    pendingInstall = null;
    sync();
  });
  nativeButton.addEventListener("click", async () => {
    if (!pendingInstall || installing || isStandalone() || installedOnPage) return;
    const event = pendingInstall;
    pendingInstall = null; // Browser installation events are single use.
    installing = true;
    nativeButton.setAttribute("aria-disabled", "true");
    try {
      await event.prompt(); // Called within the visitor's click gesture.
      await event.userChoice;
    } catch { /* Keep manual guidance available after a failed prompt. */ }
    finally {
      installing = false;
      nativeButton.removeAttribute("aria-disabled");
      sync();
    }
  });
  sync();
  maybeOfferInstallation();
})();
