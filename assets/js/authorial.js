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
  const progressText = (record) => record.percent === 100 ? finished :
    inProgress + " · " + formatPercent.format(record.percent / 100);
  const onProgressChange = (refresh) => {
    window.addEventListener("storage", (event) => {
      if (event.key === null || event.key.startsWith(progressPrefix + language + ":")) refresh(event);
    });
    window.addEventListener("pageshow", refresh);
  };
  if (document.querySelector("[data-authorial-copies]")) {
    // Offline reading verifies the cached copy before presenting these controls.
    window.authorialReading = {
      read: (path, metadata) => parseProgress(readRawProgress(progressKey(path, metadata.revision)), metadata.sections),
      progressText, continueReading, continueHash, onProgressChange,
    };
    return;
  }

  for (const thumbnail of document.querySelectorAll(".authorial-thumbnail")) {
    const image = new Image();
    image.alt = "";
    image.decoding = "async";
    image.loading = thumbnail.hasAttribute("data-lazy") ? "lazy" : "eager";
    image.addEventListener("error", () => image.remove(), { once: true });
    image.src = thumbnail.dataset.cover;
    thumbnail.append(image);
  }

  const search = document.querySelector("#article-search");
  const topic = document.querySelector("#article-tag");
  const controls = document.querySelector(".authorial-controls");
  const empty = document.querySelector(".authorial-no-results");
  const cards = [...document.querySelectorAll(".authorial-list .authorial-card")];
  const results = document.querySelector(".authorial-result-tools");
  const navigationKey = "authorial-navigation";
  const plainClick = (event) => event.button === 0 && !event.defaultPrevented &&
    !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey;
  const searchText = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/(^|[^a-z0-9#+.])(?:c#|c\s+sharp)(?=$|[^a-z0-9#+])/g, "$1csharp")
    .replace(/(^|[^a-z0-9.])\.net\b/g, "$1dotnet")
    .replace(/\b(?:complex\s+types|tipos\s+complexos|tipos\s+complejos)\b/g, "complex-types");
  const cleanQuery = (value) => value && value.length <= 160 && !/[\u0000-\u001f\u007f\ufffd]/.test(value)
    ? value.trim().replace(/\s+/g, " ") : "";

  if (cards.some((card) => card.dataset.readingRevision)) {
    const refreshReadingStates = () => {
      for (const card of cards) {
        const state = card.querySelector("[data-reading-state]");
        const resume = card.querySelector('[data-article-open="continue"]');
        if (!state || !resume) continue;
        const key = progressKey(resume.pathname, card.dataset.readingRevision);
        const record = parseProgress(readRawProgress(key), Number(card.dataset.readingSections));
        if (!resume.hidden && (!record || record.percent === 100) && document.activeElement === resume) {
          card.querySelector('[data-article-open="title"]').focus({ preventScroll: true });
        }
        state.textContent = record ? progressText(record) : "";
        state.hidden = !record;
        resume.hidden = !record || record.percent === 100;
      }
    };
    refreshReadingStates();
    onProgressChange(refreshReadingStates);
  }

  function filterUrl(query, tag) {
    const url = new URL(location.href);
    url.searchParams.delete("q");
    url.searchParams.delete("tag");
    if (query) url.searchParams.set("q", query);
    if (tag) url.searchParams.set("tag", tag);
    return url;
  }

  if (search && topic && controls && empty && cards.length) {
    const entries = cards.map((card) => ({
      card,
      text: searchText(card.dataset.search ?? card.textContent),
      tags: card.dataset.tags.split(" "),
    }));
    const filter = () => {
      const terms = searchText(cleanQuery(search.value)).split(" ").filter(Boolean);
      const tag = topic.value;
      let visible = 0;
      for (const { card, text, tags } of entries) {
        card.hidden = !terms.every((term) => text.includes(term)) || Boolean(tag && !tags.includes(tag));
        if (!card.hidden) visible += 1;
      }
      empty.hidden = visible !== 0;
      return visible;
    };
    controls.hidden = false;
    if (results) {
      enhanceIndex(filter);
    } else {
      // An older index can still load the shared script during a site update.
      search.addEventListener("input", filter);
      topic.addEventListener("change", filter);
    }
  }

  function enhanceIndex(filter) {
    const count = results.querySelector('[role="status"]');
    const clear = results.querySelector("[data-clear-filters]");
    const topics = [...document.querySelectorAll(".authorial-list [data-topic]")];
    const articleLinks = [...document.querySelectorAll("[data-article-open]")];
    const knownTags = new Set([...topic.options].map((option) => option.value));
    const numbers = new Intl.NumberFormat(document.documentElement.lang);
    let typingTag = null;
    let updateTimer;

    function render() {
      const visible = filter();
      const label = (visible === 1 ? count.dataset.one : count.dataset.many)
        .replace("{count}", numbers.format(visible));
      if (count.textContent !== label) count.textContent = label;
      const query = cleanQuery(search.value);
      clear.hidden = !query && !topic.value;
      for (const link of topics) {
        const tag = link.dataset.topic;
        link.href = filterUrl(query, tag);
        if (tag === topic.value) link.setAttribute("aria-current", "true");
        else link.removeAttribute("aria-current");
      }
    }

    function writeFilters(method, tag = topic.value) {
      clearTimeout(updateTimer);
      const url = filterUrl(cleanQuery(search.value), tag);
      if (url.href === location.href) return false;
      history[method]({}, "", url);
      return true;
    }

    function readFilters() {
      clearTimeout(updateTimer);
      typingTag = null;
      const params = new URL(location.href).searchParams;
      const query = params.getAll("q");
      const tags = params.getAll("tag");
      search.value = query.length === 1 ? cleanQuery(query[0]) : "";
      topic.value = tags.length === 1 && knownTags.has(tags[0]) ? tags[0] : "";
      if (params.has("q") || params.has("tag")) writeFilters("replaceState");
      render();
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
    }

    results.hidden = false;
    readFilters();
    search.addEventListener("input", () => {
      if (typingTag === null) {
        if (writeFilters("pushState")) typingTag = topic.value;
      } else {
        clearTimeout(updateTimer);
        updateTimer = setTimeout(() => writeFilters("replaceState", typingTag), 180);
      }
      render();
    });
    search.addEventListener("blur", finishTyping);
    topic.addEventListener("change", () => updateTopic(topic.value));
    clear.addEventListener("click", () => {
      finishTyping();
      search.value = "";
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
        history.replaceState({ authorialPosition: {
          article, action: link.dataset.articleOpen, scrollY: window.scrollY,
        } }, "");
        try {
          const index = location.origin + location.pathname + location.search;
          sessionStorage.setItem(navigationKey, JSON.stringify({ article, index }));
        } catch { /* Browser history and plain links still work. */ }
      });
    }
    window.addEventListener("popstate", readFilters);
    window.addEventListener("pagehide", finishTyping);
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted && performance.getEntriesByType("navigation")[0]?.type !== "back_forward") return;
      readFilters();
      const position = history.state?.authorialPosition;
      if (!position) return;
      const visibleLinks = articleLinks.filter((item) => item.pathname === position.article &&
        !item.hidden && !item.closest(".authorial-card").hidden);
      const link = visibleLinks.find((item) => item.dataset.articleOpen === position.action) ||
        visibleLinks.find((item) => item.dataset.articleOpen === "title");
      if (!link) return;
      requestAnimationFrame(() => {
        link.focus({ preventScroll: true });
        window.scrollTo({ top: position.scrollY, behavior: "instant" });
      });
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
      share.addEventListener("click", async () => {
        status.textContent = "";
        try { await navigator.share(data); }
        catch { /* Copy remains available after the share sheet closes. */ }
      });
    }
    copy.addEventListener("click", async () => {
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(data.url);
        url.hidden = true;
        status.textContent = status.dataset.copied;
      } catch { offerManualCopy(); }
    });
  }

  const reading = document.querySelector(".authorial-reading");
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
    const resume = controls.querySelector("[data-resume]");
    const clear = controls.querySelector("[data-clear-progress]");
    const status = reading.querySelector("[data-progress-status]");
    const canonical = document.querySelector('link[rel="canonical"]');
    const path = canonical ? new URL(canonical.href).pathname : location.pathname;
    const key = progressKey(path, body.dataset.readingRevision);
    const starts = [body, ...sections];
    const resumePercent = resume.querySelector("[data-resume-percent]");
    const resumeLabel = resume.querySelector(".resume-label")?.textContent || resume.textContent;
    const navigation = performance.getEntriesByType("navigation")[0]?.type;
    const requested = location.hash === continueHash && navigation === "navigate";
    let allowResume = !location.hash && navigation !== "back_forward";
    let raw = readRawProgress(key);
    let pending;
    let timer;
    let scrollingUntil = 0;
    let moved = false;
    let gesture = false;

    function render() {
      const record = parseProgress(raw, sections.length);
      const canResume = allowResume && record && record.percent < 100;
      if (document.activeElement === resume && !canResume && record) clear.focus();
      else if (controls.contains(document.activeElement) && !record) status.focus({ preventScroll: true });
      resume.hidden = !canResume;
      controls.hidden = !record;
      const suffix = canResume ? " (" + formatPercent.format(record.percent / 100) + ")" : "";
      if (resumePercent) {
        if (resumePercent.textContent !== suffix) resumePercent.textContent = suffix;
        resume.setAttribute("aria-label", resumeLabel + suffix);
      } else if (resume.textContent !== resumeLabel + suffix) {
        resume.textContent = resumeLabel + suffix;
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
    window.addEventListener("hashchange", () => { scrollingUntil = 0; });
    window.addEventListener("pagehide", () => { flush(); scrollingUntil = 0; });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) flush();
      else render();
    });

    const startScroll = (event) => {
      if (!event.isTrusted || event.ctrlKey || event.metaKey || event.altKey) return;
      scrollingUntil = performance.now() + 800;
      gesture = true;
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
