/* Installability stays optional: unsupported browsers behave like the regular site. */
(() => {
  "use strict";
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;

  const worker = navigator.serviceWorker;
  const root = document.documentElement;
  const reportWorker = (code) => {
    try {
      if (window.sessionStorage?.getItem("portfolio-analytics-debug") !== "1") return;
      if (code) root.dataset.pwaWorkerDiagnostic = code;
      else delete root.dataset.pwaWorkerDiagnostic;
    } catch { /* Local diagnostics are optional. */ }
  };
  // The only script URL this page may register. A policy is needed when the
  // page enforces Trusted Types; older browsers use the same fixed path.
  let workerUrl = "/sw.js";
  try {
    if (window.trustedTypes) {
      workerUrl = window.trustedTypes.createPolicy("pwa-worker", {
        createScriptURL(value) {
          if (value !== "/sw.js") throw new TypeError("Unsupported worker URL");
          return value;
        }
      }).createScriptURL(workerUrl);
    }
  } catch {
    reportWorker("policy-blocked");
    return;
  }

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
  const bookConnection = document.querySelector("[data-book-connection]");
  const connection = bookConnection || document.createElement("p");
  if (!bookConnection) {
    connection.className = "pwa-connection";
    connection.setAttribute("role", "status");
    connection.setAttribute("aria-live", "polite");
    connection.hidden = true;
    document.querySelector("footer")?.before(connection);
  }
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
      clearTimeout(onlineNoticeTimer);
      connection.hidden = state === "online" && (!wasOffline || Boolean(bookConnection));
      connection.textContent = connection.hidden ? "" : (bookConnection?.dataset.bookConnection || connectionLabels[state]);
      if (state === "online" && !connection.hidden) {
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
    if (!worker.controller || !registration.waiting ||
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
    if (!worker.controller) return;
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

  let registration;
  let registering = false;
  let registrationStarted = false;
  let retryTimer;
  let retryCount = 0;
  const retryDelays = [5000, 15000];
  const retryRegistration = () => {
    if (registration?.active || registration?.waiting ||
        retryTimer !== undefined || retryCount === retryDelays.length) return;
    retryTimer = setTimeout(() => {
      retryTimer = undefined;
      if (document.visibilityState === "visible" && navigator.onLine) void registerWorker();
    }, retryDelays[retryCount++]);
  };

  function watchInstallation(registered) {
    let observed;
    const observe = () => {
      const installing = registered.installing;
      if (!installing || installing === observed) return;
      observed = installing;
      const onStateChange = () => {
        if (installing.state === "installed") showUpdate(registered);
        if (installing.state === "activated" || installing.state === "redundant") {
          installing.removeEventListener("statechange", onStateChange);
        }
        if (installing.state === "activated") reportWorker();
        if (installing.state === "redundant") {
          const replacement = registered.installing;
          if (replacement && replacement !== installing && replacement.state !== "redundant") return;
          reportWorker("installation-failed");
          if (registered.waiting) showUpdate(registered);
          else showFailure();
          retryRegistration();
        }
      };
      installing.addEventListener("statechange", onStateChange);
      onStateChange();
    };
    registered.addEventListener("updatefound", observe);
    observe();
  }

  async function registerWorker() {
    if (registering || registration?.active || registration?.waiting ||
        (registration?.installing && registration.installing.state !== "redundant")) return;
    clearTimeout(retryTimer);
    retryTimer = undefined;
    registering = true;
    try {
      const registered = await worker.register(workerUrl, { scope: "/", updateViaCache: "none" });
      if (registered !== registration) {
        registration = registered;
        watchInstallation(registered);
      }
      showUpdate(registered);
    } catch {
      reportWorker("registration-failed");
      retryRegistration();
    } finally {
      registering = false;
    }
  }

  // A standalone PWA may resume the same document without another load.
  let updateInFlight = false;
  let lastUpdateCheck = -Infinity;
  const checkForUpdate = async (reconnected = false) => {
    if (!registrationStarted || document.visibilityState !== "visible") return;
    if (!registration?.active) {
      if (navigator.onLine) await registerWorker();
      return;
    }
    showUpdate(registration);
    if (updateInFlight || registration.installing ||
        (!reconnected && Date.now() - lastUpdateCheck < 5000)) return;
    updateInFlight = true;
    lastUpdateCheck = Date.now();
    try {
      await registration.update();
      showUpdate(registration);
    } catch {
      // Keep the active worker and retry on the next lifecycle event.
    } finally {
      updateInFlight = false;
    }
  };
  document.addEventListener("visibilitychange", () => { void checkForUpdate(); });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) void checkForUpdate();
  });
  window.addEventListener("online", () => { void checkForUpdate(true); });
  worker.addEventListener("message", (event) => {
    if (event.data?.type === "PWA_ACTIVATION_DEFERRED" && notice) {
      notice.querySelector("span").textContent = event.data.reason === "tabs" ? labels.deferred : labels.integrity;
      const action = notice.querySelector("button");
      if (action) action.disabled = false;
      requestedActivation = false;
    }
  });
  worker.addEventListener("controllerchange", () => {
    if (worker.controller) {
      reportWorker();
      clearTimeout(retryTimer);
      retryTimer = undefined;
      retryCount = 0;
    }
    checkConnection().catch(() => {});
    if (notice) { notice.remove(); notice = null; }
    if (requestedActivation) {
      requestedActivation = false;
      window.location.reload();
    }
  });
  const startRegistration = () => {
    registrationStarted = true;
    void registerWorker();
  };
  if (document.readyState === "complete") startRegistration();
  else window.addEventListener("load", startRegistration, { once: true });
})();
