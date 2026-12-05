/* Decorative continuity after a confidently identified standalone home launch. */
(() => {
  "use strict";
  if (!window.matchMedia ||
      !(matchMedia("(display-mode: standalone)").matches || navigator.standalone === true) ||
      matchMedia("(prefers-reduced-motion: reduce)").matches ||
      location.pathname !== "/" && location.pathname !== "/en/" && location.pathname !== "/es/") return;
  const navigation = performance.getEntriesByType?.("navigation")?.[0];
  if (!navigation || navigation.type !== "navigate") return;
  try {
    if (document.referrer && new URL(document.referrer).origin === location.origin) return;
  } catch { return; }
  const brandSymbol = document.querySelector(".brand-symbol-image");
  const mobileSymbol = document.querySelector(".mobile-nav-toggle");
  const symbol = brandSymbol?.getClientRects().length ? brandSymbol
    : mobileSymbol?.getClientRects().length ? mobileSymbol : null;
  if (!symbol) return;
  symbol.classList.add("pwa-startup-mark");
  symbol.addEventListener("animationend", () => symbol.classList.remove("pwa-startup-mark"), { once: true });
  // A failed animation must leave the normal header intact.
  setTimeout(() => symbol.classList.remove("pwa-startup-mark"), 700);
})();
