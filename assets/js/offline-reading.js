/* Explicit, same-origin reading list. Cache Storage remains best effort. */
(() => {
  "use strict";
  const library = Boolean(document.querySelector("[data-pwa-library]"));
  if (!("caches" in window) || !("serviceWorker" in navigator) || !window.isSecureContext) {
    const status = document.querySelector("[data-pwa-saved-status]");
    if (status) status.textContent = document.documentElement.lang.startsWith("en")
      ? "Offline storage is unavailable in this browser."
      : document.documentElement.lang.startsWith("es")
        ? "El almacenamiento sin conexión no está disponible en este navegador."
        : "O armazenamento offline não está disponível neste navegador.";
    return;
  }

  const CACHE = "rodrigo-portfolio-pwa-saved-v1";
  const INDEX = "pwa-saved-pages-v1";
  const MAX_PAGES = 10;
  const MAX_PAGE_BYTES = 2 * 1024 * 1024;
  const MAX_TOTAL_BYTES = 12 * 1024 * 1024;
  const path = location.pathname;
  const eligible = /^\/(?:en\/|es\/)?case-studies\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(path) ||
    /^\/(?:artigos|en\/articles|es\/articulos)\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(path);
  const article = /^\/(?:artigos|en\/articles|es\/articulos)\//.test(path);
  const lang = document.documentElement.lang;
  const labels = lang.startsWith("en") ? {
    heading: "Saved for offline reading", save: article ? "Save for offline reading" : "Save this case study", remove: "Remove",
    removeCopy: "Remove offline copy", saved: "Saved for offline reading.",
    removed: "Removed from offline reading.", failed: "Could not complete the download. Try again while online.",
    limit: "Offline reading limit reached. Remove an item before saving another.",
    note: "Institutional pages are prepared automatically online. Save articles and case studies here. Your browser may clear offline data.",
    empty: "No saved articles or case studies are available offline.", saving: "Saving for offline reading…", removing: "Removing saved page…",
    storage: "Offline storage is unavailable. Try again later.", library: "Open offline library",
    update: "Activate the PWA update before saving this edition.",
    unconfirmed: "Offline availability could not be confirmed.",
    copyUnavailable: "This offline copy is no longer available."
  } : lang.startsWith("es") ? {
    heading: "Guardados para leer sin conexión", save: article ? "Guardar para leer sin conexión" : "Guardar este estudio de caso", remove: "Quitar",
    removeCopy: "Quitar copia sin conexión", saved: "Disponible para leer sin conexión.",
    removed: "Se quitó de la lectura sin conexión.", failed: "No se pudo completar la descarga. Inténtalo de nuevo con conexión.",
    limit: "Se alcanzó el límite de lectura sin conexión. Quita un elemento antes de guardar otro.",
    note: "Las páginas institucionales se preparan automáticamente con conexión. Guarda aquí artículos y estudios de caso. El navegador puede borrar los datos sin conexión.",
    empty: "No hay artículos ni estudios de caso guardados sin conexión.", saving: "Guardando para leer sin conexión…", removing: "Quitando la página guardada…",
    storage: "El almacenamiento sin conexión no está disponible. Inténtalo más tarde.", library: "Abrir biblioteca sin conexión",
    update: "Activa la actualización de la PWA antes de guardar esta edición.",
    unconfirmed: "No se pudo confirmar la disponibilidad sin conexión.",
    copyUnavailable: "Esta copia sin conexión ya no está disponible."
  } : {
    heading: "Salvos para leitura offline", save: article ? "Salvar para ler offline" : "Salvar este estudo de caso", remove: "Remover",
    removeCopy: "Remover cópia offline", saved: "Disponível para leitura offline.",
    removed: "Removido da leitura offline.", failed: "Não foi possível concluir o download. Tente novamente com conexão.",
    limit: "Limite de leitura offline atingido. Remova um item antes de salvar outro.",
    note: "As páginas institucionais são preparadas automaticamente com internet. Salve artigos e estudos de caso aqui. O navegador pode apagar os dados offline.",
    empty: "Nenhum artigo ou estudo de caso salvo está disponível offline.", saving: "Salvando para leitura offline…", removing: "Removendo página salva…",
    storage: "O armazenamento offline está indisponível. Tente novamente mais tarde.", library: "Abrir biblioteca offline",
    update: "Ative a atualização do PWA antes de salvar esta edição.",
    unconfirmed: "Não foi possível confirmar a disponibilidade offline.",
    copyUnavailable: "Esta cópia offline não está mais disponível."
  };

  const validPath = (value) => typeof value === "string" &&
    (/^\/(?:en\/|es\/)?case-studies\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(value) ||
    /^\/(?:artigos|en\/articles|es\/articulos)\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(value));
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
  const savedAssets = (response) => {
    try {
      const assets = JSON.parse(response.headers.get("x-pwa-saved-assets") || "[]");
      if (Array.isArray(assets) && assets.length <= 12 && assets.every((asset) =>
        typeof asset === "string" && /^\/assets\/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp|svg|avif)$/.test(asset))) return assets;
    } catch { /* Damaged saved metadata is not evidence of availability. */ }
    return null;
  };
  const availableAssets = async (cache, response) => {
    if (!response?.headers.get("content-type")?.includes("text/html")) return null;
    const assets = savedAssets(response);
    return assets && (await Promise.all(assets.map((asset) => cache.match(asset)))).every(Boolean) ? assets : null;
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
      else reject(new Error(event.data?.type === "PWA_SAVE_RESULT" && event.data.reason === "revision"
        ? labels.update : labels.failed));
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
  const list = library ? document.querySelector("[data-pwa-saved]") : document.createElement("ul");
  const status = library ? document.querySelector("[data-pwa-saved-status]") : document.createElement("p");
  const reading = library && window.authorialReading;
  const authorialCopies = reading && JSON.parse(list.dataset.authorialCopies || "{}");
  const updatePersistence = library && prepareStoragePersistence();
  let readingStates = [];
  let libraryRows = new Map();
  let verifiedEditions = [];
  let verificationUnavailable = false;
  let verificationRetries = 0;
  let verifyCopiesTimer;
  let unavailableCopy;
  const refreshReadingStates = () => {
    for (const { path, metadata, state, resume, link } of readingStates) {
      const record = reading.read(path, metadata);
      if (document.activeElement === resume && (!record || record.percent === 100)) link.focus({ preventScroll: true });
      state.textContent = record ? reading.progressText(record) : "";
      state.hidden = !record;
      resume.hidden = !record || record.percent === 100;
    }
  };
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  const articleActions = article && eligible ? [...document.querySelectorAll("[data-offline-action]")] : [];
  let currentArticle;
  let articleBusy = false;
  const articleControls = articleActions.map((slot) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "pwa-save-action";
    button.hidden = true;
    const feedback = document.createElement("p");
    feedback.setAttribute("role", "status");
    // Put feedback after the other controls so it spans the action group.
    slot.parentElement.append(feedback);
    const icon = portfolioIcon("");
    icon.classList.add("action-icon");
    const label = document.createElement("span");
    label.className = "action-label";
    button.append(icon, label);
    slot.append(button);
    return { button, icon, label, feedback };
  });
  let saveButton;
  details.appendChild(summary);
  if (eligible && !articleControls.length) {
    saveButton = document.createElement("button");
    saveButton.type = "button";
    saveButton.textContent = labels.save;
    saveButton.className = "button secondary pwa-save-action";
    saveButton.hidden = false;
    const hero = document.querySelector(".case-study-hero .container") || document.querySelector(".authorial-body");
    if (hero) hero.append(saveButton, status);
    else document.querySelector("main")?.prepend(saveButton, status);
  }
  if (!library) {
    const libraryLink = document.createElement("a");
    libraryLink.href = lang.startsWith("en") ? "/en/offline-library/" : lang.startsWith("es") ? "/es/biblioteca-offline/" : "/biblioteca-offline/";
    libraryLink.textContent = labels.library;
    details.append(note, list, libraryLink);
    if (!eligible) details.appendChild(status);
    root.appendChild(details);
    const footer = document.querySelector("footer");
    if (footer) footer.before(root);
    else document.body.appendChild(root);
  }

  const removePage = async (cache, item) => {
    await cache.delete(item.path);
    const remaining = readIndex().filter((entry) => entry.path !== item.path);
    writeIndex(remaining);
    window.dispatchEvent(new Event("pwa-saved-pages-change"));
    for (const asset of item.assets) {
      let shared = false;
      for (const request of await cache.keys()) {
        const response = await cache.match(request);
        if (!response?.headers.get("content-type")?.includes("text/html")) continue;
        try {
          if (JSON.parse(response.headers.get("x-pwa-saved-assets") || "[]").includes(asset)) {
            shared = true;
            break;
          }
        } catch { shared = true; break; }
      }
      if (!shared) await cache.delete(asset);
    }
  };

  let renderVersion = 0;
  const render = async () => {
    const version = ++renderVersion;
    const cache = await caches.open(CACHE);
    const confirmed = reading?.verifiedCopies ? await reading.verifiedCopies(true) : null;
    const items = readIndex();
    const indexed = new Set(items.map((item) => item.path));
    // A tab can close after the worker commits but before localStorage updates.
    // Keep such pages discoverable and removable instead of hiding them.
    for (const request of await cache.keys()) {
      const url = new URL(typeof request === "string" ? request : request.url, location.origin);
      if (url.origin !== location.origin || !validPath(url.pathname) || indexed.has(url.pathname)) continue;
      const response = await cache.match(request);
      if (!response?.headers.get("content-type")?.includes("text/html")) continue;
      const assets = savedAssets(response);
      if (!assets) continue;
      let bytes = Number(response.headers.get("x-pwa-saved-size")) || 0;
      for (const asset of assets) {
        bytes += Number((await cache.match(asset))?.headers.get("x-pwa-saved-size")) || 0;
      }
      let title = url.pathname;
      try {
        // Keep recovery safe under the page's Trusted Types CSP.
        const match = /<h1\b[^>]*>([^<]{1,160})<\/h1>/i.exec(await response.text());
        if (match) title = match[1].trim();
      } catch { /* The path remains a safe, useful label. */ }
      items.push({ path: url.pathname, title, lang: url.pathname.startsWith("/en/") ? "en" :
        url.pathname.startsWith("/es/") ? "es-419" : "pt-BR", assets, bytes });
    }
    const rows = document.createDocumentFragment();
    const nextReadingStates = [];
    const nextLibraryRows = new Map();
    const nextVerifiedEditions = [];
    let nextVerificationUnavailable = false;
    let available = 0;
    const present = [];
    for (const item of items) {
      const page = await cache.match(item.path);
      const actualAssets = await availableAssets(cache, page);
      if (!actualAssets) {
        if (version !== renderVersion) return;
        if (page) await cache.delete(item.path);
        continue;
      }
      item.assets = actualAssets;
      present.push(item);
      const copyRevision = page.headers.get("x-pwa-saved-revision");
      const needsVerification = reading?.verifiedCopies && /^\/(?:artigos|en\/articles|es\/articulos)\//.test(item.path);
      const verified = !needsVerification || Boolean(copyRevision && confirmed?.get(item.path) === copyRevision);
      if (needsVerification && copyRevision) {
        if (verified) nextVerifiedEditions.push([item.path, copyRevision]);
        else if (!confirmed) nextVerificationUnavailable = true;
      }
      if (verified) available += 1;
      const row = document.createElement("li");
      const link = document.createElement(verified ? "a" : "span");
      if (verified) {
        link.href = item.path;
        link.hreflang = item.lang;
      }
      const availability = confirmed ? labels.copyUnavailable : labels.unconfirmed;
      link.textContent = verified ? item.title : item.title + " — " + availability;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = labels.remove;
      if (library) remove.setAttribute("aria-label", labels.removeCopy + " — " + item.title);
      remove.addEventListener("click", async () => {
        if (articleControls.length && item.path === path) {
          const control = articleControls.at(-1);
          control.button.focus();
          await toggleArticle(control.feedback);
          return;
        }
        remove.disabled = true;
        status.textContent = labels.removing;
        try {
          await removePage(cache, item);
          await render();
          status.textContent = labels.removed;
        } catch { status.textContent = labels.failed; remove.disabled = false; }
      });
      row.append(link, remove);
      const controls = verified ? { link, remove } : { remove };
      if (reading) nextLibraryRows.set(item.path, controls);
      const metadata = verified && authorialCopies &&
        (authorialCopies[copyRevision] ?? Object.values(authorialCopies).find((entry) => new URL(entry.url).pathname === item.path));
      if (verified && metadata && item.lang === lang && new URL(metadata.url).pathname === item.path) {
        const state = document.createElement("p");
        const resume = document.createElement("a");
        state.hidden = resume.hidden = true;
        resume.href = item.path + reading.continueHash;
        resume.textContent = reading.continueReading;
        resume.setAttribute("aria-label", reading.continueReading + " — " + item.title);
        reading.iconAction?.(resume, "continue", reading.continueReading, item.title);
        resume.addEventListener("click", async (event) => {
          if (event.button !== 0 || event.defaultPrevented ||
              event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
          event.preventDefault();
          try {
            if ((await reading.verifiedCopies(true))?.get(item.path) === copyRevision) {
              location.assign(resume.href);
              return;
            }
          } catch { /* Refresh the list when Cache Storage is unavailable. */ }
          unavailableCopy = item.path;
          status.tabIndex = -1;
          status.textContent = labels.copyUnavailable;
          await refresh();
          if (document.activeElement === document.body) status.focus({ preventScroll: true });
        });
        row.append(state, resume);
        controls.resume = resume;
        nextReadingStates.push({ path: item.path, metadata, copyRevision, state, resume, link });
      }
      rows.appendChild(row);
    }
    if (!rows.childElementCount) {
      const empty = document.createElement("li");
      empty.textContent = labels.empty;
      rows.appendChild(empty);
    }
    if (version !== renderVersion) return;
    const active = document.activeElement;
    const focused = [...libraryRows].find(([, controls]) => Object.values(controls).includes(active));
    list.replaceChildren(rows);
    writeIndex(present);
    if (updatePersistence) updatePersistence(available > 0);
    readingStates = nextReadingStates;
    libraryRows = nextLibraryRows;
    verifiedEditions = nextVerifiedEditions;
    verificationUnavailable = nextVerificationUnavailable;
    if (confirmed) verificationRetries = 0;
    refreshReadingStates();
    if (focused) {
      const [focusedPath, previous] = focused;
      const action = Object.keys(previous).find((name) => previous[name] === active);
      const replacement = libraryRows.get(focusedPath);
      const control = replacement?.[action];
      const target = control && !control.hidden ? control : replacement?.link || replacement?.remove || list;
      if (target === list) list.tabIndex = -1;
      target.focus({ preventScroll: true });
    }
    if (reading) {
      if (unavailableCopy && readingStates.some(({ path }) => path === unavailableCopy)) unavailableCopy = undefined;
      if (status.textContent === labels.storage || status.textContent === labels.copyUnavailable) {
        status.textContent = unavailableCopy ? labels.copyUnavailable : "";
      }
      scheduleCopyVerification();
    }
    if (saveButton) saveButton.hidden = Boolean(await cache.match(path));
    if (articleControls.length) {
      currentArticle = present.find((item) => item.path === path);
      for (const { button, icon, label } of articleControls) {
        const saved = Boolean(currentArticle);
        const action = saved ? labels.removeCopy : labels.save;
        label.textContent = action;
        button.setAttribute("aria-label", action);
        button.title = action;
        button.classList.toggle("is-saved", saved);
        icon.firstElementChild.setAttribute("d", saved
          ? "M4 13v7h16v-7M8 9l3 3 5-6"
          : "M4 13v7h16v-7M12 3v11m-4-4 4 4 4-4");
        button.hidden = false;
        button.closest(".authorial-share").hidden = false;
      }
    }
    if (!library) root.hidden = !available && !eligible;
    return available > 0 ? version : null;
  };

  const savePage = async () => {
    const items = readIndex();
    if (items.length >= MAX_PAGES || items.reduce((sum, item) => sum + item.bytes, 0) >= MAX_TOTAL_BYTES) {
      return labels.limit;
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
      window.dispatchEvent(new Event("pwa-saved-pages-change"));
      await render();
      return !articleControls.length || currentArticle ? labels.saved : labels.failed;
    } catch (error) {
      const latest = readIndex();
      if (saved && !latest.some((item) => item.path === path)) {
        const cache = await caches.open(CACHE);
        await cache.delete(path);
        for (const asset of assets) {
          if (!latest.some((item) => item.assets.includes(asset))) await cache.delete(asset);
        }
      }
      return error?.message === labels.update ? labels.update : labels.failed;
    }
  };

  async function toggleArticle(feedback) {
    if (articleBusy) return;
    articleBusy = true;
    for (const control of articleControls) {
      control.button.setAttribute("aria-disabled", "true");
      if (control.feedback !== feedback) control.feedback.textContent = "";
    }
    try {
      if (currentArticle) {
        feedback.textContent = labels.removing;
        await removePage(await caches.open(CACHE), currentArticle);
        await render();
        feedback.textContent = currentArticle ? labels.failed : labels.removed;
      } else {
        feedback.textContent = labels.saving;
        feedback.textContent = await savePage();
      }
    } catch {
      feedback.textContent = labels.failed;
    } finally {
      articleBusy = false;
      for (const { button } of articleControls) button.removeAttribute("aria-disabled");
    }
  }

  for (const { button, feedback } of articleControls) {
    button.addEventListener("click", () => toggleArticle(feedback));
  }
  saveButton?.addEventListener("click", async () => {
    saveButton.disabled = true;
    status.textContent = labels.saving;
    try { status.textContent = await savePage(); }
    catch { status.textContent = labels.failed; }
    finally { saveButton.disabled = false; }
  });

  const refresh = async () => {
    const version = renderVersion + 1;
    try { await render(); }
    catch {
      if (version !== renderVersion) return;
      if (!library) root.hidden = true;
      status.textContent = labels.storage;
      if (updatePersistence) updatePersistence(false);
      for (const { button } of articleControls) button.hidden = true;
      if (reading) scheduleCopyVerification();
    }
  };

  function prepareStoragePersistence() {
    const panel = document.querySelector("[data-persistent-storage]");
    const button = panel?.querySelector("button");
    const feedback = panel?.querySelector("[data-persistent-status]");
    let storage;
    try { storage = navigator.storage; } catch { return null; }
    if (!button || !feedback || typeof storage?.persisted !== "function") return null;
    let copiesConfirmed = false;
    let outcome = "";
    let attempted = false;
    let requesting = false;
    let observation;
    let lastObservation = -Infinity;

    const present = () => {
      const message = feedback.dataset[outcome] || "";
      panel.hidden = !copiesConfirmed || !message;
      if (feedback.textContent !== message) feedback.textContent = message;
      button.hidden = !copiesConfirmed || outcome !== "default" || attempted || typeof storage.persist !== "function";
      button.setAttribute("aria-disabled", String(requesting));
    };
    const observe = (confirmed) => {
      copiesConfirmed = confirmed;
      present();
      if (!confirmed || requesting || observation || performance.now() - lastObservation < 750) return;
      observation = (async () => {
        try {
          const granted = await storage.persisted();
          if (granted === true) outcome = "granted";
          else if (granted !== false) outcome = "error";
          else if (!attempted || outcome === "granted") outcome = "default";
        } catch { outcome = "error"; }
        finally {
          lastObservation = performance.now();
          present();
        }
      })();
      void observation.finally(() => { observation = null; });
    };
    button.addEventListener("click", async () => {
      if (requesting || attempted || button.hidden) return;
      requesting = true;
      present();
      try {
        const current = await storage.persisted();
        if (current === true) {
          outcome = "granted";
          return;
        }
        if (current !== false) throw new Error("Unknown persistence state");
        if (await render() !== renderVersion) return;
        attempted = true;
        const granted = await storage.persist();
        outcome = granted === true ? "granted" : granted === false ? "denied" : "error";
      } catch {
        attempted = true;
        outcome = "error";
      } finally {
        requesting = false;
        lastObservation = performance.now();
        const moveFocus = document.activeElement === button && copiesConfirmed && (attempted || outcome !== "default");
        present();
        if (moveFocus) {
          feedback.tabIndex = -1;
          feedback.focus({ preventScroll: true });
        }
      }
    });
    return observe;
  }

  function scheduleCopyVerification() {
    clearTimeout(verifyCopiesTimer);
    if (document.hidden) return;
    if (verificationUnavailable && verificationRetries < 2) {
      verifyCopiesTimer = setTimeout(() => {
        verificationRetries += 1;
        return refresh();
      }, 5000);
    } else if (verifiedEditions.length) {
      // Cache Storage has no eviction event.
      verifyCopiesTimer = setTimeout(verifyCopies, 5000);
    }
  }

  async function verifyCopies() {
    if (document.hidden) return;
    const version = renderVersion;
    let usable;
    try {
      const copies = await reading.verifiedCopies(true);
      usable = verifiedEditions.every(([path, revision]) => copies?.get(path) === revision);
    } catch { /* Reconcile once if the cache can no longer be read. */ }
    if (version !== renderVersion || document.hidden) return;
    if (!usable || status.textContent === labels.storage) await refresh();
    else scheduleCopyVerification();
  }

  void refresh();
  if (reading) {
    reading.onProgressChange(refreshReadingStates);
    window.addEventListener("pageshow", (event) => { if (event.persisted) void refresh(); });
    window.addEventListener("storage", (event) => { if (event.key === INDEX) void refresh(); });
    window.addEventListener("focus", refresh);
    navigator.serviceWorker.addEventListener("controllerchange", refresh);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) clearTimeout(verifyCopiesTimer);
      else void refresh();
    });
  } else if (articleControls.length) {
    window.addEventListener("pageshow", (event) => {
      if (event.persisted && !articleBusy) void refresh();
    });
  }
})();
