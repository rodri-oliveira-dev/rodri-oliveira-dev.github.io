(() => {
  "use strict";
  const language = document.documentElement?.lang || "pt-BR";
  const progressPrefix = "authorial-reading-v1:";
  const minimumProgress = 5;
  const continueHash = "#continue-reading";
  const progressKey = (path, revision) => progressPrefix + language + ":" + path + ":" + revision;
  const readRawProgress = (key) => {
    try { return localStorage.getItem(key); }
    catch { return null; }
  };
  function parseReadingValue(raw) {
    try { return JSON.parse(raw); }
    catch { return null; }
  }
  function parseProgress(raw, sections) {
    const record = parseReadingValue(raw);
    if (record?.percent === 100) return record;
    return Number.isInteger(record?.percent) && record.percent >= minimumProgress && record.percent < 100 &&
      Number.isInteger(record.section) && record.section >= 0 && record.section <= sections &&
      Number.isFinite(record.offset) && record.offset >= 0 && record.offset <= 1 ? record : null;
  }
  const progressLabels = {
    "pt-BR": ["Em leitura", "Leitura concluída", "Continuar de onde parei"],
    en: ["In progress", "Finished reading", "Continue reading"],
    "es-419": ["En lectura", "Lectura terminada", "Continuar la lectura"],
  };
  const [inProgress, finished, continueReading] = progressLabels[language] || progressLabels["pt-BR"];
  const formatPercent = new Intl.NumberFormat(language, { style: "percent" });
  const progressText = (record) => (record.percent === 100 ? finished : inProgress) +
    " · " + formatPercent.format(record.percent / 100);
  const actionIcons = {
    read: "M3 5h5a4 4 0 0 1 4 4v11a4 4 0 0 0-4-4H3zm18 0h-5a4 4 0 0 0-4 4v11a4 4 0 0 1 4-4h5z",
    continue: "M5 20V4h14v16l-7-4zM9 9h6m-3-3 3 3-3 3",
    favorite: "m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z",
  };
  function iconAction(control, action, label, title = "") {
    const drawing = portfolioIcon(actionIcons[action]);
    drawing.classList.add("action-icon");
    control.classList.add("authorial-action");
    control.setAttribute("aria-label", title ? label + " — " + title : label);
    control.title = label;
    control.replaceChildren(drawing);
  }
  const favoriteMessages = {
    "pt-BR": ["Adicionado aos favoritos.", "Removido dos favoritos."],
    en: ["Added to favorites.", "Removed from favorites."],
    "es-419": ["Añadido a favoritos.", "Eliminado de favoritos."],
  };
  const readProgress = (path, metadata) =>
    parseProgress(readRawProgress(progressKey(path, metadata.revision)), metadata.sections);
  const favoritePrefix = "authorial-favorite-v1:" + language + ":";
  const favoriteEvent = "authorial-favorites-change";
  const validFavoriteId = (id) => typeof id === "string" && id.length <= 252 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id);
  const isFavorite = (id) => validFavoriteId(id) && readRawProgress(favoritePrefix + id) === "1";
  const readingMatches = (filter, favorite, record, downloaded) => {
    switch (filter) {
      case "favorites": return favorite;
      case "partial": return Boolean(record && record.percent < 100);
      case "finished": return record?.percent === 100;
      case "downloaded": return downloaded;
      case "unread": return !record;
      default: return true;
    }
  };

  function bindFavorites(region, refresh = () => {}) {
    const buttons = [...region.querySelectorAll("[data-favorite]")].filter((button) => validFavoriteId(button.dataset.favorite));
    const feedback = region.querySelector("[data-favorite-feedback]");
    if (!buttons.length && !region.querySelector("[data-clear-favorites]")) return;
    const sync = () => {
      for (const button of buttons) button.setAttribute("aria-pressed", String(isFavorite(button.dataset.favorite)));
      refresh();
    };
    const change = (update, success = "") => {
      try {
        update();
        feedback.textContent = typeof success === "function" ? success() : success;
      } catch {
        feedback.textContent = feedback.dataset.error;
      }
      window.dispatchEvent(new Event(favoriteEvent));
    };
    for (const button of buttons) {
      button.hidden = false;
      button.closest(".authorial-share")?.removeAttribute("hidden");
      button.addEventListener("click", () => {
        const key = favoritePrefix + button.dataset.favorite;
        const messages = favoriteMessages[language] || favoriteMessages["pt-BR"];
        change(() => {
          if (localStorage.getItem(key) === "1") localStorage.removeItem(key);
          else localStorage.setItem(key, "1");
        }, () => messages[isFavorite(button.dataset.favorite) ? 0 : 1]);
      });
    }
    region.querySelector("[data-clear-favorites]")?.addEventListener("click", () => change(() => {
      const keys = Array.from({ length: localStorage.length }, (_, index) => localStorage.key(index));
      for (const key of keys) if (key?.startsWith(favoritePrefix)) localStorage.removeItem(key);
    }, feedback.dataset.cleared));
    window.addEventListener(favoriteEvent, sync);
    window.addEventListener("storage", (event) => {
      if (event.key === null || event.key.startsWith(favoritePrefix)) sync();
    });
    window.addEventListener("focus", sync);
    window.addEventListener("pageshow", sync);
    sync();
  }
  const onProgressChange = (refresh) => {
    window.addEventListener("storage", (event) => {
      if (event.key === null || event.key.startsWith(progressPrefix + language + ":")) refresh(event);
    });
    window.addEventListener("pageshow", refresh);
  };
  const savedIndexKey = "pwa-saved-pages-v1";
  function verifiedCopies(preferStoredRevision = false) {
    const worker = navigator.serviceWorker?.controller;
    if (!worker || typeof MessageChannel !== "function") return Promise.resolve(null);
    return new Promise((resolve) => {
      const channel = new MessageChannel();
      const finish = (value) => {
        clearTimeout(timer);
        channel.port1.close();
        resolve(value);
      };
      const timer = setTimeout(() => finish(null), 3000);
      channel.port1.onmessage = ({ data }) => {
        const entries = preferStoredRevision ? data?.stored ?? data?.available : data?.available;
        if (data?.type !== "PWA_ARTICLE_COPIES_RESULT" || !Array.isArray(entries) ||
            entries.length > 10 || entries.some((item) =>
              !Array.isArray(item) || item.length !== 2 || typeof item[0] !== "string" ||
              !/^[a-f0-9]{64}$/.test(item[1]))) finish(null);
        else finish(new Map(entries));
      };
      try { worker.postMessage({ type: "PWA_ARTICLE_COPIES" }, [channel.port2]); }
      catch { finish(null); }
    });
  }
  function watchCopyChanges(refresh) {
    window.addEventListener("pwa-saved-pages-change", refresh);
    window.addEventListener("storage", (event) => {
      if (event.key === null || event.key === savedIndexKey) refresh();
    });
    window.addEventListener("pageshow", refresh);
    window.addEventListener("focus", refresh);
    window.addEventListener("online", refresh);
    window.addEventListener("offline", refresh);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
    navigator.serviceWorker?.addEventListener("controllerchange", refresh);
  }
  const copyLabel = (region, copies, downloaded) => downloaded ? region.dataset.copyAvailable :
    copies ? region.dataset.copyOnline : region.dataset.copyUnknown;

  function restoreStatus(params, filter) {
    const values = params.getAll("status");
    filter.value = values.length === 1 && [...filter.options].some((item) => item.value === values[0]) ? values[0] : "";
  }

  function filterUrl(status, query = "", tag = "") {
    const url = new URL(location.href);
    url.search = "";
    if (query) url.searchParams.set("q", query);
    if (tag) url.searchParams.set("tag", tag);
    if (status) url.searchParams.set("status", status);
    return url;
  }

  function initPersonalLibrary(savedList) {
    const region = document.querySelector("[data-personal-library]");
    if (!region) return;
    const list = region.querySelector("[data-personal-items]");
    const filter = region.querySelector("#reading-status");
    const empty = region.querySelector("[data-personal-empty]");
    const counters = Object.fromEntries([...region.querySelectorAll("[data-library-count]")]
      .map((counter) => [counter.dataset.libraryCount, counter]));
    const numbers = new Intl.NumberFormat(language);
    let copies = null;
    let iteration = 0;
    const items = [];
    const metadata = parseReadingValue(savedList.dataset.authorialCopies) || {};
    for (const [copyRevision, edition] of Object.entries(metadata)) {
      if (!validFavoriteId(edition.id) || typeof edition.title !== "string") continue;
      const path = new URL(edition.url).pathname;
      const row = document.createElement("li");
      const heading = document.createElement("h3");
      const link = document.createElement("a");
      const state = document.createElement("p");
      const progress = document.createElement("progress");
      const availability = document.createElement("p");
      const actions = document.createElement("div");
      const open = document.createElement("a");
      const resume = document.createElement("a");
      const button = document.createElement("button");
      row.hidden = true;
      link.href = path;
      link.textContent = edition.title;
      heading.append(link);
      progress.max = 100;
      progress.setAttribute("aria-hidden", "true"); // The adjacent text exposes the same value.
      availability.className = "authorial-library-availability";
      actions.className = "authorial-card-actions";
      open.href = path;
      resume.href = path + continueHash;
      button.type = "button";
      button.dataset.favorite = edition.id;
      const readLabel = region.dataset.readLabel;
      iconAction(open, "read", readLabel || edition.title, readLabel ? edition.title : "");
      iconAction(resume, "continue", continueReading, edition.title);
      iconAction(button, "favorite", region.dataset.favoriteLabel, edition.title);
      actions.append(open, resume, button);
      row.append(heading, state, progress, availability, actions);
      list.append(row);
      items.push({ row, path, edition, copyRevision, state, progress, availability, resume, link });
    }
    const render = () => {
      let visible = 0;
      const totals = { favorites: 0, partial: 0, downloaded: 0 };
      for (const { row, path, edition, copyRevision, state, progress, availability, resume, link } of items) {
        const focused = row.contains(document.activeElement);
        const favorite = isFavorite(edition.id);
        const record = readProgress(path, edition);
        const downloaded = copies?.get(path) === copyRevision;
        if (favorite) totals.favorites += 1;
        if (record && record.percent < 100) totals.partial += 1;
        if (downloaded) totals.downloaded += 1;
        row.hidden = !(favorite || record || downloaded) || !readingMatches(filter.value, favorite, record, downloaded);
        if (row.hidden && focused) filter.focus();
        if (row.hidden) continue;
        state.textContent = record ? progressText(record) : region.dataset.unreadLabel;
        progress.value = record?.percent || 0;
        resume.hidden = !record || record.percent === 100;
        if (resume.hidden && document.activeElement === resume) link.focus();
        availability.textContent = copyLabel(region, copies, downloaded);
        availability.classList.toggle("is-available", downloaded);
        visible += 1;
      }
      for (const [status, counter] of Object.entries(counters)) {
        const unverified = status === "downloaded" && !copies;
        const value = unverified ? region.dataset.copyUnknown : numbers.format(totals[status]);
        if (counter.textContent !== value) counter.textContent = value;
        counter.toggleAttribute("data-unverified", unverified);
      }
      const message = visible ? "" : filter.value === "downloaded" && !copies ? region.dataset.copyUnknown : region.dataset.empty;
      if (empty.textContent !== message) empty.textContent = message;
    };
    const refreshCopies = async () => {
      const token = ++iteration;
      const verified = await verifiedCopies();
      if (token !== iteration) return;
      copies = verified;
      render();
    };
    filter.closest("[data-reading-filter]").hidden = false;
    region.hidden = false;
    function readFilter() {
      const params = new URL(location.href).searchParams;
      restoreStatus(params, filter);
      if (params.has("status")) {
        const url = filterUrl(filter.value);
        if (url.href !== location.href) history.replaceState(history.state, "", url);
      }
      render();
    }
    filter.addEventListener("change", () => {
      const url = filterUrl(filter.value);
      if (url.href !== location.href) history.pushState(history.state, "", url);
      render();
    });
    window.addEventListener("popstate", readFilter);
    readFilter();
    bindFavorites(region, render);
    onProgressChange(render);
    watchCopyChanges(refreshCopies);
    void refreshCopies();
  }

  const readingIndex = document.querySelector("[data-search-revision]");
  const savedList = document.querySelector("[data-authorial-copies]");
  if (savedList) {
    // Offline reading verifies the cached copy before presenting these controls.
    window.authorialReading = {
      read: readProgress,
      progressText, continueReading, continueHash, onProgressChange, verifiedCopies, iconAction,
    };
    initPersonalLibrary(savedList);
    return;
  }

  const thumbnails = [...document.querySelectorAll(".authorial-thumbnail")];
  function loadThumbnails() {
    if (navigator.onLine === false) return;
    for (const thumbnail of thumbnails) {
      if (thumbnail.firstElementChild) continue;
      const image = new Image();
      image.alt = "";
      image.decoding = "async";
      image.loading = thumbnail.hasAttribute("data-lazy") ? "lazy" : "eager";
      image.addEventListener("error", () => image.remove(), { once: true });
      image.src = thumbnail.dataset.cover;
      thumbnail.append(image);
    }
  }
  if (thumbnails.length) {
    loadThumbnails();
    window.addEventListener("online", loadThumbnails);
  }

  const search = document.querySelector("#article-search");
  const topic = document.querySelector("#article-tag");
  const readingStatus = document.querySelector("#reading-status");
  const controls = document.querySelector(".authorial-controls");
  const empty = document.querySelector(".authorial-no-results");
  const cards = [...document.querySelectorAll(".authorial-list .authorial-card")];
  const results = document.querySelector(".authorial-result-tools");
  const navigationKey = "authorial-navigation";
  const plainClick = (event) => event.button === 0 && !event.defaultPrevented &&
    !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey;
  const foldSearch = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const searchAliases = [
    [/(^|[^a-z0-9#+.])(?:c#|c\s+sharp)(?=$|[^a-z0-9#+])/g, "csharp"],
    [/(^|[^a-z0-9.])\.net\b/g, "dotnet"],
    [/()\b(?:complex\s+types|tipos\s+complexos|tipos\s+complejos)\b/g, "complex-types"],
  ];
  function searchText(value, offsets) {
    let folded = foldSearch(value);
    if (offsets) {
      // Associate normalized UTF-16 offsets with whole characters in the original text.
      for (const { 0: unit, index } of value.matchAll(/[^\u0300-\u036f][\u0300-\u036f]*|[\u0300-\u036f]+/gu)) {
        for (let i = 0; i < foldSearch(unit).length; i++) offsets.push([index, index + unit.length]);
      }
    }
    for (const [pattern, alias] of searchAliases) {
      let shift = 0;
      folded = folded.replace(pattern, (match, prefix, position) => {
        if (offsets) {
          const start = position + prefix.length + shift;
          const length = match.length - prefix.length;
          const range = [offsets[start][0], offsets[start + length - 1][1]];
          offsets.splice(start, length, ...Array(alias.length).fill(range));
          shift += alias.length - length;
        }
        return prefix + alias;
      });
    }
    return folded;
  }

  function searchRanges(value, terms) {
    if (!terms.length) return [];
    const offsets = [];
    const folded = searchText(value, offsets);
    const matches = [];
    for (const term of terms) {
      for (let start = folded.indexOf(term); start !== -1; start = folded.indexOf(term, start + 1)) {
        matches.push([offsets[start][0], offsets[start + term.length - 1][1]]);
      }
    }
    matches.sort(([a], [b]) => a - b);
    const ranges = [];
    for (const [start, end] of matches) {
      const previous = ranges.at(-1);
      if (previous && previous[1] > start) previous[1] = Math.max(previous[1], end);
      else ranges.push([start, end]);
    }
    return ranges;
  }

  const highlights = new WeakMap();
  function showHighlights(node, value, terms) {
    const query = terms.join(" ");
    const previous = highlights.get(node);
    if (previous?.query === query && previous.value === value) return;
    highlights.set(node, { query, value });
    const ranges = searchRanges(value, terms);
    if (!ranges.length) {
      if (node.childElementCount || node.textContent !== value) node.textContent = value;
      return;
    }
    const content = document.createDocumentFragment();
    let cursor = 0;
    for (const [start, end] of ranges) {
      content.append(value.slice(cursor, start));
      const mark = document.createElement("mark");
      mark.textContent = value.slice(start, end);
      content.append(mark);
      cursor = end;
    }
    content.append(value.slice(cursor));
    node.replaceChildren(content);
  }
  const cleanQuery = (value) => value && value.length <= 160 && !/[\u0000-\u001f\u007f\ufffd]/.test(value)
    ? value.trim().replace(/\s+/g, " ") : "";
  let copyCheck = 0;
  let confirmedCopies = null;
  let renderIndex;
  async function refreshCatalogCopies() {
    const check = ++copyCheck;
    const copies = await verifiedCopies();
    if (check !== copyCheck) return;
    confirmedCopies = copies;
    for (const card of cards) {
      const link = card.querySelector('[data-article-open="title"]');
      const state = card.querySelector("[data-copy-state]");
      if (!link || !state) continue;
      const confirmed = copies?.get(link.pathname) === card.dataset.copyRevision;
      state.textContent = confirmed || !navigator.onLine ? copyLabel(readingIndex, copies, confirmed) : "";
      state.hidden = !state.textContent;
    }
    renderIndex?.();
  }
  if (readingIndex && cards.some((card) => card.dataset.copyRevision)) {
    void refreshCatalogCopies();
    watchCopyChanges(refreshCatalogCopies);
  }
  const searchImports = {
    "pt-BR": (retry) => retry ? import("./authorial-search-pt-br.mjs#retry") : import("./authorial-search-pt-br.mjs"),
    en: (retry) => retry ? import("./authorial-search-en.mjs#retry") : import("./authorial-search-en.mjs"),
    "es-419": (retry) => retry ? import("./authorial-search-es-419.mjs#retry") : import("./authorial-search-es-419.mjs"),
  };

  function searchPassages(data, entry) {
    const record = data.records?.[entry.path];
    if (record?.[0] !== entry.card.dataset.readingRevision || !Array.isArray(record?.[1])) return null;
    const passages = [];
    for (const part of record[1]) {
      if (!Array.isArray(part) || part.length !== 3 || part.some((value) => typeof value !== "string") ||
          (part[0] && !/^section-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(part[0]))) return null;
      const [fragment, heading, body] = part;
      passages.push({ fragment, heading, body, name: searchText(heading), content: searchText(body) });
    }
    return passages;
  }

  function relevance(entry, terms) {
    if (!terms.length) return { score: 1 };
    const includes = (text) => terms.every((term) => text.includes(term));
    const matchCount = (text) => terms.filter((term) => text.includes(term)).length;
    let score = includes(entry.priority) ? 4 : includes(entry.text) ? 2 : 0;
    let match;
    let best = 0;
    const found = new Set(terms.filter((term) => entry.text.includes(term)));
    for (const passage of entry.passages || []) {
      const headingMatches = matchCount(passage.name);
      const bodyMatches = matchCount(passage.content);
      if (!headingMatches && !bodyMatches) continue;
      if (headingMatches === terms.length) score = Math.max(score, 3);
      for (const term of terms) {
        if (passage.name.includes(term) || passage.content.includes(term)) found.add(term);
      }
      const quality = headingMatches * 2 + bodyMatches;
      if (quality > best) {
        best = quality;
        match = passage;
      }
    }
    return { score: score || Number(found.size === terms.length), match };
  }

  function showPassage(entry, passage, terms) {
    const box = entry.card.querySelector("[data-search-match]");
    if (!box) return;
    box.hidden = !passage;
    if (!passage) {
      if (box.firstElementChild.textContent) showHighlights(box.firstElementChild, "", []);
      return;
    }
    const link = box.querySelector("a");
    const headingMatch = terms.some((term) => passage.name.includes(term));
    const sample = headingMatch ? passage.heading : passage.body;
    const index = searchRanges(sample, terms)[0]?.[0] ?? 0;
    const start = Math.max(0, index - 58);
    const excerpt = (start ? "…" : "") + sample.slice(start, start + 178) + (sample.length > start + 178 ? "…" : "");
    showHighlights(box.querySelector("span"), excerpt, terms);
    link.hidden = !passage.fragment;
    if (passage.fragment) link.href = entry.path + "#" + passage.fragment;
  }

  if (cards.some((card) => card.dataset.readingRevision)) {
    const refreshReadingStates = () => {
      for (const card of cards) {
        const state = card.querySelector("[data-reading-state]");
        const resume = card.querySelector('[data-article-open="continue"]');
        if (!state || !resume) continue;
        const record = readProgress(resume.pathname, {
          revision: card.dataset.readingRevision, sections: Number(card.dataset.readingSections),
        });
        if (!resume.hidden && (!record || record.percent === 100) && document.activeElement === resume) {
          card.querySelector('[data-article-open="title"]').focus({ preventScroll: true });
        }
        state.textContent = record ? progressText(record) : "";
        state.hidden = !record;
        resume.hidden = !record || record.percent === 100;
      }
      renderIndex?.();
    };
    refreshReadingStates();
    onProgressChange(refreshReadingStates);
  }

  if (search && topic && controls && empty && cards.length) {
    for (const card of cards) {
      const title = card.querySelector('[data-article-open="title"]')?.textContent;
      for (const [action, selector] of [
        ["read", '[data-article-open="read"]'],
        ["continue", '[data-article-open="continue"]'],
        ["favorite", "[data-favorite]"],
      ]) {
        const control = card.querySelector(selector);
        if (control) iconAction(control, action, control.textContent, title);
      }
    }
    const entries = cards.map((card) => ({
      card,
      path: card.querySelector('[data-article-open="title"]')?.pathname,
      text: searchText(card.dataset.search ?? card.textContent),
      priority: searchText(card.dataset.searchPriority ?? ""),
      favoriteId: card.querySelector("[data-favorite]")?.dataset.favorite,
      reading: { revision: card.dataset.readingRevision, sections: Number(card.dataset.readingSections) },
      tags: card.dataset.tags.split(" "),
      highlights: [...card.querySelectorAll('[data-article-open="title"], .authorial-summary, .authorial-tag')]
        .map((node) => [node, node.textContent]),
    }));
    const filter = () => {
      const terms = [...new Set(searchText(cleanQuery(search.value)).split(" ").filter(Boolean))];
      const tag = topic.value;
      const status = readingStatus?.value;
      const ranked = entries.map((entry) => ({
        entry, ...((!tag || entry.tags.includes(tag)) && (!status ||
          readingMatches(status, isFavorite(entry.favoriteId), readProgress(entry.path, entry.reading),
            confirmedCopies?.get(entry.path) === entry.card.dataset.copyRevision))
          ? relevance(entry, terms) : { score: 0 }),
      }));
      ranked.sort((a, b) => b.score - a.score);
      const count = ranked.filter(({ score }) => score > 0).length;
      const limit = terms.length ? 50 : ranked.length;
      let next = cards[0].parentElement.firstElementChild;
      const active = document.activeElement;
      for (const [index, { entry, score, match }] of ranked.entries()) {
        const { card } = entry;
        card.hidden = score === 0 || index >= limit;
        for (const [node, value] of entry.highlights) showHighlights(node, value, card.hidden ? [] : terms);
        showPassage(entry, card.hidden ? null : match, terms);
        if (card !== next) card.parentElement.insertBefore(card, next);
        next = card.nextElementSibling;
      }
      if (active?.closest(".authorial-card")) {
        if (active.closest("[hidden]")) {
          const target = active.closest(".authorial-card").hidden ? readingStatus || search :
            active.closest(".authorial-card").querySelector('[data-article-open="title"]');
          target?.focus();
        } else if (active !== document.activeElement) active.focus({ preventScroll: true });
      }
      empty.hidden = count !== 0;
      return { count, limit };
    };
    controls.hidden = false;
    if (readingStatus) readingStatus.closest("[data-reading-filter]").hidden = false;
    if (results) {
      enhanceIndex(filter, entries);
    } else {
      // An older index can still load the shared script during a site update.
      search.addEventListener("input", filter);
      topic.addEventListener("change", filter);
    }
  }
  const favoriteRegion = document.querySelector(".authorial-index, .authorial-reading");
  if (favoriteRegion) bindFavorites(favoriteRegion, () => renderIndex?.());

  function enhanceIndex(filter, entries) {
    const count = results.querySelector('[role="status"]');
    const clear = results.querySelector("[data-clear-filters]");
    const topics = [...document.querySelectorAll(".authorial-list [data-topic]")];
    const articleLinks = [...document.querySelectorAll("[data-article-open]")];
    const knownTags = new Set([...topic.options].map((option) => option.value));
    const numbers = new Intl.NumberFormat(document.documentElement.lang);
    const notice = results.querySelector("[data-search-notice]");
    const revision = document.querySelector("[data-search-revision]")?.dataset.searchRevision;
    let typingTag = null;
    let updateTimer;
    let searchTimer;
    let importPending;
    let indexState = revision ? "idle" : "unavailable";
    let retriedIndex = false;

    function loadSearchIndex() {
      const retry = indexState === "retry";
      if (!cleanQuery(search.value) || importPending || (!retry && indexState !== "idle")) return;
      // The fragment gives reconnection a fresh module record at the same HTTP URL.
      retriedIndex ||= retry;
      importPending = Promise.resolve().then(() => searchImports[language]?.(retry)).then((data) => {
        if (data?.version !== 1 || data.language !== language || data.revision !== revision ||
            Object.keys(data.records ?? {}).length !== entries.length) throw new Error("Search index revision mismatch");
        const passages = entries.map((entry) => searchPassages(data, entry));
        if (passages.some((item) => item === null)) throw new Error("Invalid search record");
        entries.forEach((entry, index) => { entry.passages = passages[index]; });
        indexState = "ready";
      }).catch(() => { indexState = "unavailable"; }).finally(() => {
        importPending = null;
        render();
      });
    }

    function render() {
      const { count: total, limit } = filter();
      readingIndex?.classList.toggle("has-query", Boolean(cleanQuery(search.value)));
      const label = (total === 1 ? count.dataset.one : count.dataset.many)
        .replace("{count}", numbers.format(total));
      if (count.textContent !== label) count.textContent = label;
      const query = cleanQuery(search.value);
      if (notice) {
        const messages = [];
        if (query && (indexState === "unavailable" || indexState === "retry")) messages.push(notice.dataset.unavailable);
        if (total > limit) messages.push(notice.dataset.limited.replace("{count}", numbers.format(limit)));
        const message = messages.join(" ");
        if (notice.textContent !== message) notice.textContent = message;
        notice.hidden = !message;
      }
      clear.hidden = !query && !topic.value && !readingStatus?.value;
      for (const link of topics) {
        const tag = link.dataset.topic;
        link.href = filterUrl(readingStatus?.value, query, tag);
        if (tag === topic.value) link.setAttribute("aria-current", "true");
        else link.removeAttribute("aria-current");
      }
    }

    function writeFilters(method, tag = topic.value) {
      clearTimeout(updateTimer);
      const url = filterUrl(readingStatus?.value, cleanQuery(search.value), tag);
      if (url.href === location.href) return false;
      history[method](method === "replaceState" ? history.state : null, "", url);
      return true;
    }

    function readFilters() {
      clearTimeout(updateTimer);
      clearTimeout(searchTimer);
      typingTag = null;
      const params = new URL(location.href).searchParams;
      const query = params.getAll("q");
      const tags = params.getAll("tag");
      search.value = query.length === 1 ? cleanQuery(query[0]) : "";
      topic.value = tags.length === 1 && knownTags.has(tags[0]) ? tags[0] : "";
      if (readingStatus) restoreStatus(params, readingStatus);
      if (params.has("q") || params.has("tag") || params.has("status")) writeFilters("replaceState");
      render();
      loadSearchIndex();
    }

    function finishTyping() {
      if (typingTag !== null) writeFilters("replaceState", typingTag);
      typingTag = null;
    }

    function updateTopic(tag) {
      finishTyping();
      topic.value = tag;
      writeFilters("pushState");
      render();
      loadSearchIndex();
    }

    results.hidden = false;
    renderIndex = render;
    readFilters();
    search.addEventListener("input", (event) => {
      const query = cleanQuery(search.value);
      const complete = query ? globalThis.beginPortfolioMetric?.("article_search", event) : undefined;
      if (typingTag === null) {
        if (writeFilters("pushState")) typingTag = topic.value;
      } else {
        clearTimeout(updateTimer);
        updateTimer = setTimeout(() => writeFilters("replaceState", typingTag), 180);
      }
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        render();
        loadSearchIndex();
        if (query === cleanQuery(search.value)) complete?.();
      }, 180);
    });
    search.addEventListener("blur", finishTyping);
    topic.addEventListener("change", () => updateTopic(topic.value));
    readingStatus?.addEventListener("change", () => {
      finishTyping();
      updateTopic(topic.value);
    });
    clear.addEventListener("click", () => {
      finishTyping();
      search.value = "";
      if (readingStatus) readingStatus.value = "";
      updateTopic("");
      search.focus();
    });
    for (const link of topics) {
      link.addEventListener("click", (event) => {
        if (!plainClick(event)) return;
        event.preventDefault();
        updateTopic(link.dataset.topic);
        if (link.closest(".authorial-card").hidden) topic.focus();
      });
    }

    for (const link of articleLinks) {
      link.addEventListener("click", (event) => {
        if (!plainClick(event)) return;
        finishTyping();
        const article = link.pathname;
        history.replaceState({ ...history.state, authorialPosition: {
          article, action: link.dataset.articleOpen, scrollY: window.scrollY,
        } }, "");
        try {
          const index = location.origin + location.pathname + location.search;
          sessionStorage.setItem(navigationKey, JSON.stringify({ article, index }));
        } catch { /* Browser history and plain links still work. */ }
      });
    }
    window.addEventListener("popstate", readFilters);
    window.addEventListener("online", () => {
      const retry = () => {
        if (revision && indexState === "unavailable" && !retriedIndex) indexState = "retry";
        loadSearchIndex();
      };
      if (importPending) void importPending.then(retry);
      else retry();
    });
    window.addEventListener("pagehide", finishTyping);
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted && performance.getEntriesByType("navigation")[0]?.type !== "back_forward") return;
      readFilters();
      const position = history.state?.authorialPosition;
      if (!position) return;
      const restore = () => {
        const visibleLinks = articleLinks.filter((item) => item.pathname === position.article && !item.closest("[hidden]"));
        const link = visibleLinks.find((item) => item.dataset.articleOpen === position.action) ||
          visibleLinks.find((item) => item.dataset.articleOpen === "title");
        if (!link) return;
        requestAnimationFrame(() => {
          if (document.activeElement !== document.body && document.activeElement !== link) return;
          link.focus({ preventScroll: true });
          window.scrollTo({ top: position.scrollY, behavior: "instant" });
        });
      };
      if (importPending) void importPending.then(restore);
      else restore();
    });
  }

  const backLinks = [...document.querySelectorAll("[data-authorial-back]")];
  if (backLinks.length) {
    let pending;
    try {
      pending = JSON.parse(sessionStorage.getItem(navigationKey));
      sessionStorage.removeItem(navigationKey);
    } catch { /* Direct and storage-blocked visits keep the static links. */ }
    if (document.referrer && pending?.article === location.pathname && pending.index?.startsWith?.(location.origin + "/") &&
        (pending.referrer ?? pending.index) === document.referrer &&
        performance.getEntriesByType("navigation")[0]?.type === "navigate") {
      const index = new URL(pending.index);
      if (index.origin === location.origin && index.pathname === backLinks[0].pathname) {
        history.replaceState({ authorialFrom: index.href, authorialReturnByHistory: !pending.referrer }, "");
      }
    }
    const from = history.state?.authorialFrom;
    if (from) {
      let returning = false;
      const returnByHistory = history.state.authorialReturnByHistory !== false;
      let sectionSteps = history.state?.authorialSectionSteps ?? 0;
      window.addEventListener("hashchange", () => {
        if (history.state?.authorialFrom === from) {
          sectionSteps = history.state.authorialSectionSteps ?? 0;
          return;
        }
        sectionSteps += 1;
        history.replaceState({ authorialFrom: from, authorialReturnByHistory: returnByHistory,
          authorialSectionSteps: sectionSteps }, "");
      });
      window.addEventListener("pageshow", () => { returning = false; });
      for (const link of document.querySelectorAll("[data-authorial-next]")) {
        link.addEventListener("click", (event) => {
          if (!plainClick(event)) return;
          try {
            sessionStorage.setItem(navigationKey, JSON.stringify({
              article: link.pathname, index: from, referrer: location.origin + location.pathname + location.search,
            }));
          } catch { /* The next article retains its static index link. */ }
        });
      }
      for (const link of backLinks) {
        link.href = from;
        link.addEventListener("click", (event) => {
          if (!returnByHistory || !plainClick(event) || history.state?.authorialFrom !== from) return;
          event.preventDefault();
          if (!returning) {
            if (sectionSteps) history.go(-1 - sectionSteps);
            else history.back();
          }
          returning = true;
        });
      }
    }
  }

  for (const button of document.querySelectorAll("[data-copy-code]")) {
    const block = button.closest(".authorial-code");
    const status = block.querySelector("[role='status']");
    const code = block.querySelector("pre > code");
    button.hidden = false;
    button.addEventListener("click", async () => {
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(code.textContent);
        status.textContent = status.dataset.copied;
      } catch {
        code.parentElement.focus({ preventScroll: true });
        const selection = window.getSelection();
        const range = document.createRange();
        range.selectNodeContents(code);
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = status.dataset.copyHelp;
      }
    });
  }

  const actionGroups = [...document.querySelectorAll(".authorial-actions-start, .authorial-actions-end")];
  // Previously saved articles use a single field in the original footer.
  for (const actions of actionGroups.length ? actionGroups : [document]) {
    const share = actions.querySelector("[data-share]");
    const copy = actions.querySelector("[data-copy]");
    const url = actions.querySelector("[data-share-url]") || actions.querySelector("#share-url");
    const status = actions.querySelector("[data-share-status]");
    if (!copy || !url || !status) continue;
    const data = { title: document.title, url: url.value };
    const offerManualCopy = () => {
      url.hidden = false;
      url.focus();
      url.select();
      status.textContent = status.dataset.copyHelp;
    };
    url.hidden = true;
    copy.hidden = false;
    if (actions !== document) actions.hidden = false;
    if (share && typeof navigator.share === "function" && (!navigator.canShare || navigator.canShare(data))) {
      share.hidden = false;
      share.addEventListener("click", async (event) => {
        const requested = globalThis.beginPortfolioMetric?.("native_share", event);
        status.textContent = "";
        try {
          const sharing = navigator.share(data);
          // Promise resolution on some platforms only confirms opening the system UI.
          requested?.();
          await sharing;
        }
        catch { /* Copy remains available after the share sheet closes. */ }
      });
    }
    copy.addEventListener("click", async (event) => {
      const complete = globalThis.beginPortfolioMetric?.("copy_article_link", event);
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(data.url);
        url.hidden = true;
        status.textContent = status.dataset.copied;
        complete?.();
      } catch { offerManualCopy(); }
    });
  }

  const reading = document.querySelector(".authorial-reading");
  reading?.querySelector(".authorial-notifications")?.remove();
  const narrationBody = reading?.querySelector(".authorial-body");
  const narrationLayout = reading?.querySelector(".authorial-text-layout");
  if (narrationBody && narrationLayout) initNarration(narrationLayout, narrationBody);

  function* narrationSegments(body) {
    const editorial = "h2,h3,h4,h5,h6,p,li,figcaption,caption";
    const excluded = "pre,.authorial-code,nav,button,script,style,dialog,th,td,[hidden],[aria-hidden='true'],[data-figure-label]";
    const walker = document.createTreeWalker(body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (node.nodeType === Node.TEXT_NODE || node.tagName === "BR") return NodeFilter.FILTER_ACCEPT;
        return node.matches(excluded) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP;
      },
    });
    const limit = 220;
    function* split(block) {
      let text = block.replace(/\s+/gu, " ").trim();
      while (text.length > limit) {
        const window = text.slice(0, limit + 1);
        const sentence = [...window.matchAll(/[.!?…]+[”’"')\]]*(?= )/gu)].at(-1);
        const wordEnd = window.lastIndexOf(" ");
        const hardEnd = /[\uD800-\uDBFF]/u.test(text[limit - 1]) ? limit - 1 : limit;
        const end = sentence ? sentence.index + sentence[0].length : (wordEnd > 0 ? wordEnd : hardEnd);
        yield text.slice(0, end);
        text = text.slice(end).trimStart();
      }
      if (text) yield text;
    }

    let block;
    let text = "";
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement.closest(editorial);
      const part = node.nodeType === Node.TEXT_NODE ? node.data : " ";
      if (!parent || !body.contains(parent) || (!part.trim() && !block)) continue;
      if (parent !== block) {
        yield* split(text);
        block = parent;
        text = "";
      }
      text += part;
    }
    yield* split(text);
  }

  function initNarration(layout, body) {
    const labels = {
      "pt-BR": {
        title: "Narração local", play: "Ouvir artigo", pause: "Pausar", resume: "Retomar", stop: "Parar",
        rate: "Velocidade", unsupported: "Este navegador não oferece narração.",
        unavailable: "Nenhuma voz local está disponível para este idioma.", ready: "Voz local disponível.",
        playing: "Narrando o artigo.",
        paused: "Narração pausada.", stopped: "Narração interrompida.", finished: "Narração concluída.",
        error: "Não foi possível narrar o artigo com a voz local. Tente novamente.",
      },
      en: {
        title: "Local narration", play: "Listen to article", pause: "Pause", resume: "Resume", stop: "Stop",
        rate: "Speed", unsupported: "This browser does not offer narration.",
        unavailable: "No local voice is available for this language.", ready: "Local voice available.",
        playing: "Reading the article aloud.",
        paused: "Narration paused.", stopped: "Narration stopped.", finished: "Narration complete.",
        error: "The local voice could not read the article. Try again.",
      },
      "es-419": {
        title: "Narración local", play: "Escuchar artículo", pause: "Pausar", resume: "Reanudar", stop: "Detener",
        rate: "Velocidad", unsupported: "Este navegador no ofrece narración.",
        unavailable: "No hay una voz local disponible para este idioma.", ready: "Hay una voz local disponible.",
        playing: "Narrando el artículo.",
        paused: "Narración en pausa.", stopped: "Narración detenida.", finished: "Narración terminada.",
        error: "No se pudo narrar el artículo con la voz local. Inténtalo de nuevo.",
      },
    }[language];
    if (!labels) return;

    const details = document.createElement("details");
    details.className = "authorial-narration";
    const summary = document.createElement("summary");
    summary.textContent = labels.title;
    const panel = document.createElement("div");
    panel.className = "authorial-share narration-controls";
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    details.append(summary, panel, status);
    layout.before(details);
    layout.dataset.narrationReady = "";

    const synth = window.speechSynthesis;
    const Utterance = window.SpeechSynthesisUtterance;
    if (typeof Utterance !== "function" ||
        !["getVoices", "speak", "cancel"].every((method) => typeof synth?.[method] === "function")) {
      panel.hidden = true;
      status.textContent = labels.unsupported;
      return;
    }

    const toggle = document.createElement("button");
    const stop = document.createElement("button");
    const rateControl = document.createElement("div");
    const rateLabel = document.createElement("label");
    const rate = document.createElement("select");
    toggle.type = stop.type = "button";
    toggle.textContent = labels.play;
    stop.textContent = labels.stop;
    rateControl.className = "narration-rate";
    rate.id = "article-narration-speed";
    rateLabel.htmlFor = rate.id;
    rateLabel.textContent = labels.rate;
    rateControl.append(rateLabel, rate);
    for (const speed of [0.75, 1, 1.25, 1.5]) {
      const option = document.createElement("option");
      option.value = String(speed);
      option.textContent = `${speed.toLocaleString(language)}×`;
      rate.append(option);
    }
    rate.value = "1";
    panel.append(toggle, stop, rateControl);

    const locale = language.toLowerCase();
    const baseLanguage = (tag) => tag.split("-")[0];
    let voice;
    let state = "idle";
    let segments;
    let segment;
    let current;
    let timeout;

    function render() {
      const active = state === "playing" || state === "paused";
      const action = state === "playing" ? labels.pause : (state === "paused" ? labels.resume : labels.play);
      if (toggle.textContent !== action) toggle.textContent = action;
      toggle.setAttribute("aria-disabled", String(!voice && state !== "playing"));
      stop.setAttribute("aria-disabled", String(!active));
      const message = labels[state] || (voice ? labels.ready : labels.unavailable);
      if (status.textContent !== message) status.textContent = message;
    }

    function clearUtterance() {
      clearTimeout(timeout);
      const utterance = current;
      current = undefined;
      if (utterance) utterance.onend = utterance.onerror = null;
      return utterance;
    }

    function reset(next) {
      const utterance = clearUtterance();
      state = next;
      if (next !== "paused") segments = segment = undefined;
      if (utterance) {
        // Detach callbacks before cancel, which may dispatch an error synchronously.
        try { synth.cancel(); }
        catch { state = "error"; }
      }
      render();
    }

    function refreshVoice() {
      let compatible;
      try {
        compatible = synth.getVoices().filter((item) => item.localService === true &&
          baseLanguage(item.lang.toLowerCase()) === baseLanguage(locale));
      } catch { compatible = []; }
      const active = state === "playing" || state === "paused";
      if (active) {
        const previous = voice;
        voice = compatible.find((item) => item.voiceURI === previous.voiceURI && item.lang === previous.lang);
        if (!voice) reset("error");
      }
      if (!active || !voice) {
        voice = compatible.find((item) => item.lang.toLowerCase() === locale) ||
          compatible.find((item) => item.default) || compatible[0];
      }
      // Keep the controls mounted if a voice disappears while they have focus.
      if (voice) panel.hidden = false;
      render();
    }

    function speak() {
      refreshVoice();
      if (state !== "playing") return;
      try {
        const utterance = new Utterance(segment);
        utterance.voice = voice;
        utterance.lang = voice.lang;
        utterance.rate = Number(rate.value);
        current = utterance;
        const fail = () => { if (current === utterance) reset("error"); };
        utterance.onerror = fail;
        utterance.onend = () => {
          if (current !== utterance) return;
          clearUtterance();
          segment = segments.next().value;
          if (segment) speak();
          else reset("finished");
        };
        // Recover even when the engine accepts the request but never emits an event.
        timeout = setTimeout(fail, 90_000);
        synth.speak(utterance);
      } catch { reset("error"); }
    }

    panel.hidden = true;
    toggle.addEventListener("click", () => {
      if (state === "playing") { reset("paused"); return; }
      const resume = state === "paused";
      refreshVoice();
      if (!voice || (resume && state !== "paused")) return;
      if (!resume) {
        segments = narrationSegments(body);
        segment = segments.next().value;
      }
      if (!segment) { reset("error"); return; }
      state = "playing";
      speak();
    });
    stop.addEventListener("click", () => {
      if (state === "playing" || state === "paused") reset("stopped");
    });
    details.addEventListener("toggle", () => {
      if (details.open) refreshVoice();
      else if (state === "playing") reset("paused");
    });
    const onVoicesChanged = () => { if (details.open) refreshVoice(); };
    synth.addEventListener?.("voiceschanged", onVoicesChanged);
    window.addEventListener("pagehide", () => {
      synth.removeEventListener?.("voiceschanged", onVoicesChanged);
      reset("idle");
    });
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted) return;
      synth.addEventListener?.("voiceschanged", onVoicesChanged);
      onVoicesChanged();
    });
  }

  const contents = reading?.querySelector(".authorial-toc");
  if (contents) {
    const wide = window.matchMedia("(min-width: 98rem) and (pointer: fine) and (display-mode: browser)");
    let compactOpen = contents.open;
    let wasWide = false;
    const adapt = () => {
      const isWide = wide.matches && !document.documentElement.classList.contains("pwa-standalone");
      if (isWide === wasWide) return;
      if (isWide) compactOpen = contents.open;
      // Keep a focused link visible when resizing out of the wide layout.
      contents.open = isWide || compactOpen || contents.contains(document.activeElement);
      wasWide = isWide;
    };
    wide.addEventListener("change", adapt);
    adapt();
  }
  const progress = reading?.querySelector(".authorial-progress");
  const header = document.querySelector(".site-header");
  if (progress && header) {
    const body = reading.querySelector(".authorial-body");
    const installedNav = document.querySelector(".installed-nav");
    const sections = [...body.querySelectorAll("h2[id]")];
    const links = [...reading.querySelectorAll("[data-authorial-toc] a")];
    const initialSection = sections.find((heading) => "#" + heading.id === location.hash);
    if (initialSection && performance.getEntriesByType("navigation")[0]?.type === "navigate") {
      // Native fragment scrolling can run before the enhanced header settles.
      // Align a fresh deep link once, leaving history restoration and user input alone.
      const alignment = new AbortController();
      for (const type of ["pointerdown", "keydown", "wheel", "touchstart"]) {
        window.addEventListener(type, () => alignment.abort(), { passive: true, signal: alignment.signal });
      }
      window.addEventListener("pageshow", () => {
        requestAnimationFrame(() => {
          if (!alignment.signal.aborted && location.hash === "#" + initialSection.id) {
            initialSection.scrollIntoView({ block: "start", behavior: "instant" });
          }
          alignment.abort();
        });
      }, { once: true });
    }
    const readingPosition = body.dataset.readingRevision && keepReadingPosition(body, sections, header, () => schedule());
    let frame = 0;
    let current;
    const measure = () => {
      const top = header.getBoundingClientRect().bottom;
      const nav = installedNav?.getBoundingClientRect();
      const viewport = window.visualViewport;
      const bottom = Math.min(nav?.height ? nav.top : Infinity,
        viewport ? viewport.offsetTop + viewport.height : window.innerHeight);
      const rect = body.getBoundingClientRect();
      const distance = rect.height - (bottom - top);
      const value = distance > 0 ? 100 * (top - rect.top) / distance : (rect.bottom <= bottom ? 100 : 0);
      progress.value = Math.max(0, Math.min(100, value));
      const scrollPadding = Number.parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
      const anchorLine = Math.max(top, scrollPadding) + 6;
      const section = sections.findLast((heading) => heading.getBoundingClientRect().top <= anchorLine);
      if (section !== current) {
        current = section;
        for (const link of links) {
          if (link.hash === "#" + current?.id) link.setAttribute("aria-current", "location");
          else link.removeAttribute("aria-current");
        }
      }
      return { short: distance <= 0, visible: rect.top < bottom && rect.bottom > top,
        percent: progress.value, section, anchorLine };
    };
    const updateReading = () => {
      frame = 0;
      const position = measure();
      readingPosition?.capture(position);
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(updateReading);
    };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    window.addEventListener("pageshow", schedule);
    window.visualViewport?.addEventListener("resize", schedule);
    window.visualViewport?.addEventListener("scroll", schedule);
    reading.addEventListener("load", schedule, true);
    contents?.addEventListener("toggle", schedule);
    if (typeof ResizeObserver === "function") {
      const observer = new ResizeObserver(schedule);
      for (const element of [reading, body, header, installedNav]) {
        if (element) observer.observe(element);
      }
    }
    updateReading();
    progress.hidden = false;
  }

  function keepReadingPosition(body, sections, header, schedule) {
    const controls = reading.querySelector("[data-reading-controls]");
    if (!controls) return null;
    const openingActions = reading.querySelector(".authorial-actions-start");
    const shareField = openingActions?.querySelector("[data-share-url]");
    if (shareField) shareField.before(controls);
    const resume = controls.querySelector("[data-resume]");
    const clear = controls.querySelector("[data-clear-progress]");
    const status = reading.querySelector("[data-progress-status]");
    const canonical = document.querySelector('link[rel="canonical"]');
    const path = canonical ? new URL(canonical.href).pathname : location.pathname;
    const key = progressKey(path, body.dataset.readingRevision);
    const starts = [body, ...sections];
    const resumePercent = resume.querySelector("[data-resume-percent]");
    const resumeLabel = resume.querySelector(".resume-label")?.textContent || resume.textContent;
    const savedPercent = resumePercent && document.createElement("span");
    if (resumePercent) {
      savedPercent.className = "authorial-saved-percent";
      savedPercent.hidden = true;
      iconAction(resume, "continue", resumeLabel);
      resume.append(resumePercent);
      controls.prepend(savedPercent);
    }
    const navigation = performance.getEntriesByType("navigation")[0]?.type;
    const requested = location.hash === continueHash && navigation === "navigate";
    let allowResume = !location.hash && navigation !== "back_forward";
    let raw = readRawProgress(key);
    let pending;
    let timer;
    let scrollingUntil = 0;
    let moved = false;
    let gesture = false;
    let readingMetric;
    let readingStarted;
    let passedMiddle = false;

    function resetReadingMetric() {
      readingMetric = undefined;
      readingStarted = undefined;
      passedMiddle = false;
    }

    function render() {
      const record = parseProgress(raw, sections.length);
      const canResume = allowResume && record && record.percent < 100;
      if (document.activeElement === resume && !canResume && record) clear.focus();
      else if (controls.contains(document.activeElement) && !record) status.focus({ preventScroll: true });
      resume.hidden = !canResume;
      controls.hidden = !record;
      const percent = record ? formatPercent.format(record.percent / 100) : "";
      if (resumePercent) {
        if (resumePercent.textContent !== percent) resumePercent.textContent = percent;
        resume.setAttribute("aria-label", percent ? resumeLabel + " (" + percent + ")" : resumeLabel);
        savedPercent.hidden = !record || Boolean(canResume);
        const summary = record ? progressText(record) : "";
        if (savedPercent.textContent !== summary) savedPercent.textContent = summary;
      } else {
        resume.textContent = percent ? resumeLabel + " (" + percent + ")" : resumeLabel;
      }
    }

    function flush() {
      clearTimeout(timer);
      timer = undefined;
      if (!pending) return;
      const value = JSON.stringify({ ...pending, reset: parseReadingValue(raw)?.reset });
      pending = undefined;
      try {
        const stored = localStorage.getItem(key);
        if (stored === raw && stored !== value) {
          localStorage.setItem(key, value);
          raw = value;
          status.textContent = "";
          if (!document.hidden) render();
        }
      } catch { /* Leave the article and its offline actions usable. */ }
    }

    function bounds(index) {
      const start = starts[index].getBoundingClientRect().top;
      const end = starts[index + 1]?.getBoundingClientRect().top ?? body.getBoundingClientRect().bottom;
      return { start, end };
    }

    function resumeReading() {
      const record = parseProgress(readRawProgress(key), sections.length);
      if (!record || record.percent === 100) return;
      const index = record.section;
      scrollingUntil = 0;
      moved = gesture = false;
      const position = () => {
        const { start, end } = bounds(index);
        return start + (end - start) * record.offset;
      };
      const target = position();
      const focusTarget = [...body.children].find((element) => {
        const rect = element.getBoundingClientRect();
        return rect.height && rect.bottom > target;
      }) || starts[index];
      if (!focusTarget.hasAttribute("tabindex")) focusTarget.tabIndex = -1;
      focusTarget.focus({ preventScroll: true });
      // Focus and text enlargement can reflow the article before the next paint.
      requestAnimationFrame(() => {
        const padding = Number.parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
        const top = Math.max(header.getBoundingClientRect().bottom, padding);
        window.scrollBy({ top: position() - top - 6, behavior: "instant" });
      });
    }

    resume.addEventListener("click", resumeReading);
    clear.addEventListener("click", () => {
      try {
        // Keep a unique reset marker so an empty position cannot look unchanged to another tab.
        const reset = crypto.getRandomValues(new Uint32Array(4)).join("-");
        const cleared = JSON.stringify({ reset });
        localStorage.setItem(key, cleared);
        raw = cleared;
        pending = undefined;
        scrollingUntil = 0;
        moved = gesture = false;
        status.textContent = status.dataset.cleared;
        render();
      } catch { status.textContent = status.dataset.failed; }
    });
    if (location.hash === continueHash) {
      history.replaceState(history.state, "", location.pathname + location.search);
      allowResume = navigation !== "back_forward";
    }
    render();
    if (requested) window.addEventListener("load", () => requestAnimationFrame(resumeReading), { once: true });

    onProgressChange((event) => {
      if (event.type === "pageshow" && event.persisted) allowResume = false;
      const latest = readRawProgress(key);
      if (raw !== latest) {
        pending = undefined;
        scrollingUntil = 0;
        moved = gesture = false;
        raw = latest;
      }
      render();
    });
    window.addEventListener("hashchange", () => {
      scrollingUntil = 0;
      resetReadingMetric();
    });
    window.addEventListener("pagehide", () => {
      flush();
      scrollingUntil = 0;
      resetReadingMetric();
    });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        flush();
        resetReadingMetric();
      }
      else render();
    });
    window.addEventListener("offline", resetReadingMetric);

    const startScroll = (event) => {
      if (!event.isTrusted || event.ctrlKey || event.metaKey || event.altKey) return;
      scrollingUntil = performance.now() + 800;
      gesture = true;
      readingMetric ??= globalThis.beginPortfolioMetric?.("article_read_complete", event);
      schedule();
    };
    window.addEventListener("wheel", startScroll, { passive: true });
    window.addEventListener("touchmove", startScroll, { passive: true });
    window.addEventListener("pointerdown", (event) => {
      if (event.clientX >= document.documentElement.clientWidth) startScroll(event);
    });
    window.addEventListener("keydown", (event) => {
      if (!["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(event.key) ||
          event.target.closest?.("input, textarea, select, [contenteditable]") ||
          (event.key === " " && event.target.closest?.("button, summary"))) return;
      startScroll(event);
    });
    window.addEventListener("scroll", () => {
      const now = performance.now();
      if (now < scrollingUntil) {
        // Keep tracking momentum and smooth scrolling from the current gesture.
        scrollingUntil = now + 800;
        moved = true;
      }
    }, { passive: true });

    return {
      capture({ short, visible, percent, section, anchorLine }) {
        const readingScroll = moved || (gesture && short);
        moved = gesture = false;
        if (readingMetric && readingScroll && !short && visible && !document.hidden) {
          const now = performance.now();
          if (percent >= 10 && percent < 50) readingStarted ??= now;
          if (readingStarted !== undefined && percent >= 50 && percent < 90) passedMiddle = true;
          if (percent >= 100) {
            if (passedMiddle && now - readingStarted >= 30000) readingMetric();
            resetReadingMetric();
          }
        }
        if (!readingScroll || (short && !visible) || percent < minimumProgress ||
            parseProgress(raw, sections.length)?.percent === 100) return;
        if (percent === 100) {
          pending = { percent: 100 };
          flush();
        } else {
          const index = sections.indexOf(section) + 1;
          const { start, end } = bounds(index);
          const offset = Math.max(0, Math.min(1, (anchorLine - start) / Math.max(end - start, 1)));
          pending = { percent: Math.min(99, Math.round(percent)),
            section: index, offset: Math.round(offset * 1000) / 1000 };
          timer ??= setTimeout(flush, 1000);
        }
      },
    };
  }

  const diagram = reading?.querySelector(".authorial-figure-dialog");
  if (typeof diagram?.showModal === "function") {
    const stage = diagram.querySelector(".authorial-figure-stage");
    const close = diagram.querySelector("[data-close-figure]");
    let trigger;
    const updateStage = () => {
      if (!diagram.open) return;
      const scrollable = stage.scrollWidth > stage.clientWidth || stage.scrollHeight > stage.clientHeight;
      stage.tabIndex = scrollable ? 0 : -1;
    };
    window.addEventListener("resize", updateStage);
    for (const link of reading.querySelectorAll("[data-authorial-figure]")) {
      link.querySelector("[data-figure-label]").hidden = false;
      link.setAttribute("aria-haspopup", "dialog");
      link.addEventListener("click", (event) => {
        if (!plainClick(event) || diagram.open) return;
        event.preventDefault();
        trigger = link;
        link.focus({ preventScroll: true });
        const image = link.querySelector("img").cloneNode();
        image.addEventListener("load", updateStage, { once: true });
        stage.replaceChildren(image);
        diagram.showModal();
        document.documentElement.classList.add("authorial-figure-open");
        stage.scrollTo(0, 0);
        updateStage();
      });
    }
    diagram.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      const last = stage.tabIndex === 0 ? stage : close;
      const active = document.activeElement;
      if (last !== close && active !== (event.shiftKey ? close : last)) return;
      event.preventDefault();
      (event.shiftKey ? last : close).focus();
    });
    close.addEventListener("click", () => diagram.close());
    diagram.addEventListener("close", () => {
      if (diagram.open) return;
      document.documentElement.classList.remove("authorial-figure-open");
      // Native closure restores focus before this event. The reader may already have moved on.
      if (document.activeElement === document.body || diagram.contains(document.activeElement)) {
        trigger?.focus({ preventScroll: true });
      }
      stage.replaceChildren();
    });
  }
})();
