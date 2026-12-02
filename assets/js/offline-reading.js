/* Explicit, same-origin reading list. Cache Storage remains best effort. */
(() => {
  "use strict";
  if (!("caches" in window) || !("serviceWorker" in navigator) || !window.isSecureContext) return;

  const CACHE = "rodrigo-portfolio-pwa-saved-v1";
  const INDEX = "pwa-saved-pages-v1";
  const MAX_PAGES = 10;
  const MAX_PAGE_BYTES = 2 * 1024 * 1024;
  const MAX_TOTAL_BYTES = 12 * 1024 * 1024;
  const path = location.pathname;
  const eligible = /^\/(?:en\/|es\/)?case-studies\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(path);
  const lang = document.documentElement.lang;
  const labels = lang.startsWith("en") ? {
    heading: "Case studies saved for offline reading", save: "Save this case study", remove: "Remove", saved: "Saved for offline reading.",
    removed: "Removed from offline reading.", failed: "Could not complete the download. Try again while online.",
    limit: "Offline reading limit reached. Remove an item before saving another.",
    note: "Institutional pages are prepared automatically online. Case studies need to be saved here. Your browser may clear offline data.",
    empty: "No saved case studies are available offline."
  } : lang.startsWith("es") ? {
    heading: "Estudios de caso guardados para leer sin conexión", save: "Guardar este estudio de caso", remove: "Quitar", saved: "Disponible para leer sin conexión.",
    removed: "Se quitó de la lectura sin conexión.", failed: "No se pudo completar la descarga. Inténtalo de nuevo con conexión.",
    limit: "Se alcanzó el límite de lectura sin conexión. Quita un elemento antes de guardar otro.",
    note: "Las páginas institucionales se preparan automáticamente con conexión. Los estudios de caso se guardan aquí. El navegador puede borrar los datos sin conexión.",
    empty: "No hay estudios de caso guardados disponibles sin conexión."
  } : {
    heading: "Estudos de caso salvos para leitura offline", save: "Salvar este estudo de caso", remove: "Remover", saved: "Disponível para leitura offline.",
    removed: "Removido da leitura offline.", failed: "Não foi possível concluir o download. Tente novamente com conexão.",
    limit: "Limite de leitura offline atingido. Remova um item antes de salvar outro.",
    note: "As páginas institucionais são preparadas automaticamente com internet. Estudos de caso precisam ser salvos aqui. O navegador pode apagar os dados offline.",
    empty: "Nenhum estudo de caso salvo está disponível offline."
  };

  const validPath = (value) => typeof value === "string" &&
    /^\/(?:en\/|es\/)?case-studies\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(value);
  const readIndex = () => {
    try {
      const items = JSON.parse(localStorage.getItem(INDEX) || "[]");
      return Array.isArray(items) ? items.filter((item) => validPath(item.path) &&
        typeof item.title === "string" && item.title.length <= 160 &&
        ["pt-BR", "en", "es-419"].includes(item.lang) &&
        Array.isArray(item.assets) && item.assets.length <= 12 &&
        item.assets.every((asset) => typeof asset === "string" &&
          /^\/assets\/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp|svg|avif)$/.test(asset)) &&
        Number.isSafeInteger(item.bytes) && item.bytes >= 0 && item.bytes <= MAX_PAGE_BYTES) : [];
    } catch { return []; }
  };
  // Cache Storage is authoritative. The index is a best-effort shortcut and
  // must not hide saved pages when localStorage is unavailable.
  const writeIndex = (items) => {
    try { localStorage.setItem(INDEX, JSON.stringify(items)); }
    catch { /* Rebuild the list from Cache Storage on the next render. */ }
  };
  const ownUrl = (value) => {
    try {
      const url = new URL(value, location.origin);
      if (url.origin !== location.origin || url.search || url.hash || !url.pathname.startsWith("/assets/")) return null;
      return url.pathname;
    } catch { return null; }
  };
  const requestSave = (assets) => new Promise((resolve, reject) => {
    const worker = navigator.serviceWorker.controller;
    if (!worker) { reject(new Error("Service worker unavailable")); return; }
    const channel = new MessageChannel();
    const deadline = Date.now() + 32000;
    const timer = setTimeout(() => reject(new Error("Download deadline exceeded")), 35000);
    channel.port1.onmessage = (event) => {
      clearTimeout(timer);
      channel.port1.close();
      if (event.data?.type === "PWA_SAVE_RESULT" && event.data.ok) resolve(event.data.bytes);
      else reject(new Error("Offline download failed"));
    };
    worker.postMessage({ type: "PWA_SAVE", path, assets, deadline }, [channel.port2]);
  });

  const root = document.createElement("aside");
  root.className = "pwa-reading";
  root.hidden = true;
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = labels.heading;
  const note = document.createElement("p");
  note.textContent = labels.note;
  const list = document.createElement("ul");
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  let saveButton;
  details.appendChild(summary);
  if (eligible) {
    saveButton = document.createElement("button");
    saveButton.type = "button";
    saveButton.textContent = labels.save;
    details.appendChild(saveButton);
  }
  details.append(note, list, status);
  root.appendChild(details);
  const footer = document.querySelector("footer");
  if (footer) footer.before(root);
  else document.body.appendChild(root);

  const render = async () => {
    const cache = await caches.open(CACHE);
    const items = readIndex();
    const indexed = new Set(items.map((item) => item.path));
    // A tab can close after the worker commits but before localStorage updates.
    // Keep such pages discoverable and removable instead of hiding them.
    for (const request of await cache.keys()) {
      const url = new URL(typeof request === "string" ? request : request.url, location.origin);
      if (url.origin !== location.origin || !validPath(url.pathname) || indexed.has(url.pathname)) continue;
      const response = await cache.match(request);
      if (!response?.headers.get("content-type")?.includes("text/html")) continue;
      let assets = [];
      try {
        const listed = JSON.parse(response.headers.get("x-pwa-saved-assets") || "[]");
        if (Array.isArray(listed) && listed.length <= 12 && listed.every((asset) =>
          typeof asset === "string" && /^\/assets\/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp|svg|avif)$/.test(asset))) {
          assets = listed;
        }
      } catch { /* Older saved pages may not include asset metadata. */ }
      let bytes = Number(response.headers.get("x-pwa-saved-size")) || 0;
      for (const asset of assets) {
        bytes += Number((await cache.match(asset))?.headers.get("x-pwa-saved-size")) || 0;
      }
      items.push({ path: url.pathname, title: url.pathname, lang: url.pathname.startsWith("/en/") ? "en" :
        url.pathname.startsWith("/es/") ? "es-419" : "pt-BR", assets, bytes });
    }
    list.replaceChildren();
    let available = 0;
    const present = [];
    for (const item of items) {
      const page = await cache.match(item.path);
      if (!page || !(await Promise.all(item.assets.map((asset) => cache.match(asset)))).every(Boolean)) {
        if (page) await cache.delete(item.path);
        continue;
      }
      present.push(item);
      available += 1;
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = item.path;
      link.hreflang = item.lang;
      link.textContent = item.title;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = labels.remove;
      remove.addEventListener("click", async () => {
        remove.disabled = true;
        try {
          await cache.delete(item.path);
          const remaining = readIndex().filter((entry) => entry.path !== item.path);
          writeIndex(remaining);
          for (const asset of item.assets) {
            if (!remaining.some((entry) => entry.assets.includes(asset))) await cache.delete(asset);
          }
          status.textContent = labels.removed;
          await render();
        } catch { status.textContent = labels.failed; remove.disabled = false; }
      });
      row.append(link, remove);
      list.appendChild(row);
    }
    writeIndex(present);
    if (!available) {
      const empty = document.createElement("li");
      empty.textContent = labels.empty;
      list.appendChild(empty);
    }
    if (saveButton) saveButton.hidden = Boolean(await cache.match(path));
    root.hidden = !available && !eligible;
  };

  saveButton?.addEventListener("click", async () => {
    saveButton.disabled = true;
    const items = readIndex();
    if (items.length >= MAX_PAGES || items.reduce((sum, item) => sum + item.bytes, 0) >= MAX_TOTAL_BYTES) {
      status.textContent = labels.limit;
      saveButton.disabled = false;
      return;
    }
    let saved = false;
    const assets = [];
    try {
      for (const image of document.querySelectorAll("main img[src]")) {
        const asset = ownUrl(image.currentSrc || image.src);
        if (asset && !assets.includes(asset)) assets.push(asset);
      }
      if (assets.length > 12) throw new Error("Too many assets");
      const bytes = await requestSave(assets);
      saved = true;
      const current = readIndex().filter((item) => item.path !== path);
      if (bytes > MAX_PAGE_BYTES || current.length >= MAX_PAGES ||
          current.reduce((sum, item) => sum + item.bytes, 0) + bytes > MAX_TOTAL_BYTES) {
        throw new Error("Offline size limit");
      }
      const title = (document.querySelector("main h1")?.textContent || document.title).trim().slice(0, 160);
      writeIndex([...current, { path, title, lang, bytes, assets }]);
      status.textContent = labels.saved;
      await render();
    } catch {
      const latest = readIndex();
      if (saved && !latest.some((item) => item.path === path)) {
        const cache = await caches.open(CACHE);
        await cache.delete(path);
        for (const asset of assets) {
          if (!latest.some((item) => item.assets.includes(asset))) await cache.delete(asset);
        }
      }
      status.textContent = labels.failed;
    } finally { saveButton.disabled = false; }
  });
  render().catch(() => { root.remove(); });
})();
