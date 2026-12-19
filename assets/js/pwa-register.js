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
    ? { available: "A new version is available.", action: "Update now", updating: "Updating…", close: "Dismiss update notice", deferred: "Close other portfolio tabs, then try again.", integrity: "This update could not be verified. The current version remains available; try again while online.", failed: "The update failed. The current version remains available." }
    : language.startsWith("es")
      ? { available: "Hay una nueva versión disponible.", action: "Actualizar ahora", updating: "Actualizando…", close: "Cerrar aviso de actualización", deferred: "Cierra las otras pestañas del portafolio y vuelve a intentarlo.", integrity: "No se pudo verificar esta actualización. La versión actual sigue disponible; inténtalo con conexión.", failed: "Falló la actualización. La versión actual sigue disponible." }
      : { available: "Uma nova versão está disponível.", action: "Atualizar agora", updating: "Atualizando…", close: "Fechar aviso de atualização", deferred: "Feche as outras abas do portfólio e tente novamente.", integrity: "Não foi possível verificar esta atualização. A versão atual continua disponível; tente novamente com conexão.", failed: "A atualização falhou. A versão atual continua disponível." };
  const connectionLabels = language.startsWith("en")
    ? { online: "Connected", offline: "Connection unavailable. Prepared institutional pages and saved case studies may open offline. External links, PDF downloads and notifications need a connection." }
    : language.startsWith("es")
      ? { online: "Conectado", offline: "Conexión no disponible. Las páginas institucionales preparadas y los estudios guardados pueden abrirse sin conexión. Los enlaces externos, PDF y notificaciones necesitan internet." }
      : { online: "Conectado", offline: "Conexão indisponível. Páginas institucionais preparadas e estudos salvos podem abrir offline. Links externos, PDFs e notificações precisam de internet." };
  const connection = document.createElement("p");
  connection.className = "pwa-connection";
  connection.setAttribute("role", "status");
  connection.setAttribute("aria-live", "polite");
  connection.hidden = true;
  document.querySelector("footer")?.before(connection);
  let connectionState = "";
  let onlineNoticeTimer;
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
      const wasOffline = connectionState === "offline";
      connectionState = state;
      connection.dataset.state = state;
      clearTimeout(onlineNoticeTimer);
      connection.hidden = state === "online" && !wasOffline;
      connection.textContent = connection.hidden ? "" : connectionLabels[state];
      if (state === "online" && wasOffline) {
        onlineNoticeTimer = setTimeout(() => { connection.hidden = true; connection.textContent = ""; }, 3500);
      }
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
  let noticeIsFailure = false;
  let dismissedWorker = null;
  const clearBadgeOnOpen = () => {
    if (document.visibilityState === "visible" && typeof navigator.clearAppBadge === "function") {
      Promise.resolve().then(() => navigator.clearAppBadge()).catch(() => {});
    }
  };
  window.addEventListener("pageshow", clearBadgeOnOpen);
  document.addEventListener("visibilitychange", clearBadgeOnOpen);
  const showUpdate = (registration) => {
    if (!navigator.serviceWorker.controller || !registration.waiting ||
        registration.waiting === dismissedWorker || notice && !noticeIsFailure) return;
    if (notice) notice.remove();
    noticeIsFailure = false;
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
      if (!registration.waiting) return;
      requestedActivation = true;
      action.disabled = true;
      message.textContent = labels.updating;
      registration.waiting.postMessage({ type: "PWA_ACTIVATE" });
    });
    const dismiss = document.createElement("button");
    dismiss.type = "button";
    dismiss.className = "pwa-update-dismiss";
    dismiss.setAttribute("aria-label", labels.close);
    dismiss.textContent = "×";
    dismiss.addEventListener("click", () => {
      dismissedWorker = registration.waiting;
      notice.remove();
      notice = null;
    });
    notice.append(message, action, dismiss);
    document.body.appendChild(notice);
  };
  const showFailure = () => {
    if (!navigator.serviceWorker.controller) return;
    noticeIsFailure = true;
    if (!notice) {
      notice = document.createElement("aside");
      notice.className = "pwa-update-notice";
      notice.setAttribute("role", "status");
      notice.setAttribute("aria-live", "polite");
      const message = document.createElement("span");
      message.textContent = labels.failed;
      const dismiss = document.createElement("button");
      dismiss.type = "button";
      dismiss.className = "pwa-update-dismiss";
      dismiss.setAttribute("aria-label", labels.close);
      dismiss.textContent = "×";
      dismiss.addEventListener("click", () => { notice.remove(); notice = null; });
      notice.append(message, dismiss);
      document.body.appendChild(notice);
    } else {
      notice.querySelector("span").textContent = labels.failed;
      const action = notice.querySelector("button:not(.pwa-update-dismiss)");
      action?.remove();
    }
    requestedActivation = false;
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
          if (installing.state === "redundant") {
            if (registration.waiting) showUpdate(registration);
            else showFailure();
          }
        });
      });
      // A standalone PWA may resume the same document without another load.
      // Coalesce foreground events; reconnects may retry immediately.
      let updateInFlight = false;
      let lastUpdateCheck = -Infinity;
      const checkForUpdate = async (reconnected = false) => {
        if (document.visibilityState !== "visible" || !registration.active) return;
        showUpdate(registration);
        if (updateInFlight || registration.installing ||
            (!reconnected && Date.now() - lastUpdateCheck < 5000)) return;
        updateInFlight = true;
        lastUpdateCheck = Date.now();
        try {
          await registration.update();
          showUpdate(registration);
        } catch {
          // A failed network check must not discard the active worker or
          // interrupt offline reading. Retry on the next lifecycle event.
        } finally {
          updateInFlight = false;
        }
      };
      document.addEventListener("visibilitychange", () => { void checkForUpdate(); });
      window.addEventListener("pageshow", (event) => {
        if (event.persisted) void checkForUpdate();
      });
      window.addEventListener("online", () => { void checkForUpdate(true); });
      navigator.serviceWorker.addEventListener("message", (event) => {
        if (event.data?.type === "PWA_ACTIVATION_DEFERRED" && notice) {
          notice.querySelector("span").textContent = event.data.reason === "tabs" ? labels.deferred : labels.integrity;
          const action = notice.querySelector("button");
          if (action) action.disabled = false;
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
