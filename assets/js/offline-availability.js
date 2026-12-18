/* Offline route availability is reported by the active worker's complete shell. */
(() => {
  "use strict";
  const lang = document.documentElement.lang;
  const en = lang.startsWith("en");
  const es = lang.startsWith("es");
  let routes;
  let unavailable;
  let availableLabel;
  let checking;
  if (en) {
    routes = [["/en/", "Home"], ["/en/resume/", "Resume"],
      ["/en/services/", "Services"], ["/en/articles/", "Articles"], ["/en/offline-library/", "Offline library"]];
    unavailable = "No prepared pages could be verified on this device.";
    availableLabel = "Available offline";
    checking = "Checking pages available on this device…";
  } else if (es) {
    routes = [["/es/", "Inicio"], ["/es/curriculo/", "Currículum"],
      ["/es/servicios/", "Servicios"], ["/es/articulos/", "Artículos"], ["/es/biblioteca-offline/", "Biblioteca sin conexión"]];
    unavailable = "No se pudieron verificar páginas preparadas en este dispositivo.";
    availableLabel = "Disponible sin conexión";
    checking = "Verificando páginas disponibles en este dispositivo…";
  } else {
    routes = [["/", "Início"], ["/curriculo/", "Currículo"],
      ["/servicos/", "Serviços"], ["/artigos/", "Artigos"], ["/biblioteca-offline/", "Biblioteca offline"]];
    unavailable = "Não foi possível verificar páginas preparadas neste dispositivo.";
    availableLabel = "Disponível offline";
    checking = "Verificando páginas disponíveis neste dispositivo…";
  }
  const list = document.querySelector("[data-pwa-institutional]");
  if (!list) return;
  document.querySelector("[data-pwa-retry]")?.addEventListener("click", () => location.reload());
  const status = document.querySelector("[data-pwa-availability-status]");
  const allowedRoute = (path) => routes.some(([route]) => route === path);
  const verifiedRoutes = (data) => data?.type === "PWA_AVAILABILITY_RESULT" && Array.isArray(data.available)
    ? data.available.filter(allowedRoute) : [];
  const render = (available) => {
    list.replaceChildren();
    for (const [path, title] of routes) {
      if (!available.includes(path)) continue;
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = path;
      link.textContent = title;
      const state = document.createElement("span");
      state.textContent = " — " + availableLabel;
      row.append(link, state);
      list.appendChild(row);
    }
    if (status) status.textContent = available.length ? "" : unavailable;
  };
  const check = () => new Promise((resolve) => {
    const worker = navigator.serviceWorker?.controller;
    if (!worker) { resolve([]); return; }
    const channel = new MessageChannel();
    const timer = setTimeout(() => { channel.port1.close(); resolve([]); }, 3000);
    channel.port1.onmessage = (event) => {
      clearTimeout(timer);
      channel.port1.close();
      resolve(verifiedRoutes(event.data));
    };
    worker.postMessage({ type: "PWA_AVAILABILITY", paths: routes.map(([path]) => path) }, [channel.port2]);
  });
  let latestCheck = 0;
  const refresh = () => {
    const current = ++latestCheck;
    list.replaceChildren();
    if (status) status.textContent = checking;
    const apply = (available) => { if (current === latestCheck) render(available); };
    return check().then(apply).catch(() => apply([]));
  };
  void refresh();
  navigator.serviceWorker?.addEventListener("controllerchange", refresh);
  window.addEventListener("pageshow", refresh);
})();
