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
  const connectionLabels = language.startsWith("en")
    ? { online: "Connected", offline: "Connection unavailable. Prepared institutional pages and saved case studies may open offline. External links, PDF downloads and notifications need a connection." }
    : language.startsWith("es")
      ? { online: "Conectado", offline: "Conexión no disponible. Las páginas institucionales preparadas y los estudios guardados pueden abrirse sin conexión. Los enlaces externos, PDF y notificaciones necesitan internet." }
      : { online: "Conectado", offline: "Conexão indisponível. Páginas institucionais preparadas e estudos salvos podem abrir offline. Links externos, PDFs e notificações precisam de internet." };
  const connection = document.createElement("p");
  connection.className = "pwa-connection";
  connection.setAttribute("role", "status");
  connection.setAttribute("aria-live", "polite");
  document.querySelector("footer")?.before(connection);
  let connectionState = "";
  let probeSequence = 0;
  const checkConnection = async () => {
    const sequence = ++probeSequence;
    const reachable = await new Promise((resolve) => {
      // img-src permits the probe under the existing CSP. The unique query
      // cannot use a queryless shell/runtime response in sw.js or HTTP cache.
      const probe = document.createElement("img");
      let settled = false;
      const finish = (result) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        probe.onload = probe.onerror = null;
        resolve(result);
      };
      const timer = setTimeout(() => finish(false), 4000);
      probe.onload = () => finish(true);
      probe.onerror = () => finish(false);
      probe.src = "/favicon.svg?pwa-network-check=" + sequence + "-" + Date.now();
    });
    if (sequence !== probeSequence) return;
    const state = reachable ? "online" : "offline";
    if (state !== connectionState) {
      connectionState = state;
      connection.textContent = connectionLabels[state];
    }
  };
  window.addEventListener("pageshow", checkConnection);
  window.addEventListener("online", checkConnection);
  window.addEventListener("offline", checkConnection);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") checkConnection().catch(() => {});
  });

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
        checkConnection().catch(() => {});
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
