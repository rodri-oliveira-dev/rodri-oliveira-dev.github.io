/* Installability stays optional: unsupported browsers behave like the regular site. */
(() => {
  "use strict";
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;

  // The only script URL this page may register. A policy is needed when the
  // page enforces Trusted Types; older browsers use the same fixed path.
  const workerUrl = window.trustedTypes
    ? window.trustedTypes.createPolicy("pwa-worker", {
      createScriptURL(value) {
        if (value !== "/sw.js") throw new TypeError("Unsupported worker URL");
        return value;
      }
    }).createScriptURL("/sw.js")
    : "/sw.js";

  const language = document.documentElement.lang;
  const labels = language.startsWith("en")
    ? { available: "A new version is available.", action: "Update now", close: "Dismiss update notice", deferred: "Close other portfolio tabs, then try again.", integrity: "This update could not be verified. Try again while online." }
    : language.startsWith("es")
      ? { available: "Hay una nueva versión disponible.", action: "Actualizar ahora", close: "Cerrar aviso de actualización", deferred: "Cierra las otras pestañas del portafolio y vuelve a intentarlo.", integrity: "No se pudo verificar esta actualización. Inténtalo de nuevo con conexión." }
      : { available: "Uma nova versão está disponível.", action: "Atualizar agora", close: "Fechar aviso de atualização", deferred: "Feche as outras abas do portfólio e tente novamente.", integrity: "Não foi possível verificar esta atualização. Tente novamente com conexão." };

  let requestedActivation = false;
  let notice = null;
  const clearBadgeOnOpen = () => {
    if (document.visibilityState === "visible" && typeof navigator.clearAppBadge === "function") {
      Promise.resolve().then(() => navigator.clearAppBadge()).catch(() => {});
    }
  };
  window.addEventListener("pageshow", clearBadgeOnOpen);
  document.addEventListener("visibilitychange", clearBadgeOnOpen);
  const showUpdate = (registration) => {
    if (!navigator.serviceWorker.controller || !registration.waiting || notice) return;
    notice = document.createElement("aside");
    notice.className = "pwa-update-notice";
    notice.setAttribute("role", "status");
    notice.setAttribute("aria-live", "polite");
    const message = document.createElement("span");
    message.textContent = labels.available;
    const action = document.createElement("button");
    action.type = "button";
    action.textContent = labels.action;
    action.addEventListener("click", () => {
      registration.waiting?.postMessage({ type: "PWA_ACTIVATE" });
      requestedActivation = true;
    });
    const dismiss = document.createElement("button");
    dismiss.type = "button";
    dismiss.className = "pwa-update-dismiss";
    dismiss.setAttribute("aria-label", labels.close);
    dismiss.textContent = "×";
    dismiss.addEventListener("click", () => { notice.remove(); notice = null; });
    notice.append(message, action, dismiss);
    document.body.appendChild(notice);
  };

  window.addEventListener("load", () => {
    navigator.serviceWorker.register(workerUrl, {
      scope: "/",
      updateViaCache: "none"
    }).then((registration) => {
      showUpdate(registration);
      registration.addEventListener("updatefound", () => {
        const installing = registration.installing;
        installing?.addEventListener("statechange", () => {
          if (installing.state === "installed") showUpdate(registration);
        });
      });
      navigator.serviceWorker.addEventListener("message", (event) => {
        if (event.data?.type === "PWA_ACTIVATION_DEFERRED" && notice) {
          notice.querySelector("span").textContent = event.data.reason === "tabs" ? labels.deferred : labels.integrity;
          requestedActivation = false;
        }
      });
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        if (notice) { notice.remove(); notice = null; }
        if (requestedActivation) {
          requestedActivation = false;
          window.location.reload();
        }
      });
    }).catch(() => {
      // Never interfere with the portfolio when service workers are unavailable.
    });
  }, { once: true });
})();
